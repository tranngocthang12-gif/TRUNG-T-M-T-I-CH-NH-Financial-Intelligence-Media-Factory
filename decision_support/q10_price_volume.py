"""BH-20. Phân rã doanh thu giả lập, chỉ dùng để đặt câu hỏi nghiên cứu."""

from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re

from tools.experience_audit import NOTEBOOK, parse_lessons

from . import experience as exp
from .q0607 import facts_v2 as q06
from .q0607.registry import DocMeta
from .q0607.units import Rounding, Unit


_ENTITY = "SYNTH_MFG_NEXT_20"
_PREFIX = "SYNTHETIC_MFG_"
_MONEY = Unit("money", "VND", 9)
_INDEX = Unit("ratio", None, 0)
# Bí danh chỉ nhận dạng quan sát. So sánh khóa kinh tế riêng, kể cả scale_exp
# (không nằm trong FactVersion.key).
_FIELDS = {
    "REV24": ("B02", "REV", "2024", _MONEY, "doanh thu thuần năm gốc"),
    "REV25": ("B02", "REV", "2025", _MONEY, "doanh thu thuần năm sau"),
    "PRICE25": ("NOTE", "PRICE", "2025", _INDEX, "hệ số giá bán thuần"),
    "VOLUME25": ("NOTE", "VOLUME", "2025", _INDEX, "hệ số lượng tiêu thụ"),
}
_BOOK_SHA = "08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332"
_ROW_SHA = "9fcafcaa0c6a4a1bca627b2ad1a758a634565f0a51198ada2e5b7fab6774b515"


def _instant(value, field):
    # Nền Q06 này dùng datetime.fromisoformat, có thể lặng lẽ cắt phần lẻ.
    if type(value) is not str or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6}0{0,3})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", value
    ):
        raise ValueError(f"{field} cần thời điểm có múi giờ, chính xác tới microgiây")
    try:
        return q06.ts(value)
    except (ValueError, OverflowError) as error:
        raise ValueError(f"{field} không hợp lệ") from error


def _incompatible(alias, fact):
    statement, metric, year, unit, name = _FIELDS[alias]
    if fact.period != q06.Period(year + "-01-01", year + "-12-31", "FY"):
        return "PERIOD", f"{name} không phải dòng cả năm {year}"
    if fact.scope != "CONSOLIDATED":
        return "SCOPE", f"{name} chỉ của công ty mẹ, cần số hợp nhất"
    if fact.line != q06.LineItem(statement, "MFG_NEXT_01", "MFG_" + metric):
        return "METRIC", f"sai dòng báo cáo hoặc định nghĩa của {name}"
    given = fact.quantity.unit
    if given.dim != unit.dim:
        return "UNIT", f"{name} sai loại đơn vị, cần {unit.dim}"
    if given.currency != unit.currency:
        return "CURRENCY", f"{name} ghi bằng {given.currency}, cần cùng cơ sở VND"
    if given.scale_exp != unit.scale_exp:
        return "SCALE", f"{name} sai thang đo, cần lũy thừa {unit.scale_exp}"
    return None


