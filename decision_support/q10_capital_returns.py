"""BH05-P1 · Sinh lời trên vốn của một doanh nghiệp sản xuất giả lập.

Biên vào là một lịch sử ô đã bung. Chỉ dùng bộ đọc giờ của Q06 và bộ xét
câu hỏi của Q10. Mỗi lần đọc dựng lại căn cứ tại mốc cắt, không lưu kết quả.
"""

from dataclasses import dataclass
from datetime import timedelta, timezone
from fractions import Fraction
from hashlib import sha256
from operator import sub
from pathlib import Path
import re

from tools.experience_audit import NOTEBOOK, parse_lessons

from . import experience as exp
from .q0607 import facts_v2 as q06


_HEADER = dict(spec="BH05-P1", namespace="SYNTHETIC", entity="SYNTH_MFG_05",
               scope="CONSOLIDATED", authority="SYNTHETIC_ISSUER",
               money="VND_10^9", shares="COMMON_10^6")
_YEARS = (2021, 2022, 2023, 2024, 2025)
_STOCKS = ("E", "NCI", "D")
_FUNDING = ("draw", "repay", "issue_cash", "issue_shares")
_FLOWS = ("PAT_parent", "PAT_group", "EBIT", *_FUNDING)
_AXES = ("published_at", "available_at", "received_at", "recorded_at")
_BOOK_SHA = "08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332"
_ROW_SHA = "8407bfef15db3b7aaaddd4c0ca499ddadcaeb3d89d70dbd2fad3cc9299816cf4"


def _shape(obj, fields):
    if type(obj) is not dict or set(obj) != set(fields):
        raise ValueError("Sai cấu trúc bản ghi BH05-P1")


def _validate(req):
    # Bản tóm tắt cũ tùy chọn chỉ là đối chứng khi phát lại. Không đọc nội dung.
    fields = set(_HEADER) | {"panel", "years", "cutoff", "assumptions", "times_order",
                             "original_times", "data", "updates"}
    if type(req) is dict and "stale_summary" in req:
        fields.add("stale_summary")
    _shape(req, fields)
    if (any(req[k] != v for k, v in _HEADER.items())
            or type(req["panel"]) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", req["panel"])
            or req["times_order"] != list(_AXES) or type(req["updates"]) is not list
            or req["years"] != list(_YEARS) or any(type(y) is not int for y in req["years"])):
        raise ValueError("Sai định danh, phạm vi, đơn vị, năm hoặc trục thời gian")
    cut = q06.ts(req["cutoff"])
    p = req["assumptions"]
    _shape(p, ("id", "tax", "excess_cash", "stress_year", "stress_reason", "fixed_at"))
    fixed = q06.ts(p["fixed_at"])
    if (fixed != q06.ts("2020-12-31T08:00:00+07:00") or fixed > cut
            or p["id"] != "P1" or p["tax"] != "1/5"
            or type(p["excess_cash"]) is not int or p["excess_cash"] != 0
            or type(p["stress_year"]) is not int or p["stress_year"] != 2023
            or p["stress_reason"] != "Giả định nhu cầu ngành giảm, cố định trước mọi biến thể."):
        raise ValueError("Sai giả định P1 đã chốt trước kỳ quan sát")
    _shape(req["original_times"], map(str, (2020, *_YEARS)))
    _shape(req["data"], (*_STOCKS, *_FLOWS))
    for metric, series in req["data"].items():
        if type(series) is not list or len(series) != len(_YEARS) + (metric in _STOCKS):
            raise ValueError("Sai số kỳ của " + metric)
    return cut


def _amount(metric, number):
    if number is not None and (type(number) is not int or
                               (metric in ("D", *_FUNDING) and number < 0)):
        raise ValueError("Sai kiểu hoặc dấu của " + metric)


