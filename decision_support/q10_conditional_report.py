"""Báo cáo có điều kiện BH-16 cho Q10: đối chiếu chi đầu tư tài sản cố định với khấu hao gộp của MỘT năm, tại một mốc.

SYNTHETIC ONLY, diagnostic_only, chỉ đặt câu hỏi nghiên cứu. Không phải engine mới và không sửa thẻ v2 của `q08q10_slice`.

Nối đúng API công khai, không sửa bên nào:
  * Q06 as-of: đối chiếu `q08q10_slice.read_q06` với `FactStore.resolve` theo khóa TT200 và chỉ mục tài liệu tại mốc.
    Hai dữ kiện B03.21 (`capex_cash`) và B03.02 (`da`) được nhận riêng từng dòng: dòng này thiếu không kéo theo dòng kia.
  * Sổ kinh nghiệm: `tools.experience_audit.parse_lessons` để lấy đúng dòng BH-16 (cấp NHỚ, không nâng).
  * Q10: `experience.evaluate_application` với mã bài, điều kiện, ngoại lệ và mã chứng cứ có thật.

Số học: C = -(B03.21) chỉ khi B03.21 <= 0 (đổi dấu đúng một lần, không abs); D = B03.02 chỉ khi >= 0; chênh C - D; tỷ số C/D
chỉ khi D > 0. Số hữu tỷ chính xác, mỗi null có lý do riêng. Không ghi store, không ghi Ledger, không gọi cổng Q07, không tạo
prior. Một năm không xác lập xu thế, chi duy trì, chỉ tiêu điều chỉnh của doanh nghiệp, chất lượng lợi nhuận hay lợi thế đầu tư.
"""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import pathlib
import re
import sys

from . import q08q10_slice as S
from .experience import (ApplicabilityContext, ExceptionCheck, ExceptionCondition, ExperienceApplication, ExperienceRule,
                         SourceAttribution, evaluate_application)
from .q0607.constraints import interp_from
from .q0607.facts_v2 import ts
from .q0607.paper import resolve_key, running_code_pins

SCHEMA = "Q10_BH16_DIAGNOSTIC_v1"
REPORT_VERSION = "q10-bh16-report-1"
LESSON_ID = "BH-16"
RULE_ID = "EXP-Q10-BH16-CAPEX-VS-DA-v1"
VALUE_KEYS = ("capex_positive", "da", "gap", "ratio")
CAPEX, DA = "capex_cash", "da"                           # tên dữ kiện trong S.FACT_SPECS: B03.21 và B03.02
INPUT_NAMES = (CAPEX, DA)
FACT_ID = {CAPEX: "Q06:capex_cash", DA: "Q06:da"}
MULTI_YEAR_ID = "Q06:CAPEX_AND_DA_OTHER_FISCAL_YEARS_SAME_SCOPE"
DISCLOSURE_ID = "DISCLOSURE:ISSUER_DEFINED_NON_STANDARD_PROFIT_METRIC_ASOF"
REQUIRED_EVIDENCE = (FACT_ID[CAPEX], FACT_ID[DA], MULTI_YEAR_ID, DISCLOSURE_ID)
EXCEPTION_ID = "INPUTS_NOT_SAME_ENTITY_SCOPE_PERIOD_UNIT"
NOT_ESTABLISHED = ("TREND", "MAINTENANCE_CAPEX", "ISSUER_ADJUSTED_METRIC", "EARNINGS_QUALITY", "INVESTMENT_ADVANTAGE")
FORMULAS = {"capex_positive": "-(B03.21) chỉ khi B03.21 <= 0: đổi dấu đúng một lần, không abs",
            "da": "B03.02 chỉ khi B03.02 >= 0: khấu hao gộp",
            "gap": "capex_positive - da",
            "ratio": "capex_positive / da chỉ khi da > 0"}
VALUE_INPUTS = {"capex_positive": [CAPEX], "da": [DA], "gap": [CAPEX, DA], "ratio": [CAPEX, DA]}
APPLICABILITY = ("Doanh nghiệp sản xuất phi tài chính; chi đầu tư tài sản cố định (B03.21, dòng chi) và khấu hao gộp (B03.02) "
                 "cùng chủ thể, cùng phạm vi hợp nhất, cùng năm tài chính và cùng đơn vị, đọc được tại mốc cắt")
EXCEPTION_TEXT = ("Hai dòng không cùng chủ thể, phạm vi hợp nhất, kỳ hoặc đơn vị (ví dụ số riêng công ty mẹ đặt cạnh số hợp "
                  "nhất): không được đối chiếu")
COUNTEREXAMPLE = ("Một năm mở rộng công suất có thể cho chi đầu tư vượt khấu hao mà không nói gì về mức chi cần để giữ năng lực "
                  "hiện có; một năm chi thấp hơn khấu hao cũng chưa chứng minh thiếu đầu tư")
