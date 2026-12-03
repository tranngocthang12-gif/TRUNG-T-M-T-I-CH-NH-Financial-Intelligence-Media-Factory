"""Q11 consumer READ-ONLY: universe fixture 4 issuer `TEST_FIXTURE_ONLY` và đường E2E thật một `SYNTH_STEEL` qua
`q08q10_slice.analyze` / `replay`. SYNTHETIC ONLY, diagnostic_only. Không phải engine mới.

Nối đúng API công khai, không sửa bên nào:
  * Q08–Q10 (`q08q10_slice.analyze`, `replay`, `demo_store`, `demo_assumptions`, `demo_price`, `load_ledger`);
  * Q09 `valuation_constrained.Refuse`/`exact` (biên);
  * Q11 `q11_scan` (scanner thuần + tranh tiên).
Không gọi market_gate (ENTRY/EXIT/SCAN), evaluator, PaperDesk, K5; không tạo danh mục; không lấy ADV từ shares × giá; không
sửa upstream (U1: `Refuse` lọt qua `_baseline_main` được bắt ở boundary, ngoại lệ hệ thống khác không bị nuốt).
Hợp đồng: docs/Q11_INTEGRATION.md §6.
"""
import argparse
from datetime import timedelta
import hashlib
import json
import re
import sys

from . import q08q10_slice as S
from . import q11_scan as Q
from .valuation_constrained import Refuse, exact

CONSUMER_VERSION = "q11-slice-1"
FIXTURE_UNIVERSE_ID = "SYNTH_UNIVERSE_PUBLIC_ABCD"
E2E_UNIVERSE_ID = "SYNTH_STEEL_E2E_UPSTREAM"
E2E_LABEL = "UPSTREAM_SYNTH_STEEL_CARD"
E2E_PRICES = ("12800", "11000", "10000")
PRICE_KEYS = frozenset({"value", "unit", "currency", "entity", "price_date", "available_at", "provenance"})
# §6: giá tại boundary trước analyze là CHUỖI thập phân chuẩn (không mũ, không phân số, không dấu +, không số 0 đứng đầu,
# chỉ chữ số ASCII). Dấu − được nhận ở ngữ pháp để giá ≤ 0 báo đúng PRICE_NONPOSITIVE. Chỉ áp ở boundary này; scanner giữ
# ngữ pháp `exact` Q09 (phân số/mũ) cho VPS rational thật (C1-R1 D5).
BOUNDARY_PRICE = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", re.ASCII)
ADV_WINDOW_DAYS = 20
FX_CUTOFF, FX_VDATE, FX_AVAIL = "2026-07-01T09:00:00+07:00", "2026-06-30", "2026-06-30T15:30:00+07:00"
FX_SCENARIOS = ("S_BASE", "S_LOW", "S_HIGH")


# ----------------------------------------------------------------------------- fixture công khai A/B/C/D
def fixture_manifest():
    return {"schema": Q.SCHEMA_MANIFEST, "namespace": "SYNTHETIC", "universe_id": FIXTURE_UNIVERSE_ID,
            "issuers": ["SYNTH_SCAN_A", "SYNTH_SCAN_B", "SYNTH_SCAN_C", "SYNTH_SCAN_D"], "cutoff": FX_CUTOFF,
            "valuation_date": FX_VDATE, "horizon": {"years": 5, "label": "FY+5"},
            "scenarios": {"S_BASE": {"label": "kịch bản cơ sở fixture", "rationale": "giá trị khai báo, không mô hình",
                                     "refutation_condition": "giá trị quan sát khác dấu/khoảng khai báo"},
                          "S_LOW": {"label": "kịch bản thấp fixture", "rationale": "giá trị khai báo",
                                    "refutation_condition": "như trên"},
                          "S_HIGH": {"label": "kịch bản cao fixture", "rationale": "giá trị khai báo",
                                     "refutation_condition": "như trên"}},
            "baseline_scenario": "S_BASE", "cost_rule": {"kind": "PROPORTIONAL_ROUND_TRIP", "unit": "FRACTION_OF_PRICE"},
            "liquidity_rule": {"adv_window_days": 20, "basis": "DECLARED_SYNTHETIC_FIXTURE"}, "max_price_age_days": 5,
            "risk_rule": {"kind": "DECLARED_SYNTHETIC_VETO_FLAG"},
            "baseline": {"version": Q.BASELINE_VERSION, "comparator": Q.COMPARATOR_VERSION},
            "price_unit": "VND_PER_SHARE", "currency": "VND",
            "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "tests/_q11_oracle.py#PUBLIC"},
            "registered_at": "2026-06-30T08:00:00+07:00"}