def _read(req, cut):
    # heads kiểm cả chuỗi được giao, kể cả đuôi sau giờ cắt. Chỉ visible
    # và history mới đi sang phép tính và báo cáo.
    heads, visible, history, prefix = {}, {}, [], []
    for year in (2020, *_YEARS):
        stamp = req["original_times"][str(year)]
        moment = q06.ts(stamp)
        if moment < q06.ts(f"{year + 1}-01-01T00:00:00+07:00"):
            raise ValueError("Công bố trước khi kết thúc kỳ")
        for metric in (_STOCKS if year == 2020 else (*_STOCKS, *_FLOWS)):
            key = f'{req["panel"]}.{metric}.{year}'
            value = req["data"][metric][year - (2020 if metric in _STOCKS else 2021)]
            _amount(metric, value)
            vid = key + ".v1"
            heads[vid] = (key, metric, 1, (moment,) * 4)
            if moment <= cut:
                row = dict(id=vid, supersedes=None, value=value, times=[stamp] * 4,
                           reason="MISSING" if value is None else "ORIGINAL")
                visible[key] = row
                history.append(row)

    previous = None
    for update in req["updates"]:
        _shape(update, ("id", "supersedes", "value", "reason", "times"))
        times = update["times"]
        if type(times) is not list or len(times) != 4:
            raise ValueError("Cần đủ bốn mốc của bản cập nhật")
        instants = tuple(q06.ts(t) for t in times)
        parent = update["supersedes"]
        if type(parent) is not str or parent not in heads:
            raise ValueError("Bản cập nhật phải thay đúng phiên bản liền trước")
        key, metric, n, prior = heads.pop(parent)
        vid, value = update["id"], update["value"]
        _amount(metric, value)
        if (vid != f"{key}.v{n + 1}"
                or update["reason"] != ("WITHDRAWN" if value is None else "RESTATED")):
            raise ValueError("Sai định danh, phiên bản hoặc lý do sửa")
        if (instants != tuple(sorted(instants)) or instants[-1] <= prior[-1]
                or any(t < old for t, old in zip(instants, prior))
                or (previous is not None and instants[-1] < previous)):
            raise ValueError("Sai thứ tự công bố, tiếp nhận hoặc ghi sổ")
        previous = instants[-1]
        heads[vid] = key, metric, n + 1, instants
        if instants[-1] <= cut:  # Đã kiểm cả bốn mốc không giảm.
            row = dict(update, times=times.copy())
            visible[key] = row
            history.append(row)
            prefix.append(vid)

    trace = dict(_HEADER, panel=req["panel"], cutoff=req["cutoff"], years=list(_YEARS),
                 times_order=list(_AXES), assumptions=req["assumptions"].copy(),
                 history=history, resolved={k: v["id"] for k, v in visible.items()})
    return visible, trace, prefix


@dataclass(frozen=True)
class _Result:
    value: int | Fraction | None
    ids: tuple = ()
    gaps: tuple = ()


def _compute(formula, *args):
    """Một danh sách toán hạng quyết định cả trị, căn cứ và phạm vi rút."""
    gaps = tuple(dict.fromkeys(g for arg in args for g in arg.gaps))
    if gaps:
        return _Result(None, gaps=gaps)
    ids = tuple(dict.fromkeys(i for arg in args for i in arg.ids))
    return _Result(formula(*(arg.value for arg in args)), ids)


def _calculate(trace, visible):
    required, usable, boundaries = [], [], {}

    def read(metric, year):
        key = f'{trace["panel"]}.{metric}.{year}'
        row = visible.get(key)
        required.append(key if row is None else row["id"])
        if row is None:
            return _Result(None, gaps=(key + ":NOT_AVAILABLE",))
        if row["value"] is None:
            return _Result(None, gaps=(row["id"] + ":" + row["reason"],))
        usable.append(row["id"])
        return _Result(row["value"], (row["id"],))

    def positive(amount, code, label=None):
        if amount.value is not None and amount.value <= 0:
            gap = (label or amount.ids[0]) + ":" + code
            boundaries[gap] = list(amount.ids)
            return _Result(None, gaps=(gap,))
        return amount

    equity, capital, debt = [], [], []
    for year in (2020, *_YEARS):
        e, nci, d = (read(m, year) for m in _STOCKS)
        debt.append(d)
        ic = _compute(lambda a, b, c: a + b + c, e, nci, d)
        equity.append(positive(e, "NONPOSITIVE_EQUITY_BOUNDARY"))
        capital.append(positive(ic, "NONPOSITIVE_IC_BOUNDARY", f'{trace["panel"]}.IC.{year}'))

    def differences(series):
        return [_compute(sub, b, a) for a, b in zip(series, series[1:])]

    flows = {m: [read(m, year) for year in _YEARS] for m in _FLOWS if m != "PAT_group"}
    finance = {"debt_delta": differences(debt), **{k: flows[k] for k in _FUNDING}}
    for delta, draw, repay in zip(finance["debt_delta"], flows["draw"], flows["repay"]):
        net = _compute(sub, draw, repay)
        if net.value is not None and delta.value is not None and net.value != delta.value:
            raise ValueError("Biến động nợ không khớp vay thực nhận trừ trả gốc")

    p = trace["assumptions"]
    stress = _YEARS.index(p["stress_year"])

    def rates(profits, balances, factor):
        def ratio(profit, start, end):
            return Fraction(2 * profit, start + end) * factor
        return [_compute(ratio, profit, balances[i], balances[i + 1])
                for i, profit in enumerate(profits)]

    roe = rates(flows["PAT_parent"], equity, 1)
    roic = rates(flows["EBIT"], capital, 1 - Fraction(p["tax"]))
    ratios = (roe, roic)
    lows = [_compute(min, *series) for series in ratios]
    years = [None if low.gaps else [y for y, item in zip(_YEARS, series) if item.value == low.value]
             for low, series in zip(lows, ratios)]
    changes = [_compute(sub, series[stress], series[stress - 1]) for series in ratios]
    result = dict(roe=roe, roic=roic, min5=lows, stress_diff=changes,
                  pat_change=differences(flows["PAT_parent"]))
    values, evidence, reasons = {}, {"invalid_boundaries": boundaries}, {}

    def encode(name, items):
        numbers, refs = [], []
        for i, item in enumerate(items):
            if item.gaps:
                reasons[f"{name}[{i}]"] = list(item.gaps)
            numbers.append(str(item.value) if isinstance(item.value, Fraction) else item.value)
            refs.append(list(item.ids))
        return numbers, refs

    for name, items in result.items():
        values[name], evidence[name] = encode(name, items)
    values["min5_years"] = years
    evidence["min5_years"] = [ids.copy() for ids in evidence["min5"]]
    for i, low in enumerate(lows):
        if low.gaps:
            reasons[f"min5_years[{i}]"] = list(low.gaps)
    values["finance"], evidence["finance"] = {}, {}
    for name, items in finance.items():
        values["finance"][name], evidence["finance"][name] = encode("finance." + name, items)
    values["unknown"] = sorted({reason for group in reasons.values() for reason in group})
    outside = True if boundaries else (None if any(x.gaps for x in equity + capital) else False)
    return values, evidence, reasons, tuple(required), tuple(usable), outside


