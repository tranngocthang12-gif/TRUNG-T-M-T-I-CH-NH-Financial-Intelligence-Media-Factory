"""BH-12. Hồi cứu giả lập một kỳ trả nợ, tách dòng tiền năm và tiền sát hạn."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from tools.experience_audit import NOTEBOOK, parse_lessons

from . import experience as E
from .q0607 import facts_v2 as Q


_ENTITY = "SYNTH_MFG_NEXT_12"
_PREFIX = "SYNTHETIC_MFG_"
_BOOK_SHA = "08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332"
_ROW_SHA = "18939afecde4cdcbbb0c871d8b840dbeb8fe754d58c0c930aeb9da0f5b8ca381"
_YEAR = Q.Period("2025-01-01", "2025-12-31", "FY")
_DUE = Q.Period("2025-06-30", "2025-06-30", "INSTANT")
_OPEN = Q.Period("2024-12-31", "2024-12-31", "INSTANT")
_YTD = Q.Period("2025-01-01", "2025-06-29", "YTD")
_REQUIRED = ("CFO25", "PRINCIPAL25", "DUE25", "CASHJ25", "OPEN25")
# Bí danh nhận diện nguồn. Phải đối chiếu cả định nghĩa, kỳ và dạng số.
_FIELDS = {
    "CFO25": ("B03", ("CFO_AFTER", "CFO_BEFORE", "CFO_UNKNOWN"), _YEAR, "CFO báo cáo năm 2025"),
    "PRINCIPAL25": ("NOTE", ("PRINCIPAL",), _DUE, "gốc đến hạn đầu ngày 30/06/2025"),
    "DUE25": ("NOTE", ("DUE",), _DUE, "lãi đến hạn đầu ngày 30/06/2025"),
    "CASHJ25": ("B03", ("CASHJ",), _YTD, "dòng tiền kinh doanh thuần trước lãi từ 01/01 đến hết 29/06/2025"),
    "OPEN25": ("B01", ("OPEN",), _OPEN, "tiền tự do sau khi loại tiền bị hạn chế cuối ngày 31/12/2024"),
    "PAID25": ("B03", ("PAID",), _YEAR, "lãi thực trả năm 2025"),
}


def _incompatible(alias, fact):
    statement, definitions, period, _ = _FIELDS[alias]
    if fact.line.statement != statement or fact.locator.row_label not in definitions:
        return "METRIC", "sai chỉ tiêu hoặc định nghĩa trên báo cáo"
    if fact.period != period:
        return "PERIOD", "sai ngày, kỳ tích lũy hoặc dạng số dư và dòng tiền"
    if fact.scope != "CONSOLIDATED":
        return "SCOPE", "chỉ có số riêng công ty mẹ, thiếu số hợp nhất"
    unit = fact.quantity.unit
    if unit.dim != "money":
        return "DIMENSION", "sai loại đơn vị tiền"
    if unit.currency != "VND":
        return "CURRENCY", "khác tiền tệ, cần số bằng VND"
    if unit.scale_exp != 9:
        return "SCALE", "sai thang đo tỷ VND"
    if alias not in ("CFO25", "CASHJ25") and fact.quantity.value < 0:
        return "SIGN", "mang dấu âm ngoài giả định của phép thử"
    return None


def _check_history(store, fact, alias, limit, logged):
    """Chỉ lần ngược từ bản đã phân giải. Bản sửa chỉ đổi số và giờ ghi."""
    history = []
    while True:
        vid = fact.version_id
        times = fact.times
        axes = [Q.ts(getattr(times, field)) for field in
                ("published_at", "available_at", "received_at", "recorded_at")]
        if axes != sorted(axes) or axes[-1] > limit:
            raise ValueError(f"{alias} sai trục thời gian")
        if store.versions.get(vid) != fact or vid in logged:
            raise ValueError(f"{alias} sai version_id")
        logged[vid] = times.recorded_at
        history.append((Fraction(fact.quantity.value), times.recorded_at))
        if fact.supersedes is None:
            return list(reversed(history))
        parent = store.versions.get(fact.supersedes)
        if (parent is None or parent.version_id != fact.supersedes
                or Q.ts(parent.times.recorded_at) >= axes[-1]
                or fact != replace(parent, supersedes=parent.version_id,
                                   revision_reason="SYNTHETIC_EXTRACTION_CORRECTION",
                                   quantity=replace(parent.quantity, value=fact.quantity.value),
                                   times=replace(parent.times, recorded_at=times.recorded_at))):
            raise ValueError(f"{alias} sai chuỗi sửa phiên bản")
        fact = parent


def _check_prefix(store, head, logged):
    """Kiểm dấu và đối chiếu đủ phiên bản trong phần nhật ký đã biết."""
    previous = "0" * 64
    recorded = {}
    for pos, entry in enumerate(store.log):
        if previous == head:
            break
        digest = sha256((previous + entry["kind"] + entry["id"]).encode()).hexdigest()
        if entry["prev"] != previous or digest != entry["chain"]:
            raise ValueError(f"store.log[{pos}] sai dấu")
        previous = digest
        if entry["kind"] == "FACT":
            if entry["id"] in recorded:
                raise ValueError(f"store.log[{pos}] lặp phiên bản")
            recorded[entry["id"]] = entry["recorded_at"]
    if previous != head or logged != recorded:
        raise ValueError("store.log không khớp các phiên bản tại cutoff")


def _read(store, cutoff, limit):
    if type(store) is not Q.FactStore or store.namespace != "SYNTHETIC":
        raise ValueError("store phải là FactStore có namespace SYNTHETIC")
    resolved, excluded, data, issues, revisions, logged = {}, {}, {}, {}, {}, {}
    classification = None
    documents = store.docmeta.as_of(cutoff)
    for fact in store.known_observations(cutoff, require_recorded=True):
        if fact.entity != _ENTITY or fact.namespace != store.namespace:
            raise ValueError("store sai entity hoặc namespace")
        alias = fact.source_doc_id.removeprefix(_PREFIX)
        if alias not in _FIELDS or fact.source_doc_id != _PREFIX + alias or alias in resolved:
            raise ValueError(f"source_doc_id sai hoặc trùng tại {alias}")
        loc, period = fact.locator, fact.period
        doc = loc.doc_sha256
        meta = Q.DocMeta(doc, period.end, fact.scope, "SYNTHETIC_FILING_INDEX")
        if (fact.authority != "ISSUER" or fact.relation != "ORIGINAL"
                or store.doc_ids.get(doc) != fact.source_doc_id
                or [item for item in documents if item.doc_sha256 == doc] != [meta]
                or not store.backed(doc, fact.authority, cutoff)):
            raise ValueError(f"{alias} sai quyền hoặc chỉ mục tài liệu")
        if (fact.line.form_version != "MFG_NEXT_01" or fact.canonical_metric is not None
                or fact.extractor_provider != "deterministic_tool" or fact.rounding != Q.Rounding("EXACT")
                or loc.page != 1 or loc.table_id != fact.line.statement
                or loc.row_code_on_page != fact.line.row_code or fact.line.row_code != "MFG_" + loc.row_label
                or loc.scope_header != fact.scope or loc.col_label != period.end
                or loc.period_header != f"{period.start}..{period.end}|{period.basis}"):
            raise ValueError(f"{alias} sai mã, định vị nguồn hoặc độ chính xác")
        result = store.resolve(fact.key, cutoff, require_recorded=True)
        if result["status"] != "RESOLVED" or result["head"] != fact:
            raise ValueError(f"{alias} chưa phân giải được phiên bản Q06")
        history = _check_history(store, fact, alias, limit, logged)
        vid = fact.version_id
        if {"CONFLICTED", "CONTRADICTED"} & set(store.status(vid, at=cutoff).values()):
            raise ValueError(f"{alias} chứng cứ Q06 mâu thuẫn hoặc bác bỏ số liệu")
        resolved[alias] = vid
        problem = _incompatible(alias, fact)
        if problem:
            excluded[alias], issues[alias] = problem
            continue
        data[alias] = history[-1][0]
        if len(history) > 1:
            revisions[alias] = history
        if alias == "CFO25":
            classification = loc.row_label

    head = store.head_at(cutoff)
    _check_prefix(store, head, logged)
    trace = dict(entity=_ENTITY, cutoff=cutoff, head_at=head, resolved=resolved)
    for alias in _REQUIRED + (("PAID25",) if classification == "CFO_AFTER" else ()):
        if alias not in resolved:
            issues[alias] = "chưa có số liệu tại mốc chốt"
    gaps = {a: f"{a} ({_FIELDS[a][-1]}) {issues[a]}" for a in _FIELDS if a in issues}
    return trace, excluded, data, gaps, revisions, classification


def _calculate(data, resolved, gaps, classification):
    values, evidence, nulls = {}, {}, {}

    def put(name, aliases, formula, extra=None):
        causes = [gaps[a] for a in aliases if a in gaps]
        if extra:
            causes.append(extra)
        if causes:
            values[name] = None
            nulls[name] = ". ".join(causes)
        else:
            values[name] = formula()
            evidence[name] = sorted({resolved[a] for a in aliases})

    year = ("CFO25", "PAID25") if classification == "CFO_AFTER" else ("CFO25",)
    due = ("PRINCIPAL25", "DUE25")
    unknown = ("CFO25 chưa rõ trình bày trước hay sau lãi năm 2025"
               if classification == "CFO_UNKNOWN" else None)
    put("reported_cfo", ("CFO25",), lambda: data["CFO25"])
    put("before_interest", year, lambda: sum(data[a] for a in year), unknown)
    put("service", due, lambda: data["PRINCIPAL25"] + data["DUE25"])
    service = values["service"]
    before = values["before_interest"]
    put("annual_gap", year + due, lambda: before - service, unknown)
    zero = "Gốc PRINCIPAL25 và lãi DUE25 đều bằng 0 tỷ VND, không chia cho 0" if service == 0 else None
    put("coverage", year + due, lambda: before / service, ". ".join(filter(None, (unknown, zero))))
    put("dated_gap", ("OPEN25", "CASHJ25") + due, lambda: data["OPEN25"] + data["CASHJ25"] - service)
    complete = values["annual_gap"] is not None and values["dated_gap"] is not None
    return values, evidence, nulls, (service == 0 if complete else None)


def _question(cutoff, data, outside):
    raw = (Path(__file__).resolve().parents[1] / NOTEBOOK).read_bytes()
    if sha256(raw).hexdigest() != _BOOK_SHA:
        raise ValueError("sai dấu sổ kinh nghiệm")
    book = {row.id: row for row in parse_lessons(raw.decode("utf-8"))}
    ref = book["BH-12"]
    author, title = "Howard Marks", "The Most Important Thing (Điều quan trọng nhất)"
    if (ref.line_number != 42 or sha256(ref.original_line.encode()).hexdigest() != _ROW_SHA
            or ref.source != author + ", " + title or ref.source_tier != "NHỚ"):
        raise ValueError("sai dòng hoặc nguồn BH-12")
    rule = E.ExperienceRule(
        "TEST_" + ref.id, (ref.id,), ref.question, E.SourceAttribution(ref.source_tier, author, title),
        ("VN",), ("MANUFACTURING",), ("NON_FINANCIAL",), ("FUNDAMENTAL_RESEARCH",), 365, 365,
        "Đối chiếu đủ tổng năm và một kỳ trả nợ có gốc hoặc lãi dương, có thể quy CFO về trước lãi.",
        (E.ExceptionCondition("OUT", "Tổng nghĩa vụ bằng 0. Nếu không rõ phân loại CFO hoặc thiếu lãi "
                                     "phải cộng lại, trạng thái kiểm ngoại lệ chưa xác định."),),
        "Tổng năm dư nhưng tiền về sau ngày đáo hạn.",
        "Đối chiếu tiền khả dụng ngay trước hạn, tiền lãi đã trả và lãi đến hạn.",
        _REQUIRED, (), "Sổ ghi — ở cột Ngược với, giới hạn trong đúng câu hỏi này.",
    )
    context = E.ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL",
                                     "FUNDAMENTAL_RESEARCH", 365, cutoff[:10])
    ids = tuple(sorted(data))
    app = E.ExperienceApplication(rule.id, context, ids, (E.ExceptionCheck("OUT", outside, ids),), ())
    verdict = E.evaluate_application(rule, app, available_fact_ids=ids, known_lesson_ids=tuple(book))
    if (verdict.status not in {"APPLICABLE_FOR_RESEARCH", "INSUFFICIENT_EVIDENCE", "EXCLUDED"}
            or verdict.question != (ref.question if verdict.status == "APPLICABLE_FOR_RESEARCH" else None)
            or verdict.financial_fact_verified is not False or verdict.execution_authorized is not False
            or verdict.attribution_status != "UNVERIFIED" or verdict.profitability_status != "UNTESTED"):
        raise ValueError("BH-12 vượt giới hạn nghiên cứu")
    controls = dict(
        namespace="SYNTHETIC", lesson_id=ref.id, question=ref.question, source_label=ref.source,
        source_tier=ref.source_tier, ledger_sha256=_BOOK_SHA, ledger_row_sha256=_ROW_SHA,
        attribution_status=verdict.attribution_status, profitability_status=verdict.profitability_status,
        financial_fact_verified=verdict.financial_fact_verified, execution_authorized=verdict.execution_authorized,
        requested_output=app.requested_output, decision_effect="NONE", economic_edge="NOT_VALIDATED",
        causal_attribution="NOT_IDENTIFIED",
    )
    return controls, verdict


def _balance(gap):
    if gap == 0:
        return "vừa đủ, chênh lệch 0 tỷ VND"
    return ("dư " if gap > 0 else "thiếu ") + f"{abs(gap)} tỷ VND"


def _explain(cutoff, data, gaps, revisions, classification, values, verdict):
    kept = [f"Hồi cứu năm 2025 từ dữ liệu hợp nhất giả lập đã ghi tới {cutoff}."]
    limits, need = [], []
    service, annual, dated = (values[k] for k in ("service", "annual_gap", "dated_gap"))
    if service is not None:
        kept.append(f"Đầu ngày 30/06/2025 có {data['PRINCIPAL25']} tỷ VND gốc và "
                    f"{data['DUE25']} tỷ VND lãi đến hạn, tổng cộng {service} tỷ VND.")
    if "OPEN25" in data and "CASHJ25" in data:
        opening, flow = data["OPEN25"], data["CASHJ25"]
        kept.append(f"Tiền tự do cuối ngày 31/12/2024 là {opening} tỷ VND. Dòng tiền kinh doanh thuần "
                    f"trước lãi từ 01/01 đến hết 29/06/2025 là {flow} tỷ VND. "
                    f"Tổng trước hạn là {opening + flow} tỷ VND.")
    if dated is not None:
        if service == 0:
            kept.append(f"Không có khoản phải trả tại mốc này. Số dư giả định là {dated} tỷ VND.")
        else:
            kept.append(f"So với nghĩa vụ đầu ngày 30/06/2025, tiền sát hạn {_balance(dated)}.")
    else:
        limits.append("Chưa tính được chênh lệch sát hạn. Không chia đều dòng cả năm hay điền 0 thay số thiếu.")
    if classification:
        kept.append(f"Dòng tiền kinh doanh (CFO) báo cáo năm 2025 là {data['CFO25']} tỷ VND.")
    if classification == "CFO_BEFORE":
        kept.append("CFO đã là số trước lãi. Cộng lại lãi thực trả sẽ tính trùng.")
    elif classification == "CFO_AFTER":
        if "PAID25" in data:
            kept.append(f"CFO đã trừ lãi. Cộng lại đúng một lần {data['PAID25']} tỷ VND lãi thực trả "
                        f"năm 2025 được {values['before_interest']} tỷ VND trước lãi.")
        else:
            limits.append("CFO đã trừ lãi. Không thể dùng lãi đến hạn thay cho lãi thực trả.")
    elif classification == "CFO_UNKNOWN":
        limits.append("CFO25 chưa rõ trình bày trước hay sau lãi. Chỉ giữ số báo cáo cho dòng này.")
        need.append("Cần thuyết minh cách phân loại lãi thực trả trong CFO năm 2025.")
    if "PAID25" in data and "DUE25" in data and data["PAID25"] != data["DUE25"]:
        delta = data["PAID25"] - data["DUE25"]
        direction = "nhiều hơn" if delta > 0 else "ít hơn"
        kept.append(f"Lãi thực trả năm 2025 là {data['PAID25']} tỷ VND, {direction} {abs(delta)} tỷ VND "
                    f"so với khoản lãi {data['DUE25']} tỷ VND đến hạn ngày 30/06/2025.")
        limits.append("Chưa rõ nguyên nhân chênh lệch lãi, chưa thể kết luận quá hạn.")
        need.append("Cần đối chiếu giấy báo nợ từng khoản lãi với lịch trả và kỳ tính lãi.")
    if annual is not None:
        if service == 0:
            kept.append(f"Chênh lệch cả năm là {annual} tỷ VND.")
        else:
            kept.append(f"So với cùng nghĩa vụ, dòng tiền trước lãi cả năm 2025 {_balance(annual)}. "
                        f"Hệ số bao phủ năm là {values['coverage']} lần.")
            if annual > 0 and dated is not None and dated < 0:
                kept.append("Phần dư cả năm không có sẵn để bù thiếu hụt vào ngày đáo hạn.")
    else:
        if values["before_interest"] is None:
            limits.append("Chưa xác định được dòng trước lãi cả năm.")
        if service is None:
            limits.append("Chưa xác định được tổng nghĩa vụ hợp nhất.")
        limits.append("Rút chênh lệch năm và hệ số bao phủ.")
    if service == 0:
        limits.append("Nghĩa vụ bằng 0 tỷ VND nên không chia để tính hệ số bao phủ.")
    if verdict.question:
        kept.append(verdict.question)
    elif verdict.status == "EXCLUDED":
        limits.append("Loại phép thử trọn vẹn vì không có gốc hoặc lãi dương đến hạn.")
    else:
        limits.append("Thiếu căn cứ áp dụng trọn vẹn câu hỏi.")
    for alias, history in sorted(revisions.items()):
        sequence = " → ".join(f"{amount} tỷ VND lúc {stamp}" for amount, stamp in history)
        kept.append(f"{alias} ({_FIELDS[alias][-1]}) qua {len(history) - 1} lần sửa có các bản đọc "
                    f"{sequence}. Khi phát lại ở mốc cũ vẫn giữ bản đã biết khi đó.")
        if history[0][0] == history[-1][0]:
            kept.append("Số cuối trùng lần đọc đầu nhưng mang mã phiên bản mới.")
    if revisions:
        need.append("Cần so dòng tài liệu gốc với nhật ký từng lần sửa cách đọc.")
    for alias, why in gaps.items():
        limits.append(why + ".")
        form = {"B01": "bảng cân đối và bảng tiền phong tỏa", "B03": "bảng lưu chuyển tiền tệ",
                "NOTE": "lịch trả nợ theo hợp đồng"}[_FIELDS[alias][0]]
        need.append(f"Cần {form} hợp nhất thể hiện {_FIELDS[alias][-1]} bằng tỷ VND.")
    limits.append("Mô hình giả định trước hạn không có dòng đầu tư, tài trợ, nghĩa vụ khác hay lãi "
                  "kỳ này trả sớm. Không cộng lãi năm vào dòng lũy kế trước hạn. Chưa có căn cứ nói "
                  "đã biết kết quả vào tháng 6/2025. Không mặc định tái cấp vốn hay suy ra vỡ nợ hoặc sinh lợi.")
    need.append("Để kiểm tra số tiền thực dùng được, cần sao kê chốt 29/06/2025 và lịch từng khoản "
                "đến hạn. Đối chiếu tiền bị hạn chế, dòng đầu tư và tài trợ, hạn mức thực rút, "
                "bảo lãnh và cam kết ngoài bảng trước khi mở rộng kết luận.")
    return " ".join(kept), " ".join(limits), " ".join(need)


def build_report(store, cutoff, entity):
    """Báo cáo BH-12 chỉ đọc. Kiểm yêu cầu trước khi truy cập kho."""
    try:
        limit = Q.ts(cutoff)
    except ValueError as exc:
        exc.args = (f"{exc} (cutoff)",)
        raise
    if type(entity) is not str or entity != _ENTITY:
        raise ValueError("entity phải là " + _ENTITY)
    trace, excluded, data, gaps, revisions, classification = _read(store, cutoff, limit)
    values, evidence, nulls, outside = _calculate(data, trace["resolved"], gaps, classification)
    controls, verdict = _question(cutoff, data, outside)
    owner, withdraw, need = _explain(cutoff, data, gaps, revisions, classification, values, verdict)
    return dict(controls=controls, trace=trace, excluded=excluded, exception=outside,
                question_status=verdict.status, evidence=evidence, null_reasons=nulls,
                values={k: str(v) if v is not None else None for k, v in values.items()},
                owner_text=owner, withdraw=withdraw, next_evidence=need)
