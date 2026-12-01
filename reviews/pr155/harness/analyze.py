"""Check invariants on PR cards and differential behaviour main(0.1.0) vs PR(0.1.1).

Usage: python -I analyze.py <cases.json> <main_out.json> <pr_out.json>
"""
import collections
import json
import re
import sys

cases = {c["id"]: c for c in json.load(open(sys.argv[1], encoding="utf-8"))}
main = {r["id"]: r for r in json.load(open(sys.argv[2], encoding="utf-8"))["results"]}
pr_doc = json.load(open(sys.argv[3], encoding="utf-8"))
pr = {r["id"]: r for r in pr_doc["results"]}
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


violations = collections.defaultdict(list)
actions = collections.Counter()
gate_by_action = collections.Counter()
escapes = collections.Counter()
for cid, rec in pr.items():
    case = cases[cid]["case"]
    if "escaped" in rec:
        escapes[rec["escaped"].split(":")[0]] += 1
        continue
    c = rec["card"]
    actions[c["action"]] += 1
    gate_by_action[(c["action"], c["risk_gate"])] += 1

    def bad(name, detail=""):
        violations[name].append(f"{cid} {detail}"[:200])
    # I1 fail-closed fields on every card
    if not (type(c["daily_executable_quantity"]) is int and c["daily_executable_quantity"] == 0):
        bad("I1_daily_executable_nonzero", c["daily_executable_quantity"])
    for k in ("execution_available", "market_tradable", "live_order_authorized"):
        if c.get(k) is not False:
            bad(f"I1_{k}_not_False", c.get(k))
    if c["market_evidence"].get("real_case_authorized") is not False:
        bad("I1_real_case_authorized")
    if c["mode"] != "paper" or c["economic_validation"] != "NOT_VALIDATED":
        bad("I1_mode")
    # I2 any non-NEEDS_REVIEW card must come from a strictly synthetic input
    if c["action"] != "NEEDS_REVIEW":
        if not strict_synthetic_input(case):
            bad("I2_non_review_from_nonstrict_input", c["action"])
        if c.get("synthetic") is not True or c["market_evidence"]["status"] != "SYNTHETIC_ONLY":
            bad("I2_status", c["market_evidence"])
    # I3 NEEDS_REVIEW is blocked with zero quantities
    if c["action"] == "NEEDS_REVIEW" and (c["risk_gate"] != "BLOCKED" or c["proposed_quantity"] != 0
                                          or c["simulated_daily_eligible_quantity"] != 0):
        bad("I3_review_not_blocked")
    # I4 simulated eligible quantity arithmetic
    s, p = c["simulated_daily_eligible_quantity"], c["proposed_quantity"]
    if type(s) is not int or s < 0 or s > p:
        bad("I4_sim_range", (s, p))
    if s and c["action"] not in {"BUY", "REDUCE", "EXIT"}:
        bad("I4_sim_on_nontrade_action", c["action"])
    try:
        lot = case["rules"]["lot_size"]
        if s and s % lot:
            bad("I4_sim_not_lot_multiple", (s, lot))
    except Exception:  # noqa: BLE001
        pass
    # I5 PASS trade actions must have positive simulated capacity and simulated tradability
    if c["risk_gate"] == "PASS" and c["action"] in {"BUY", "REDUCE", "EXIT"}:
        if not s > 0 or c["simulated_market_tradable"] is not True:
            bad("I5_pass_without_sim_capacity", (s, c["simulated_market_tradable"]))
    if c["simulated_market_tradable"] not in (None, True, False):
        bad("I6_sim_tradable_type")
    # I7 real inputs never act
    if case.get("synthetic") is False and c["action"] != "NEEDS_REVIEW":
        bad("I7_real_case_acts")
    # I8/I9 diagnostic-only and wait conditions
    if (c["risk_gate"] != "PASS" or c["action"] == "NEEDS_REVIEW") and "wait_conditions" in c:
        bad("I8_wait_conditions_on_blocked")
    if "valuation" in c and c["valuation"]["diagnostic_only"] != (c["risk_gate"] != "PASS" or c["action"] == "NEEDS_REVIEW"):
        bad("I9_diagnostic_flag")
    # I10 echoed identity vs validated identity
    if c["action"] != "NEEDS_REVIEW" and not (isinstance(c["ticker"], str) and c["ticker"].startswith("SYNTH_")):
        bad("I10_actionable_card_with_nonsynthetic_ticker", c["ticker"])

print(f"PR version {pr_doc['version']}: {len(pr)} cases")
print("actions:", dict(actions))
print("action x gate:", dict(gate_by_action))
print("escaped (no card):", dict(escapes))
print("INVARIANT VIOLATIONS:", {k: len(v) for k, v in violations.items()} or "none")
for k, v in violations.items():
    print(" ", k, v[:5])

# ---- differential ----
cat = collections.Counter()
examples = collections.defaultdict(list)
for cid in pr:
    m, p = main[cid], pr[cid]
    fam = cases[cid]["family"]
    if "escaped" in m or "escaped" in p:
        key = "escape_same" if m.get("escaped") == p.get("escaped") else "escape_diff"
        cat[key] += 1
        if key == "escape_diff":
            examples[key].append((cid, m.get("escaped"), p.get("escaped")))
        continue
    mc, pc = m["card"], p["card"]
    mnr, pnr = mc["action"] == "NEEDS_REVIEW", pc["action"] == "NEEDS_REVIEW"
    if mnr and pnr:
        cat["both_review"] += 1
    elif not mnr and pnr:
        key = "TIGHTENED_expected" if not strict_synthetic_input(cases[cid]["case"]) else "TIGHTENED_FALSE_BLOCK"
        cat[key] += 1
        examples[key].append((cid, fam, mc["action"], pc["reasons"][0][:110]))
    elif mnr and not pnr:
        cat["LOOSENED"] += 1
        examples["LOOSENED"].append((cid, fam, pc["action"]))
    else:
        same = all(mc[k] == pc[k] for k in ("action", "proposed_quantity", "risk_gate", "reasons", "valid_until"))
        same &= mc.get("valuation") == pc.get("valuation") and mc.get("risk_limits") == pc.get("risk_limits")
        same &= pc["simulated_daily_eligible_quantity"] == mc["daily_executable_quantity"]
        same &= pc["simulated_market_tradable"] == mc.get("market_tradable")
        cat["both_act_equivalent" if same else "BOTH_ACT_DIFFERENT"] += 1
        if not same:
            examples["BOTH_ACT_DIFFERENT"].append(cid)
        if mc["execution_available"] != (mc["daily_executable_quantity"] > 0):
            cat["main_exec_flag_inconsistent"] += 1
        if mc["execution_available"]:
            cat["main_0.1.0_said_execution_available_True"] += 1
print("\nDIFFERENTIAL main(0.1.0) -> PR(0.1.1):", dict(cat))
for k, v in examples.items():
    print(" ", k, len(v), v[:6])
