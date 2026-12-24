"""BH-18 • Compare two annual changes on the synthetic MFG_NEXT_01 panel.

DEBT denotes gross interest-bearing borrowings at 31 December.
Revenue and EBIT are annual flows. A higher rate can mean a slower decline.
The notebook supplies a research question only. No portfolio decisions.
"""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re

from tools.experience_audit import NOTEBOOK, parse_lessons
from . import experience as E
from .q0607 import facts_v2 as Q

_ENTITY = "SYNTH_MFG_NEXT_18"
_PREFIX = "SYNTHETIC_MFG_"
_YEARS = (23, 24, 25)
_METRICS = {"DEBT": "debt", "REV": "revenue", "EBIT": "ebit"}
_REQUIRED = tuple(f"{key}{year}" for key in _METRICS for year in _YEARS)
_LABEL = {"DEBT": "dư nợ vay", "REV": "doanh thu thuần", "EBIT": "EBIT"}
_LEDGER = "08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332"
_ROW = "3c9c3885dd16de3c5f4fff5e7f377810093113265402d63decbb114bebd55843"
_STAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:[.][0-9]{1,6}0{0,3})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _time(value, field):
    # This Q06 baseline uses datetime, which can silently truncate sub-microseconds.
    if type(value) is not str or not _STAMP.fullmatch(value):
        raise ValueError(f"{field} requires an ISO timestamp with timezone and exact precision")
    try:
        return Q.ts(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"{field} invalid ISO timestamp") from exc


def _exclusion(alias, fact):
    """Preserve the source alias even when the observation cannot be compared."""
    metric, year = alias[:-2], "20" + alias[-2:]
    instant = metric == "DEBT"
    end = year + "-12-31"
    period = Q.Period(end if instant else year + "-01-01", end, "INSTANT" if instant else "FY")
    line = Q.LineItem("B01" if instant else "B02", "MFG_NEXT_01", "MFG_" + metric)
    loc = fact.locator
    if fact.line != line or loc.row_label != metric or loc.row_code_on_page != line.row_code:
        return "METRIC"
    if fact.period != period:
        return "PERIOD"
    if fact.scope != "CONSOLIDATED":
        return "SCOPE"
    unit = fact.quantity.unit
    if unit.dim != "money":
        return "DIMENSION"
    if unit.currency != "VND":
        return "CURRENCY"
    if unit.scale_exp != 9:
        return "SCALE"
    return None