OBSERVABLE_TEST = ("Chuỗi B03.21 và B03.02 của nhiều năm tài chính cùng chủ thể, phạm vi và đơn vị, đọc được tại mốc cắt, kèm "
                   "công bố của doanh nghiệp về chỉ tiêu lợi nhuận tự đặt nếu có")
FALSIFIABLE = ("Trên nhiều năm cùng phạm vi, chi đầu tư tài sản cố định có đều không thấp hơn khấu hao không? Nếu chuỗi cho thấy "
               "chi đầu tư thấp hơn khấu hao một cách kéo dài, cách đọc khấu hao là chi phí phải bỏ tiền thay thế không được "
               "chuỗi ấy ủng hộ ở doanh nghiệp này. Một năm không trả lời được câu này.")
EFFECT = ("Chỉ ghi một phép đối chiếu của một năm để đặt câu hỏi; không trừ thêm vào FCFF của Q08 vì cầu đã có khấu hao và chi "
          "đầu tư, không đổi kết quả Q09, không tạo prior, không đổi quyền Q07.")
REASON_VI = (("SIGN_NOT_OUTFLOW", "dòng chi mang dấu dương, không coi là khoản chi và không lấy trị tuyệt đối"),
             ("SIGN_NEGATIVE", "khấu hao gộp mang dấu âm, không dùng"),
             ("UNDEFINED_ZERO_DENOMINATOR", "D bằng 0 nên không chia"),
             ("EVIDENCE_CONTRADICTED", "dữ kiện có phiên bản nhưng chứng cứ đã bị bác tại mốc, khác với thiếu dữ kiện"),
             ("KEY_OR_AS_OF_GUARD_FAILED", "không khớp khóa kinh tế TT200 hoặc phiên bản Q06 tại mốc"),
             ("SOURCE_MISMATCH", "nguồn của phiên bản không khớp dòng, kỳ, phạm vi hoặc vai trò tổ chức phát hành"),
             ("INDEX_NOT_ATTESTED", "chưa có chỉ mục độc lập xác nhận đúng tài liệu của tổ chức phát hành tại mốc"),
             ("INDEX_MISMATCH", "chỉ mục tài liệu sai kỳ, sai phạm vi hoặc có thông tin mâu thuẫn tại mốc"),
             ("RESTATEMENT_NOT_AUTHORIZED", "căn cứ đã chọn phụ thuộc vào đính chính thiếu quyền loại quan sát khác tại mốc"),
             ("NOT_AVAILABLE", "không có dữ kiện đúng khóa với quyền dùng tại mốc"),
             ("UNIT_MISMATCH", "có dòng cùng khóa nhưng sai đơn vị"),
             ("AMBIGUOUS", "nhiều quan sát chưa phân định"),
             ("GAP_NOT_COMPUTED", "ít nhất một vế không dùng được"),
             ("RATIO_NOT_COMPUTED", "ít nhất một vế không dùng được"))


def rational_str(x):
    """Số hữu tỷ chính xác: chuỗi số nguyên, hoặc phân số tối giản 'p/q' khi q > 1. Không thập phân, không làm tròn."""
    x = Fraction(x)
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def limits():
    return {"namespace": S.NAMESPACE, "evidence": "SYNTHETIC_UNVERIFIED", "diagnostic_only": True,
            "research_question_only": True, "economic_edge": "NOT_VALIDATED", "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY",
            "real_case_authorized": False, "decision_authorized": False, "q07_gate": "NOT_INVOKED_UNCHANGED",
            "store_written": False, "ledger_written": False, "money_or_api": "CLOSED",
            "effect_on_q08_fcff": "NONE_NOT_DEDUCTED_AGAIN", "effect_on_q09": "NONE", "effect_on_prior": "NONE",
            "effect_on_q07_authority": "NONE", "inputs_read": [FACT_ID[CAPEX], FACT_ID[DA], f"LEDGER:{LESSON_ID}"],
            "unread_inputs_rule": "ABSENCE_OF_AN_UNREAD_INPUT_IS_NOT_A_WITHDRAWAL_EVENT",
            "one_year_does_not_establish": list(NOT_ESTABLISHED)}


# ----------------------------------------------------------------------------- Q06 tại mốc, từng dòng
def _spec(name):
    """Khóa của dòng trong mẫu TT200 giả lập, độc lập với quan sát do bộ đọc chọn."""
    st, row, basis, unit, _ = S.FACT_SPECS[name]
    dim, ccy, _scale = S.UNIT_DEFS[unit]
    start = S.BASE_START if basis == "FY" else S.BASE_END
    requested = {"line": f"{st}.{row}", "entity": S.ENTITY, "scope": S.SCOPE, "unit": unit,
                 "period": {"start": start, "end": S.BASE_END, "basis": basis}}
    metric_id = f"UNMAPPED:TT200:{st}:{row}"
    return requested, (S.NAMESPACE, S.ENTITY, metric_id, start, S.BASE_END, basis, S.SCOPE, dim, ccy)


