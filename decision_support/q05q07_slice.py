"""Lát cắt Q05 -> Q06 -> Q07: gói CHUẨN BỊ tích hợp, SYNTHETIC ONLY, NOT_ACCEPTED. Không phải engine mới.

Nối đúng API công khai, không sửa bên nào:
  * Q05/K5 của main (`audit_checkpointed_window`, `read_revisions`, `blocked_uses`);
  * Q06/Q07 V3 đóng băng (`PaperDesk`, `Market`, `DecisionLog`, `HypothesisLedger`, `postmortem`);
  * evaluator hiện hành của main (`decision_support.decision.evaluate_case`) qua `PaperDesk`.
Mã mới ở đây chỉ có: (1) CỔNG THỊ TRƯỜNG biến báo cáo K5 + khai báo fixture thành `Market` của V3 KHI VÀ CHỈ KHI
mọi ranh giới đạt; (2) BẢN GHI LÁT CẮT khóa và lưu giữ riêng, ràng buộc V3 lock với digest byte K5/khai báo/mapping;
(3) HẬU KIỂM bao ngoài: replay cổng từ byte lưu giữ, cổng giá thoát, rồi hậu kiểm V3.

Cổng chỉ CHẶN, không bao giờ nâng cấp: K5 `uses` giữ BLOCKED, giá/ADV/danh mục mang nhãn SYNTHETIC_FIXTURE_NOT_VERIFIED,
không nhân cổ phiếu x giá ra ADV tiền, không suy đồng nhất mã K5 (SYNTH...) với thực thể (SYNTH_...).
REAL_CASE_PIT_ADAPTER_NOT_READY; economic_edge = NOT_VALIDATED.

Adapter v2 (tích hợp, docs/Q05Q07_INTEGRATION.md §2): D1 tách và khóa mốc riêng của giá (revision: session_end,
source_available, received, recorded; receipt; checkpoint; as-of K5; cutoff gốc), ADV tiền (cửa sổ, available_at, nguồn
gốc) và danh mục (kỳ, available_at, nguồn gốc); không dùng giờ nguồn để hợp thức revision ghi muộn; độ tươi từng thành
phần theo đúng rules của evaluator; chỉ chiếu sang Market V3 khi trung thực (ảnh chụp đầy đủ tại mốc muộn nhất).
D2 kiểm chuỗi thập phân chuẩn/miền/biểu diễn trước mọi chuyển đổi và trả chẩn đoán có cấu trúc khi đầu vào không canon.

Adapter v3 (DATE-Q05, docs/Q05Q07_INTEGRATION.md §5): tầng khai báo chỉ nhận ngày lịch chính tắc ASCII `YYYY-MM-DD`
có thật (Gregorian, khứ hồi đúng từng ký tự) tại declaration.period (ENTRY/EXIT), portfolio.period và
adv_value.window_start/window_end (ENTRY, khi adv_value khác None); sai ⇒ đúng một mã DECLARATION_SCHEMA_INVALID,
không chuẩn hóa, không sửa dict của caller. Hậu kiểm chỉ coi adapter_code MATCH khi CẢ phiên bản lẫn SHA-256 mã khớp.
"""
from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
import math
import pathlib
import re

from decision_support.facts import instant, synthetic_id
from decision_support.market_evidence import _key, blocked_uses, read_revisions, sha256 as bytes_sha256
from decision_support.market_window import audit_checkpointed_window
from .q0607.hypothesis import HypothesisLedger
from .q0607.paper import DecisionLog, Market, PaperDesk
from .q0607.postmortem import postmortem as v3_postmortem

ADAPTER_VERSION = "q05q07-slice-3"
SLICE_SCHEMA = "Q05Q07_SLICE_DECISION_v2"
PM_SCHEMA = "Q05Q07_SLICE_POSTMORTEM_v2"
DECL_SCHEMA = "Q05Q07_MARKET_DECLARATION_v2"
DIAG_SCHEMA = "Q05Q07_SLICE_DIAGNOSTIC_v1"
PROJECTION_RULE = "SNAPSHOT_COMPLETE_AT_MAX_COMPONENT_TIME_V1"
MAP_SCHEMA = "Q05Q07_SYMBOL_MAPPING_v1"
GATE_OK = "SYNTHETIC_CONSISTENT_NOT_VERIFIED"
QUALIFIED = "PAPER_QUALIFIED_SYNTHETIC_ONLY"
NOT_QUALIFIED = "NOT_QUALIFIED"
K5_MODE = "SYNTHETIC_CHECKPOINTED_WINDOW_ONLY"
MAPPING_STATUS = "DECLARED_SYNTHETIC_MAPPING"
EVIDENCE = "SYNTHETIC_FIXTURE"
OK, VETO, NOT_ELIGIBLE = "OK", "VETO", "NOT_ELIGIBLE"
K5_CONTRACT = (("schema_version", 1), ("mode", K5_MODE), ("real_case_authorized", False),
               ("temporal_evidence", "UNKNOWN"), ("checkpoint_time_evidence", "UNKNOWN"),
               ("source_verification", "NOT_PERFORMED"), ("custodian_verification", "NOT_PERFORMED"),
               ("semantic_review", "NOT_PERFORMED"), ("rights", "UNKNOWN"),
               ("total_return", None), ("realized_return", None), ("actual_turnover", None))