def _read_panel(store, cutoff, entity, limit):
    if type(store) is not Q.FactStore or store.namespace != "SYNTHETIC":
        raise ValueError("store.namespace must be SYNTHETIC")
    resolved, excluded, amounts, corrections = {}, {}, {}, {}
    index = store.docmeta.as_of(cutoff)
    for fact in store.known_observations(cutoff):
        alias = fact.source_doc_id.removeprefix(_PREFIX)
        if fact.entity != entity or fact.namespace != store.namespace:
            raise ValueError("store.entity or namespace mismatch")
        if alias not in _REQUIRED or fact.source_doc_id != _PREFIX + alias or alias in resolved:
            raise ValueError(f"source_doc_id invalid or duplicate at {alias}")
        loc, period = fact.locator, fact.period
        meta = Q.DocMeta(loc.doc_sha256, period.end, fact.scope, "SYNTHETIC_FILING_INDEX")
        if (fact.authority != "ISSUER" or fact.relation != "ORIGINAL"
                or [m for m in index if m.doc_sha256 == loc.doc_sha256] != [meta]
                or not store.backed(loc.doc_sha256, fact.authority, cutoff)):
            raise ValueError(f"{alias} missing or ambiguous authority")
        if (fact.line.form_version != "MFG_NEXT_01" or fact.canonical_metric is not None
                or fact.extractor_provider != "deterministic_tool"
                or fact.rounding != Q.Rounding("EXACT", 0)
                or loc.page != 1 or loc.table_id != fact.line.statement or loc.col_label != period.end
                or loc.period_header != f"{period.start}..{period.end}|{period.basis}"
                or loc.scope_header != fact.scope):
            raise ValueError(f"{alias} invalid source metadata")

        result = store.resolve(fact.key, cutoff)
        vid = fact.version_id
        if (result["status"] != "RESOLVED" or result["head"] != fact
                or store.versions.get(vid) != fact):
            raise ValueError(f"{alias} unresolved observation")
        if {"CONFLICTED", "CONTRADICTED"} & set(store.status(vid, at=cutoff).values()):
            raise ValueError(f"{alias} contradictory evidence")

        # Only traverse predecessors of the resolved version, never a later reading.
        history = []
        version = fact
        while True:
            times = version.times
            stamps = [_time(getattr(times, name), f"{alias}.{name}")
                      for name in ("published_at", "available_at", "received_at", "recorded_at")]
            if stamps != sorted(stamps) or stamps[-1] > limit:
                raise ValueError(f"{alias} time axes")
            history.append((Fraction(version.quantity.value), times.recorded_at))
            if version.supersedes is None:
                break
            parent = store.versions.get(version.supersedes)
            if (parent is None or parent.version_id != version.supersedes
                    or parent.lineage != fact.lineage or parent.source_doc_id != fact.source_doc_id
                    or version.revision_reason != "SYNTHETIC_EXTRACTION_CORRECTION"
                    or parent.times.published_at != times.published_at
                    or parent.times.available_at != times.available_at
                    or parent.times.received_at != times.received_at
                    or parent.locator != loc or parent.quantity.unit != fact.quantity.unit
                    or Q.ts(parent.times.recorded_at) >= stamps[-1]):
                raise ValueError(f"{alias} invalid correction")
            version = parent

        resolved[alias] = vid
        reason = _exclusion(alias, fact)
        if reason:
            excluded[alias] = reason
        else:
            amounts[alias] = history[0][0]
            if len(history) > 1:
                corrections[alias] = list(reversed(history))
    trace = dict(entity=entity, cutoff=cutoff, head_at=store.head_at(cutoff), resolved=resolved)
    return trace, excluded, amounts, corrections


def _question(cutoff, amounts):
    raw = (Path(__file__).resolve().parents[1] / NOTEBOOK).read_bytes()
    if sha256(raw).hexdigest() != _LEDGER:
        raise ValueError("ledger_sha256 mismatch")
    book = {row.id: row for row in parse_lessons(raw.decode("utf-8"))}
    ref = book["BH-18"]
    author, title = "Ray Dalio", "Principles for Navigating Big Debt Crises"
    if (ref.line_number != 48 or sha256(ref.original_line.encode()).hexdigest() != _ROW
            or ref.source != author + ", " + title or ref.source_tier != "NHỚ"):
        raise ValueError("BH-18 notebook row mismatch")
    rule = E.ExperienceRule(
        "TEST_" + ref.id, (ref.id,), ref.question, E.SourceAttribution(ref.source_tier, author, title),
        ("VN",), ("MANUFACTURING",), ("NON_FINANCIAL",), ("FUNDAMENTAL_RESEARCH",), 365, 365,
        "Đối chiếu đủ hai khoảng của cả ba chuỗi, cùng định nghĩa và phạm vi.",
        (E.ExceptionCondition("OUT", "Gốc của ít nhất một phép chia không dương."),),
        "Nợ giảm chậm hơn doanh thu vẫn có thể cho GT.",
        "Đối chiếu từng khoảng, giữ dấu và mức thay đổi EBIT.", _REQUIRED, (),
        "Sổ ghi — ở cột Ngược với, giới hạn trong đúng câu hỏi này.",
    )
    context = E.ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL",
                                     "FUNDAMENTAL_RESEARCH", 365, cutoff[:10])
    ids = tuple(sorted(amounts))
    outside = None
    if set(_REQUIRED) == set(ids):
        outside = any(amounts[f"{metric}{y}"] <= 0 for metric in _METRICS for y in _YEARS[:-1])
    app = E.ExperienceApplication(rule.id, context, ids, (E.ExceptionCheck("OUT", outside, ids),), ())
    verdict = E.evaluate_application(rule, app, available_fact_ids=ids, known_lesson_ids=tuple(book))
    if (verdict.status not in {"INSUFFICIENT_EVIDENCE", "EXCLUDED", "APPLICABLE_FOR_RESEARCH"}
            or verdict.question != (ref.question if verdict.status == "APPLICABLE_FOR_RESEARCH" else None)
            or verdict.execution_authorized or verdict.financial_fact_verified
            or verdict.attribution_status != "UNVERIFIED" or verdict.profitability_status != "UNTESTED"):
        raise ValueError("BH-18 invalid research evaluation")
    controls = dict(
        namespace="SYNTHETIC", lesson_id=ref.id, question=ref.question, source_label=ref.source,
        source_tier=ref.source_tier, ledger_sha256=_LEDGER, ledger_row_sha256=_ROW,
        attribution_status=verdict.attribution_status, profitability_status=verdict.profitability_status,
        financial_fact_verified=verdict.financial_fact_verified, execution_authorized=verdict.execution_authorized,
        requested_output=app.requested_output, decision_effect="NONE", economic_edge="NOT_VALIDATED",
        causal_attribution="NOT_IDENTIFIED",
    )
    return controls, outside, verdict