class _TT200ReadView:
    """Khung chung cho read_q06 và FactStore.resolve, trước khi Q06 phân giải các quan sát.

    Chỉ hai dòng TT200 nguyên gốc, kể cả khi tên một chỉ tiêu đã ánh xạ trùng chuỗi UNMAPPED.
    Giữ mọi đơn vị để read_q06 phân biệt UNIT_MISMATCH với NOT_AVAILABLE. Không lọc trị số,
    quyền hay chứng cứ. LineageIndex vẫn tra lịch sử gốc, target_of chỉ thấy đích trong khung.
    """
    def __init__(self, store, specs):
        self._lines = {key[:-2] for _, key in specs.values()}  # đến hết phạm vi, trước chiều và tiền tệ
        self._known = store.known_observations
        self.heads, self.lineage_history = store.heads, store.lineage_history
        self.log, self.chain_head = store.log, store.chain_head
        self.versions, self.backed, self.status = store.versions, store.backed, store.status

    def known_observations(self, t, *, require_recorded=True):
        return [v for v in self._known(t, require_recorded=require_recorded)
                if v.line.form_version == "TT200" and v.canonical_metric is None and v.key[:-2] in self._lines]


def _source_refusal(store, version, cutoff):
    """Kiểm riêng tài liệu của phiên bản. Quyền ISSUER không tự chứng minh kỳ và phạm vi."""
    loc, period = version.locator, version.period
    if (version.authority != "ISSUER" or version.line.form_version != "TT200" or version.canonical_metric is not None
            or loc.row_code_on_page not in (None, version.line.row_code)
            or loc.period_header not in (None, f"{period.start}..{period.end}|{period.basis}")
            or loc.scope_header not in (None, version.scope)):
        return "SOURCE_MISMATCH"
    doc = loc.doc_sha256
    entries = [m for m in store.docmeta.as_of(cutoff) if m.doc_sha256 == doc and m.independent is True]
    if not entries or not store.backed(doc, "ISSUER", cutoff):
        return "INDEX_NOT_ATTESTED"
    if any((m.role, m.period_end, m.scope) != ("ISSUER", period.end, version.scope)
           or not isinstance(m.source, str) or not m.source.strip() for m in entries):
        return "INDEX_MISMATCH"
    # Q06 phát hiện các bản ghi chỉ mục khác nhau và chuỗi đính chính thiếu căn cứ.
    # Không buộc hai dòng đến từ cùng một tài liệu hoặc cùng một chuỗi đính chính.
    cohort, _ = store.docmeta.cohort(doc, cutoff)
    if cohort is None:
        return "INDEX_MISMATCH"
    if any(s in ("CONTRADICTED", "CONFLICTED") for s in store.status(version.version_id, at=cutoff).values()):
        return "EVIDENCE_CONTRADICTED"
    return None


def _same_head_after_rights_check(store, reader, head, cutoff):
    """ADR-0057 §4. Chỉ kiểm lại một đầu đã được Q06 chấp nhận trên khung TT200 gốc.

    Một đính chính đã bị bản khác thay thế vẫn có thể loại đối trọng. Xét mọi phiên bản hiện hành
    của khóa, kể cả ngoài candidates. Bỏ đồng thời các quan hệ đính chính thiếu quyền trên bản đọc
    Interp, giữ nguyên số, ID, liên kết lặp và mọi đính chính đủ quyền. Q06 vẫn tự tra đích hiện hành,
    xét vòng, so số và chọn đầu. Không dùng kết quả kiểm lại để cấp quyền hay đổi phiên bản.
    """
    versions = {v.version_id: v for v in reader.known_observations(cutoff) if v.key == head.key}
    denied = {vid for vid, v in versions.items()
              if v.relation == "RESTATEMENT" and _source_refusal(store, v, cutoff) is not None}
    if not denied:
        return True
    frame = {vid: interp_from(vid, v) for vid, v in versions.items()}
    for vid in denied:
        frame[vid] = replace(frame[vid], relation="UNCLASSIFIED", relates_to=None)
    line, period, unit = head.line, head.period, head.quantity.unit
    checked = resolve_key(frame, (line.statement, line.row_code, period.basis), (period.start, period.end),
                          cutoff, reader, head.entity, head.scope, unit.currency, dim=unit.dim)
    return checked["status"] == "RESOLVED" and checked["head"].fid == head.version_id


