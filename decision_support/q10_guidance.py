"""BH-8, doanh thu thuần hợp nhất FY2025 giả lập. Chỉ đặt câu hỏi nghiên cứu.

Hai lần công bố kế hoạch là hai quan sát riêng. Định danh thuộc bộ giả lập,
không phải phiên bản FactStore. Phần đọc văn bản chỉ nhận ba mẫu câu hẹp.
"""

from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re

from tools.experience_audit import NOTEBOOK, parse_lessons

from . import experience as exp
from .q0607 import facts_v2 as q06


_KEY = dict(entity="SYNTH_MFG_NEXT_08", basis="FY", start="2025-01-01", end="2025-12-31",
            metric="NET_REVENUE", scope="CONSOLIDATED", dim="money", currency="VND", scale_exp=9)
_TIMES = ("published_at", "available_at", "received_at", "recorded_at")
_ORIGINAL, _REVISION = "ORIGINAL_TARGET", "REVISED_TARGET"
_ACTUAL, _REPORT = "ACTUAL", "ANNUAL_REPORT"
_PAYLOAD = {_ORIGINAL: {"low", "high"}, _REVISION: {"low", "high", "revises"},
            _ACTUAL: {"amount"}, _REPORT: {"locator", "text"}}
_COMMON = set(_KEY) | set(_TIMES) | {"role", "version_id", "source_doc_id"}
_BOOK_SHA = "08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332"
_ROW_SHA = "25f5a5ca7a9606f3bd2c06f94ca038fbcdf1ef6070c0e2bb55ed7f46330cafec"


def _time(value, field):
    try:
        return q06.ts(value)
    except ValueError as error:
        # Giữ loại từ chối của Q06 và không chép dữ liệu nguồn vào lỗi.
        if hasattr(error, "code"):
            error.args = (f"{error.code}: {field} không hợp lệ",)
        raise


def _number(token):
    if type(token) is not str or not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", token):
        raise ValueError("Cần chuỗi thập phân hữu hạn")
    return Fraction(token)


def _validate(row):
    if type(row) is not dict or type(row.get("role")) is not str or row["role"] not in _PAYLOAD:
        raise ValueError("Sai role của bản ghi")
    role = row["role"]
    if set(row) != _COMMON | _PAYLOAD[role]:
        raise ValueError("Sai trường của bản ghi")
    if (type(row["scale_exp"]) is not int
            or any(type(row[k]) is not str or not row[k].strip() for k in row if k != "scale_exp")):
        raise ValueError("Sai kiểu trường hoặc trường trống")
    if row["entity"] != _KEY["entity"]:
        raise ValueError("Sai entity")
    if q06.iso_date(row["start"]) > q06.iso_date(row["end"]):
        raise ValueError("Kỳ đảo ngược")
    for field in ("version_id", "revises"):
        if field in row and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", row[field]):
            raise ValueError(f"Sai {field}")
    if row["source_doc_id"] != "SYNTHETIC_" + row["version_id"]:
        raise ValueError("source_doc_id không khớp version_id")
    if role in (_ORIGINAL, _REVISION) and _number(row["low"]) > _number(row["high"]):
        raise ValueError("Khoảng mục tiêu đảo ngược")
    if role == _ACTUAL:
        _number(row["amount"])


def _read(request):
    fields = {"namespace", "contract", "comparison_key", "entity", "cutoff", "records"}
    if type(request) is not dict or set(request) != fields or type(request["records"]) is not list:
        raise ValueError("Sai cấu trúc yêu cầu BH-8")
    key = request["comparison_key"]
    if (request["namespace"] != "SYNTHETIC" or request["contract"] != "BH08_PUBLIC_PREP_V1"
            or request["entity"] != _KEY["entity"] or type(key) is not dict or key != _KEY
            or type(key["scale_exp"]) is not int):
        raise ValueError("Sai miền, hợp đồng hoặc comparison_key của BH-8")
    cutoff = _time(request["cutoff"], "cutoff")
    seen, published, recorded, versions = {}, {}, {}, set()
    for row in request["records"]:
        if type(row) is not dict:
            raise ValueError("Cần bản ghi dạng đối tượng")
        stamps = [_time(row.get(k), k) for k in _TIMES]
        if stamps != sorted(stamps):
            raise ValueError("Sai thứ tự công bố, tiếp cận, tiếp nhận, ghi sổ")
        if stamps[-1] > cutoff:
            continue
        _validate(row)
        role, vid = row["role"], row["version_id"]
        if role in seen or vid in versions:
            raise ValueError("Trùng vai trò hoặc mã phiên bản tại mốc chốt")
        seen[role], published[role], recorded[role] = row, stamps[0], stamps[-1]
        versions.add(vid)

    # So thời điểm công bố, không suy thứ tự sửa kế hoạch từ lúc nhận tài liệu.
    if _REVISION in seen:
        parent = seen[_REVISION]["revises"]
        if _ORIGINAL in seen:
            if parent != seen[_ORIGINAL]["version_id"] or published[_ORIGINAL] >= published[_REVISION]:
                raise ValueError("Bản sửa phải trỏ về đúng bản gốc công bố trước đó")
        elif parent in versions:
            raise ValueError("Liên kết sửa trỏ sai vai trò")
    for role in (_ORIGINAL, _REVISION):
        if role in seen and _ACTUAL in seen and published[role] >= published[_ACTUAL]:
            raise ValueError("Mục tiêu phải công bố trước kết quả")

    rows = {role: seen[role] for role in sorted(seen, key=lambda r: (recorded[r], seen[r]["version_id"]))}
    return rows, cutoff


