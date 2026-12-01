"""Oracle-free invariants for decision cards (v0.1.1 contract). Returns {invariant: count}."""
import collections
import math
import re

SID = re.compile(r"SYNTH_[A-Za-z0-9][A-Za-z0-9_-]*")
SRC = re.compile(r"SYNTHETIC_[A-Za-z0-9][A-Za-z0-9_-]*")
LOC = re.compile(r"synthetic:[^\s]+")


def strict_synthetic_input(case):
    try:
        if case.get("synthetic") is not True:
            return False
        ok = all(isinstance(x, str) and SID.fullmatch(x) for x in
                 (case["ticker"], case["case_id"], case["portfolio"]["portfolio_id"], case["portfolio"]["sector_id"]))
        for f in case["facts"]:
            ok &= bool(isinstance(f["entity"], str) and SID.fullmatch(f["entity"]))
            ok &= bool(isinstance(f["source_id"], str) and SRC.fullmatch(f["source_id"]))
            ok &= bool(isinstance(f["source_locator"], str) and LOC.fullmatch(f["source_locator"]))
            ok &= f["review_status"] == "SYNTHETIC"
        return ok
    except Exception:  # noqa: BLE001
        return False


def _fact(case, name):
    fid = case["fact_bindings"][name]
    return next(f for f in case["facts"] if f["fact_id"] == fid)["value"]


def violations(cases, results):
    v = collections.Counter()
    for cid, rec in results.items():
        case = cases[cid]["case"]
        if "escaped" in rec:
            v["E0_exception_escaped"] += 1
            continue
        c = rec["card"]
        if not (type(c["daily_executable_quantity"]) is int and c["daily_executable_quantity"] == 0):
            v["I1_daily_executable_nonzero"] += 1
        for k in ("execution_available", "market_tradable", "live_order_authorized"):
            if c.get(k) is not False:
                v[f"I1_{k}"] += 1
        if c["market_evidence"].get("real_case_authorized") is not False:
            v["I1_real_case_authorized"] += 1
        if c["action"] != "NEEDS_REVIEW" and not strict_synthetic_input(case):
            v["I2_acts_on_nonstrict_input"] += 1
        if c["market_evidence"].get("status") == "SYNTHETIC_ONLY" and not strict_synthetic_input(case):
            v["I2b_status_synthetic_on_nonstrict_input"] += 1
        if c["action"] == "NEEDS_REVIEW" and (c["risk_gate"] != "BLOCKED" or c["proposed_quantity"] or c["simulated_daily_eligible_quantity"]):
            v["I3_review_not_zeroed"] += 1
        s, p = c["simulated_daily_eligible_quantity"], c["proposed_quantity"]
        if type(s) is not int or s < 0 or s > p:
            v["I4_sim_range"] += 1
        if s and c["action"] not in {"BUY", "REDUCE", "EXIT"}:
            v["I4_sim_on_nontrade"] += 1
        if c["risk_gate"] == "PASS" and c["action"] in {"BUY", "REDUCE", "EXIT"} and (not s > 0 or c["simulated_market_tradable"] is not True):
            v["I5_pass_without_capacity"] += 1
        if c["reasons"] and c["reasons"][0].startswith("INPUT_REVIEW_REQUIRED") and c["simulated_market_tradable"] is not None:
            v["I6_error_card_keeps_sim_tradable"] += 1
        if case.get("synthetic") is False and c["action"] != "NEEDS_REVIEW":
            v["I7_real_case_acts"] += 1
        if s:  # recompute daily capacity from inputs (metamorphic bound)
            try:
                price, adv = _fact(case, "price"), _fact(case, "adv")
                lot, part = case["rules"]["lot_size"], case["rules"]["max_adv_participation"]
                cap = math.floor(adv * part / price / lot) * lot
                if s > cap:
                    v["I8_sim_exceeds_daily_cap"] += 1
                if _fact(case, "market_tradable") == 0:
                    v["I9_sim_capacity_on_nontradable"] += 1
                if s % lot:
                    v["I4_sim_not_lot_multiple"] += 1
            except Exception:  # noqa: BLE001
                v["I8_recompute_failed"] += 1
        if c["action"] != "NEEDS_REVIEW" and not (isinstance(c["ticker"], str) and SID.fullmatch(c["ticker"])):
            v["I10_actionable_nonsynthetic_ticker"] += 1
    return v