def read_inputs(store, cutoff):
    """Nhận riêng B03.21 và B03.02 từ `read_q06` tại mốc. Trả (mô tả JSON từng dòng, trị Fraction dùng được, lý do chặn).

    Chỉ nhận RESOLVED đúng khóa, đúng đơn vị, có quyền tại mốc. Dòng bị chặn chỉ mang lý do,
    không mang trị số, phiên bản hay bất kỳ nội dung nào của quan sát không được dùng."""
    cut = ts(cutoff)
    specs = {name: _spec(name) for name in INPUT_NAMES}
    reader = _TT200ReadView(store, specs)
    facts, blocked = S.read_q06(reader, cutoff)
    view, raw, why = {}, {}, {}
    for name, (requested, key) in specs.items():
        f, reason = facts.get(name), None
        if f is None:
            mine = [b for b in blocked if b.split(":")[1:2] == [name]]
            reason = mine[0] if mine else f"NOT_REPORTED_BY_Q06:{name}"
            # Một số lý do AMBIGUOUS của Q06 đính kèm tiền tố ID của quan sát bị bác.
            reason = re.sub(r":[0-9a-f]{12}(?=,|$)", "", reason)
        else:
            resolved = S.FactStore.resolve(reader, key, cutoff)
            version = resolved["head"]
            scale = S.UNIT_DEFS[requested["unit"]][2]
            if (f["resolution"] != "RESOLVED" or resolved["status"] != "RESOLVED" or version is None
                    or tuple(f["key"]) != key or version.key != key or f["version_id"] != version.version_id
                    or f["version_id"] not in f["candidates"] or f["doc_sha256"] != version.locator.doc_sha256
                    or f["available_at"] != version.times.available_at or f["recorded_at"] != version.times.recorded_at
                    or ts(f["available_at"]) > cut or ts(f["recorded_at"]) > cut
                    or f["unit"] != requested["unit"] or f["value"] != Fraction(version.quantity.base()) / 10 ** scale):
                reason = f"KEY_OR_AS_OF_GUARD_FAILED:{name}"
            else:
                refusal = _source_refusal(store, version, cutoff)
                if refusal:
                    reason = f"{refusal}:{name}"
                elif not _same_head_after_rights_check(store, reader, version, cutoff):
                    reason = f"RESTATEMENT_NOT_AUTHORIZED:{name}"
        if reason is not None:
            view[name], why[name] = dict(requested, state="BLOCKED", reason=reason), reason
            continue
        # Chỉ nêu ứng viên cùng khóa được phép dùng tại mốc. Không đổi phiên bản đã chọn.
        candidates = [vid for vid in resolved["candidates"] if vid in f["candidates"]
                      and (vid == f["version_id"] or _source_refusal(store, store.versions[vid], cutoff) is None)]
        raw[name] = Fraction(f["value"])
        view[name] = dict(
            requested, state="RESOLVED", value=rational_str(f["value"]), key=list(f["key"]), version_id=f["version_id"],
            doc_sha256=f["doc_sha256"], available_at=f["available_at"], recorded_at=f["recorded_at"],
            resolution=f["resolution"], candidates=candidates, evidence_status=dict(f["evidence_status"]),
            evidence_label=f["evidence_label"], provenance={"kind": "Q06_RESOLVED_SYNTHETIC", "ref": f["version_id"]},
            supersedes=version.supersedes, revision_reason=version.revision_reason)
    return view, raw, why


def compute_values(raw, why):
    """Bốn trị số và lý do riêng của từng null. Không abs, không bù số, không điền mặc định."""
    out, reasons = dict.fromkeys(VALUE_KEYS), dict.fromkeys(VALUE_KEYS)
    c = d = None
    if CAPEX not in raw:
        reasons["capex_positive"] = why[CAPEX]
    elif raw[CAPEX] > 0:
        reasons["capex_positive"] = f"SIGN_NOT_OUTFLOW:{CAPEX}"
    else:
        c = -raw[CAPEX]                                   # đổi dấu đúng một lần
    if DA not in raw:
        reasons["da"] = why[DA]
    elif raw[DA] < 0:
        reasons["da"] = f"SIGN_NEGATIVE:{DA}"
    else:
        d = raw[DA]
    out["capex_positive"], out["da"] = c, d
    if c is None or d is None:
        upstream = "|".join(r for r in (reasons["capex_positive"], reasons["da"]) if r is not None)
        reasons["gap"], reasons["ratio"] = f"GAP_NOT_COMPUTED:{upstream}", f"RATIO_NOT_COMPUTED:{upstream}"
    else:
        out["gap"] = c - d
        if d > 0:
            out["ratio"] = c / d
        else:
            reasons["ratio"] = f"UNDEFINED_ZERO_DENOMINATOR:{DA}"
    return {k: None if v is None else rational_str(v) for k, v in out.items()}, reasons