def _read(store, cutoff, entity, cut):
    if not isinstance(store, q06.FactStore) or store.namespace != "SYNTHETIC":
        raise ValueError("store phải là FactStore có namespace SYNTHETIC")
    resolved, excluded, data, problems, revisions = {}, {}, {}, {}, {}
    mixed_price = False
    documents = store.docmeta.as_of(cutoff)
    for fact in store.known_observations(cutoff, require_recorded=True):
        if fact.entity != entity or fact.namespace != store.namespace:
            raise ValueError("store sai entity hoặc namespace")
        if not fact.source_doc_id.startswith(_PREFIX):
            raise ValueError("store sai source_doc_id")
        alias = fact.source_doc_id.removeprefix(_PREFIX)
        if alias not in _FIELDS:
            continue  # Ví dụ tồn kho không được dùng thay cho lượng bán.
        if alias in resolved:
            raise ValueError(f"{alias} có nhiều quan sát khác nhau")
        for field in ("published_at", "available_at", "received_at", "recorded_at"):
            if _instant(getattr(fact.times, field), f"{alias}.{field}") > cut:
                raise ValueError(f"{alias}.{field} sau cutoff")
        doc = fact.locator.doc_sha256
        vid = fact.version_id
        if store.versions.get(vid) != fact or store.doc_ids.get(doc) != fact.source_doc_id:
            raise ValueError(f"{alias} sai version_id hoặc source_doc_id")
        index = DocMeta(doc, fact.period.end, fact.scope, "SYNTHETIC_FILING_INDEX")
        if (fact.authority != "ISSUER" or not store.backed(doc, fact.authority, cutoff)
                or {d for d in documents if d.doc_sha256 == doc} != {index}):
            raise ValueError(f"{alias} thiếu quyền hoặc sai chỉ mục tài liệu")
        loc = fact.locator
        period = fact.period
        if (fact.canonical_metric is not None or loc.table_id != fact.line.statement
                or loc.row_code_on_page != fact.line.row_code or "MFG_" + loc.row_label != fact.line.row_code
                or loc.scope_header != fact.scope or loc.col_label != period.end
                or loc.period_header != f"{period.start}..{period.end}|{period.basis}"):
            raise ValueError(f"{alias} sai định danh dòng hoặc cột nguồn")
        if fact.rounding != Rounding("EXACT", 0):
            raise ValueError(f"{alias} chưa có số chính xác")
        result = store.resolve(fact.key, cutoff, require_recorded=True)
        if result["status"] != "RESOLVED" or result["head"] != fact:
            raise ValueError(f"{alias} không phân định được phiên bản Q06")
        resolved[alias] = vid
        statuses = store.status(vid, at=cutoff)
        issue = _incompatible(alias, fact)
        if {"CONFLICTED", "CONTRADICTED"} & set(statuses.values()):
            issue = "EVIDENCE", "chứng cứ Q06 mâu thuẫn hoặc bác bỏ phiên bản"
        if issue:
            excluded[alias], problems[alias] = issue
            if (alias == "PRICE25" and excluded[alias] == "METRIC"
                    and fact.line == q06.LineItem("NOTE", "MFG_NEXT_01", "MFG_MIXED_PRICE")):
                mixed_price = True
                problems[alias] = "giá của giỏ hàng thay đổi cơ cấu, cần giá riêng của cùng sản phẩm"
        else:
            data[alias] = Fraction(fact.quantity.value)
            if fact.supersedes is not None:
                revisions[alias] = fact.times.recorded_at
    for alias in _FIELDS:
        if alias not in resolved:
            problems[alias] = f"thiếu quan sát độc lập về {_FIELDS[alias][-1]} tại mốc chốt"
    trace = dict(entity=entity, cutoff=cutoff, head_at=store.head_at(cutoff), resolved=resolved)
    return trace, excluded, data, problems, revisions, mixed_price


# Mỗi phép tính và căn cứ tối thiểu của chính nó đi cùng nhau.
_FORMULAS = {
    "delta": (("REV24", "REV25"), lambda a, b: b - a),
    "growth": (("REV24", "REV25"), lambda a, b: (b - a) / a),
    "price_effect": (("REV24", "PRICE25"), lambda a, p: a * (p - 1)),
    "volume_effect": (("REV24", "VOLUME25"), lambda a, q: a * (q - 1)),
    "interaction": (("REV24", "PRICE25", "VOLUME25"), lambda a, p, q: a * (p - 1) * (q - 1)),
    "residual": (("REV24", "REV25", "PRICE25", "VOLUME25"), lambda a, b, p, q: b - a * p * q),
}


def _calculate(data, problems, excluded, resolved, mixed_price):
    values, evidence, nulls = {}, {}, {}
    for key, (inputs, formula) in _FORMULAS.items():
        why = [f"{a} — {problems[a]}" for a in inputs if a in problems]
        if key != "delta" and "REV24" in data and data["REV24"] <= 0:
            why.append(f"REV24 bằng {data['REV24']} tỷ VND, phép tính cần gốc dương")
        if why:
            values[key] = None
            nulls[key] = ". ".join(why)
        else:
            values[key] = formula(*(data[a] for a in inputs))
            evidence[key] = sorted(resolved[a] for a in inputs)
    out = None
    if problems:
        alias = next(a for a in _FIELDS if a in problems)
        reason = alias + "_" + excluded.get(alias, "MISSING")
        if alias == "VOLUME25" and alias not in excluded:
            reason = "MISSING_VOLUME"
        elif alias == "PRICE25" and excluded.get(alias) == "SCOPE":
            reason = "PRICE_SCOPE"
        elif alias == "PRICE25" and mixed_price:
            reason = "MIX_CHANGE"
        elif alias == "REV25" and excluded.get(alias) == "CURRENCY":
            reason = "REV_CURRENCY"
    elif data["REV24"] < 0:
        reason = "NEGATIVE_BASE"
    elif data["REV24"] == 0:
        reason, out = "ZERO_BASE", True
    else:
        out = values["residual"] != 0
        reason = "UNRECONCILED" if out else "OK"
    return values, evidence, nulls, reason, out