def _incompatible(row):
    for field, expected in _KEY.items():
        if row[field] != expected:
            if field == "metric" and row["role"] == _ACTUAL:
                return "ACTUAL_METRIC_MISMATCH"
            return field.upper() + "_MISMATCH"
    if row["role"] == _REPORT and row["locator"] != "p.12 §2":
        return "LOCATOR_MISMATCH"
    return None


def _compare(rows, problems):
    values, evidence, nulls, notes = {}, {}, {}, []
    actual = rows.get(_ACTUAL)
    if not actual or _ACTUAL in problems:
        nulls["actual"] = problems.get(_ACTUAL, "ACTUAL_NOT_OBSERVED")
        notes.append("Thiếu doanh thu thuần hợp nhất thực hiện cùng cơ sở. "
                     "Không dùng lợi nhuận gộp hay lời giải trình thay số thực hiện.")
        x = None
    else:
        x = _number(actual["amount"])
    values["actual"] = x
    evidence["actual"] = [] if x is None else [actual["version_id"]]

    for role, key, label, missing in (
        (_ORIGINAL, "original_gap", "gốc", "ORIGINAL_NOT_OBSERVED"),
        (_REVISION, "revised_gap", "điều chỉnh", "REVISION_NOT_OBSERVED"),
    ):
        target = rows.get(role)
        values[key], evidence[key] = None, []
        if x is None:
            nulls[key] = nulls["actual"]
        elif not target or role in problems:
            nulls[key] = problems.get(role, missing)
            if not target and role == _ORIGINAL:
                notes.append("Thiếu công bố đầu tiên. Không suy ngược bản gốc từ bản sửa hay báo cáo năm.")
            elif not target:
                notes.append("Chưa thấy bản điều chỉnh tại mốc chốt.")
            elif target["scope"] == "SEPARATE":
                notes.append(f"Kế hoạch {label} chỉ cho công ty mẹ. Cần bản hợp nhất cùng cơ sở.")
            else:
                notes.append(f"Cần kế hoạch {label} cùng kỳ, chỉ tiêu, phạm vi và đơn vị.")
        else:
            low, high = _number(target["low"]), _number(target["high"])
            gap = x - min(high, max(low, x))
            values[key], evidence[key] = gap, [actual["version_id"], target["version_id"]]
            if gap < 0:
                description = f"hụt {abs(gap)} tỷ đồng so với cận dưới"
            elif gap > 0:
                description = f"vượt cận trên {gap} tỷ đồng"
            elif x == low:
                description = "bằng cận dưới"
            elif x == high:
                description = "bằng cận trên"
            else:
                description = "nằm trong khoảng"
            notes.append(f"So với kế hoạch {label}, doanh thu {description}.")
    return values, evidence, nulls, notes


# Xét trọn đoạn để không gán nhãn cho câu phủ định, trích dẫn lẫn lộn hoặc thiếu cơ chế.
_MISS = r"Doanh thu thuần hợp nhất năm 2025 thấp hơn cận dưới kế hoạch ban đầu "
_LINK = re.compile(_MISS + r"(?P<amount>[0-9]+(?:[.,][0-9]+)?) tỷ đồng\. "
                   r"Lô (?P<lot>[A-Z][A-Z0-9-]*) bị hoãn nghiệm thu từ tháng (?P<start>1[0-2]|[1-9]) "
                   r"sang tháng (?P<end>1[0-2]|[1-9]) năm sau nên chưa thể ghi nhận doanh thu trong năm 2025\.")