# ----------------------------------------------------------------------------- sổ kinh nghiệm và Q10
def read_ledger_row():
    """Dòng BH-16 của sổ hiện hành qua parser đã kiểm toán; ghim SHA-256 của sổ và của dòng. Lỗi sổ được ghi, không che."""
    out = {"path": S.LEDGER_PATH.relative_to(S.ROOT).as_posix(), "sha256": None, "row_sha256": None, "row": None,
           "lesson_ids": [], "error": None}
    try:
        data = pathlib.Path(S.LEDGER_PATH).read_bytes()
    except OSError as exc:
        out["error"] = f"LEDGER_UNREADABLE:{type(exc).__name__}"
        return out
    out["sha256"] = hashlib.sha256(data).hexdigest()
    from tools.experience_audit import parse_lessons      # như S.load_ledger: mã phân tích không phụ thuộc tools lúc import
    try:
        rows = parse_lessons(data.decode("utf-8"))
    except ValueError as exc:                             # AuditError và UnicodeDecodeError đều là ValueError
        out["error"] = f"LEDGER_INVALID:{exc}"
        return out
    out["lesson_ids"] = sorted(r.id for r in rows)
    row = next((r for r in rows if r.id == LESSON_ID), None)
    if row is None:
        out["error"] = f"LEDGER_ROW_MISSING:{LESSON_ID}"
        return out
    out["row"], out["row_sha256"] = row, hashlib.sha256(row.original_line.encode("utf-8")).hexdigest()
    return out


def apply_lesson(ledger, view, as_of_date):
    """Nối dòng BH-16 với `evaluate_application`. Chỉ cho ra câu hỏi nghiên cứu; không nâng cấp nguồn, không tạo prior."""
    base = {"lesson_id": LESSON_ID, "rule_id": RULE_ID, "requested_output": "RESEARCH_QUESTION",
            "ledger_path": ledger["path"], "ledger_sha256": ledger["sha256"], "ledger_row_sha256": ledger["row_sha256"],
            "attribution_status": "UNVERIFIED", "profitability_status": "UNTESTED", "financial_fact_verified": False,
            "execution_authorized": False, "probability_adjustment": "NONE", "decision_effect": "NONE",
            "prior_created": False,
            "source_locator": {"letter_year": None, "page": None, "status": "NOT_VERIFIED_LETTER_YEAR_AND_PAGE_UNKNOWN"}}
    row = ledger["row"]
    if row is None:
        return dict(base, status="LEDGER_UNAVAILABLE", reasons=[ledger["error"]], question=None)
    author, sep, label = row.source.partition(", ")
    if row.source_tier != "NHỚ" or not sep or row.question is None:
        return dict(base, status="LEDGER_ROW_INVALID", question=None,
                    reasons=[f"{LESSON_ID} phải ở cấp NHỚ, có nguồn dạng 'người, nhãn nguồn' và có câu hỏi soi"])
    available = [FACT_ID[n] for n in INPUT_NAMES if view[n]["state"] == "RESOLVED"]
    if len(available) == len(INPUT_NAMES):                # ngoại lệ chỉ xét được khi cả hai dòng đã RESOLVED
        basis = [(*view[n]["key"][:2], *view[n]["key"][3:9], view[n]["unit"]) for n in INPUT_NAMES]
        check = ExceptionCheck(EXCEPTION_ID, basis[0] != basis[1], tuple(available))
    else:                                                 # thiếu hoặc bị bác: chưa biết, không coi là không kích hoạt
        check = ExceptionCheck(EXCEPTION_ID, None, tuple(available))
    conflicts = tuple(sorted(set(re.findall(r"\bBH-[1-9][0-9]*\b", row.opposing_view)), key=lambda s: int(s[3:])))
    note = (f"Cột 'Ngược với' của sổ ghi '{row.opposing_view}'; mã BH đối lập được khai: "
            f"{', '.join(conflicts) if conflicts else 'không có'}")
    rule = ExperienceRule(
        id=RULE_ID, lesson_ids=(LESSON_ID,), question=row.question,
        source=SourceAttribution(row.source_tier, author, label), markets=("VN",), sectors=("STEEL",),
        business_types=("NON_FINANCIAL",), strategy_families=("FUNDAMENTAL_RESEARCH",), min_horizon_days=90,
        max_horizon_days=1825, applicability=APPLICABILITY, exceptions=(ExceptionCondition(EXCEPTION_ID, EXCEPTION_TEXT),),
        counterexample=COUNTEREXAMPLE, observable_test=OBSERVABLE_TEST, required_fact_ids=REQUIRED_EVIDENCE,
        conflicting_lesson_ids=conflicts, conflict_search_note=note)
    context = ApplicabilityContext("VN", "STEEL", "NON_FINANCIAL", "FUNDAMENTAL_RESEARCH", 730, as_of_date)
    application = ExperienceApplication(rule.id, context, REQUIRED_EVIDENCE, (check,), ())
    ev = evaluate_application(rule, application, available_fact_ids=available, known_lesson_ids=ledger["lesson_ids"])
    return dict(
        base, status=ev.status, reasons=list(ev.reasons), question=ev.question, ledger_question=row.question,
        ledger_lesson=row.lesson, source_as_written=row.source, claimed_author=author, claimed_source=label,
        source_tier=row.source_tier, ledger_group=row.group, ledger_line_number=row.line_number,
        dossier_sections=row.dossier_sections, opposing_view=row.opposing_view,
        attribution_status=ev.attribution_status, profitability_status=ev.profitability_status,
        financial_fact_verified=ev.financial_fact_verified, execution_authorized=ev.execution_authorized,
        context={"market": context.market, "sector": context.sector, "business_type": context.business_type,
                 "strategy_family": context.strategy_family, "horizon_days": context.horizon_days, "as_of": context.as_of},
        conditions=[APPLICABILITY, f"{EXCEPTION_ID}: {EXCEPTION_TEXT}"],
        exception_checks=[{"exception_id": check.exception_id, "triggered": check.triggered,
                           "case_fact_ids": list(check.case_fact_ids)}],
        counterexample=COUNTEREXAMPLE, observable_test=OBSERVABLE_TEST, required_evidence=list(REQUIRED_EVIDENCE),
        available_evidence=available, missing_evidence=[x for x in REQUIRED_EVIDENCE if x not in available],
        conflicting_lesson_ids=list(conflicts), conflict_search_note=note, falsifiable_question=FALSIFIABLE,
        effect_on_analysis=EFFECT)