def _question(data, out, cutoff):
    raw = (Path(__file__).resolve().parents[1] / NOTEBOOK).read_bytes()
    if sha256(raw).hexdigest() != _BOOK_SHA:
        raise ValueError("sai dấu sổ kinh nghiệm")
    book = {item.id: item for item in parse_lessons(raw.decode("utf-8"))}
    ref = book["BH-20"]
    author, title = "Peter Lynch", "One Up on Wall Street"
    if (ref.line_number != 55 or sha256(ref.original_line.encode()).hexdigest() != _ROW_SHA
            or ref.source != author + ", " + title or ref.source_tier != "NHỚ"):
        raise ValueError("sai nguồn BH-20")
    rule = exp.ExperienceRule(
        "TEST_" + ref.id, (ref.id,), ref.question,
        exp.SourceAttribution(ref.source_tier, author, title),
        ("VN",), ("MANUFACTURING",), ("NON_FINANCIAL",), ("FUNDAMENTAL_RESEARCH",), 365, 365,
        "Đối chiếu giá và lượng cùng sản phẩm cho cả hai kỳ.",
        (exp.ExceptionCondition("OUT", "Gốc bằng 0 hoặc doanh thu đối chiếu có phần dư khác 0."),),
        "Doanh thu tăng dù số lượng bán giảm.",
        "Kiểm phần tương tác, phần dư và chứng cứ về công suất trước khi nói tới mở rộng.",
        tuple(_FIELDS), (), "Sổ ghi — ở cột Ngược với, giới hạn trong đúng câu hỏi này.",
    )
    context = exp.ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL",
                                       "FUNDAMENTAL_RESEARCH", 365, cutoff[:10])
    ids = tuple(sorted(data))  # Chỉ bí danh hợp lệ, đối chiếu ID thật ở trace.resolved.
    app = exp.ExperienceApplication(rule.id, context, ids, (exp.ExceptionCheck("OUT", out, ids),), ())
    check = exp.evaluate_application(rule, app, available_fact_ids=ids, known_lesson_ids=tuple(book))
    if (check.status not in {"APPLICABLE_FOR_RESEARCH", "INSUFFICIENT_EVIDENCE", "EXCLUDED"}
            or check.question != (ref.question if check.status == "APPLICABLE_FOR_RESEARCH" else None)
            or check.execution_authorized or check.financial_fact_verified
            or check.attribution_status != "UNVERIFIED" or check.profitability_status != "UNTESTED"):
        raise ValueError("BH-20 sai giới hạn câu hỏi nghiên cứu")
    controls = dict(
        ledger_sha256=_BOOK_SHA, ledger_row_sha256=_ROW_SHA, lesson_id=ref.id,
        source_tier=ref.source_tier, source_label=ref.source, question=ref.question,
        requested_output=app.requested_output, attribution_status=check.attribution_status,
        profitability_status=check.profitability_status, financial_fact_verified=check.financial_fact_verified,
        execution_authorized=check.execution_authorized, namespace="SYNTHETIC",
        economic_edge="NOT_VALIDATED", decision_effect="NONE", causal_attribution="NOT_IDENTIFIED",
    )
    return controls, check


def _change(rate):
    if rate == 0:
        return "không đổi"
    return ("tăng " if rate > 0 else "giảm ") + f"{abs(rate) * 100}%"