_GOOD = re.compile(r"Năm 2025 công ty mở thêm (?:một|hai|ba|[1-9][0-9]*) điểm bán "
                   r"và được khách hàng bình chọn là nhà cung cấp tiêu biểu\.")


def _observe(gap, excerpt, notes):
    if gap is None:
        return "NOT_ASSESSABLE", None
    if gap >= 0:
        notes.append("Không hụt kế hoạch gốc nên không xét câu hỏi dành cho năm hụt.")
        return "OUT_OF_SCOPE", None
    if not excerpt:
        notes.append("Cần đoạn giải trình năm 2025, trang 12 đoạn 2. Giữ các phép so có căn cứ.")
        return "NO_EXCERPT", None
    text = " ".join(excerpt["text"].split())
    match = _LINK.fullmatch(text)
    if match:
        lot = match["lot"]
        claimed = _number(match["amount"].replace(",", "."))
        if claimed > 0:
            notes.append(f"Doanh nghiệp nói lô {lot} dời nghiệm thu từ tháng {match['start']} "
                         f"sang tháng {match['end']} năm sau nên chưa ghi nhận doanh thu năm 2025. "
                         f"Cần kiểm biên bản nghiệm thu lô {lot}, điều khoản ghi nhận và bảng đối chiếu "
                         "doanh thu chuyển kỳ. Chưa xác định nguyên nhân thực tế.")
            if claimed != -gap:
                notes.append(f"Mức hụt {claimed} tỷ đồng trong đoạn không khớp phép tính từ số liệu.")
            return "SPECIFIC_LINK", dict(stated_shortfall=str(claimed), matches_calculation=claimed == -gap)
    if _GOOD.fullmatch(text):
        notes.append("Đoạn trích chỉ nêu thành tích. Chưa biết các phần khác của báo cáo nói gì.")
        return "POSITIVE_ONLY", None
    if re.fullmatch(_MISS + r"do nhiều khó khăn chung\.", text):
        notes.append("Đoạn trích nhắc hụt kế hoạch gốc nhưng thiếu con số, sự kiện và cơ chế cụ thể.")
        return "GENERIC_ONLY", None
    notes.append("Đoạn trích ngoài mẫu giả lập. Cần đọc thủ công trước khi phân loại.")
    return "NEEDS_MANUAL_REVIEW", None


