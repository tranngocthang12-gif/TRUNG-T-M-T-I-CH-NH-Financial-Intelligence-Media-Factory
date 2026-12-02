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
"""
from dataclasses import asdict
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
import pathlib

from decision_support.facts import instant, synthetic_id
from decision_support.market_evidence import _key, blocked_uses, read_revisions, sha256 as bytes_sha256
from decision_support.market_window import audit_checkpointed_window
from .q0607.hypothesis import HypothesisLedger
from .q0607.paper import DecisionLog, Market, PaperDesk
from .q0607.postmortem import postmortem as v3_postmortem

ADAPTER_VERSION = "q05q07-slice-1"
SLICE_SCHEMA = "Q05Q07_SLICE_DECISION_v1"
PM_SCHEMA = "Q05Q07_SLICE_POSTMORTEM_v1"
DECL_SCHEMA = "Q05Q07_MARKET_DECLARATION_v1"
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
          "k3b_2b_trust_time_rights_coverage": "NOT_IMPLEMENTED", "v3": "CANDIDATE_FROZEN_NOT_ACCEPTED",
          "mode": "paper", "live_order_authorized": False}
_MISSING = object()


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


def _dec(value):
    if not isinstance(value, str):
        return None
    try:
        d = Decimal(value)
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _representable(d: Decimal) -> bool:
    return Decimal(repr(float(d))) == d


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
    if not isinstance(decl, dict) or decl.get("schema") != DECL_SCHEMA or decl.get("purpose") != purpose:
        return ["DECLARATION_SCHEMA_INVALID"]
    if not all(isinstance(decl.get(k), str) and decl[k] for k in ("entity", "venue", "k5_ticker", "period")):
        return ["DECLARATION_SCHEMA_INVALID"]
    try:
        date.fromisoformat(decl["period"])
    except ValueError:
        return ["DECLARATION_SCHEMA_INVALID"]
    p = decl.get("price")
    if (not isinstance(p, dict) or set(p) != {"value", "unit", "revision_id", "available_at", "evidence"}
            or not all(isinstance(p[k], str) for k in p) or _instant(p["available_at"]) is None):
        return ["DECLARATION_SCHEMA_INVALID"]
    if purpose == "ENTRY":
        adv = decl.get("adv_value", _MISSING)
        if adv is _MISSING or (adv is not None and (
                not isinstance(adv, dict) or set(adv) != {"value", "unit", "window_start", "window_end", "basis", "evidence"}
                or not all(isinstance(adv[k], str) for k in adv))):
            return ["DECLARATION_SCHEMA_INVALID"]
        pf = decl.get("portfolio")
        if not isinstance(pf, dict) or set(pf) != {"nav", "cash", "quantity", "sector_value", "tradable", "evidence"}:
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


def market_gate(report, bundle, decl, mapping, *, entity, at, purpose, k5_error=None):
    """Trả (gate, Market|None). Market chỉ dựng khi status == GATE_OK và purpose == ENTRY."""
    reasons, binding, adv_money = [], None, None
    cut = _instant(at)
    problems = _decl_problems(decl, purpose)
    if problems or cut is None:
        reasons += problems or ["DECISION_TIME_INVALID"]
    else:
        for part in ("price", "adv_value", "portfolio"):
            x = decl.get(part)
            if isinstance(x, dict) and x.get("evidence") != EVIDENCE:
                reasons.append(f"SELF_ATTESTATION_REFUSED:{part}")
        reasons += _mapping_problems(mapping, decl, entity)
        price = _dec(decl["price"]["value"])
        if decl["price"]["unit"] != "VND_PER_SHARE":
            reasons.append("PRICE_UNIT_INVALID")
        if price is None or price <= 0:
            reasons.append("PRICE_INVALID")
        elif not _representable(price):
            reasons.append("PRICE_NOT_REPRESENTABLE")
        available = _instant(decl["price"]["available_at"])
        if available > cut:
            reasons.append("PRICE_AVAILABLE_AFTER_DECISION")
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
            if row is not None:
                close = Decimal(str(row["ohlcv"]["close"]))
                binding = {"revision_id": rid, "session": row["session"], "close": format(close, "f"),
                           "session_end_at": row["session_end_at"], "source_available_at": row["source_available_at"],
                           "recorded_at": row["recorded_at"], "prefix_byte_count": receipt["byte_count"],
                           "prefix_sha256": receipt["prefix_sha256"], "receipt_id": receipt.get("receipt_id")}
                if decl["price"]["revision_id"] != rid:
                    reasons.append("PRICE_REVISION_NOT_SELECTED")
                if price is not None and price != close:
                    reasons.append("PRICE_NOT_EQUAL_REVISION_CLOSE")
                if instant(row["recorded_at"]) > cut:
                    reasons.append("REVISION_RECORDED_AFTER_DECISION")
                if available < instant(row["source_available_at"]):
                    reasons.append("PRICE_AVAILABLE_BEFORE_SOURCE")
        if purpose == "ENTRY":
            adv = decl["adv_value"]
            if adv is None:
                reasons.append("ADV_MONEY_NOT_DECLARED")     # KHÔNG tính từ conditional_adv_shares x giá
            elif adv["unit"] != "VND_PER_DAY":
                reasons.append("ADV_UNIT_NOT_MONEY")
            else:
                v = _dec(adv["value"])
                try:
                    window_ok = (date.fromisoformat(adv["window_start"]) <= date.fromisoformat(adv["window_end"])
                                 and adv["window_end"] == decl["period"] and adv["basis"] == "DECLARED_SYNTHETIC_FIXTURE")
                except ValueError:
                    window_ok = False
                if v is None or v < 0:
                    reasons.append("ADV_INVALID")
                elif not _representable(v):
                    reasons.append("ADV_NOT_REPRESENTABLE")
                if not window_ok:
                    reasons.append("ADV_WINDOW_INVALID")
                if v is not None and v >= 0 and window_ok:
                    adv_money = {"value": format(v, "f"), "unit": "VND_PER_DAY",
                                 "window": [adv["window_start"], adv["window_end"]], "source": "DECLARED_SYNTHETIC_FIXTURE"}
            pf = decl["portfolio"]
            nav, cash, sector = (_dec(pf[k]) if isinstance(pf.get(k), str) else None for k in ("nav", "cash", "sector_value"))
            if (nav is None or cash is None or sector is None or not nav > 0 or not 0 <= cash <= nav or sector < 0
                    or type(pf["quantity"]) is not int or pf["quantity"] < 0
                    or type(pf["tradable"]) is not int or pf["tradable"] not in (0, 1)):
                reasons.append("PORTFOLIO_FIELDS_INVALID")
    status = GATE_OK if not reasons else "BLOCKED"
    gate = {
        "purpose": purpose, "status": status, "reasons": sorted(set(reasons)), "k5_error": k5_error,
        "k5_window": None if report is None else {
            k: report.get(k) for k in ("venue", "ticker", "start", "end", "as_of", "complete_declared_window",
                                       "late_claim_receipt_ids", "action_coverage_claim", "selected_checkpoint_id",
                                       "declared_session_count", "dependency_policy")},
        "binding": binding, "adv_money": adv_money,
        "adv_shares_k5": {"value": None if report is None else report.get("conditional_adv_shares"),
                          "unit": "SHARES_PER_DECLARED_SESSION", "use": "DIAGNOSTIC_ONLY_NOT_MONEY"},
        "raw_close_ratio_k5": {"value": None if report is None else report.get("raw_close_endpoint_ratio_minus_one"),
                               "use": "DIAGNOSTIC_NOT_RETURN"},
        "k5_uses": None if report is None else report.get("uses"),
        "evidence_level": "SYNTHETIC_FIXTURE_NOT_VERIFIED",
    }
    market = None
    if status == GATE_OK and purpose == "ENTRY":
        pf = decl["portfolio"]
        market = Market(decl["period"], decl["price"]["available_at"], float(_dec(decl["price"]["value"])),
                        float(_dec(decl["adv_value"]["value"])), float(_dec(pf["nav"])), float(_dec(pf["cash"])),
                        pf["quantity"], float(_dec(pf["sector_value"])), pf["tradable"])
    return gate, market


# ------------------------------------------------------------------ Q06/Q07: quyết định, khóa, hậu kiểm
class Slice:
    def __init__(self, *, store, template, policy, evaluate_case, enabled, policy_pin=None, code_pins=None):
        self.store = store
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
        report, err = run_k5(k5_bundle)
        gate, market = market_gate(report, k5_bundle, declaration, mapping, entity=entity, at=decision_at,
                                   purpose="ENTRY", k5_error=err)
        reasons, v3, v3rec = [], None, None
        if gate["status"] != GATE_OK:
            reasons.append("MARKET_GATE_BLOCKED")        # không gọi evaluator, không khóa V3
        else:
            v3rec = self.desk.decide(entity=entity, market=market, decision_at=decision_at, valid_until=valid_until,
                                     fy=tuple(fy), scope=scope, hypothesis=hypothesis, code_identity=self.code_identity())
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
        self.slice_log.append(rec)
        if rec["status"] == QUALIFIED:
            self.ledger.lock(hypothesis.id, v3rec["lock_sha256"])
        return rec, v3rec

    def postmortem(self, *, slice_record, v3_record, hypothesis, review_at, retained_k5_bundle, declaration, mapping,
                   exit_bundle=None, exit_declaration=None, use_slice_log=True, use_v3_log=True,
                   slice_pin=None, v3_pin=None):
        labels, a = [], {}
        body = {k: v for k, v in slice_record.items() if k != "lock_sha256"}
        a["content_hash"] = "MATCH" if jsha(body) == slice_record.get("lock_sha256") else "MISMATCH"
        a["retained_lock"] = (self.slice_log.retained_status(slice_record.get("lock_sha256"), slice_pin)
                              if use_slice_log else "NOT_PROVIDED")
        a["adapter_code"] = "MATCH" if slice_record.get("adapter_sha256") == adapter_sha256() else "RUNNING_CODE_DIFFERS"
        inputs = slice_record.get("inputs") or {}
        same = (bundle_digest(retained_k5_bundle) == inputs.get("k5_bundle")
                and jsha(declaration) == inputs.get("declaration_sha256") and jsha(mapping) == inputs.get("mapping_sha256"))
        a["retained_inputs"] = "MATCH" if same else "MISMATCH"
        if same:
            try:
                rep, err = run_k5(retained_k5_bundle)
                gate2, _ = market_gate(rep, retained_k5_bundle, declaration, mapping, entity=slice_record.get("entity"),
                                       at=slice_record.get("decision_at"), purpose="ENTRY", k5_error=err)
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
                                           at=review_at, purpose="EXIT", k5_error=err_x)
                if exit_gate["status"] == GATE_OK:
                    outcome = {"exit_price": float(_dec(exit_declaration["price"]["value"])),
                               "exit_observed_for": exit_gate["binding"]["session_end_at"],
                               "price_known_at": exit_declaration["price"]["available_at"],
                               "price_evidence": EVIDENCE}
            if took and not outcome:
                labels.append("EXIT_PRICE_NOT_BOUND")
            v3pm = v3_postmortem(record=v3_record, hypothesis=hypothesis, store=self.store, review_at=review_at,
                                 outcome=outcome, replay_desk=self.desk,
                                 retained_log=self.v3_log if use_v3_log else None, retained_pin=v3_pin)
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