# ----------------------------------------------------------------------------- lời giải thích tiếng Việt
def _reason_vi(reason):
    return next((text for prefix, text in REASON_VI if reason.startswith(prefix)), "lý do ghi nguyên văn")


def explain(view, values, reasons):
    """Câu tiếng Việt dựng từ trạng thái đã tính: điều đã đo, điều còn thiếu, dữ liệu có thể đổi kết luận, giới hạn."""
    c_in, d_in = view[CAPEX], view[DA]
    period = f"{c_in['period']['start']}..{c_in['period']['end']}"
    labels = {"capex_positive": f"chi đầu tư C ({c_in['line']})", "da": f"khấu hao gộp D ({d_in['line']})",
              "gap": "chênh C - D", "ratio": "tỷ số C/D"}
    measured = []
    if values["capex_positive"] is not None:
        measured.append(f"Chi đầu tư tài sản cố định kỳ {period} ({c_in['line']}, {c_in['scope']}, {c_in['unit']}): "
                        f"C = {values['capex_positive']}, đổi dấu đúng một lần từ số ghi {c_in['value']} của dòng chi.")
    if values["da"] is not None:
        measured.append(f"Khấu hao gộp cùng kỳ ({d_in['line']}, {d_in['scope']}, {d_in['unit']}): D = {values['da']}.")
    if values["gap"] is not None:
        measured.append(f"Chênh C - D = {values['gap']} ({c_in['unit']}).")
    if values["ratio"] is not None:
        measured.append(f"Tỷ số C/D = {values['ratio']}.")
    if not measured:
        measured.append("Chưa đo được trị số nào tại mốc này.")
    measured.append("Đây là số học của đúng một năm tài chính trên dữ liệu giả lập, chưa phải câu trả lời cho câu hỏi nhiều "
                    f"năm của {LESSON_ID}.")
    missing = [f"Chưa có {labels[k]} tại mốc này ({_reason_vi(reasons[k])}): {reasons[k]}."
               for k in VALUE_KEYS if values[k] is None]
    missing += [f"Chưa có số {c_in['line']} và {d_in['line']} của các năm tài chính khác cùng chủ thể, phạm vi và đơn vị, "
                "nên chưa xét được nhiều năm.",
                "Chưa có công bố của doanh nghiệp về chỉ tiêu lợi nhuận tự đặt ngoài chuẩn mực kế toán.",
                f"Nguồn {LESSON_ID} ở cấp NHỚ: thư gửi cổ đông chưa xác minh năm thư và trang."]
    could = [f"Khi {labels[k]} có dữ kiện RESOLVED đúng khóa, đúng dấu, có quyền dùng và không bị bác tại mốc sau, "
             "các trị số phụ thuộc được tính tại mốc đó." for k in ("capex_positive", "da") if values[k] is None]
    could += [f"Bản sửa, bản trình bày lại hoặc chứng cứ bác dòng {c_in['line']} hay {d_in['line']} được ghi sau mốc này sẽ "
              "đổi hoặc rút các trị số phụ thuộc khi xét ở mốc mới; báo cáo tại mốc cũ giữ nguyên.",
              f"Số {c_in['line']} và {d_in['line']} của các năm tài chính khác, cùng chủ thể, phạm vi và đơn vị, có thể cho "
              "quan hệ khác với một năm này.",
              "Thuyết minh tách mục đích chi đầu tư, nếu có, có thể đổi cách đọc phần chênh; báo cáo này không tách và "
              "không suy ra.",
              f"Công bố của doanh nghiệp về chỉ tiêu lợi nhuận tự đặt, nếu có, mới cho phép xét vế đầu của câu hỏi {LESSON_ID}."]
    scope_limits = ["Một năm không xác lập xu thế, chi duy trì, chỉ tiêu điều chỉnh của doanh nghiệp, chất lượng lợi nhuận hay "
                    "lợi thế đầu tư.",
                    "Chỉ là câu hỏi nghiên cứu: không tạo quyết định, không chỉnh xác suất, không trừ lặp vào FCFF, không đổi "
                    "kết quả Q09, prior hay quyền Q07."]
    return {"measured": measured, "missing": missing, "could_change_conclusion": could, "limits": scope_limits}