def _fx_value(v):
    return {"value": v, "unit": "VND_PER_SHARE", "currency": "VND", "valuation_date": FX_VDATE, "available_at": FX_AVAIL,
            "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:value"},
            "reverse": {"status": "UNIQUE_ROOT", "eligibility": "ALL_ROOTS_STABLE"}}


def _fx_record(issuer, values, adv=None):
    return {"issuer_id": issuer, "label": "TEST_FIXTURE_ONLY", "entity": issuer,
            "price": {"value": "100", "unit": "VND_PER_SHARE", "currency": "VND", "price_date": FX_VDATE, "available_at": FX_AVAIL,
                      "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:price"}},
            "values": {s: _fx_value(v) for s, v in zip(FX_SCENARIOS, values)},
            "cost": {"value": "0.02", "unit": "FRACTION_OF_PRICE", "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "fixture:cost"}},
            "adv": adv or {"value": "50000000000", "unit": "VND_PER_DAY", "window_start": "2026-06-11", "window_end": FX_VDATE,
                           "available_at": FX_AVAIL, "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:adv"},
                           "basis": "DECLARED_SYNTHETIC_FIXTURE", "derived_from_shares_times_price": False},
            "risk": {"status": "PASS", "reasons": [], "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "fixture:risk"}}}


def fixture_records():
    bad_adv = {"value": "50000000000", "unit": "VND_PER_DAY", "window_start": "2026-06-06", "window_end": "2026-06-25",
               "available_at": "2026-06-20T15:30:00+07:00", "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:adv"},
               "basis": "DECLARED_SYNTHETIC_FIXTURE", "derived_from_shares_times_price": False}
    return [_fx_record("SYNTH_SCAN_A", ("120", "110", "130")), _fx_record("SYNTH_SCAN_B", ("125", "90", "140")),
            _fx_record("SYNTH_SCAN_C", ("150", "160", "170"), adv=bad_adv), _fx_record("SYNTH_SCAN_D", ("140", "UNKNOWN", "160"))]


def scan_fixture():
    return Q.scan(fixture_manifest(), fixture_records())


# ----------------------------------------------------------------------------- tranh tiên demo (W1–W4 + dải khóa)
def first_mover_worlds():
    base = {"unit": "VND_PER_SHARE", "news_usable_at": "2026-06-30T09:00:00+07:00",
            "early": {"decision_at": "2026-06-30T09:00:05+07:00", "fill_at": "2026-06-30T09:00:10+07:00", "fill_price": "100"},
            "late": {"decision_at": "2026-06-30T09:05:00+07:00", "fill_at": "2026-06-30T09:05:05+07:00", "fill_price": "112"},
            "exit": {"price": "110", "observed_at": "2026-07-07T15:00:00+07:00"}, "fee_round_trip": "2"}
    worlds = {
        "W1_early_advantage": dict(base, world_id="W1_early_advantage"),
        "W2_instant_absorption": dict(base, world_id="W2_instant_absorption", early=dict(base["early"], fill_price="112")),
        "W3_missing_fill": dict(base, world_id="W3_missing_fill", early=dict(base["early"], fill_at=None, fill_price="UNKNOWN")),
        "W4_false_alarm": dict(base, world_id="W4_false_alarm", late=dict(base["late"], fill_price="97"),
                               exit={"price": "95", "observed_at": "2026-07-07T15:00:00+07:00"}),
    }
    return {"worlds": {k: Q.first_mover(v) for k, v in worlds.items()},
            "sweep": Q.first_mover_sweep(dict(base, world_id="SWEEP"), fees=["0", "2", "5"],
                                         early_fills=["100", "106", "112", "115"])}