def _question(cut, required, usable, outside):
    raw = (Path(__file__).resolve().parents[1] / NOTEBOOK).read_bytes()
    if sha256(raw).hexdigest() != _BOOK_SHA:
        raise ValueError("Sai dấu sổ kinh nghiệm")
    book = {r.id: r for r in parse_lessons(raw.decode("utf-8"))}
    ref = book.get("BH-5")
    author, title = "Warren Buffett", "thư gửi cổ đông Berkshire Hathaway"
    if (ref is None or ref.line_number != 30 or sha256(ref.original_line.encode()).hexdigest() != _ROW_SHA
            or ref.source != author + ", " + title or ref.source_tier != "NHỚ"):
        raise ValueError("Sai nguồn BH-5")
    rule = exp.ExperienceRule(
        "BH05-P1", (ref.id,), ref.question, exp.SourceAttribution(ref.source_tier, author, title),
        ("VN",), ("MANUFACTURING",), ("NON_FINANCIAL",), ("FUNDAMENTAL_RESEARCH",), 1826, 1826,
        "Năm năm dương lịch 2021–2025, cùng phạm vi hợp nhất và cùng giả định P1.",
        (exp.ExceptionCondition("BOUNDARY", "Có mốc vốn chủ mẹ hoặc vốn đầu tư không dương."),),
        "Lãi mẹ có thể tăng trong khi ROIC giảm và dư nợ cuối kỳ bằng đầu kỳ.",
        "So từng tỷ suất năm nhu cầu giảm với năm trước rồi kiểm các dòng tài trợ riêng.",
        required, (), ref.opposing_view + ". Sổ không dẫn một mã bài đối lập cụ thể.",
    )
    try:
        day = cut.astimezone(timezone(timedelta(hours=7))).date().isoformat()
    except OverflowError as exc:
        raise ValueError("Mốc cắt ngoài lịch Việt Nam") from exc
    context = exp.ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL",
                                       "FUNDAMENTAL_RESEARCH", 1826, day)
    balances = tuple(i for i in usable if i.split(".")[1] in _STOCKS)
    app = exp.ExperienceApplication(rule.id, context, usable,
                                    (exp.ExceptionCheck("BOUNDARY", outside, balances),), ())
    check = exp.evaluate_application(rule, app, available_fact_ids=usable, known_lesson_ids=tuple(book))
    if (check.status not in {"APPLICABLE_FOR_RESEARCH", "INSUFFICIENT_EVIDENCE", "EXCLUDED"}
            or check.question != (ref.question if check.status == "APPLICABLE_FOR_RESEARCH" else None)
            or check.attribution_status != "UNVERIFIED" or check.profitability_status != "UNTESTED"
            or check.financial_fact_verified or check.execution_authorized):
        raise ValueError("BH-5 vượt phạm vi câu hỏi nghiên cứu")
    controls = dict(lesson_id=ref.id, ledger_sha256=_BOOK_SHA, ledger_row_sha256=_ROW_SHA,
                    namespace="SYNTHETIC", source_tier=ref.source_tier, requested_output=app.requested_output,
                    source_label=ref.source, tier=ref.source_tier, verified=False,
                    use=app.requested_output, economic_edge="NOT_VALIDATED", advantage="UNKNOWN",
                    decision_authorized=False, execution_available=False, decision_effect="NONE",
                    attribution_status=check.attribution_status, profitability_status=check.profitability_status,
                    financial_fact_verified=check.financial_fact_verified,
                    execution_authorized=check.execution_authorized)
    application = dict(status=check.status, reasons=list(check.reasons), question=check.question,
                       as_of=day, rule_id=rule.id, opposing_view=ref.opposing_view,
                       supporting_case_fact_ids=list(usable), exception=outside)
    return controls, application