LIMITS = {"economic_edge": "NOT_VALIDATED", "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY",
          "real_case_authorized": False, "k5_uses": "BLOCKED_AS_REPORTED_BY_K5",
          "price_evidence": "SYNTHETIC_FIXTURE_NOT_VERIFIED", "adv_money_source": "DECLARED_SYNTHETIC_FIXTURE_ONLY",
          "adv_shares_converted_to_money": False, "raw_ratio_is_return": False, "actual_turnover": None,
          "k3b_2b_trust_time_rights_coverage": "NOT_IMPLEMENTED", "v3": "ACCEPTED_WITHIN_SYNTHETIC_PROTOTYPE_CONTRACT",
          "market_projection_rule": PROJECTION_RULE, "receipt_checkpoint_times": "DECLARED_UNVERIFIED",
          "mode": "paper", "live_order_authorized": False}
_MISSING = object()
# D2: miền khai báo (không phải luật kinh tế); số tiền/giá là chuỗi thập phân chuẩn ASCII, không số mũ, không -0.
_NUM_RE = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", re.ASCII)
MAX_NUM_CHARS = 1000
# DATE-Q05: ngày khai báo là chuỗi ASCII YYYY-MM-DD đúng 10 ký tự (không basic/ISO week/giờ/khoảng trắng/chữ số Unicode).
_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
MAX_PRICE = Decimal(10) ** 12          # VND / cổ phiếu
MAX_MONEY = Decimal(10) ** 18          # VND
MAX_QUANTITY = 10 ** 12                # cổ phiếu (< 2**53: float hóa không mất chính xác)
PRICE_KEYS = {"value", "unit", "revision_id", "known_at", "evidence"}
ADV_KEYS = {"value", "unit", "window_start", "window_end", "available_at", "basis", "evidence", "provenance"}
PORTFOLIO_KEYS = {"nav", "cash", "quantity", "sector_value", "tradable", "period", "available_at", "evidence", "provenance"}
TOP_KEYS = {"schema", "purpose", "entity", "venue", "k5_ticker", "period", "price"}


# ------------------------------------------------------------------ tiện ích tất định
def _default(o):
    if isinstance(o, Decimal):
        return format(o, "f")
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(type(o).__name__)


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
                      default=_default).encode("utf-8")


def jsha(obj) -> str:
    return hashlib.sha256(canon(obj)).hexdigest()


def adapter_sha256() -> str:
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


def _num(value, field, *, hi, lo=Decimal(0), lo_open=False):
    """D2: (Decimal | None, mã lỗi). Chỉ nhận chuỗi thập phân chuẩn; kiểm miền và biểu diễn float chính xác TRƯỚC khi đổi."""
    if (type(value) is not str or len(value) > MAX_NUM_CHARS or not _NUM_RE.fullmatch(value)
            or (value.startswith("-") and Decimal(value) == 0)):
        return None, [f"NUMBER_INVALID:{field}"]
    d = Decimal(value)
    codes = []
    if d < lo or d > hi or (lo_open and d == lo):
        codes.append(f"NUMBER_OUT_OF_DOMAIN:{field}")
    f = float(d)
    if not math.isfinite(f) or Decimal(repr(f)) != d:
        codes.append(f"NUMBER_NOT_REPRESENTABLE:{field}")
    return (None if codes else d), codes


def _rules(rules):
    """Đúng rules của template evaluator; thiếu/sai ⇒ None (cổng chặn POLICY_RULES_INVALID)."""
    try:
        q, m = rules["max_quote_age_hours"], rules["max_market_age_days"]
    except (KeyError, TypeError):
        return None
    ok = (type(q) in (int, float) and math.isfinite(q) and 0 <= q <= 168
          and type(m) is int and 0 <= m <= 3660)
    return {"max_quote_age_hours": q, "max_market_age_days": m} if ok else None