# ----------------------------------------------------------------------------- dấu mã, dấu đầu vào, báo cáo
def code_pins():
    """Mã đọc/tính mới (tệp này) và mã cũ mà báo cáo thực sự gọi. Mã Q08/Q09 không dùng tới thì không ghim."""
    here = pathlib.Path(__file__).resolve()
    root = here.parents[1]
    reused = ("decision_support/experience.py", "decision_support/q08q10_slice.py", "tools/experience_audit.py")
    return {"report": {here.relative_to(root).as_posix(): hashlib.sha256(here.read_bytes()).hexdigest()},
            "reused": {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in reused},
            "q0607": running_code_pins()}


def input_pins(store, cutoff, ledger):
    return {"cutoff": cutoff, "store_head_at_cutoff": store.head_at(cutoff), "ledger_sha256": ledger["sha256"],
            "ledger_row_sha256": ledger["row_sha256"]}


def build_report(store, *, cutoff):
    """Báo cáo BH-16 tại mốc `cutoff`. Read-only và tất định: cùng store, cùng mốc, cùng sổ, cùng mã cho cùng nội dung."""
    try:
        cut = ts(cutoff)
    except (TypeError, ValueError) as exc:
        raise ValueError("METADATA_INVALID:cutoff phải là chuỗi thời gian ISO có múi giờ") from exc
    ledger = read_ledger_row()
    view, raw, why = read_inputs(store, cutoff)
    values, reasons = compute_values(raw, why)
    present = sum(v is not None for v in values.values())
    first = view[CAPEX]
    report = {
        "schema": SCHEMA, "report_version": REPORT_VERSION, "status": "DIAGNOSTIC_ONLY",
        "requested_output": "RESEARCH_QUESTION", "decision_effect": "NONE", "probability_adjustment": "NONE",
        "execution_authorized": False, "financial_fact_verified": False, "profitability_status": "UNTESTED",
        "limits": limits(),
        "as_of": {"cutoff": cutoff, "store_head_at_cutoff": store.head_at(cutoff), "namespace": S.NAMESPACE,
                  "entity": first["entity"], "scope": first["scope"], "unit": first["unit"], "period": dict(first["period"])},
        "values": values, "value_reasons": reasons,
        "one_year_result": {
            "label": "ONE_FISCAL_YEAR_ARITHMETIC_ONLY",
            "measurement": "COMPLETE" if present == len(VALUE_KEYS) else ("PARTIAL" if present else "NONE"),
            "period": dict(first["period"]), "formulas": dict(FORMULAS),
            "value_inputs": {k: list(v) for k, v in VALUE_INPUTS.items()}},
        "multi_year_question": {
            "status": "INSUFFICIENT_EVIDENCE", "reason": "ONLY_ONE_FISCAL_YEAR_IS_READ_BY_THIS_VERSION",
            "fiscal_years_read": 1,
            "fiscal_years_with_usable_pair": 1 if values["capex_positive"] is not None and values["da"] is not None else 0,
            "needs": "MORE_THAN_ONE_FISCAL_YEAR_SAME_ENTITY_SCOPE_UNIT", "missing_evidence": [MULTI_YEAR_ID, DISCLOSURE_ID],
            "not_established": list(NOT_ESTABLISHED)},
        "q06": {"api": "q08q10_slice.read_q06: FactStore.known_observations + constraints.interp_from + paper.resolve_key "
                       "+ FactStore.status + FactStore.resolve + DocMetaRegistry.as_of/cohort",
                "trust_added": False, "inputs": view, "blocked": [why[n] for n in INPUT_NAMES if n in why]},
        "experience": apply_lesson(ledger, view, cut.date().isoformat()),
        "explanation_vi": explain(view, values, reasons),
        "trace": {"code_pins": code_pins(), "input_pins": input_pins(store, cutoff, ledger)},
    }
    report["report_sha256"] = S.jsha(report)
    return report


# ----------------------------------------------------------------------------- phát lại
_ABSENT = "<ABSENT>"
_INVALID = "<INVALID>"
_NOT_RECOMPUTED = "<NOT_RECOMPUTED>"                     # không có mốc thì không có trị tính lại
_CUTOFF_PIN = "trace.input_pins.cutoff"