# ----------------------------------------------------------------------------- E2E một issuer thật
def declared_inputs(valuation_date, available_at):
    """Chi phí/ADV/risk synthetic khai rõ và ghim trước; không lấy từ K5, không từ shares × giá, không danh mục.
    Cửa sổ ADV khai báo = đúng `adv_window_days` ngày kết thúc ở ngày định giá (không ghim ngày bắt đầu cứng)."""
    end = Q._date(valuation_date)
    start = (end - timedelta(days=ADV_WINDOW_DAYS - 1)).isoformat() if end is not None else None
    return {"cost": {"value": "0.02", "unit": "FRACTION_OF_PRICE",
                     "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "q11:e2e:cost_round_trip_2pct"}},
            "adv": {"value": "50000000000", "unit": "VND_PER_DAY", "window_start": start, "window_end": valuation_date,
                    "available_at": available_at, "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "q11:e2e:adv_declared"},
                    "basis": "DECLARED_SYNTHETIC_FIXTURE", "derived_from_shares_times_price": False},
            "risk": {"status": "PASS", "reasons": [], "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "q11:e2e:risk_flag"}}}


def _e2e_manifest(card, cutoff, assumptions):
    vdate = card["as_of"]["valuation_date"]
    sc = {}
    for sid in card["q08"]["scenarios"]:
        a = (assumptions.get("scenarios") or {}).get(sid, {})
        sc[sid] = {"label": a.get("label") or ("không cú sốc" if sid == "BASELINE" else sid),
                   "rationale": "kịch bản Q08 khai báo trong thẻ upstream (cơ chế cạnh tranh, giả định synthetic)",
                   "refutation_condition": "giá nội địa thực hiện khác dấu/dung sai đã khóa (xem q08.refutation_conditions)"}
    return {"schema": Q.SCHEMA_MANIFEST, "namespace": "SYNTHETIC", "universe_id": E2E_UNIVERSE_ID, "issuers": [S.ENTITY],
            "cutoff": cutoff, "valuation_date": vdate, "horizon": {"years": 5, "label": "TWO_STAGE_LEAD N=5"},
            "scenarios": sc, "baseline_scenario": "BASELINE",
            "cost_rule": {"kind": "PROPORTIONAL_ROUND_TRIP", "unit": "FRACTION_OF_PRICE"},
            "liquidity_rule": {"adv_window_days": ADV_WINDOW_DAYS, "basis": "DECLARED_SYNTHETIC_FIXTURE"}, "max_price_age_days": 5,
            "risk_rule": {"kind": "DECLARED_SYNTHETIC_VETO_FLAG"},
            "baseline": {"version": Q.BASELINE_VERSION, "comparator": Q.COMPARATOR_VERSION},
            "price_unit": "VND_PER_SHARE", "currency": "VND",
            "provenance": {"kind": "UPSTREAM_CARD", "ref": f"q08q10:{card['card_sha256']}"},
            "registered_at": "2026-04-15T08:00:00+07:00"}


def _blank_manifest(cutoff, valuation_date, ref):
    sc = {sid: {"label": sid, "rationale": "kịch bản Q08 khai báo", "refutation_condition": "xem thẻ upstream"}
          for sid in S.SCENARIO_IDS}
    return {"schema": Q.SCHEMA_MANIFEST, "namespace": "SYNTHETIC", "universe_id": E2E_UNIVERSE_ID, "issuers": [S.ENTITY],
            "cutoff": cutoff, "valuation_date": valuation_date, "horizon": {"years": 5, "label": "TWO_STAGE_LEAD N=5"},
            "scenarios": sc, "baseline_scenario": "BASELINE",
            "cost_rule": {"kind": "PROPORTIONAL_ROUND_TRIP", "unit": "FRACTION_OF_PRICE"},
            "liquidity_rule": {"adv_window_days": ADV_WINDOW_DAYS, "basis": "DECLARED_SYNTHETIC_FIXTURE"}, "max_price_age_days": 5,
            "risk_rule": {"kind": "DECLARED_SYNTHETIC_VETO_FLAG"},
            "baseline": {"version": Q.BASELINE_VERSION, "comparator": Q.COMPARATOR_VERSION},
            "price_unit": "VND_PER_SHARE", "currency": "VND", "provenance": {"kind": "UPSTREAM_CARD", "ref": ref},
            "registered_at": "2026-04-15T08:00:00+07:00"}


def _frame_date(valuation_date, cutoff):
    """Ngày khung cho manifest của dòng BLOCKED: ngày định giá nếu hợp lệ và không sau ngày cutoff, ngược lại ngày cutoff.
    Dòng đã BLOCKED từ boundary, ngày khung không được chấm; mục đích là ngày/id sai của đầu vào cho ra dòng BLOCKED kèm lý
    do thay vì ném ScanInvalid (cutoff sai vẫn là manifest sai)."""
    cut, vd = Q._ts(cutoff), Q._date(valuation_date)
    if cut is None or (vd is not None and vd <= cut.date()):
        return valuation_date
    return cut.date().isoformat()


def _blocked(reasons, *, cutoff, valuation_date, upstream, price=None):
    rec = {"issuer_id": S.ENTITY, "label": E2E_LABEL, "entity": S.ENTITY, "block": {"reasons": list(reasons)},
           "upstream": {k: v for k, v in upstream.items() if k in ("card_sha256", "card_schema", "replay", "card_status")}}
    if isinstance(price, dict):
        rec["price"] = price
    sha = upstream.get("card_sha256")
    return {"scan": Q.scan(_blank_manifest(cutoff, _frame_date(valuation_date, cutoff), sha if Q._label(sha) else "none"), [rec]),
            "upstream": upstream, "consumer_version": CONSUMER_VERSION}


def _q0607_tree_sha256(pins):
    return hashlib.sha256("".join(f"{pins[n]}  {n}\n" for n in sorted(pins)).encode()).hexdigest()


def scan_card(card, *, store, assumptions, price, ledger, cutoff=None):
    """Thẻ Q08–Q10 thật ⇒ phát lại (pin mã + pin đầu vào + tính lại) ⇒ bản ghi issuer ⇒ scan universe một issuer."""
    card_cutoff = ((card.get("trace") or {}).get("input_pins") or {}).get("cutoff") if isinstance(card, dict) else None
    upstream = {"invoked": True, "card_sha256": card.get("card_sha256") if isinstance(card, dict) else None,
                "card_schema": card.get("schema") if isinstance(card, dict) else None,
                "card_status": card.get("status") if isinstance(card, dict) else None, "cutoff": card_cutoff}
    vdate = (card.get("as_of") or {}).get("valuation_date") if isinstance(card, dict) else None
    vdate = vdate or (price.get("price_date") if isinstance(price, dict) else None) or "1970-01-01"
    eff_cutoff = cutoff or card_cutoff or S.DEMO_CUTOFF
    if cutoff is not None and card_cutoff != cutoff:
        upstream["replay"] = "NOT_RUN"
        return _blocked(["CUTOFF_MISMATCH"], cutoff=cutoff, valuation_date=vdate, upstream=upstream, price=price)
    rep = S.replay(card, store, assumptions=assumptions, price=price, ledger=ledger)
    upstream["replay"] = rep["status"]
    if rep["status"] != "REPLAY_MATCH":
        return _blocked([f"UPSTREAM_REPLAY:{rep['status']}"], cutoff=eff_cutoff, valuation_date=vdate, upstream=upstream, price=price)
    upstream.update({"input_pins": dict(card["trace"]["input_pins"]),
                     "code_pins": {"modules": dict(card["trace"]["code_pins"]["modules"]),
                                   "q0607_tree_sha256": _q0607_tree_sha256(card["trace"]["code_pins"]["q0607"])},
                     "q07_gate": card["limits"].get("q07_gate")})
    if card["status"] != "DIAGNOSTIC_ONLY":
        return _blocked([f"UPSTREAM_BLOCKED:{r}" for r in card.get("blocked_reasons", [])] or ["UPSTREAM_BLOCKED:UNKNOWN"],
                        cutoff=eff_cutoff, valuation_date=vdate, upstream=upstream, price=price)
    manifest = _e2e_manifest(card, eff_cutoff, assumptions)
    facts_avail = max((f["available_at"] for f in card["q06"]["facts"].values()), key=S.ts, default=price["available_at"])
    value_avail = max([facts_avail, price["available_at"]], key=S.ts)
    declared = declared_inputs(manifest["valuation_date"], price["available_at"])
    values = {}
    for sid, sc in card["q09"]["scenarios"].items():
        fwd = sc.get("forward") or {}
        ok = sc.get("status") == "COMPUTED" and fwd.get("status") == "OK"
        rev = sc.get("reverse") or {}
        values[sid] = {"value": fwd["value_per_share"] if ok else "UNKNOWN", "unit": "VND_PER_SHARE", "currency": "VND",
                       "valuation_date": manifest["valuation_date"], "available_at": value_avail,
                       "provenance": {"kind": "UPSTREAM_CARD_FORWARD", "ref": f"{card['card_sha256']}:{sid}:g={fwd.get('growth')}"},
                       "reverse": {"status": rev.get("status") if ok else sc.get("status"),
                                   "eligibility": (rev.get("eligibility") or {}).get("status") if ok else None}}
    record = {"issuer_id": S.ENTITY, "label": E2E_LABEL, "entity": price.get("entity"),
              "price": {k: price.get(k) for k in ("value", "unit", "currency", "price_date", "available_at", "provenance")},
              "values": values, "cost": declared["cost"], "adv": declared["adv"], "risk": declared["risk"],
              "upstream": {"card_sha256": card["card_sha256"], "card_schema": card["schema"], "replay": rep["status"],
                           "card_status": card["status"]}}
    upstream.update({"declared_inputs": declared, "declared_inputs_sha256": Q.jsha(declared)})
    return {"scan": Q.scan(manifest, [record]), "upstream": upstream, "consumer_version": CONSUMER_VERSION}


def run_upstream(price, *, store, assumptions, ledger, cutoff):
    """Gọi analyze thật; chỉ bắt `Refuse` đã biết (U1) tại boundary. Ngoại lệ hệ thống khác lan truyền, không nuốt thành PASS."""
    try:
        card = S.analyze(store, cutoff=cutoff, assumptions=assumptions, price=price, ledger=ledger)
    except Refuse as exc:
        return {"status": "UPSTREAM_REFUSE", "refuse_status": exc.status, "refuse_reason": exc.reason, "card": None}
    return {"status": "OK", "card": card}


def _price_dict(price):
    if isinstance(price, dict):
        return price
    return dict(S.demo_price(), value=price)


def analyze_upstream(price, *, store=None, assumptions=None, ledger=None, cutoff=S.DEMO_CUTOFF):
    """Boundary ⇒ analyze thật ⇒ replay ⇒ scan một issuer. Giá sai hình dạng/ngữ pháp/số ⇒ dòng BLOCKED, không gọi upstream.
    Ngữ pháp boundary: chuỗi thập phân chuẩn (§6); sau đó `exact` Q09 áp giới hạn độ dài/độ lớn; rồi giá > 0."""
    p = _price_dict(price)
    upstream = {"invoked": False, "card_sha256": None, "card_schema": None, "card_status": None, "replay": "NOT_RUN",
                "cutoff": cutoff}
    vdate = p.get("price_date") if isinstance(p.get("price_date"), str) else "1970-01-01"
    if set(p) != PRICE_KEYS or not isinstance(p.get("provenance"), dict):
        return _blocked(["PRICE_SHAPE_INVALID"], cutoff=cutoff, valuation_date=vdate, upstream=upstream)
    if not isinstance(p["value"], str) or not BOUNDARY_PRICE.fullmatch(p["value"]):
        # Ngữ pháp §6 kiểm TRƯỚC exact/analyze: mũ, phân số, int/Decimal/Fraction không phải chuỗi thập phân chuẩn (D5)
        return _blocked(["PRICE_INVALID:NOT_CANONICAL_DECIMAL"], cutoff=cutoff, valuation_date=vdate, upstream=upstream, price=p)
    try:
        v = exact(p["value"], "price")
    except Refuse as exc:
        return _blocked([f"PRICE_INVALID:{exc.status}"], cutoff=cutoff, valuation_date=vdate, upstream=upstream, price=p)
    if v <= 0:
        return _blocked(["PRICE_NONPOSITIVE"], cutoff=cutoff, valuation_date=vdate, upstream=upstream, price=p)
    store = store if store is not None else S.demo_store()
    assumptions = assumptions if assumptions is not None else S.demo_assumptions()
    ledger = ledger if ledger is not None else S.load_ledger()
    upstream["invoked"] = True
    run = run_upstream(p, store=store, assumptions=assumptions, ledger=ledger, cutoff=cutoff)
    if run["status"] != "OK":
        upstream.update(refuse_status=run["refuse_status"], refuse_reason=run["refuse_reason"])
        return _blocked([f"UPSTREAM_REFUSE:{run['refuse_status']}"], cutoff=cutoff, valuation_date=vdate, upstream=upstream, price=p)
    out = scan_card(run["card"], store=store, assumptions=assumptions, price=p, ledger=ledger, cutoff=cutoff)
    out["upstream"]["invoked"] = True
    return out


def demo():
    store, a, led = S.demo_store(), S.demo_assumptions(), S.load_ledger()
    return {"schema": "Q11_DEMO_v1", "consumer_version": CONSUMER_VERSION, "scanner_version": Q.SCANNER_VERSION,
            "limits": dict(Q.LIMITS), "fixture_scan": scan_fixture(), "first_mover": first_mover_worlds(),
            "e2e": {pv: analyze_upstream(pv, store=store, assumptions=a, ledger=led) for pv in E2E_PRICES}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Q11 synthetic scan (diagnostic_only; thứ tự ưu tiên nghiên cứu, không lệnh)")
    ap.add_argument("--demo", action="store_true", help="fixture A/B/C/D + tranh tiên W1–W4 + E2E SYNTH_STEEL ba giá")
    args = ap.parse_args(argv)
    if not args.demo:
        ap.error("chỉ hỗ trợ --demo (synthetic); không có chế độ dữ liệu thật")
    sys.stdout.write(json.dumps(demo(), sort_keys=True, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