def _explain(cutoff, data, values, problems, revisions, check):
    kept = [f"Số liệu giả lập hợp nhất tại {cutoff}, năm 2025 so với 2024."]
    limits, need = [], []
    if values["delta"] is not None:
        growth = values["growth"]
        rate = "" if growth is None else f" ({_change(growth)})"
        kept.append(f"Doanh thu thuần năm gốc là {data['REV24']} tỷ VND, năm sau là "
                    f"{data['REV25']} tỷ VND{rate}. Chênh lệch {values['delta']} tỷ VND.")
    if "REV24" in data and data["REV24"] <= 0:
        limits.append("Gốc không dương nên rút tỷ lệ tăng trưởng, ba thành phần và phần dư.")
        need.append("Cần chứng từ bán hàng từng năm để xác định kỳ gốc có doanh thu dương so sánh được.")
    else:
        for alias, field, label, fixed in (
            ("PRICE25", "price_effect", "Giá bán thuần", "lượng"),
            ("VOLUME25", "volume_effect", "Lượng tiêu thụ", "giá"),
        ):
            if alias in data:
                effect = values[field]
                suffix = "" if effect is None else f", ứng với {effect} tỷ VND khi giữ {fixed} năm gốc"
                kept.append(f"{label} {_change(data[alias] - 1)}{suffix}.")
        if values["interaction"] is not None:
            kept.append(f"Phần tương tác {values['interaction']} tỷ VND được tính riêng một lần.")
        if values["residual"] is not None:
            implied = data["REV25"] - values["residual"]
            kept.append(f"Tổng theo hai hệ số là {implied} tỷ VND. Phần dư bằng doanh thu ghi nhận "
                        f"trừ tổng này, được {values['residual']} tỷ VND.")
            if values["residual"]:
                limits.append("Tổng chưa khớp. Chưa thể quy hết biến động cho giá và lượng, "
                              "chưa xác định dòng nào sai hoặc vì sao lệch.")
                need.append("Đối chiếu doanh thu thuần với hóa đơn, giảm trừ và lượng giao nhận "
                            "theo mã hàng của cả hai năm trước khi sửa bất kỳ dòng nào.")
    for alias, stamp in sorted(revisions.items()):
        kept.append(f"Bản sửa cách đọc {_FIELDS[alias][-1]} ghi lúc {stamp} chỉ thay căn cứ "
                    "của các phép tính dùng dòng này.")
        if len(revisions) == 1 and not problems and values["residual"] is not None:
            if alias == "VOLUME25":
                kept.append("Giữ phép so doanh thu và phần giá tại lượng gốc.")
            if alias == "REV25":
                kept.append("Giữ cả ba thành phần tính theo doanh thu gốc.")
    for alias, problem in sorted(problems.items()):
        limits.append(f"{alias} — {problem}.")
        if alias in ("PRICE25", "VOLUME25"):
            part = "giá" if alias == "PRICE25" else "lượng"
            limits.append(f"Rút phần {part}, tương tác và phần dư. Không suy ngược hệ số từ doanh thu.")
            need.append(f"Cần {_FIELDS[alias][-1]} hợp nhất của cùng sản phẩm từ bảng bán hàng từng kỳ.")
        elif alias == "REV25":
            limits.append("Rút chênh lệch doanh thu, tỷ lệ tăng và phần dư. Các cấu phần còn lại là giả định.")
            need.append("Cần doanh thu thuần hợp nhất năm 2025 trên báo cáo kết quả cùng đơn vị tỷ VND.")
        else:
            limits.append("Thiếu gốc để đối chiếu doanh thu và phân rã.")
            need.append("Cần doanh thu thuần hợp nhất năm 2024 cùng sản phẩm, tính bằng tỷ VND.")
    if check.question:
        kept.append("Câu hỏi nghiên cứu từ sổ ở mức NHỚ. " + check.question)
    else:
        limits.append("Chưa áp dụng trọn câu hỏi trong sổ.")
    limits.append("Chưa chứng minh quan hệ nhân quả giữa giá và lượng, việc mở điểm bán hay dư địa công suất.")
    if "PRICE25" in data and "VOLUME25" in data and data.get("REV24", 0) > 0:
        if data["PRICE25"] > 1 and data["VOLUME25"] < 1:
            need.append("Để kiểm giả thuyết tăng giá làm giảm lượng, cần so lượng bán trước và sau "
                        "đổi giá với nhóm tương đồng giữ nguyên giá, có kiểm soát mùa vụ và thiếu hàng.")
    need.append("Tách lượng bán theo điểm cũ, điểm mới và điểm đóng bằng mã điểm và ngày mở, đóng. "
                "Đối chiếu công suất thiết kế và tỷ lệ sử dụng từng năm.")
    return " ".join(kept), " ".join(limits), " ".join(need)


def build_report(store, cutoff, entity):
    """Đọc một lịch sử Q06 tại mốc đã cho. Không sửa kho, không phát lệnh."""
    cut = _instant(cutoff, "cutoff")
    if type(entity) is not str or entity != _ENTITY:
        raise ValueError("entity phải là " + _ENTITY)
    trace, excluded, data, problems, revisions, mixed_price = _read(store, cutoff, entity, cut)
    values, evidence, nulls, reason, out = _calculate(data, problems, excluded, trace["resolved"], mixed_price)
    controls, check = _question(data, out, cutoff)
    owner, withdraw, need = _explain(cutoff, data, values, problems, revisions, check)
    encoded = {k: None if v is None else str(v) for k, v in values.items()}
    return dict(controls=controls, trace=trace, excluded=excluded, evidence=evidence,
                values=dict(encoded, reason=reason), null_reasons=nulls,
                exception=out, question_status=check.status, owner_text=owner,
                withdraw=withdraw, next_evidence=need)