def _question(cutoff, ids, gap):
    raw = (Path(__file__).resolve().parents[1] / NOTEBOOK).read_bytes()
    if sha256(raw).hexdigest() != _BOOK_SHA:
        raise ValueError("Sai dấu sổ kinh nghiệm")
    book = {row.id: row for row in parse_lessons(raw.decode("utf-8"))}
    ref = book.get("BH-8")
    author, title = "Philip Fisher", "Common Stocks and Uncommon Profits"
    if (ref is None or ref.line_number != 33 or sha256(ref.original_line.encode()).hexdigest() != _ROW_SHA
            or ref.source != author + ", " + title or ref.source_tier != "NHỚ" or ref.opposing_view != "—"):
        raise ValueError("Sai nguồn BH-8")

    # Chỉ số thực hiện và bản gốc đủ chứng minh ngoại lệ. Mọi trường hợp
    # phát câu hỏi đều cần cả bốn vai trò, mỗi vai trò gắn một phiên bản.
    outside = None if gap is None else gap >= 0
    base = (_ACTUAL, _ORIGINAL)
    required = base if outside else base + (_REVISION, _REPORT)
    rule = exp.ExperienceRule(
        "TEST_" + ref.id, (ref.id,), ref.question, exp.SourceAttribution(ref.source_tier, author, title),
        ("VN",), ("MANUFACTURING",), ("NON_FINANCIAL",), ("FUNDAMENTAL_RESEARCH",), 365, 365,
        "Doanh thu thuần hợp nhất cả năm dưới cận gốc, có bản sửa và đoạn báo cáo năm để đối chiếu.",
        (exp.ExceptionCondition("NO_SHORTFALL", "Thực hiện bằng hoặc cao hơn cận dưới ban đầu."),),
        "Đạt mục tiêu đã hạ vẫn có thể hụt mục tiêu ban đầu.",
        "So riêng từng khoảng và đối chiếu lời giải trình với chứng từ ghi nhận doanh thu.",
        required, (), "Cột Ngược với của sổ ghi —.",
    )
    context = exp.ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL",
                                       "FUNDAMENTAL_RESEARCH", 365, cutoff[:10])
    available = tuple(k for k in base + (_REVISION, _REPORT) if k in ids)
    check = exp.ExceptionCheck("NO_SHORTFALL", outside, tuple(k for k in base if k in ids))
    app = exp.ExperienceApplication(rule.id, context, available, (check,), ())
    result = exp.evaluate_application(rule, app, available_fact_ids=available, known_lesson_ids=tuple(book))
    released = result.status == "APPLICABLE_FOR_RESEARCH"
    if (result.status not in {"APPLICABLE_FOR_RESEARCH", "EXCLUDED", "INSUFFICIENT_EVIDENCE"}
            or (released and (outside is not False or available != required))
            or (result.status == "EXCLUDED" and outside is not True)
            or result.question != (ref.question if released else None)
            or result.execution_authorized or result.financial_fact_verified
            or result.attribution_status != "UNVERIFIED" or result.profitability_status != "UNTESTED"):
        raise ValueError("Sai giới hạn câu hỏi nghiên cứu BH-8")
    controls = dict(
        lesson_id=ref.id, source_label=ref.source, source_tier=ref.source_tier, question=ref.question,
        ledger_sha256=_BOOK_SHA, ledger_row_sha256=_ROW_SHA, attribution_status=result.attribution_status,
        requested_output=app.requested_output, namespace="SYNTHETIC", decision_effect="NONE",
        probability_adjustment="NONE", execution_authorized=result.execution_authorized,
        financial_fact_verified=result.financial_fact_verified, causal_attribution="NOT_IDENTIFIED",
        economic_edge="NOT_VALIDATED", profitability_status=result.profitability_status,
    )
    log = dict(rule_id=rule.id, context=asdict(context), status=result.status, question=result.question,
               question_released=released, requested_output=app.requested_output,
               reasons=list(result.reasons), required_fact_ids=list(required), available_fact_ids=list(available),
               supporting_case_fact_ids=list(app.supporting_case_fact_ids), case_versions=ids,
               exception_checks=[dict(exception_id=check.exception_id, triggered=check.triggered,
                                      case_fact_ids=list(check.case_fact_ids))])
    return controls, log


def build_report(request):
    """Đọc một lịch sử giả lập tại mốc chốt, không sửa đầu vào hoặc sổ."""
    rows, cutoff = _read(request)
    problems = {role: why for role, row in rows.items() if (why := _incompatible(row))}
    values, evidence, nulls, notes = _compare(rows, problems)
    gap = values["original_gap"]
    observation, excerpt_check = _observe(gap, None if _REPORT in problems else rows.get(_REPORT), notes)
    used = observation in {"SPECIFIC_LINK", "POSITIVE_ONLY", "GENERIC_ONLY"}
    evidence["excerpt_used"] = [rows[_REPORT]["version_id"]] if used else []
    ids = {role: row["version_id"] for role, row in rows.items()
           if role not in problems and (role != _REPORT or used)}
    if values["revised_gap"] is not None and q06.ts(rows[_REVISION]["recorded_at"]) == cutoff:
        notes.append(f"Đúng mốc ghi sổ, thêm phép so với bản sửa {ids[_REVISION]}.")
    controls, application = _question(request["cutoff"], ids, gap)
    # Ghim văn bản, không sao chép đoạn lạ hoặc mã gốc chưa thấy qua trường revises.
    sources = {}
    for role, row in rows.items():
        source = {k: v for k, v in sorted(row.items()) if k not in {"text", "revises", "version_id"}}
        if role == _REPORT:
            source["text_sha256"] = sha256(row["text"].encode()).hexdigest()
        if role == _REVISION and _ORIGINAL in rows:
            source["revises"] = row["revises"]
        sources[row["version_id"]] = source
    trace = dict(entity=request["entity"], cutoff=request["cutoff"], visible_versions=list(sources))
    return dict(trace=trace, sources=sources, excluded={rows[k]["version_id"]: v for k, v in problems.items()},
                values={k: None if v is None else str(v) for k, v in values.items()}, null_reasons=nulls,
                evidence=evidence, annual_report_observation=observation, excerpt_check=excerpt_check,
                question_status=application["status"], review_note=" ".join(notes),
                controls=controls, application=application)