def _name(alias):
    return f"{_LABEL[alias[:-2]]} năm 20{alias[-2:]}"


def _gaps(amounts, excluded, store, resolved):
    reasons = {
        "SCOPE": "là số riêng, thiếu số hợp nhất",
        "METRIC": "khác chỉ tiêu yêu cầu",
        "PERIOD": "sai kỳ hoặc nhầm số dư với dòng năm",
        "CURRENCY": "khác tiền tệ, chưa có căn cứ quy đổi sang VND",
        "DIMENSION": "không phải đơn vị tiền",
        "SCALE": "sai thang đo tỷ VND",
    }
    gaps = {}
    for alias in _REQUIRED:
        if alias in amounts:
            continue
        code = excluded.get(alias)
        reason = reasons.get(code, "chưa có số liệu tại mốc này")
        if code == "METRIC":
            actual = store.versions[resolved[alias]].locator.row_label
            reason += f", không thể lấy dòng {actual} thay thế"
        if code == "CURRENCY":
            currency = store.versions[resolved[alias]].quantity.unit.currency
            reason += f" từ {currency}"
        gaps[alias] = f"{alias} ({_name(alias)}) {reason}"
    return gaps


def _calculate(amounts, ids, gaps):
    values, evidence, missing = {}, {}, {}

    def put(key, value, aliases=(), *, why=None):
        if why:
            values[key] = None
            missing[key] = why
        else:
            values[key] = str(value)
            evidence[key] = sorted({ids[a] for a in aliases})

    def cause(aliases):
        return ". ".join(gaps[a] for a in aliases if a in gaps)

    for y in _YEARS[1:]:
        for metric, name in _METRICS.items():
            left, right = pair = (f"{metric}{y - 1}", f"{metric}{y}")
            why = cause(pair)
            if metric == "EBIT":
                delta = None if why else amounts[right] - amounts[left]
                put(f"ebit_delta_{y}", delta, pair, why=why)
                end = amounts.get(right)
                state = None if end is None else ("LOSS" if end < 0 else "ZERO" if end == 0 else "POSITIVE")
                put(f"ebit_state_{y}", state, (right,), why=gaps.get(right))
            if left in amounts and amounts[left] <= 0:
                reason = f"{left} bằng {amounts[left]} tỷ VND, không thể dùng làm gốc dương"
                why = ". ".join(filter(None, (why, reason)))
            growth = None if why else amounts[right] / amounts[left] - 1
            put(f"{name}_growth_{y}", growth, pair, why=why)

    for metric in ("REV", "EBIT"):
        name = _METRICS[metric]
        comparisons = {}
        for y in _YEARS[1:]:
            a, b = f"debt_growth_{y}", f"{name}_growth_{y}"
            field = f"debt_vs_{name}_{y}"
            comparisons[y] = field
            absent = [missing[k] for k in (a, b) if k in missing]
            if absent:
                put(field, None, why=". ".join(absent))
                continue
            debt, flow = Fraction(values[a]), Fraction(values[b])
            outcome = "GT" if debt > flow else "LT" if debt < flow else "EQ"
            put(field, outcome, [f"{m}{i}" for m in ("DEBT", metric) for i in (y - 1, y)])

        # One proven counterexample suffices even when the other interval is unknown.
        repeat = f"repeat_vs_{name}"
        for y, field in comparisons.items():
            if values[field] in ("EQ", "LT"):
                put(repeat, "NO", [f"{m}{i}" for m in ("DEBT", metric) for i in (y - 1, y)])
                break
        else:
            reasons = dict.fromkeys(missing[k] for k in comparisons.values() if k in missing)
            if reasons:
                put(repeat, None, why="Chưa đủ hai khoảng. " + ". ".join(reasons))
            else:
                put(repeat, "YES", [f"{m}{i}" for m in ("DEBT", metric) for i in _YEARS])
    return values, evidence, missing