def _canonical_date(value):
    """DATE-Q05: True khi và chỉ khi `value` là str ASCII YYYY-MM-DD, là ngày Gregorian có thật và khứ hồi đúng
    (`date.fromisoformat(v).isoformat() == v`). Chỉ kiểm, không chuẩn hóa: '20260316' không bao giờ thành '2026-03-16'."""
    if type(value) is not str or not _DATE_RE.fullmatch(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _iso(stamp):
    return None if stamp is None else stamp.isoformat()


def _instant(value):
    try:
        return instant(value)
    except (ValueError, TypeError):
        return None


def bundle_digest(bundle):
    if not isinstance(bundle, dict):
        return None
    out = {k: (hashlib.sha256(bundle[k]).hexdigest() if isinstance(bundle.get(k), bytes) else None)
           for k in ("raw", "calendar_bytes", "checkpoint_journal_bytes", "context_bytes")}
    pin = bundle.get("expected_context_sha256")
    out["expected_context_sha256"] = pin if isinstance(pin, str) else None
    cats = bundle.get("catalog_versions")
    out["catalog_versions"] = (sorted([k, hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else None]
                                      for k, v in cats.items()) if isinstance(cats, dict) else None)
    return out


# ------------------------------------------------------------------ Q05: K5
def run_k5(bundle):
    """Gọi đúng K5 của main trên byte gốc. Lỗi bất kỳ ⇒ (None, lý do): fail closed, không fallback."""
    try:
        return audit_checkpointed_window(
            bundle["raw"], context_bytes=bundle["context_bytes"], expected_context_sha256=bundle["expected_context_sha256"],
            calendar_bytes=bundle["calendar_bytes"], checkpoint_journal_bytes=bundle["checkpoint_journal_bytes"],
            catalog_versions=bundle["catalog_versions"]), None
    except Exception as exc:                      # noqa: BLE001 - mọi lỗi đều chặn, có ghi lý do
        return None, f"{type(exc).__name__}:{exc}"


def _decl_problems(decl, purpose):
    """Khai báo v2: đúng tập trường; chuỗi mốc thời gian parse được; ngày lịch chính tắc YYYY-MM-DD (DATE-Q05, adapter v3).
    Số KHÔNG kiểm kiểu ở đây (D2 kiểm riêng, có mã). Mọi vi phạm ⇒ đúng một mã DECLARATION_SCHEMA_INVALID."""
    top = TOP_KEYS | ({"adv_value", "portfolio"} if purpose == "ENTRY" else set())
    if (not isinstance(decl, dict) or set(decl) != top or decl.get("schema") != DECL_SCHEMA
            or decl.get("purpose") != purpose):
        return ["DECLARATION_SCHEMA_INVALID"]
    if not all(isinstance(decl.get(k), str) and decl[k] for k in ("entity", "venue", "k5_ticker", "period")):
        return ["DECLARATION_SCHEMA_INVALID"]
    if not _canonical_date(decl["period"]):
        return ["DECLARATION_SCHEMA_INVALID"]
    p = decl.get("price")
    if (not isinstance(p, dict) or set(p) != PRICE_KEYS
            or not all(isinstance(p[k], str) for k in PRICE_KEYS - {"value"}) or _instant(p["known_at"]) is None):
        return ["DECLARATION_SCHEMA_INVALID"]
    if purpose == "ENTRY":
        adv = decl["adv_value"]
        if adv is not None and (not isinstance(adv, dict) or set(adv) != ADV_KEYS
                                or not all(isinstance(adv[k], str) for k in ADV_KEYS - {"value"})
                                or _instant(adv["available_at"]) is None
                                or not _canonical_date(adv["window_start"]) or not _canonical_date(adv["window_end"])):
            return ["DECLARATION_SCHEMA_INVALID"]
        pf = decl["portfolio"]
        if (not isinstance(pf, dict) or set(pf) != PORTFOLIO_KEYS
                or not all(isinstance(pf[k], str) for k in ("period", "available_at", "evidence", "provenance"))
                or _instant(pf["available_at"]) is None):
            return ["DECLARATION_SCHEMA_INVALID"]
        if not _canonical_date(pf["period"]):
            return ["DECLARATION_SCHEMA_INVALID"]
    return []


def _mapping_problems(mapping, decl, entity):
    r = []
    if (not isinstance(mapping, dict) or mapping.get("schema") != MAP_SCHEMA
            or not isinstance(mapping.get("entries"), list) or not all(isinstance(e, dict) for e in mapping["entries"])):
        return ["MAPPING_SCHEMA_INVALID"]
    if mapping.get("status") != MAPPING_STATUS:
        r.append("MAPPING_STATUS_INVALID")
    hits = [e for e in mapping["entries"] if e.get("venue") == decl["venue"] and e.get("k5_ticker") == decl["k5_ticker"]]
    if not hits:
        r.append("MAPPING_MISSING")              # không suy SYNTHX ~ SYNTH_X
    elif len(hits) > 1:
        r.append("MAPPING_AMBIGUOUS")
    else:
        ent = hits[0].get("entity")
        if sum(1 for e in mapping["entries"] if e.get("entity") == ent) != 1:
            r.append("MAPPING_AMBIGUOUS")
        if not synthetic_id(ent):
            r.append("MAPPING_ENTITY_NOT_SYNTHETIC")
        if ent != decl["entity"] or ent != entity:
            r.append("MAPPING_ENTITY_MISMATCH")
    if decl["entity"] != entity:
        r.append("DECLARATION_ENTITY_MISMATCH")
    return r


def _stale(cut, stamp, hours):
    return stamp is not None and cut - stamp > timedelta(hours=hours)


def market_gate(report, bundle, decl, mapping, *, entity, at, purpose, rules, k5_error=None):
    """Trả (gate, Market|None). Market chỉ dựng khi status == GATE_OK và purpose == ENTRY (adapter v2: D1 + D2)."""
    reasons, binding, adv_money = [], None, None
    prov = {"price": None, "adv": None, "portfolio": None, "freshness_rules": None}
    cut = _instant(at)
    rl = _rules(rules)
    prov["freshness_rules"] = rl
    price = known = adv_v = adv_at = pf_at = None
    nav = cash = sector = None
    problems = _decl_problems(decl, purpose)
    if problems or cut is None:
        reasons += problems or ["DECISION_TIME_INVALID"]
    else:
        if rl is None:
            reasons.append("POLICY_RULES_INVALID")
        for part in ("price", "adv_value", "portfolio"):
            x = decl.get(part)
            if isinstance(x, dict) and x.get("evidence") != EVIDENCE:
                reasons.append(f"SELF_ATTESTATION_REFUSED:{part}")
        reasons += _mapping_problems(mapping, decl, entity)
        # ---- giá: D2 trước mọi chuyển đổi
        price, codes = _num(decl["price"]["value"], "price", hi=MAX_PRICE, lo_open=True)
        reasons += codes
        if any(c.startswith(("NUMBER_INVALID", "NUMBER_OUT_OF_DOMAIN")) for c in codes):
            reasons.append("PRICE_INVALID")
        if any(c.startswith("NUMBER_NOT_REPRESENTABLE") for c in codes):
            reasons.append("PRICE_NOT_REPRESENTABLE")
        if decl["price"]["unit"] != "VND_PER_SHARE":
            reasons.append("PRICE_UNIT_INVALID")
        known = _instant(decl["price"]["known_at"])
        if known > cut:
            reasons.append("PRICE_KNOWN_AFTER_DECISION")
        if purpose == "ENTRY" and rl is not None:
            if _stale(cut, known, rl["max_quote_age_hours"]):
                reasons.append("PRICE_STALE")
            age_days = (cut.date() - date.fromisoformat(decl["period"])).days
            if age_days > rl["max_market_age_days"]:
                reasons.append("MARKET_PERIOD_STALE")
            if age_days < 0:
                reasons.append("MARKET_PERIOD_AFTER_DECISION")
        p_prov = {"period": decl["period"], "known_at": _iso(known), "decision_at": _iso(cut)}
        if report is None:
            reasons.append("K5_REPLAY_ERROR")
        else:
            for field, want in K5_CONTRACT:
                got = report.get(field, _MISSING)
                if got is _MISSING or type(got) is not type(want) or got != want:
                    reasons.append(f"K5_CONTRACT_VIOLATION:{field}")
            if report.get("uses") != blocked_uses():
                reasons.append("K5_CONTRACT_VIOLATION:uses")
            if (report.get("venue"), report.get("ticker")) != (decl["venue"], decl["k5_ticker"]):
                reasons.append("WINDOW_KEY_MISMATCH")
            if report.get("end") != decl["period"]:
                reasons.append("WINDOW_END_NOT_MARKET_PERIOD")
            as_of = _instant(report.get("as_of"))
            if as_of is None or as_of > cut:
                reasons.append("K5_REPORT_AFTER_DECISION")
            if report.get("complete_declared_window") is not True:
                reasons.append("WINDOW_INCOMPLETE")
            if report.get("blocking_by_date"):
                reasons.append("WINDOW_BLOCKING_DATES")
            if report.get("late_claim_receipt_ids"):
                reasons.append("LATE_CLAIM_RECEIPT_SELECTED")     # bảo thủ: bất kỳ late claim nào trong chuỗi as-of
            if report.get("conditional_blocked_by"):
                reasons.append("K5_CONDITIONAL_BLOCKED")
            if report.get("action_coverage_claim") != "NONE_DECLARED":
                reasons.append("ACTION_COVERAGE_NOT_NONE")
            receipt = report.get("selected_receipt")
            rid = (report.get("selected_revision_ids") or {}).get(decl["period"])
            row = None
            if not isinstance(receipt, dict) or rid is None:
                reasons.append("NO_SELECTED_REVISION")
            else:
                prefix = bundle["raw"][:receipt["byte_count"]] if isinstance(bundle.get("raw"), bytes) else b""
                if bytes_sha256(prefix) != receipt.get("prefix_sha256"):
                    reasons.append("PREFIX_BINDING_MISMATCH")
                else:
                    try:
                        rows = read_revisions(prefix)
                    except ValueError:
                        rows = []
                        reasons.append("PREFIX_BINDING_MISMATCH")
                    row = next((r for r in reversed(rows) if r["revision_id"] == rid), None)
                    if row is None or _key(row) != (decl["venue"], decl["k5_ticker"], decl["period"]):
                        row = None
                        reasons.append("NO_SELECTED_REVISION")
            witnessed = _instant(receipt.get("witnessed_at")) if isinstance(receipt, dict) else None
            if isinstance(receipt, dict) and (witnessed is None or witnessed > cut):
                reasons.append("RECEIPT_AFTER_DECISION")
            p_prov.update(receipt_id=receipt.get("receipt_id") if isinstance(receipt, dict) else None,
                          receipt_witnessed_at=_iso(witnessed), receipt_time_evidence="DECLARED_UNVERIFIED",
                          checkpoint_id=report.get("selected_checkpoint_id"), checkpoint_time_evidence="UNKNOWN",
                          k5_as_of=_iso(as_of))
            if row is not None:
                close = Decimal(str(row["ohlcv"]["close"]))
                t = {k: instant(row[k]) for k in ("session_end_at", "source_available_at", "received_at", "recorded_at")}
                floor = max(t["source_available_at"], t["received_at"], t["recorded_at"])
                binding = {"revision_id": rid, "session": row["session"], "close": format(close, "f"),
                           "session_end_at": row["session_end_at"], "source_available_at": row["source_available_at"],
                           "recorded_at": row["recorded_at"], "prefix_byte_count": receipt["byte_count"],
                           "prefix_sha256": receipt["prefix_sha256"], "receipt_id": receipt.get("receipt_id")}
                p_prov.update({k: _iso(v) for k, v in t.items()}, known_floor=_iso(floor))
                if decl["price"]["revision_id"] != rid:
                    reasons.append("PRICE_REVISION_NOT_SELECTED")
                if price is not None and price != close:
                    reasons.append("PRICE_NOT_EQUAL_REVISION_CLOSE")
                if t["recorded_at"] > cut:
                    reasons.append("REVISION_RECORDED_AFTER_DECISION")
                if known < floor:
                    reasons.append("PRICE_KNOWN_BEFORE_REVISION_RECORDED")   # không mượn giờ nguồn cho revision ghi muộn
        prov["price"] = p_prov
        session_end = None if binding is None else instant(binding["session_end_at"])
        if purpose == "ENTRY":
            adv = decl["adv_value"]
            if adv is None:
                reasons.append("ADV_MONEY_NOT_DECLARED")     # KHÔNG tính từ conditional_adv_shares x giá
            else:
                if adv["unit"] != "VND_PER_DAY":
                    reasons.append("ADV_UNIT_NOT_MONEY")
                adv_v, codes = _num(adv["value"], "adv_value", hi=MAX_MONEY)
                reasons += codes
                if any(c.startswith(("NUMBER_INVALID", "NUMBER_OUT_OF_DOMAIN")) for c in codes):
                    reasons.append("ADV_INVALID")
                if any(c.startswith("NUMBER_NOT_REPRESENTABLE") for c in codes):
                    reasons.append("ADV_NOT_REPRESENTABLE")
                try:
                    window_ok = (date.fromisoformat(adv["window_start"]) <= date.fromisoformat(adv["window_end"])
                                 and adv["window_end"] == decl["period"] and adv["basis"] == "DECLARED_SYNTHETIC_FIXTURE")
                except ValueError:
                    window_ok = False
                if not window_ok:
                    reasons.append("ADV_WINDOW_INVALID")
                adv_at = _instant(adv["available_at"])
                if session_end is not None and adv_at < session_end:
                    reasons.append("ADV_AVAILABLE_BEFORE_WINDOW_END")
                if adv_at > cut:
                    reasons.append("ADV_AVAILABLE_AFTER_DECISION")
                if rl is not None and _stale(cut, adv_at, rl["max_quote_age_hours"]):
                    reasons.append("ADV_STALE")
                if not adv["provenance"].strip():
                    reasons.append("ADV_PROVENANCE_MISSING")
                prov["adv"] = {"unit": adv["unit"], "window_start": adv["window_start"], "window_end": adv["window_end"],
                               "available_at": _iso(adv_at), "basis": adv["basis"], "provenance": adv["provenance"]}
                if adv_v is not None and window_ok:
                    adv_money = {"value": format(adv_v, "f"), "unit": "VND_PER_DAY",
                                 "window": [adv["window_start"], adv["window_end"]], "available_at": _iso(adv_at),
                                 "source": "DECLARED_SYNTHETIC_FIXTURE", "provenance": adv["provenance"]}
            pf = decl["portfolio"]
            bad_pf = False
            vals = {}
            for k, lo_open in (("nav", True), ("cash", False), ("sector_value", False)):
                vals[k], codes = _num(pf[k], f"portfolio.{k}", hi=MAX_MONEY, lo_open=lo_open)
                reasons += codes
                bad_pf |= bool(codes)
            nav, cash, sector = vals["nav"], vals["cash"], vals["sector_value"]
            if type(pf["quantity"]) is not int:
                reasons.append("QUANTITY_INVALID")
                bad_pf = True
            elif not 0 <= pf["quantity"] <= MAX_QUANTITY:
                reasons.append("QUANTITY_OUT_OF_DOMAIN")
                bad_pf = True
            if type(pf["tradable"]) is not int or pf["tradable"] not in (0, 1):
                reasons.append("TRADABLE_INVALID")
                bad_pf = True
            if bad_pf:
                reasons.append("PORTFOLIO_FIELDS_INVALID")
            if nav is not None and cash is not None and sector is not None and cash + sector > nav:
                reasons.append("PORTFOLIO_CONSTRAINT_VIOLATED")
            if pf["period"] != decl["period"]:
                reasons.append("PORTFOLIO_PERIOD_NOT_MARKET_PERIOD")   # Market V3 chỉ mang một period
            pf_at = _instant(pf["available_at"])
            if session_end is not None and pf_at < session_end:
                reasons.append("PORTFOLIO_AVAILABLE_BEFORE_PERIOD_END")
            if pf_at > cut:
                reasons.append("PORTFOLIO_AVAILABLE_AFTER_DECISION")
            if rl is not None and _stale(cut, pf_at, rl["max_quote_age_hours"]):
                reasons.append("PORTFOLIO_STALE")
            if not pf["provenance"].strip():
                reasons.append("PORTFOLIO_PROVENANCE_MISSING")
            prov["portfolio"] = {"period": pf["period"], "available_at": _iso(pf_at), "provenance": pf["provenance"]}
    status = GATE_OK if not reasons else "BLOCKED"
    projection = None
    if status == GATE_OK and purpose == "ENTRY":
        snap = max(known, adv_at, pf_at)
        projection = {"rule": PROJECTION_RULE, "period": decl["period"], "available_at": _iso(snap)}
    gate = {
        "purpose": purpose, "status": status, "reasons": sorted(set(reasons)), "k5_error": k5_error,
        "k5_window": None if report is None else {
            k: report.get(k) for k in ("venue", "ticker", "start", "end", "as_of", "complete_declared_window",
                                       "late_claim_receipt_ids", "action_coverage_claim", "selected_checkpoint_id",
                                       "declared_session_count", "dependency_policy")},
        "binding": binding, "adv_money": adv_money, "provenance": prov, "market_projection": projection,
        "adv_shares_k5": {"value": None if report is None else report.get("conditional_adv_shares"),
                          "unit": "SHARES_PER_DECLARED_SESSION", "use": "DIAGNOSTIC_ONLY_NOT_MONEY"},
        "raw_close_ratio_k5": {"value": None if report is None else report.get("raw_close_endpoint_ratio_minus_one"),
                               "use": "DIAGNOSTIC_NOT_RETURN"},
        "k5_uses": None if report is None else report.get("uses"),
        "evidence_level": "SYNTHETIC_FIXTURE_NOT_VERIFIED",
    }
    market = None
    if projection is not None:
        pf = decl["portfolio"]
        market = Market(decl["period"], projection["available_at"], float(price), float(adv_v), float(nav), float(cash),
                        pf["quantity"], float(sector), pf["tradable"])
    return gate, market


# ------------------------------------------------------------------ Q06/Q07: quyết định, khóa, hậu kiểm
class Slice:
    def __init__(self, *, store, template, policy, evaluate_case, enabled, policy_pin=None, code_pins=None):
        self.store = store
        self.rules = (template or {}).get("rules") if isinstance(template, dict) else None
        self.v3_log = DecisionLog()
        self.desk = PaperDesk(evaluate_case, policy, template, store, enabled, policy_pin=policy_pin,
                              code_pins=code_pins or {}, record_log=self.v3_log)
        self.slice_log = DecisionLog()
        self.ledger = HypothesisLedger()

    def register_hypothesis(self, h):
        return self.ledger.append(h, store=self.store)

    @staticmethod
    def code_identity():
        return f"{ADAPTER_VERSION}:{adapter_sha256()[:16]}"

    def decide(self, *, k5_bundle, declaration, mapping, hypothesis, entity, decision_at, valid_until, fy, scope):
        # D2: đầu vào phải canon được TRƯỚC mọi bước có thể ghi; nếu không, chẩn đoán có cấu trúc, không ghi gì.
        try:
            canon({"declaration": declaration, "mapping": mapping, "entity": entity, "decision_at": decision_at,
                   "valid_until": valid_until, "fy": list(fy), "scope": scope})
        except (ValueError, TypeError) as exc:
            return {"schema": DIAG_SCHEMA, "status": "INPUT_NOT_CANONICAL", "adapter_version": ADAPTER_VERSION,
                    "reasons": [f"INPUT_NOT_CANONICAL:{type(exc).__name__}"], "appended": False,
                    "evaluator_called": False, "limits": dict(LIMITS)}, None
        report, err = run_k5(k5_bundle)
        gate, market = market_gate(report, k5_bundle, declaration, mapping, entity=entity, at=decision_at,
                                   purpose="ENTRY", rules=self.rules, k5_error=err)
        reasons, v3, v3rec = [], None, None
        if gate["status"] != GATE_OK:
            reasons.append("MARKET_GATE_BLOCKED")        # không gọi evaluator, không khóa V3
        else:                                            # ADR-0062 §2: chỉ tính, chưa nối sổ (log=False)
            v3rec = self.desk.decide(entity=entity, market=market, decision_at=decision_at, valid_until=valid_until,
                                     fy=tuple(fy), scope=scope, hypothesis=hypothesis, code_identity=self.code_identity(),
                                     log=False)
            if v3rec["decision_context"]["market"] != asdict(market):
                reasons.append("V3_MARKET_NOT_LOCKED_AS_GATED")
            v3 = {"lock_sha256": v3rec["lock_sha256"], "intent": v3rec["intent"], "qualified": v3rec["qualified"],
                  "q06_gate_status": v3rec["q06_gate"]["status"], "q06_gate_reasons": list(v3rec["q06_gate"]["reasons"]),
                  "evaluator_pin": v3rec["evaluator_pin"], "case_sha256": v3rec["case_sha256"],
                  "code_identity": v3rec["code_identity"], "outcome_spec": v3rec["outcome_spec"],
                  "market_locked": v3rec["decision_context"]["market"]}
            if not v3rec["qualified"]:
                reasons.append("V3_NOT_QUALIFIED")
        rec = {"schema": SLICE_SCHEMA, "adapter_version": ADAPTER_VERSION, "adapter_sha256": adapter_sha256(),
               "decision_at": decision_at, "entity": entity,
               "decision_args": {"valid_until": valid_until, "fy": list(fy), "scope": scope, "hypothesis_id": hypothesis.id},
               "inputs": {"k5_bundle": bundle_digest(k5_bundle), "k5_report_sha256": None if report is None else jsha(report),
                          "declaration_sha256": jsha(declaration), "mapping_sha256": jsha(mapping)},
               "market_gate": gate, "v3": v3, "status": NOT_QUALIFIED if reasons else QUALIFIED,
               "status_reasons": sorted(set(reasons)), "limits": dict(LIMITS)}
        rec["lock_sha256"] = jsha(rec)
        # Bản Slice đã dựng xong. Bước khóa còn có thể từ chối nên đứng trước hai lần nối sổ; lỗi tới đây chưa ghi gì.
        if rec["status"] == QUALIFIED:
            self.ledger.lock(hypothesis.id, v3rec["lock_sha256"])
        if v3rec is not None:
            self.desk.record_log.append(v3rec)
        self.slice_log.append(rec)
        return rec, v3rec

    def postmortem(self, *, slice_record, v3_record, hypothesis, review_at, retained_k5_bundle, declaration, mapping,
                   exit_bundle=None, exit_declaration=None, use_slice_log=True, use_v3_log=True,
                   slice_pin=None, v3_pin=None):
        labels, a = [], {}
        body = {k: v for k, v in slice_record.items() if k != "lock_sha256"}
        a["content_hash"] = "MATCH" if jsha(body) == slice_record.get("lock_sha256") else "MISMATCH"
        a["retained_lock"] = (self.slice_log.retained_status(slice_record.get("lock_sha256"), slice_pin)
                              if use_slice_log else "NOT_PROVIDED")
        a["adapter_code"] = ("MATCH" if slice_record.get("adapter_version") == ADAPTER_VERSION
                             and slice_record.get("adapter_sha256") == adapter_sha256() else "RUNNING_CODE_DIFFERS")
        inputs = slice_record.get("inputs") or {}
        same = (bundle_digest(retained_k5_bundle) == inputs.get("k5_bundle")
                and jsha(declaration) == inputs.get("declaration_sha256") and jsha(mapping) == inputs.get("mapping_sha256"))
        a["retained_inputs"] = "MATCH" if same else "MISMATCH"
        if same:
            try:
                rep, err = run_k5(retained_k5_bundle)
                gate2, _ = market_gate(rep, retained_k5_bundle, declaration, mapping, entity=slice_record.get("entity"),
                                       at=slice_record.get("decision_at"), purpose="ENTRY", rules=self.rules, k5_error=err)
                a["market_gate_replay"] = "VERIFIED" if gate2 == slice_record.get("market_gate") else "MISMATCH"
            except Exception as exc:             # noqa: BLE001
                a["market_gate_replay"] = f"ERROR:{type(exc).__name__}"
        else:
            a["market_gate_replay"] = "NOT_PERFORMED"
        v3s = slice_record.get("v3")
        if v3s is None:
            a["v3_binding"] = "NOT_APPLICABLE"
        elif v3_record is None or v3_record.get("lock_sha256") != v3s.get("lock_sha256"):
            a["v3_binding"] = "MISMATCH"
        else:
            a["v3_binding"] = "MATCH"
        effects = {
            "content_hash": OK if a["content_hash"] == "MATCH" else VETO,
            "retained_lock": {"VERIFIED": OK, "NOT_PROVIDED": NOT_ELIGIBLE}.get(a["retained_lock"], VETO),
            "adapter_code": OK if a["adapter_code"] == "MATCH" else NOT_ELIGIBLE,
            "retained_inputs": OK if a["retained_inputs"] == "MATCH" else VETO,
            "market_gate_replay": {"VERIFIED": OK, "NOT_PERFORMED": NOT_ELIGIBLE}.get(a["market_gate_replay"], VETO),
            "v3_binding": {"MATCH": OK, "NOT_APPLICABLE": NOT_ELIGIBLE}.get(a["v3_binding"], VETO),
        }
        a["effects"] = effects
        for k, e in effects.items():
            if e != OK:
                labels.append(f"SLICE_AUTHENTICITY_{e}:{k}:{a[k]}")
        qualified = slice_record.get("status") == QUALIFIED and v3_record is not None
        exit_gate, v3pm, took = None, None, False
        if not qualified:
            labels.append("NOT_GRADABLE_NO_QUALIFIED_DECISION")
        else:
            took = bool(v3_record.get("qualified")) and v3_record.get("intent") in {"BUY", "HOLD"}
            outcome = {}
            if exit_bundle is not None and exit_declaration is not None:
                rep_x, err_x = run_k5(exit_bundle)
                exit_gate, _ = market_gate(rep_x, exit_bundle, exit_declaration, mapping, entity=slice_record.get("entity"),
                                           at=review_at, purpose="EXIT", rules=self.rules, k5_error=err_x)
                if exit_gate["status"] == GATE_OK:
                    outcome = {"exit_price": float(Decimal(exit_gate["binding"]["close"])),
                               "exit_observed_for": exit_gate["binding"]["session_end_at"],
                               "price_known_at": exit_gate["provenance"]["price"]["known_at"],
                               "price_evidence": EVIDENCE}
            if took and not outcome:
                labels.append("EXIT_PRICE_NOT_BOUND")
            v3pm = v3_postmortem(record=v3_record, hypothesis=hypothesis, store=self.store, review_at=review_at,
                                 outcome=outcome, replay_desk=self.desk,
                                 retained_log=self.v3_log if use_v3_log else None, retained_pin=v3_pin)
            # Surface the warning even if the caller only displays the outer report.
            labels.extend(x for x in v3pm["labels"] if x not in {
                "CONSISTENT_WITH_PREDECLARED_PREDICTIONS", "DIAGNOSTIC_CONSISTENT_NOT_GRADABLE"})
        exit_ok = (not took) or (exit_gate is not None and exit_gate["status"] == GATE_OK)
        grading = bool(qualified and all(e == OK for e in effects.values()) and v3pm is not None
                       and v3pm["grading_eligible"] and exit_ok)
        result = {"schema": PM_SCHEMA, "slice_lock_sha256": slice_record.get("lock_sha256"), "review_at": review_at,
                  "slice_authenticity": a, "exit_gate": exit_gate, "v3_postmortem": v3pm,
                  "grading_eligible": grading,
                  "consistent_with_predictions": bool(grading and v3pm["consistent_with_predictions"]),
                  "labels": sorted(set(labels)), "causal_attribution": "NOT_IDENTIFIED", "limits": dict(LIMITS)}
        result["postmortem_sha256"] = jsha(result)
        return result
