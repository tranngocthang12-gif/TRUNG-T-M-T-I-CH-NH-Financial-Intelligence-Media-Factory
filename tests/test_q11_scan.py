"""Q11 scanner thuần + tranh tiên — khóa TRƯỚC mã (lệnh C1, #148/7384117989).

Hợp đồng docs/Q11_INTEGRATION.md §2–5. Kỳ vọng từ oracle công khai tests/_q11_oracle.py (Fraction, không import mã Q11).
SYNTHETIC / TEST_FIXTURE_ONLY; hồi quy, không phải holdout; không phải bằng chứng lợi thế kinh tế.
"""
import copy
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import _q11_oracle as O                                                      # noqa: E402
from decision_support import q11_scan as Q                                   # noqa: E402

CUTOFF = "2026-07-01T09:00:00+07:00"
VDATE = "2026-06-30"
AVAIL = "2026-06-30T15:30:00+07:00"
FORBIDDEN = {"action", "buy", "sell", "quantity", "order", "trade", "position", "portfolio", "probability", "expected",
             "realized", "recommend", "recommendation", "target", "alpha"}
ALLOWED_EXACT = {"no_trade", "harmful_false_eligibility"}


def keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from keys(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from keys(v)


def P(s):
    return F(s) if "/" in str(s) else F(str(s))


def manifest(**over):
    m = {"schema": "Q11_SCAN_MANIFEST_v1", "namespace": "SYNTHETIC", "universe_id": "SYNTH_UNIVERSE_PUBLIC_ABCD",
         "issuers": list(O.UNIVERSE), "cutoff": CUTOFF, "valuation_date": VDATE, "horizon": {"years": 5, "label": "FY+5"},
         "scenarios": {s: {"label": s, "rationale": "fixture", "refutation_condition": "fixture refuted if observed otherwise"}
                       for s in O.SCENARIOS},
         "baseline_scenario": "S_BASE",
         "cost_rule": {"kind": "PROPORTIONAL_ROUND_TRIP", "unit": "FRACTION_OF_PRICE"},
         "liquidity_rule": {"adv_window_days": 20, "basis": "DECLARED_SYNTHETIC_FIXTURE"}, "max_price_age_days": 5,
         "risk_rule": {"kind": "DECLARED_SYNTHETIC_VETO_FLAG"},
         "baseline": {"version": "single-scenario-gap-minus-cost-1", "comparator": "fixed-no-priority-1"},
         "price_unit": "VND_PER_SHARE", "currency": "VND",
         "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "tests/_q11_oracle.py"}, "registered_at": "2026-06-30T08:00:00+07:00"}
    m.update(over)
    return m


def value_entry(v, **over):
    d = {"value": v if v == "UNKNOWN" else str(v), "unit": "VND_PER_SHARE", "currency": "VND", "valuation_date": VDATE,
         "available_at": AVAIL, "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:value"},
         "reverse": {"status": "UNIQUE_ROOT", "eligibility": "ALL_ROOTS_STABLE"}}
    d.update(over)
    return d


def record(issuer, values, *, cost="0.02", adv=None, risk=None, price="100", **over):
    r = {"issuer_id": issuer, "label": "TEST_FIXTURE_ONLY", "entity": issuer,
         "price": {"value": str(price) if isinstance(price, (int, F)) else price, "unit": "VND_PER_SHARE", "currency": "VND",
                   "price_date": VDATE, "available_at": AVAIL,
                   "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:price"}},
         "values": {s: value_entry(v) for s, v in zip(O.SCENARIOS, values)},
         "cost": {"value": cost, "unit": "FRACTION_OF_PRICE", "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "fixture:cost"}},
         "adv": adv or {"value": "50000000000", "unit": "VND_PER_DAY", "window_start": "2026-06-11", "window_end": VDATE,
                        "available_at": AVAIL, "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:adv"}},
         "risk": risk or {"status": "PASS", "reasons": [], "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "fixture:risk"}}}
    r.update(over)
    return r


def public_records():
    bad_adv = {"value": "50000000000", "unit": "VND_PER_DAY", "window_start": "2026-06-06", "window_end": "2026-06-25",
               "available_at": "2026-06-20T15:30:00+07:00", "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "fixture:adv"}}
    return [record("SYNTH_SCAN_A", O.PUBLIC["SYNTH_SCAN_A"]["values"]),
            record("SYNTH_SCAN_B", O.PUBLIC["SYNTH_SCAN_B"]["values"]),
            record("SYNTH_SCAN_C", O.PUBLIC["SYNTH_SCAN_C"]["values"], adv=bad_adv),
            record("SYNTH_SCAN_D", O.PUBLIC["SYNTH_SCAN_D"]["values"])]


def rows(result):
    return {r["issuer_id"]: r for r in result["rows"]}


class Invariants(unittest.TestCase):
    def assertInvariants(self, result):
        lim = result["limits"]
        self.assertEqual((lim["economic_edge"], lim["causal_attribution"], lim["market_gate"]),
                         ("NOT_VALIDATED", "NOT_IDENTIFIED", "NOT_INVOKED"))
        for k in ("real_case_authorized", "decision_authorized", "execution_available"):
            self.assertIs(lim[k], False)
        self.assertIs(lim["diagnostic_only"], True)
        bad = {k for k in keys(result) if k not in ALLOWED_EXACT and FORBIDDEN & set(k.lower().split("_"))}
        self.assertFalse(bad, bad)
        json.dumps(result, allow_nan=False)
        self.assertEqual([r["issuer_id"] for r in result["rows"]], sorted(r["issuer_id"] for r in result["rows"]))

    def refuse(self, fn, *a, status="MANIFEST_INVALID"):
        with self.assertRaises(Q.ScanInvalid) as cm:
            fn(*a)
        self.assertEqual(cm.exception.status, status)
        return cm.exception


class ManifestTests(Invariants):
    def test_valid_manifest_is_canonical(self):
        m = Q.validate_manifest(manifest())
        self.assertEqual(m["issuers"], list(O.UNIVERSE))
        self.assertEqual(m["baseline_scenario"], "S_BASE")

    def test_duplicate_or_out_of_scope_ids_invalidate_the_scan(self):
        self.refuse(Q.validate_manifest, manifest(issuers=["SYNTH_SCAN_A", "SYNTH_SCAN_A"]))
        recs = public_records() + [record("SYNTH_SCAN_A", O.PUBLIC["SYNTH_SCAN_A"]["values"])]
        self.refuse(Q.scan, manifest(), recs)
        recs = public_records() + [record("SYNTH_SCAN_E", O.PUBLIC["SYNTH_SCAN_A"]["values"])]
        self.refuse(Q.scan, manifest(), recs)

    def test_universe_size_namespace_and_schema_bounds(self):
        self.refuse(Q.validate_manifest, manifest(issuers=[]))
        self.refuse(Q.validate_manifest, manifest(issuers=list(O.UNIVERSE) + ["SYNTH_SCAN_E"]))
        self.refuse(Q.validate_manifest, manifest(namespace="REAL"))
        self.refuse(Q.validate_manifest, manifest(schema="Q11_SCAN_MANIFEST_v0"))
        self.refuse(Q.validate_manifest, manifest(issuers=["HPG"]))
        self.refuse(Q.validate_manifest, dict(manifest(), extra_field=1))

    def test_time_fields_and_baseline_scenario(self):
        self.refuse(Q.validate_manifest, manifest(cutoff="2026-07-01T09:00:00"))
        self.refuse(Q.validate_manifest, manifest(valuation_date="2026-07-02"))
        self.refuse(Q.validate_manifest, manifest(baseline_scenario="S_OTHER"))
        self.refuse(Q.validate_manifest, manifest(scenarios={}))
        self.refuse(Q.validate_manifest, manifest(registered_at="2026-07-02T09:00:00+07:00"))
        for bad in ({"kind": "FLAT_FEE", "unit": "FRACTION_OF_PRICE"}, {"kind": "PROPORTIONAL_ROUND_TRIP", "unit": "BPS"}):
            self.refuse(Q.validate_manifest, manifest(cost_rule=bad))


class PublicUniverseTests(Invariants):
    def setUp(self):
        self.result = Q.scan(manifest(), public_records())
        self.rows = rows(self.result)

    def test_statuses_scores_and_ranks_match_oracle(self):
        for iid, exp in O.PUBLIC.items():
            with self.subTest(issuer=iid):
                r = self.rows[iid]
                self.assertEqual(r["status"], exp["status"])
                self.assertEqual(None if r["score"] is None else P(r["score"]), exp["score"])
                self.assertEqual(None if r["baseline_score"] is None else P(r["baseline_score"]), exp["baseline_score"])
                self.assertEqual(r["rank"], exp["rank"])
                self.assertEqual(r["label"], "TEST_FIXTURE_ONLY")
        self.assertIn("ADV_WINDOW_INVALID", self.rows["SYNTH_SCAN_C"]["reasons"])
        self.assertIn("ADV_AVAILABLE_BEFORE_WINDOW_END", self.rows["SYNTH_SCAN_C"]["reasons"])
        self.assertEqual(self.rows["SYNTH_SCAN_D"]["reasons"], ["VALUE_UNKNOWN:S_LOW"])
        self.assertEqual(P(self.rows["SYNTH_SCAN_A"]["gaps"]["S_LOW"]), F(10, 100))
        self.assertEqual((P(self.rows["SYNTH_SCAN_A"]["gap_min"]), P(self.rows["SYNTH_SCAN_A"]["gap_max"])), (F(1, 10), F(3, 10)))
        self.assertInvariants(self.result)

    def test_coverage_counts_registered_universe(self):
        cov = self.result["coverage"]
        self.assertEqual((cov["registered"], cov["processed"], cov["coverage"]), (4, 4, "1"))
        self.assertEqual((cov["data_complete"], cov["eligible"]), (3, 2))
        self.assertEqual((cov["blocked"], cov["needs_review"], cov["no_robust_gap"], cov["research_priority"]), (1, 1, 1, 1))
        self.assertEqual([r["data_complete"] for r in self.result["rows"]], [True, True, True, False])
        self.assertEqual([r["eligible"] for r in self.result["rows"]], [True, True, False, False])

    def test_null_fields_for_blocked_and_review_rows(self):
        for iid in ("SYNTH_SCAN_C", "SYNTH_SCAN_D"):
            r = self.rows[iid]
            self.assertIsNone(r["score"])
            self.assertIsNone(r["rank"])
            self.assertIsNone(r["baseline_score"])
            self.assertIsNone(r["baseline_status"])
            self.assertIsNone(r["baseline_rank"])
        self.assertIsNone(self.rows["SYNTH_SCAN_D"]["raw_diagnostic"]["gap_min_minus_cost"])
        self.assertEqual(self.rows["SYNTH_SCAN_D"]["raw_diagnostic"]["label"], "RAW_DIAGNOSTIC_NOT_FOR_RANKING")
        self.assertIsNone(self.rows["SYNTH_SCAN_C"]["raw_diagnostic"]["gap_min_minus_cost"])     # dữ liệu sai: không tính

    def test_baseline_and_comparators_share_eligibility(self):
        cmp_ = self.result["comparison"]
        self.assertEqual(cmp_["method_priority_ids"], ["SYNTH_SCAN_A"])
        self.assertEqual(cmp_["baseline_priority_ids"], ["SYNTH_SCAN_B", "SYNTH_SCAN_A"])    # theo baseline_rank (B 23/100 > A 18/100)
        self.assertEqual(cmp_["no_priority_ids"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(cmp_["harmful_false_eligibility"], 0)
        self.assertIs(cmp_["same_sequence"], False)
        self.assertEqual(cmp_["verdict"], "ORDER_DIFFERS_NOT_EVIDENCE_OF_ADVANTAGE")
        self.assertEqual(self.rows["SYNTH_SCAN_B"]["baseline_status"], "RESEARCH_PRIORITY")
        self.assertEqual(self.rows["SYNTH_SCAN_B"]["baseline_rank"], 1)      # baseline xếp B trước A (23/100 > 18/100)
        self.assertEqual(self.rows["SYNTH_SCAN_A"]["baseline_rank"], 2)

    def test_missing_issuer_gets_blocked_row_not_dropped(self):
        result = Q.scan(manifest(), public_records()[:3])
        r = rows(result)["SYNTH_SCAN_D"]
        self.assertEqual((r["status"], r["reasons"]), ("BLOCKED", ["MISSING_RECORD"]))
        self.assertEqual((result["coverage"]["registered"], result["coverage"]["processed"]), (4, 4))
        self.assertIs(r["data_complete"], False)

    def test_input_order_permutation_gives_identical_hashes(self):
        recs = public_records()
        shuffled = [recs[2], recs[0], recs[3], recs[1]]
        a, b = Q.scan(manifest(), recs), Q.scan(manifest(), shuffled)
        self.assertEqual(a["result_sha256"], b["result_sha256"])
        self.assertEqual(a["as_of_sha256"], b["as_of_sha256"])
        self.assertEqual(a["records_sha256"], b["records_sha256"])

    def test_cost_ten_percent_gives_zero_score_and_no_priority(self):
        recs = [record("SYNTH_SCAN_A", O.PUBLIC["SYNTH_SCAN_A"]["values"], cost="0.10")]
        r = rows(Q.scan(manifest(issuers=["SYNTH_SCAN_A"]), recs))["SYNTH_SCAN_A"]
        self.assertEqual((r["status"], P(r["score"]), r["rank"]), ("NO_ROBUST_GAP", F(0), None))

    def test_tie_is_technical_and_flagged(self):
        recs = [record("SYNTH_SCAN_A", O.TIE_VALUES), record("SYNTH_SCAN_D", O.TIE_VALUES)]
        res = Q.scan(manifest(issuers=["SYNTH_SCAN_A", "SYNTH_SCAN_D"]), recs)
        a, d = rows(res)["SYNTH_SCAN_A"], rows(res)["SYNTH_SCAN_D"]
        self.assertEqual((a["rank"], d["rank"]), (1, 2))
        self.assertTrue(a["tie"] and d["tie"])
        self.assertEqual(res["comparison"]["method_priority_ids"], ["SYNTH_SCAN_A", "SYNTH_SCAN_D"])
        self.assertEqual(res["ranking_rule"], "SCORE_DESC_THEN_ISSUER_ID_TECHNICAL_TIE_NO_ECONOMIC_MEANING")

    def test_tampered_result_fails_verification(self):
        self.assertEqual(Q.verify_result(self.result)["status"], "RESULT_OK")
        bad = copy.deepcopy(self.result)
        bad["rows"][0]["score"] = "0.5"
        self.assertEqual(Q.verify_result(bad)["status"], "RESULT_HASH_MISMATCH")

    def test_future_revision_does_not_change_as_of_result(self):
        recs = public_records()
        base = Q.scan(manifest(), recs)
        rev = copy.deepcopy(recs)
        cur = rev[0]["values"]["S_BASE"]
        rev[0]["values"]["S_BASE"] = {"revisions": [cur, dict(cur, value="300", available_at="2026-07-02T09:00:00+07:00")]}
        later = Q.scan(manifest(), rev)
        self.assertEqual(later["as_of_sha256"], base["as_of_sha256"])
        self.assertEqual(P(rows(later)["SYNTH_SCAN_A"]["gaps"]["S_BASE"]), F(20, 100))
        only_future = copy.deepcopy(recs)
        only_future[0]["values"]["S_BASE"] = dict(cur, available_at="2026-07-02T09:00:00+07:00")
        r = rows(Q.scan(manifest(), only_future))["SYNTH_SCAN_A"]
        self.assertEqual((r["status"], r["reasons"]), ("BLOCKED", ["FUTURE_VALUE:S_BASE"]))

    def test_deterministic_and_inputs_not_mutated(self):
        m, recs = manifest(), public_records()
        m0, r0 = copy.deepcopy(m), copy.deepcopy(recs)
        a, b = Q.scan(m, recs), Q.scan(m, recs)
        self.assertEqual(a, b)
        self.assertEqual((m, recs), (m0, r0))


class FailClosedTests(Invariants):
    def one(self, rec, issuer="SYNTH_SCAN_A"):
        return rows(Q.scan(manifest(issuers=[issuer]), [rec]))[issuer]

    def test_identity_unit_period_mismatches_block(self):
        good = O.PUBLIC["SYNTH_SCAN_A"]["values"]
        def with_price(**over):
            rec = record("SYNTH_SCAN_A", good)
            rec["price"].update(over)
            return rec
        cases = (
            (record("SYNTH_SCAN_A", good, entity="SYNTH_OTHER"), "ENTITY_MISMATCH"),
            (with_price(currency="USD"), "UNIT_MISMATCH:price"),
            (with_price(unit="VND"), "UNIT_MISMATCH:price"),
            (with_price(price_date="2026-06-29"), "PERIOD_MISMATCH:price"),
        )
        for rec, reason in cases:
            with self.subTest(reason=reason):
                r = self.one(rec)
                self.assertEqual(r["status"], "BLOCKED")
                self.assertIn(reason, r["reasons"])
                self.assertIsNone(r["score"])
        rec = record("SYNTH_SCAN_A", good)
        rec["values"]["S_LOW"]["currency"] = "USD"
        self.assertIn("UNIT_MISMATCH:S_LOW", self.one(rec)["reasons"])
        rec = record("SYNTH_SCAN_A", good)
        rec["values"]["S_LOW"]["valuation_date"] = "2026-03-31"
        self.assertIn("PERIOD_MISMATCH:S_LOW", self.one(rec)["reasons"])

    def test_noncanonical_numbers_block(self):
        good = O.PUBLIC["SYNTH_SCAN_A"]["values"]
        for bad in ("NaN", "Infinity", 120.0, True, " 120", "1e400", "1_20", None):
            with self.subTest(bad=bad):
                rec = record("SYNTH_SCAN_A", good)
                rec["values"]["S_HIGH"]["value"] = bad
                r = self.one(rec)
                self.assertEqual(r["status"], "BLOCKED")
                self.assertTrue(any(x.startswith("VALUE_INVALID:S_HIGH") for x in r["reasons"]), r["reasons"])
        for bad in ("NaN", 100.0, False):
            with self.subTest(price=bad):
                r = self.one(record("SYNTH_SCAN_A", good, price=bad))
                self.assertEqual(r["status"], "BLOCKED")
                self.assertIn("PRICE_INVALID", r["reasons"])

    def test_price_domain_and_timing(self):
        good = O.PUBLIC["SYNTH_SCAN_A"]["values"]
        for pv in ("0", "-5"):
            r = self.one(record("SYNTH_SCAN_A", good, price=pv))
            self.assertEqual((r["status"], "PRICE_NONPOSITIVE" in r["reasons"]), ("BLOCKED", True))
        rec = record("SYNTH_SCAN_A", good)
        rec["price"]["available_at"] = "2026-07-01T09:00:01+07:00"
        self.assertIn("FUTURE_PRICE", self.one(rec)["reasons"])
        m = manifest(issuers=["SYNTH_SCAN_A"], valuation_date="2026-06-20", cutoff="2026-07-01T09:00:00+07:00")
        rec = record("SYNTH_SCAN_A", good)
        rec["price"]["price_date"] = "2026-06-20"
        rec["price"]["available_at"] = "2026-06-20T15:30:00+07:00"
        for s in rec["values"].values():
            s["valuation_date"] = "2026-06-20"
        rec["adv"].update(window_start="2026-06-01", window_end="2026-06-20", available_at="2026-06-20T15:30:00+07:00")
        r = rows(Q.scan(m, [rec]))["SYNTH_SCAN_A"]
        self.assertEqual(r["status"], "BLOCKED")
        self.assertIn("STALE_PRICE", r["reasons"])

    def test_reverse_states_split_blocked_and_review(self):
        good = O.PUBLIC["SYNTH_SCAN_A"]["values"]
        for st in ("MULTIPLE_ROOTS", "NO_ROOT_PROVEN", "ROOT_CONTINUUM", "OUTSIDE_DOMAIN", "UNSUPPORTED",
                   "INCOMPLETE_UNCERTIFIED_MODEL", "NEEDS_REVIEW", "UNKNOWN"):
            with self.subTest(status=st):
                rec = record("SYNTH_SCAN_A", good)
                rec["values"]["S_BASE"]["reverse"] = {"status": st, "eligibility": None}
                r = self.one(rec)
                self.assertEqual(r["status"], "NEEDS_REVIEW")
                self.assertIn("REVERSE_NOT_UNIQUE_OR_UNSTABLE:S_BASE", r["reasons"])
                self.assertEqual(P(r["raw_diagnostic"]["gap_min_minus_cost"]), F(8, 100))   # dữ liệu hợp lệ: raw có nhãn
                self.assertIsNone(r["score"])
        rec = record("SYNTH_SCAN_A", good)
        rec["values"]["S_BASE"]["reverse"] = {"status": "UNIQUE_ROOT", "eligibility": "ROOTS_NEED_REVIEW"}
        self.assertEqual(self.one(rec)["status"], "NEEDS_REVIEW")
        for st in ("INVALID_INPUT", "METADATA_INVALID", "PERIOD_SCOPE_MISMATCH", "AS_OF_VIOLATION", "CLAIM_NOT_ACCEPTED",
                   "BASIS_MISMATCH", "MISSING_INPUT", "INTERNAL_INCONSISTENCY", "UNIT_MISMATCH"):
            with self.subTest(status=st):
                rec = record("SYNTH_SCAN_A", good)
                rec["values"]["S_HIGH"]["reverse"] = {"status": st, "eligibility": None}
                r = self.one(rec)
                self.assertEqual(r["status"], "BLOCKED")
                self.assertIn("REVERSE_INPUT_ERROR:S_HIGH", r["reasons"])
                self.assertIsNone(r["raw_diagnostic"]["gap_min_minus_cost"])

    def test_risk_cost_adv_and_scenario_set(self):
        good = O.PUBLIC["SYNTH_SCAN_A"]["values"]
        r = self.one(record("SYNTH_SCAN_A", good, risk={"status": "VETO", "reasons": ["DRAWDOWN_LOCK"], "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "x"}}))
        self.assertEqual((r["status"], "RISK_VETO" in r["reasons"]), ("BLOCKED", True))
        r = self.one(record("SYNTH_SCAN_A", good, risk={"status": "UNKNOWN", "reasons": [], "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "x"}}))
        self.assertEqual((r["status"], r["reasons"]), ("NEEDS_REVIEW", ["RISK_UNKNOWN"]))
        r = self.one(record("SYNTH_SCAN_A", good, cost="UNKNOWN"))
        self.assertEqual((r["status"], r["reasons"]), ("NEEDS_REVIEW", ["COST_UNKNOWN"]))
        self.assertIsNone(r["raw_diagnostic"]["gap_min_minus_cost"])          # không trừ chi phí ngầm 0
        for bad in ("-0.01", "1.5", "NaN", 0.02):
            r = self.one(record("SYNTH_SCAN_A", good, cost=bad))
            self.assertEqual((r["status"], "COST_INVALID" in r["reasons"]), ("BLOCKED", True))
        r = self.one(record("SYNTH_SCAN_A", good, adv={"value": "UNKNOWN"}))
        self.assertEqual((r["status"], r["reasons"]), ("NEEDS_REVIEW", ["ADV_UNKNOWN"]))
        rec = record("SYNTH_SCAN_A", good)
        rec["adv"]["available_at"] = "2026-07-02T09:00:00+07:00"
        self.assertIn("ADV_FUTURE", self.one(rec)["reasons"])
        rec = record("SYNTH_SCAN_A", good)
        del rec["values"]["S_LOW"]
        r = self.one(rec)
        self.assertEqual((r["status"], r["reasons"]), ("BLOCKED", ["SCENARIO_OMITTED:S_LOW"]))
        rec = record("SYNTH_SCAN_A", good)
        rec["values"]["S_EXTRA"] = value_entry("200")
        self.assertIn("SCENARIO_NOT_REGISTERED:S_EXTRA", self.one(rec)["reasons"])

    def test_provenance_claims_nonpositive_values_and_boundary_block(self):
        good = O.PUBLIC["SYNTH_SCAN_A"]["values"]
        rec = record("SYNTH_SCAN_A", good)
        rec["values"]["S_BASE"]["provenance"] = {"kind": "VERIFIED", "ref": "self-declared"}
        self.assertIn("CLAIM_NOT_ACCEPTED:S_BASE", self.one(rec)["reasons"])
        rec = record("SYNTH_SCAN_A", good)
        rec["price"]["provenance"] = {"kind": "Q06_VERIFIED_REAL", "ref": "x"}
        self.assertIn("CLAIM_NOT_ACCEPTED:price", self.one(rec)["reasons"])
        r = self.one(record("SYNTH_SCAN_A", (F(120), F(0), F(130))))
        self.assertEqual((r["status"], r["reasons"]), ("NEEDS_REVIEW", ["VALUE_NONPOSITIVE:S_LOW"]))
        r = self.one(record("SYNTH_SCAN_A", good, block={"reasons": ["UPSTREAM_REFUSE:INVALID_INPUT"]}))
        self.assertEqual((r["status"], r["reasons"]), ("BLOCKED", ["UPSTREAM_REFUSE:INVALID_INPUT"]))
        rec = record("SYNTH_SCAN_A", good)
        rec["label"] = "REAL_ISSUER"
        self.assertEqual(self.one(rec)["status"], "BLOCKED")

    def test_blocked_precedes_review_precedes_score(self):
        rec = record("SYNTH_SCAN_A", O.PUBLIC["SYNTH_SCAN_D"]["values"],
                     risk={"status": "VETO", "reasons": [], "provenance": {"kind": "SYNTHETIC_ASSUMPTION", "ref": "x"}})
        r = self.one(rec)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertEqual(r["reasons"], ["RISK_VETO", "VALUE_UNKNOWN:S_LOW"])


class BaselineFairnessTests(Invariants):
    def test_good_baseline_same_order_is_no_additional_value(self):
        ids = sorted(O.GOOD_BASELINE)
        res = Q.scan(manifest(issuers=ids), [record(i, v) for i, v in O.GOOD_BASELINE.items()])
        self.assertEqual(res["comparison"]["method_priority_ids"], ["SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(res["comparison"]["baseline_priority_ids"], ["SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertIs(res["comparison"]["same_sequence"], True)
        self.assertEqual(res["comparison"]["verdict"], "NO_ADDITIONAL_VALUE_IN_FIXTURE")
        self.assertEqual(res["comparison"]["disagreements"], [])
        self.assertInvariants(res)

    def test_different_order_is_not_evidence_of_advantage(self):
        ids = sorted(O.DIFF_ORDER)
        res = Q.scan(manifest(issuers=ids), [record(i, v) for i, v in O.DIFF_ORDER.items()])
        c = res["comparison"]
        self.assertEqual(c["method_priority_ids"], ["SYNTH_SCAN_B", "SYNTH_SCAN_A"])
        self.assertEqual(c["baseline_priority_ids"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(c["verdict"], "ORDER_DIFFERS_NOT_EVIDENCE_OF_ADVANTAGE")
        self.assertEqual(c["harmful_false_eligibility"], 0)
        self.assertEqual(c["no_priority_ids"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertTrue(all(r["rank"] is not None for r in res["rows"]))
        self.assertTrue(c["note"])


class FirstMoverTests(Invariants):
    def spec(self, **over):
        s = {"world_id": "W", "unit": "VND_PER_SHARE", "news_usable_at": "2026-06-30T09:00:00+07:00",
             "early": {"decision_at": "2026-06-30T09:00:05+07:00", "fill_at": "2026-06-30T09:00:10+07:00", "fill_price": "100"},
             "late": {"decision_at": "2026-06-30T09:05:00+07:00", "fill_at": "2026-06-30T09:05:05+07:00", "fill_price": "112"},
             "exit": {"price": "110", "observed_at": "2026-07-07T15:00:00+07:00"}, "fee_round_trip": "2"}
        s.update(over)
        return s

    def test_w1_to_w4_match_oracle(self):
        worlds = {
            "W1": (self.spec(), O.W["W1_early_advantage"]),
            "W2": (self.spec(early={"decision_at": "2026-06-30T09:00:05+07:00", "fill_at": "2026-06-30T09:00:10+07:00",
                                    "fill_price": "112"}), O.W["W2_instant_absorption"]),
            "W4": (self.spec(late={"decision_at": "2026-06-30T09:05:00+07:00", "fill_at": "2026-06-30T09:05:05+07:00",
                                   "fill_price": "97"}, exit={"price": "95", "observed_at": "2026-07-07T15:00:00+07:00"}),
                   O.W["W4_false_alarm"]),
        }
        for name, (spec, w) in worlds.items():
            with self.subTest(world=name):
                out = Q.first_mover(spec)
                want = O.first_mover(**w)
                self.assertEqual(out["status"], "COMPUTED")
                self.assertEqual(P(out["policies"]["EARLY"]["net_return"]), want["early"])
                self.assertEqual(P(out["policies"]["LATE_FORCED"]["net_return"]), want["late_forced"])
                self.assertEqual(P(out["policies"]["NO_TRADE"]["net_return"]), F(0))
                self.assertEqual(P(out["delta_early_vs_late"]), want["delta_early_vs_late"])
                self.assertEqual(P(out["delta_early_vs_no_trade"]), want["delta_early_vs_no_trade"])
                self.assertEqual(out["label"], "SIMULATED_UTILITY_NOT_ALPHA")
        w2 = Q.first_mover(worlds["W2"][0])
        self.assertEqual(P(w2["delta_early_vs_late"]), F(0))
        self.assertLess(P(w2["policies"]["EARLY"]["net_return"]), 0)
        w4 = Q.first_mover(worlds["W4"][0])
        self.assertLess(P(w4["policies"]["LATE_FORCED"]["net_return"]), 0)          # late forced giữ lỗ, không max(·, 0)

    def test_w3_missing_fill_is_unknown(self):
        out = Q.first_mover(self.spec(early={"decision_at": "2026-06-30T09:00:05+07:00", "fill_at": None, "fill_price": "UNKNOWN"}))
        self.assertEqual(out["status"], "UNKNOWN_MISSING_FILL")
        self.assertIsNone(out["policies"]["EARLY"]["net_return"])
        self.assertIsNone(out["delta_early_vs_late"])
        self.assertEqual(P(out["policies"]["LATE_FORCED"]["net_return"]), F(-1, 28))

    def test_lookahead_and_bad_inputs_are_invalid(self):
        out = Q.first_mover(self.spec(early={"decision_at": "2026-06-30T08:59:59+07:00", "fill_at": "2026-06-30T09:00:10+07:00",
                                              "fill_price": "100"}))
        self.assertEqual(out["status"], "INVALID_LOOKAHEAD")
        self.assertIsNone(out["delta_early_vs_late"])
        out = Q.first_mover(self.spec(exit={"price": "110", "observed_at": "2026-06-30T09:00:00+07:00"}))
        self.assertEqual(out["status"], "INVALID_LOOKAHEAD")
        for bad in ("NaN", 110.0, True):
            self.assertEqual(Q.first_mover(self.spec(exit={"price": bad, "observed_at": "2026-07-07T15:00:00+07:00"}))["status"],
                             "INVALID_INPUT")
        self.assertEqual(Q.first_mover(self.spec(fee_round_trip="-1"))["status"], "INVALID_INPUT")

    def test_locked_sweep_includes_zero_and_negative_advantage(self):
        sw = Q.first_mover_sweep(self.spec(), fees=[str(f) for f in O.SWEEP_FEES],
                                 early_fills=[str(x) for x in O.SWEEP_EARLY_FILLS])
        want = O.sweep()
        self.assertEqual(len(sw["cells"]), 12)
        for cell in sw["cells"]:
            self.assertEqual(P(cell["delta_early_vs_late"]), want[(F(cell["fee"]), F(cell["early_fill"]))])
        self.assertEqual((sw["counts"]["positive"], sw["counts"]["zero"], sw["counts"]["negative"]), (6, 3, 3))
        self.assertEqual(sw["policy_set"], ["EARLY", "LATE_FORCED", "NO_TRADE"])
        self.assertEqual(sw["label"], "SIMULATED_UTILITY_NOT_ALPHA")
        self.assertFalse({"probability", "alpha_estimate", "backtest"} & set(keys(sw)))


# ============================================================================ C1-R1 — hồi quy công khai D1–D5
# Lệnh #148/7387228363 (vòng sửa tổng hợp duy nhất). Thêm SAU khóa lịch sử; không sửa ca nào phía trên, không đổi oracle.
# Viết và chạy đỏ trước mã sửa. Ca ghi "đối chứng dương" xanh cả trước sửa: chặn sửa quá tay làm chặn sai ca sạch.
NULL_FIELDS = ("score", "rank", "baseline_score", "baseline_status", "baseline_rank")
PROV = {"kind": "SYNTHETIC_ASSUMPTION", "ref": "fixture:r1"}
SUBS = (["x"], {"x": 1}, 1.5, None, True)
NOT_IN_LOCKED_GRAMMAR = (("cost", "provenance"), ("risk", "provenance"), ("risk", "reasons"))   # §3: cost {value, unit}, risk {status, reasons}


def leaf_paths(o, path=()):
    if path:
        yield path
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaf_paths(v, path + (k,))


def put(o, path, v):
    o = copy.deepcopy(o)
    cur = o
    for k in path[:-1]:
        cur = cur[k]
    cur[path[-1]] = v
    return o


class C1R1Base(Invariants):
    good = O.PUBLIC["SYNTH_SCAN_A"]["values"]

    def one(self, rec, issuer="SYNTH_SCAN_A", m=None):
        res = Q.scan(m or manifest(issuers=[issuer]), [rec])
        self.assertInvariants(res)
        self.assertEqual((res["coverage"]["registered"], res["coverage"]["processed"]), (1, 1))
        self.assertEqual(res["comparison"]["harmful_false_eligibility"], 0)
        return rows(res)[issuer]

    def assertFailClosed(self, r, status, *reasons):
        self.assertEqual(r["status"], status, r["reasons"])
        for x in reasons:
            self.assertIn(x, r["reasons"])
        self.assertIs(r["eligible"], False)
        for k in NULL_FIELDS:
            self.assertIsNone(r[k], k)

    def assertClean(self, r):
        self.assertEqual((r["status"], P(r["score"]), r["rank"], r["reasons"]), ("RESEARCH_PRIORITY", F(8, 100), 1, []))
        self.assertIs(r["eligible"], True)


class C1R1AdvMetadataTests(C1R1Base):
    """D1: metadata ADV kiểm độc lập với UNKNOWN; sai ⇒ BLOCKED (ưu tiên), UNKNOWN sạch ⇒ NEEDS_REVIEW, không điểm."""

    def adv_unknown(self, **over):
        rec = record("SYNTH_SCAN_A", self.good)
        rec["adv"].update(value="UNKNOWN", **over)
        return rec

    def test_d1_wrong_adv_metadata_blocks_even_when_value_unknown(self):
        cases = (({"unit": "VND"}, "UNIT_MISMATCH:adv"), ({"unit": "VND_PER_SHARE"}, "UNIT_MISMATCH:adv"),
                 ({"available_at": "2026-07-02T09:00:00+07:00"}, "ADV_FUTURE"),
                 ({"available_at": "garbage"}, "METADATA_INVALID:adv:available_at"),
                 ({"available_at": "2026-06-30T15:30:00"}, "METADATA_INVALID:adv:available_at"),
                 ({"available_at": "2026-06-29T15:30:00+07:00"}, "ADV_AVAILABLE_BEFORE_WINDOW_END"),
                 ({"window_end": "2026-06-25"}, "ADV_WINDOW_INVALID"), ({"window_start": "2026-06-12"}, "ADV_WINDOW_INVALID"),
                 ({"window_start": None}, "ADV_WINDOW_INVALID"),
                 ({"provenance": {"kind": "VERIFIED", "ref": "self-declared"}}, "CLAIM_NOT_ACCEPTED:adv"),
                 ({"provenance": {"kind": "SYNTHETIC_FIXTURE"}}, "METADATA_INVALID:adv:provenance"))
        for over, reason in cases:
            with self.subTest(over=over):
                self.assertFailClosed(self.one(self.adv_unknown(**over)), "BLOCKED", reason, "ADV_UNKNOWN")

    def test_d1_clean_unknown_adv_is_review_only(self):            # đối chứng dương
        partial = {"value": "UNKNOWN", "unit": "VND_PER_DAY", "provenance": dict(PROV)}
        for rec in (self.adv_unknown(), record("SYNTH_SCAN_A", self.good, adv={"value": "UNKNOWN"}),
                    record("SYNTH_SCAN_A", self.good, adv=partial)):
            with self.subTest(adv=rec["adv"]):
                r = self.one(rec)
                self.assertFailClosed(r, "NEEDS_REVIEW")
                self.assertEqual(r["reasons"], ["ADV_UNKNOWN"])

    def test_d1_wrong_plus_unknown_everywhere_is_blocked_with_all_reasons(self):
        rec = record("SYNTH_SCAN_A", O.PUBLIC["SYNTH_SCAN_D"]["values"], cost="UNKNOWN",
                     risk={"status": "UNKNOWN", "reasons": [], "provenance": dict(PROV)})
        rec["adv"].update(value="UNKNOWN", unit="VND")
        r = self.one(rec)
        self.assertFailClosed(r, "BLOCKED", "UNIT_MISMATCH:adv", "ADV_UNKNOWN", "VALUE_UNKNOWN:S_LOW", "COST_UNKNOWN", "RISK_UNKNOWN")
        self.assertIsNone(r["raw_diagnostic"]["gap_min_minus_cost"])

    def test_d1_universe_keeps_clean_peer_and_full_coverage(self):
        bad = record("SYNTH_SCAN_D", self.good)
        bad["adv"].update(value="UNKNOWN", available_at="2026-07-02T09:00:00+07:00")
        res = Q.scan(manifest(issuers=["SYNTH_SCAN_A", "SYNTH_SCAN_D"]), [record("SYNTH_SCAN_A", self.good), bad])
        self.assertInvariants(res)
        self.assertClean(rows(res)["SYNTH_SCAN_A"])
        self.assertFailClosed(rows(res)["SYNTH_SCAN_D"], "BLOCKED", "ADV_FUTURE")
        self.assertEqual(res["comparison"]["method_priority_ids"], ["SYNTH_SCAN_A"])
        self.assertEqual(res["comparison"]["baseline_priority_ids"], ["SYNTH_SCAN_A"])
        self.assertEqual((res["coverage"]["processed"], res["coverage"]["blocked"], res["coverage"]["eligible"]), (2, 1, 1))


class C1R1ProvenanceTests(C1R1Base):
    """D2: không xếp hạng khi thiếu tham chiếu nguồn gốc hợp lệ; quy tắc như giá/kịch bản; không gán VERIFIED."""

    def test_d2_adv_without_valid_reference_is_not_eligible(self):
        malformed = ({"kind": "SYNTHETIC_FIXTURE"}, {"kind": "SYNTHETIC_FIXTURE", "ref": ""},
                     {"kind": "SYNTHETIC_FIXTURE", "ref": " "}, {"kind": "SYNTHETIC_FIXTURE", "ref": " fixture:adv"},
                     {"kind": "SYNTHETIC_FIXTURE", "ref": ["fixture:adv"]}, {"kind": "SYNTHETIC_FIXTURE", "ref": None},
                     {"kind": "SYNTHETIC_FIXTURE", "ref": 7}, {"ref": "fixture:adv"}, {"kind": "", "ref": "fixture:adv"},
                     {"kind": ["SYNTHETIC_FIXTURE"], "ref": "fixture:adv"}, "SYNTHETIC_FIXTURE", None)
        for prov in malformed:
            with self.subTest(provenance=prov):
                rec = record("SYNTH_SCAN_A", self.good)
                rec["adv"]["provenance"] = prov
                self.assertFailClosed(self.one(rec), "BLOCKED", "METADATA_INVALID:adv:provenance")
        rec = record("SYNTH_SCAN_A", self.good)
        del rec["adv"]["provenance"]
        self.assertFailClosed(self.one(rec), "BLOCKED", "METADATA_INVALID:adv:provenance")
        for kind in ("VERIFIED", "Q06_VERIFIED_REAL", "REAL_MARKET_DATA"):
            with self.subTest(kind=kind):
                rec = record("SYNTH_SCAN_A", self.good)
                rec["adv"]["provenance"] = {"kind": kind, "ref": "self-declared"}
                r = self.one(rec)
                self.assertFailClosed(r, "BLOCKED", "CLAIM_NOT_ACCEPTED:adv")
                self.assertNotIn("VERIFIED", json.dumps(r))

    def test_d2_one_provenance_rule_for_price_values_and_adv(self):
        for prov, fmt in (({"kind": "SYNTHETIC_FIXTURE", "ref": ""}, "METADATA_INVALID:{}:provenance"),
                          ({"kind": "SYNTHETIC_FIXTURE"}, "METADATA_INVALID:{}:provenance"),
                          ({"kind": "VERIFIED", "ref": "x"}, "CLAIM_NOT_ACCEPTED:{}")):
            for name in ("price", "S_LOW", "adv"):
                with self.subTest(target=name, provenance=prov):
                    rec = record("SYNTH_SCAN_A", self.good)
                    (rec["values"][name] if name.startswith("S_") else rec[name])["provenance"] = dict(prov)
                    self.assertFailClosed(self.one(rec), "BLOCKED", fmt.format(name))

    def test_d2_valid_sources_stay_eligible(self):                  # đối chứng dương
        for kind in sorted(Q.EVIDENCE_KINDS):
            with self.subTest(kind=kind):
                rec = record("SYNTH_SCAN_A", self.good)
                rec["adv"]["provenance"] = {"kind": kind, "ref": f"src:{kind.lower()}"}
                self.assertClean(self.one(rec))


class C1R1TypeContractTests(C1R1Base):
    """D3: kiểu/định dạng issuer_id (và trường cùng nguyên nhân) kiểm trước set/membership/hash; lỗi cấu trúc ⇒ ScanInvalid."""

    def test_d3_manifest_issuer_ids_checked_before_set(self):
        for bad in (["SYNTH_SCAN_A", ["SYNTH_SCAN_B"]], [{"id": "SYNTH_SCAN_A"}], [["SYNTH_SCAN_A"]], [("SYNTH_SCAN_A",)], [1], [None],
                    [True], [1.5], ["synth_scan_a"], ["SYNTH_SCAN_A "]):
            with self.subTest(issuers=bad):
                self.refuse(Q.validate_manifest, manifest(issuers=bad))
                self.refuse(Q.scan, manifest(issuers=bad), [])

    def test_d3_record_issuer_ids_checked_before_set(self):
        for bad in (["SYNTH_SCAN_A"], {"id": "SYNTH_SCAN_A"}, ("SYNTH_SCAN_A",), 1, 1.5, None, True, "synth_scan_a", "SYNTH_SCAN_A "):
            with self.subTest(issuer_id=bad):
                rec = record("SYNTH_SCAN_A", self.good)
                rec["issuer_id"] = bad
                self.refuse(Q.scan, manifest(), [rec])
                self.refuse(Q.scan, manifest(), public_records()[1:] + [rec])
        rec = record("SYNTH_SCAN_A", self.good)
        del rec["issuer_id"]
        self.refuse(Q.scan, manifest(), [rec])
        self.assertClean(self.one(record("SYNTH_SCAN_A", self.good)))        # đối chứng dương

    def test_d3_same_cause_manifest_fields_give_scan_invalid(self):
        h, pv, sc = manifest()["horizon"], manifest()["provenance"], manifest()["scenarios"]
        for over in ({"baseline_scenario": ["S_BASE"]}, {"baseline_scenario": {"S_BASE": 1}},
                     {"horizon": dict(h, note=0.5)}, {"provenance": dict(pv, weight=1.5)},
                     {"scenarios": dict(sc, S_BASE=dict(sc["S_BASE"], prior=0.3))}, {"horizon": {**h, 1: "x"}}):
            with self.subTest(over=over):
                self.refuse(Q.scan, manifest(**over), public_records())

    def test_d3_same_cause_record_fields_fail_closed_without_python_errors(self):
        for lab in (["TEST_FIXTURE_ONLY"], {"x": 1}, 1.5):
            with self.subTest(label=lab):
                r = self.one(record("SYNTH_SCAN_A", self.good, label=lab))
                self.assertFailClosed(r, "BLOCKED", "LABEL_INVALID")
        for rev in ({"status": ["UNIQUE_ROOT"], "eligibility": "ALL_ROOTS_STABLE"}, {"status": {"s": 1}, "eligibility": "ALL_ROOTS_STABLE"},
                    {"status": 1.5, "eligibility": "ALL_ROOTS_STABLE"}, {"status": "UNIQUE_ROOT", "eligibility": 2.5}):
            with self.subTest(reverse=rev):
                rec = record("SYNTH_SCAN_A", self.good)
                rec["values"]["S_BASE"]["reverse"] = rev
                self.assertFailClosed(self.one(rec), "NEEDS_REVIEW", "REVERSE_NOT_UNIQUE_OR_UNSTABLE:S_BASE")
        r = self.one(record("SYNTH_SCAN_A", self.good, block={"reasons": 5}))
        self.assertFailClosed(r, "BLOCKED")
        r = self.one(record("SYNTH_SCAN_A", self.good, upstream={"card_sha256": 1.5, "note": [0.5]}))
        self.assertClean(r)                                                    # passthrough rác không được chấm, không làm vỡ đầu ra
        self.assertNotIn("note", r["upstream"])

    def test_d3_leaf_substitution_never_escapes_contract(self):
        m1 = manifest(issuers=["SYNTH_SCAN_A"])
        base = record("SYNTH_SCAN_A", self.good)
        for path in leaf_paths(m1):
            for s in SUBS:
                with self.subTest(manifest=path, sub=s):
                    self.refuse(Q.scan, put(m1, path, s), [base])
        for path in leaf_paths(base):
            if path[:2] in NOT_IN_LOCKED_GRAMMAR:
                continue
            for s in SUBS:
                with self.subTest(record=path, sub=s):
                    if path == ("issuer_id",):
                        self.refuse(Q.scan, m1, [put(base, path, s)])
                        continue
                    r = self.one(put(base, path, s))
                    self.assertIn(r["status"], ("BLOCKED", "NEEDS_REVIEW"))
                    self.assertFailClosed(r, r["status"])


class C1R1ObservationDateTests(C1R1Base):
    """D4: price_date là ngày quan sát; price.available_at không được ở ngày trước đó. Ngày lấy theo UTC offset của cutoff
    manifest (một quy ước công khai cho cả scan), không theo ngày UTC hay offset tự viết của từng mốc."""

    def price_at(self, av):
        rec = record("SYNTH_SCAN_A", self.good)
        rec["price"]["available_at"] = av
        return self.one(rec)

    def test_d4_price_available_before_observation_date_blocks(self):
        for av in ("2026-06-29T15:30:00+07:00", "2026-06-29T23:59:59+07:00", "2026-06-29T16:59:59Z", "2026-06-30T01:00:00+14:00",
                   "2026-06-01T09:00:00+07:00"):
            with self.subTest(available_at=av):
                self.assertFailClosed(self.price_at(av), "BLOCKED", "PRICE_AVAILABLE_BEFORE_PRICE_DATE")

    def test_d4_boundary_and_clean_times_stay_eligible(self):         # đối chứng dương
        for av in ("2026-06-30T00:00:00+07:00", "2026-06-29T17:00:00Z", "2026-06-29T17:30:00Z", "2026-06-30T03:00:00+10:00",
                   AVAIL, "2026-07-01T08:00:00+07:00", CUTOFF):
            with self.subTest(available_at=av):
                self.assertClean(self.price_at(av))

    def test_d4_same_instant_written_in_any_offset_gives_same_verdict(self):
        for group in (("2026-06-30T00:30:00+07:00", "2026-06-29T17:30:00Z", "2026-06-30T03:30:00+10:00"),
                      ("2026-06-29T18:00:00+07:00", "2026-06-29T11:00:00Z", "2026-06-30T01:00:00+14:00")):
            for field in ("price", "adv"):
                with self.subTest(field=field, instant=group[0]):
                    seen = set()
                    for av in group:
                        rec = record("SYNTH_SCAN_A", self.good)
                        rec[field]["available_at"] = av
                        r = self.one(rec)
                        seen.add((r["status"], tuple(r["reasons"])))
                    self.assertEqual(len(seen), 1, seen)

    def test_d4_adv_window_end_uses_same_observation_date(self):
        rec = record("SYNTH_SCAN_A", self.good)
        rec["adv"]["available_at"] = "2026-06-29T20:00:00Z"                    # 06-30 03:00 +07: cùng ngày cuối cửa sổ
        self.assertClean(self.one(rec))
        rec = record("SYNTH_SCAN_A", self.good)
        rec["adv"]["available_at"] = "2026-06-30T01:00:00+14:00"               # 06-29 18:00 +07: trước ngày cuối cửa sổ
        self.assertFailClosed(self.one(rec), "BLOCKED", "ADV_AVAILABLE_BEFORE_WINDOW_END")

    def test_d4_cutoff_and_stale_rules_unchanged(self):                # đối chứng dương + biên cũ
        self.assertFailClosed(self.price_at("2026-07-01T09:00:01+07:00"), "BLOCKED", "FUTURE_PRICE")

        def dated(vd, start):
            m = manifest(issuers=["SYNTH_SCAN_A"], valuation_date=vd)
            rec = record("SYNTH_SCAN_A", self.good)
            rec["price"].update(price_date=vd, available_at=f"{vd}T15:30:00+07:00")
            for s in rec["values"].values():
                s["valuation_date"] = vd
            rec["adv"].update(window_start=start, window_end=vd, available_at=f"{vd}T15:30:00+07:00")
            return self.one(rec, m=m)
        self.assertClean(dated("2026-06-26", "2026-06-07"))                    # 5 ngày = max_price_age_days
        self.assertFailClosed(dated("2026-06-25", "2026-06-06"), "BLOCKED", "STALE_PRICE")


class C1R1NumericGrammarGuardTests(C1R1Base):
    """D5 không lan sang scanner: scanner giữ ngữ pháp `exact` Q09 (phân số, mũ, Fraction) cho VPS rational thật."""

    def test_scanner_keeps_q09_exact_rational_grammar(self):           # đối chứng dương
        for vals in (("1200/10", "1100/10", "1300/10"), (F(120), F(110), F(130)), ("1.2e2", "1.1E+2", "13e1"),
                     ("120.000", "110.0", "130")):
            with self.subTest(values=vals):
                rec = record("SYNTH_SCAN_A", self.good)
                for s, v in zip(O.SCENARIOS, vals):
                    rec["values"][s]["value"] = v
                self.assertClean(self.one(rec))
        self.assertClean(self.one(record("SYNTH_SCAN_A", self.good, price="1000/10")))
        r = self.one(record("SYNTH_SCAN_A", ("120", "-0.0", "130")))
        self.assertFailClosed(r, "NEEDS_REVIEW", "VALUE_NONPOSITIVE:S_LOW")


class C1R1CoverageTests(C1R1Base):
    """Đóng đột biến sống MQ11R-07 (coverage tính theo số bản ghi): ca thiếu issuer lịch sử không khẳng định trường coverage."""

    def test_coverage_is_rows_over_registered_even_when_records_missing(self):
        for present in (3, 2, 1, 0):
            with self.subTest(records=present):
                res = Q.scan(manifest(), public_records()[:present])
                cov = res["coverage"]
                self.assertEqual((cov["registered"], cov["processed"], cov["coverage"]), (4, 4, "1"))
                self.assertEqual(cov["blocked"], sum(r["status"] == "BLOCKED" for r in res["rows"]))
                self.assertEqual(sum(r["reasons"] == ["MISSING_RECORD"] for r in res["rows"]), 4 - present)
                for r in res["rows"]:
                    if r["status"] in ("BLOCKED", "NEEDS_REVIEW"):
                        self.assertFailClosed(r, r["status"])


class C1R1FirstMoverTests(Invariants):
    """Cùng nguyên nhân D1 ở tranh tiên: fill UNKNOWN không được che lỗi thời điểm khớp đã khai."""

    def spec(self, early_fill_at, **over):
        s = {"world_id": "W", "unit": "VND_PER_SHARE", "news_usable_at": "2026-06-30T09:00:00+07:00",
             "early": {"decision_at": "2026-06-30T09:00:05+07:00", "fill_at": early_fill_at, "fill_price": "UNKNOWN"},
             "late": {"decision_at": "2026-06-30T09:05:00+07:00", "fill_at": "2026-06-30T09:05:05+07:00", "fill_price": "112"},
             "exit": {"price": "110", "observed_at": "2026-07-07T15:00:00+07:00"}, "fee_round_trip": "2"}
        s.update(over)
        return s

    def test_unknown_fill_does_not_mask_fill_time_errors(self):
        out = Q.first_mover(self.spec("garbage"))
        self.assertEqual(out["status"], "INVALID_INPUT")
        self.assertIn("early.fill_at", out["reasons"])
        for fa in ("2026-06-30T09:00:00+07:00", "2026-07-08T09:00:00+07:00"):
            with self.subTest(fill_at=fa):
                out = Q.first_mover(self.spec(fa))
                self.assertEqual(out["status"], "INVALID_LOOKAHEAD")
                self.assertIsNone(out["delta_early_vs_late"])

    def test_clean_unknown_fill_stays_unknown(self):                   # đối chứng dương
        for fa in (None, "2026-06-30T09:00:10+07:00"):
            with self.subTest(fill_at=fa):
                out = Q.first_mover(self.spec(fa))
                self.assertEqual(out["status"], "UNKNOWN_MISSING_FILL")
                self.assertEqual(P(out["policies"]["LATE_FORCED"]["net_return"]), F(-1, 28))
        s = self.spec(None)
        del s["early"]["fill_at"]
        self.assertEqual(Q.first_mover(s)["status"], "UNKNOWN_MISSING_FILL")

    def test_world_id_echo_never_breaks_output(self):
        s = self.spec("2026-06-30T09:00:10+07:00", world_id=1.5)
        s["early"]["fill_price"] = "100"
        out = Q.first_mover(s)
        self.assertEqual(out["status"], "COMPUTED")
        self.assertEqual(P(out["delta_early_vs_late"]), O.first_mover(**O.W["W1_early_advantage"])["delta_early_vs_late"])
        self.assertIsNone(out["world_id"])
        json.dumps(out, allow_nan=False)


# ============================================================================ Q11-CLOSE (#148/7390297284): canonical issuers
# Một ngoại lệ sửa hẹp: cùng TẬP issuer (chỉ khác thứ tự) phải cho cùng định danh. Hoán vị KHÔNG trộn với đổi dữ liệu;
# đổi membership/dữ liệu thật thì định danh tương ứng phải đổi. Fixture công khai ABCD, label TEST_FIXTURE_ONLY, không che
# eligibility (A RESEARCH_PRIORITY 0.08, B NO_ROBUST_GAP -0.12, C BLOCKED, D NEEDS_REVIEW).
from itertools import permutations                                           # noqa: E402

HASHES = ("records_sha256", "as_of_sha256", "manifest_sha256", "result_sha256")


class Q11CloseCanonicalTests(Invariants):
    def setUp(self):
        self.recs = public_records()
        self.base = Q.scan(manifest(), self.recs)

    def digest(self, res):
        return {k: res[k] for k in HASHES}

    def assertSameIdentity(self, res):
        self.assertInvariants(res)
        self.assertEqual(self.digest(res), self.digest(self.base))
        for part in ("rows", "comparison", "coverage", "manifest"):
            self.assertEqual(res[part], self.base[part], part)
        self.assertEqual(Q.verify_result(res)["status"], "RESULT_OK")

    def test_public_abcd_control_is_unmasked(self):                    # điều kiện tiền đề, không phải đối tượng sửa
        r = rows(self.base)
        self.assertEqual({i: (x["label"], x["status"], x["eligible"]) for i, x in r.items()},
                         {"SYNTH_SCAN_A": ("TEST_FIXTURE_ONLY", "RESEARCH_PRIORITY", True),
                          "SYNTH_SCAN_B": ("TEST_FIXTURE_ONLY", "NO_ROBUST_GAP", True),
                          "SYNTH_SCAN_C": ("TEST_FIXTURE_ONLY", "BLOCKED", False),
                          "SYNTH_SCAN_D": ("TEST_FIXTURE_ONLY", "NEEDS_REVIEW", False)})
        self.assertEqual((P(r["SYNTH_SCAN_A"]["score"]), P(r["SYNTH_SCAN_B"]["score"])), (F(8, 100), F(-12, 100)))
        self.assertEqual(self.base["comparison"]["no_priority_ids"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])

    def test_records_permutation_keeps_rows_comparison_and_four_hashes(self):
        for perm in permutations(self.recs):
            with self.subTest(records=[r["issuer_id"] for r in perm]):
                self.assertSameIdentity(Q.scan(manifest(), list(perm)))

    def test_issuers_permutation_keeps_rows_comparison_and_four_hashes(self):
        for perm in permutations(O.UNIVERSE):
            with self.subTest(issuers=perm):
                self.assertSameIdentity(Q.scan(manifest(issuers=list(perm)), self.recs))

    def test_both_permuted_keep_rows_comparison_and_four_hashes(self):
        rec_perms = list(permutations(self.recs))
        for k, perm in enumerate(permutations(O.UNIVERSE)):
            recs = list(rec_perms[(7 * k + 3) % len(rec_perms)])       # 24 cặp khác nhau, xác định
            with self.subTest(issuers=perm, records=[r["issuer_id"] for r in recs]):
                self.assertSameIdentity(Q.scan(manifest(issuers=list(perm)), recs))

    def test_validated_manifest_issuers_are_canonical_set_order(self):
        for perm in permutations(O.UNIVERSE):
            with self.subTest(issuers=perm):
                m = Q.validate_manifest(manifest(issuers=list(perm)))
                self.assertEqual(m["issuers"], sorted(O.UNIVERSE))
                self.assertEqual(Q.jsha(m), self.base["manifest_sha256"])

    def test_real_membership_change_changes_manifest_and_result_identity(self):
        three = Q.scan(manifest(issuers=["SYNTH_SCAN_C", "SYNTH_SCAN_A", "SYNTH_SCAN_B"]), self.recs[:3])
        four = Q.scan(manifest(issuers=["SYNTH_SCAN_D", "SYNTH_SCAN_C", "SYNTH_SCAN_B", "SYNTH_SCAN_A"]), self.recs[:3])
        self.assertEqual(three["records_sha256"], four["records_sha256"])          # cùng bản ghi, chỉ khác membership
        self.assertNotEqual(three["manifest_sha256"], four["manifest_sha256"])
        self.assertNotEqual(three["result_sha256"], four["result_sha256"])
        self.assertEqual((three["coverage"]["registered"], four["coverage"]["registered"]), (3, 4))
        self.assertEqual(rows(four)["SYNTH_SCAN_D"]["reasons"], ["MISSING_RECORD"])
        swapped = Q.scan(manifest(issuers=["SYNTH_SCAN_A", "SYNTH_SCAN_B", "SYNTH_SCAN_C", "SYNTH_SCAN_E"]), self.recs[:3])
        self.assertNotEqual(swapped["manifest_sha256"], four["manifest_sha256"])    # cùng cỡ, khác thành viên
        self.assertNotEqual(swapped["result_sha256"], four["result_sha256"])
        for perm in permutations(["SYNTH_SCAN_A", "SYNTH_SCAN_B", "SYNTH_SCAN_C"]):  # bất biến trong membership mới
            with self.subTest(issuers=perm):
                self.assertEqual(self.digest(Q.scan(manifest(issuers=list(perm)), self.recs[:3])), self.digest(three))

    def test_duplicate_outside_and_wrong_type_still_refused_in_any_order(self):
        for bad in (["SYNTH_SCAN_B", "SYNTH_SCAN_A", "SYNTH_SCAN_B"], ["SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_A"],
                    ["SYNTH_SCAN_B", 7], [["SYNTH_SCAN_A"], "SYNTH_SCAN_B"], ["SYNTH_SCAN_B", {"id": "SYNTH_SCAN_A"}],
                    ["SYNTH_SCAN_B", None], ["SYNTH_SCAN_B", "scan_a"], [], "SYNTH_SCAN_A"):
            with self.subTest(issuers=bad):
                self.refuse(Q.validate_manifest, manifest(issuers=bad))
                self.refuse(Q.scan, manifest(issuers=bad), self.recs)
        for perm in permutations(["SYNTH_SCAN_C", "SYNTH_SCAN_A", "SYNTH_SCAN_B"]):
            with self.subTest(outside_record_issuers=perm):
                self.refuse(Q.scan, manifest(issuers=list(perm)), self.recs)        # bản ghi D ngoài universe
        self.refuse(Q.scan, manifest(issuers=["SYNTH_SCAN_D", "SYNTH_SCAN_B", "SYNTH_SCAN_A", "SYNTH_SCAN_C"]),
                    self.recs + [copy.deepcopy(self.recs[0])])                       # bản ghi trùng id

    def test_inputs_are_not_mutated_and_output_is_not_aliased(self):
        m_in = manifest(issuers=["SYNTH_SCAN_D", "SYNTH_SCAN_B", "SYNTH_SCAN_C", "SYNTH_SCAN_A"])
        recs_in = [self.recs[3], self.recs[1], self.recs[0], self.recs[2]]
        m_copy, recs_copy = copy.deepcopy(m_in), copy.deepcopy(recs_in)
        res = Q.scan(m_in, recs_in)
        self.assertEqual((m_in, recs_in), (m_copy, recs_copy))
        self.assertEqual(m_in["issuers"], ["SYNTH_SCAN_D", "SYNTH_SCAN_B", "SYNTH_SCAN_C", "SYNTH_SCAN_A"])
        self.assertIsNot(res["manifest"]["issuers"], m_in["issuers"])
        res["manifest"]["issuers"].append("SYNTH_SCAN_Z")
        self.assertEqual(m_in, m_copy)

    def test_tamper_after_canonicalisation_still_fails_verification(self):
        res = Q.scan(manifest(issuers=["SYNTH_SCAN_C", "SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_B"]), self.recs)
        self.assertEqual(Q.verify_result(res)["status"], "RESULT_OK")
        for name, edit in (("issuers_order", lambda r: r["manifest"]["issuers"].reverse()),
                           ("issuers_member", lambda r: r["manifest"]["issuers"].pop()),
                           ("manifest_sha256", lambda r: r.__setitem__("manifest_sha256", "0" * 64)),
                           ("records_sha256", lambda r: r.__setitem__("records_sha256", "0" * 64)),
                           ("row_score", lambda r: r["rows"][0].__setitem__("score", "0.5"))):
            with self.subTest(tamper=name):
                bad = copy.deepcopy(res)
                edit(bad)
                self.assertEqual(Q.verify_result(bad)["status"], "RESULT_HASH_MISMATCH")

    def test_real_data_change_is_not_a_permutation(self):
        changed = copy.deepcopy(self.recs)
        changed[1]["values"]["S_BASE"]["value"] = str(P(changed[1]["values"]["S_BASE"]["value"]) + 1)
        res = Q.scan(manifest(issuers=["SYNTH_SCAN_B", "SYNTH_SCAN_A", "SYNTH_SCAN_D", "SYNTH_SCAN_C"]), changed)
        self.assertEqual(res["manifest_sha256"], self.base["manifest_sha256"])       # cùng tập issuer
        self.assertNotEqual(res["records_sha256"], self.base["records_sha256"])      # dữ liệu thật đổi
        self.assertNotEqual(res["as_of_sha256"], self.base["as_of_sha256"])
        self.assertNotEqual(res["result_sha256"], self.base["result_sha256"])


if __name__ == "__main__":
    unittest.main()