def _explain(report, application):
    def show(amount):
        return "chưa biết" if amount is None else str(amount)

    text = ["Số hợp nhất giả lập, tỷ suất theo thang 1. P1 ấn định trước năm 2023 là năm giảm nhu cầu."]
    for i, metric in enumerate(("roe", "roic")):
        years = report["min5_years"][i]
        low = "chưa đủ năm để xác định" if years is None else (
            f'{report["min5"][i]} vào năm ' + ", ".join(map(str, years)))
        text.append(f'{metric.upper()} năm 2023 là {show(report[metric][2])}, '
                    f'chênh so với 2022 là {show(report["stress_diff"][i])}. Đáy năm năm {low}.')
    for i, year in enumerate(_YEARS):
        change = report["pat_change"][i - 1] if i else None
        funding = {k: series[i] for k, series in report["finance"].items()}
        if (change is not None and change > 0) or any(v != 0 for v in funding.values()):
            f = {k: show(v) for k, v in funding.items()}
            profit = "" if not i else f"chênh lãi mẹ {show(change)} tỷ VND, "
            text.append(f'Năm {year}, {profit}vay {f["draw"]}, trả gốc {f["repay"]}, '
                        f'chênh dư nợ {f["debt_delta"]} tỷ VND. Số cổ phiếu mới bán lấy tiền '
                        f'(triệu) là {f["issue_shares"]}, số thu (tỷ VND) là {f["issue_cash"]}.')
    if report["unknown"]:
        text.append("Chỉ rút phần phụ thuộc vào " + ", ".join(report["unknown"]) + ".")
    if application["question"]:
        text.append("Câu hỏi từ sổ ở mức NHỚ, chưa đối chiếu nguyên tác. " + application["question"])
    else:
        text.append("Chưa áp dụng trọn câu hỏi ở mức NHỚ của sổ. Chưa đối chiếu nguyên tác.")
    text.append("Tăng tốc gần đây theo góc nhìn sổ gắn với O’Neil vẫn có thể đi cùng một năm suy giảm. "
                "ROE dùng lãi và vốn chủ phổ thông của cổ đông mẹ. ROIC dùng EBIT hợp nhất sau thuế "
                "giả định 1/5 trên vốn bình quân gồm vốn chủ mẹ, NCI và nợ vay. P1 coi toàn bộ tài sản "
                "phục vụ hoạt động. Bình quân hai mốc không đo thời gian dùng vốn trong năm. "
                "Không suy phát hành từ thay đổi vốn chủ. Cần đối chiếu chứng từ và bảng biến động vốn. "
                "Chưa đủ căn cứ tính pha loãng, quy nguyên nhân hay kết luận về lợi thế cạnh tranh.")
    return " ".join(text)


def build_report(request):
    """Đọc một lịch sử BH05-P1. evidence cùng chỉ số với trị, [] khi phải rút.

    Các cặp dùng thứ tự ROE, ROIC. Dãy bắt đầu từ 2021, riêng pat_change từ
    2022. min5_years dùng đúng các căn cứ và điều kiện xác định của min5.
    """
    cut = _validate(request)
    visible, trace, prefix = _read(request, cut)
    values, evidence, reasons, required, usable, outside = _calculate(trace, visible)
    controls, application = _question(cut, required, usable, outside)
    return dict(values, controls=controls, application=application, prefix=prefix, trace=trace,
                evidence=evidence, null_reasons=reasons, owner_text=_explain(values, application))