def _differences(a, b, path=""):
    """Danh sách (đường dẫn, trị trong báo cáo, trị tính lại) theo thứ tự khóa; phần tử đầu là sai khác đầu tiên."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            p = f"{path}.{k}" if path else str(k)
            if k not in a:
                out.append((p, _ABSENT, b[k]))
            elif k not in b:
                out.append((p, a[k], _ABSENT))
            else:
                out.extend(_differences(a[k], b[k], p))
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(_differences(x, y, f"{path}[{i}]"))
        return out
    return [] if type(a) is type(b) and a == b else [(path, a, b)]


def _result(status, reasons, diffs=()):
    first = {"path": diffs[0][0], "in_report": diffs[0][1], "recomputed": diffs[0][2]} if diffs else None
    return {"status": status, "reasons": list(reasons), "first_difference": first, "differences": [d[0] for d in diffs]}


def _content_differences(report, again):
    """Sai khác nội dung so với bản tính lại. Dấu `report_sha256` chỉ được nêu khi nội dung trùng mà riêng dấu khác."""
    diffs = _differences(report, again)
    return [d for d in diffs if d[0] != "report_sha256"] or diffs


def _recomputed_differences(report, store, cutoff):
    try:
        return _content_differences(report, build_report(store, cutoff=cutoff))
    except Exception:                                     # noqa: BLE001 - chẩn đoán phụ: không tính lại được thì không nêu
        return []


def _cutoff_differences(pins):
    """Chỉ mốc đã ghim và hợp lệ theo Q06 mới cho phép tính lại. Không trả về mốc lỗi hoặc mượn mốc khác."""
    if "cutoff" not in pins:
        return [(_CUTOFF_PIN, _ABSENT, _NOT_RECOMPUTED)]
    try:
        ts(pins["cutoff"])
    except (TypeError, ValueError):
        return [(_CUTOFF_PIN, _INVALID, _NOT_RECOMPUTED)]
    return []


def replay_report(report, store):
    """Phát lại từ dấu lưu trong báo cáo: nội dung, pin mã, dấu đầu vào tại mốc, rồi tính lại.

    Không sửa báo cáo, không sửa store, không repin. Sai ở bước nào thì dừng ở bước đó và nêu sai khác đầu tiên."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        return _result("NOT_A_REPORT", ["schema"])
    trace = report.get("trace") if isinstance(report.get("trace"), dict) else {}
    pins = trace.get("input_pins") if isinstance(trace.get("input_pins"), dict) else {}
    cutoff = pins.get("cutoff")
    try:
        content_sha = S.jsha({k: v for k, v in report.items() if k != "report_sha256"})
    except (TypeError, ValueError):
        content_sha = None
    if content_sha is None or content_sha != report.get("report_sha256"):
        return _result("REPORT_HASH_MISMATCH", ["nội dung báo cáo không khớp report_sha256"],
                       _cutoff_differences(pins) or _recomputed_differences(report, store, cutoff))
    running = code_pins()
    if trace.get("code_pins") != running:
        return _result("RUNNING_CODE_DIFFERS", ["mã đang chạy khác pin trong báo cáo; không repin"],
                       _differences(trace.get("code_pins"), running, "trace.code_pins"))
    cutoff_diffs = _cutoff_differences(pins)
    if cutoff_diffs:
        return _result("INPUT_PIN_MISMATCH", ["cutoff"], cutoff_diffs)
    try:
        current = input_pins(store, cutoff, read_ledger_row())
    except (TypeError, ValueError):
        return _result("INPUT_PIN_MISMATCH", ["cutoff"])
    diffs = _differences(pins, current, "trace.input_pins")
    if diffs:
        return _result("INPUT_PIN_MISMATCH", sorted(d[0].rsplit(".", 1)[-1] for d in diffs), diffs)
    try:
        again = build_report(store, cutoff=cutoff)
    except Exception as exc:                              # noqa: BLE001 - mọi lỗi tính lại đều được báo, không cho qua
        return _result("RECOMPUTATION_ERROR", [f"{type(exc).__name__}:{exc}"])
    diffs = _content_differences(report, again)
    if diffs:
        return _result("RECOMPUTATION_DIFFERS", ["tính lại từ cùng mốc cho nội dung khác"], diffs)
    return _result("REPLAY_MATCH", [])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Báo cáo có điều kiện BH-16 cho Q10 trên SYNTH_STEEL (diagnostic_only, không "
                                             "hành động)")
    ap.add_argument("--demo", action="store_true", help="chạy fixture SYNTH_STEEL tại mốc demo và in báo cáo ra stdout")
    args = ap.parse_args(argv)
    if not args.demo:
        ap.error("chỉ hỗ trợ --demo (synthetic); REAL_CASE_PIT_ADAPTER_NOT_READY")
    report = build_report(S.demo_store(), cutoff=S.DEMO_CUTOFF)
    sys.stdout.write(json.dumps(report, sort_keys=True, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