def _explain(cutoff, amounts, corrections, gaps, values, missing, verdict):
    text = [f"Dữ kiện giả lập đến {cutoff}. So sánh dư nợ vay gộp có lãi vào 31/12 "
            "với doanh thu thuần và EBIT cả năm trên cùng phạm vi hợp nhất."]
    if verdict.question:
        text.append(verdict.question)
    for metric in _METRICS:
        series = " → ".join(str(amounts.get(f"{metric}{y}", "chưa rõ")) for y in _YEARS)
        label = _LABEL[metric].capitalize() if metric != "EBIT" else metric
        text.append(f"{label} qua ba năm 2023–2025 là {series} (tỷ VND).")
    for alias, readings in sorted(corrections.items()):
        first, prev, last = readings[0][0], readings[-2][0], readings[-1][0]
        text.append(f"Bản đọc thứ {len(readings)} của {_name(alias)}, ghi lúc {readings[-1][1]}, "
                    f"thay {prev} bằng {last} tỷ VND. Khi phát lại tại {readings[-2][1]}, "
                    f"giữ bản trước với {prev} tỷ VND.")
        if last == first:
            text.append("Số trùng lần đọc đầu nhưng căn cứ đã đổi.")
        if alias.endswith("25"):
            text.append("Bản sửa năm 2025 giữ nguyên khoảng 2023–2024.")

    for y in _YEARS[1:]:
        changes = []
        for metric, key in _METRICS.items():
            rate = values[f"{key}_growth_{y}"]
            if rate is None:
                continue
            rate = Fraction(rate)
            move = "không đổi" if not rate else f"{'tăng' if rate > 0 else 'giảm'} {abs(rate)*100}%"
            changes.append(f"{_LABEL[metric]} {move}")
        if changes:
            text.append(f"Năm 20{y} so với 20{y-1}, " + ", ".join(changes) + ".")
        state = values[f"ebit_state_{y}"]
        if state:
            sign = {"POSITIVE": "dương", "LOSS": "âm (lỗ)", "ZERO": "bằng 0"}[state]
            delta = values[f"ebit_delta_{y}"]
            diff = ""
            if delta is not None:
                diff = f", thay đổi {delta} tỷ VND so với năm trước"
                if Fraction(delta) > 0:
                    diff = f", tăng {delta} tỷ VND so với năm trước"
            text.append(f"EBIT năm 20{y} {sign}{diff}.")

    if (values["debt_growth_24"] is not None and values["debt_growth_25"] is not None
            and Fraction(values["debt_growth_24"]) * Fraction(values["debt_growth_25"]) < 0):
        text.append("Chỉ so dư nợ cuối năm 2023 với cuối năm 2025 sẽ che mất lần đảo chiều ở năm cuối.")
    for metric in ("REV", "EBIT"):
        name = _METRICS[metric]
        label = _LABEL[metric]
        repeat = values[f"repeat_vs_{name}"]
        comparisons = [values[f"debt_vs_{name}_{y}"] for y in _YEARS[1:]]
        if repeat == "YES":
            if all(Fraction(values[f"debt_growth_{y}"]) < 0 for y in _YEARS[1:]):
                text.append(f"Dư nợ giảm chậm hơn {label} ở cả hai khoảng.")
            elif all(Fraction(values[f"debt_growth_{y}"]) > 0 for y in _YEARS[1:]):
                text.append(f"Dư nợ tăng nhanh hơn {label} ở cả hai khoảng.")
            else:
                text.append(f"Tốc độ biến động của dư nợ cao hơn của {label} ở cả hai khoảng.")
            continue
        phrases = []
        for y, comparison in zip(_YEARS[1:], comparisons):
            if comparison:
                relation = {"GT": "cao hơn", "EQ": "ngang bằng", "LT": "thấp hơn"}[comparison]
                phrases.append(f"{relation} trong năm 20{y}")
        if phrases:
            text.append(f"So với {label}, tốc độ biến động dư nợ " + " và ".join(phrases) + ".")
        if repeat == "NO":
            text.append(f"Đã bác bỏ giả thuyết tốc độ của dư nợ luôn cao hơn của {label}.")
        else:
            text.append(f"Chưa phân định được kết quả hai khoảng so với {label}.")

    withdraw = []
    if verdict.status == "EXCLUDED":
        withdraw.append("Loại phép thử trọn vẹn do có gốc không dương. Giữ chênh lệch và từng so sánh hợp lệ.")
    elif verdict.status == "INSUFFICIENT_EVIDENCE":
        withdraw.append("Thiếu căn cứ áp dụng toàn bộ câu hỏi. Không nối tắt năm thiếu.")
    for reason in dict.fromkeys(list(gaps.values()) + [v for k, v in missing.items() if "_growth_" in k]):
        withdraw.append(reason + ".")
    withdraw.append("Hai khoảng chưa xác lập chu kỳ dài. Từ biến động dư nợ không thể suy ra "
                    "đã vay thêm, mất khả năng trả nợ hay nguyên nhân thay đổi.")
    need = []
    for alias in gaps:
        form = "bảng cân đối và thuyết minh vay" if alias.startswith("DEBT") else "báo cáo kết quả kinh doanh"
        need.append(f"Cần {form} hợp nhất ghi {_name(alias)} theo đơn vị tỷ VND.")
    if corrections:
        need.append("Đối chiếu dòng gốc với nhật ký sửa và giờ ghi từng phiên bản.")
    need.append("Để kiểm tra giả thuyết biến động do vay ròng, đối chiếu bảng vay mới, trả gốc "
                "và điều chỉnh phi tiền với thuyết minh cùng kỳ. "
                "Cần lịch đáo hạn và nguồn tiền trả nợ để đánh giá áp lực thanh toán.")
    return " ".join(text), " ".join(withdraw), " ".join(need)


def build_report(store, cutoff, entity):
    """Return traceable synthetic comparisons as known at cutoff, without writing to Q06."""
    limit = _time(cutoff, "cutoff")
    if type(entity) is not str or entity != _ENTITY:
        raise ValueError("entity must be " + _ENTITY)
    trace, excluded, amounts, corrections = _read_panel(store, cutoff, entity, limit)
    controls, exception, verdict = _question(cutoff, amounts)
    gaps = _gaps(amounts, excluded, store, trace["resolved"])
    values, evidence, missing = _calculate(amounts, trace["resolved"], gaps)
    owner, withdraw, next_evidence = _explain(cutoff, amounts, corrections, gaps, values, missing, verdict)
    return dict(controls=controls, trace=trace, excluded=excluded, exception=exception,
                question_status=verdict.status, values=values, evidence=evidence, null_reasons=missing,
                owner_text=owner, withdraw=withdraw, next_evidence=next_evidence)
