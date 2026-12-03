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
         "price": {"value": str(price), "unit": "VND_PER_SHARE", "currency": "VND", "price_date": VDATE, "available_at": AVAIL,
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
        self.assertEqual(cmp_["method_priority_order"], ["SYNTH_SCAN_A"])
        self.assertEqual(cmp_["baseline_priority_order"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(cmp_["no_priority_order"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(cmp_["harmful_false_eligibility"], 0)
        self.assertIs(cmp_["same_order"], False)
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
        self.assertEqual(res["comparison"]["method_priority_order"], ["SYNTH_SCAN_A", "SYNTH_SCAN_D"])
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
        cases = (
            (record("SYNTH_SCAN_A", good, entity="SYNTH_OTHER"), "ENTITY_MISMATCH"),
            (record("SYNTH_SCAN_A", good, price="100", **{"price": {"value": "100", "unit": "VND_PER_SHARE", "currency": "USD",
                                                                   "price_date": VDATE, "available_at": AVAIL,
                                                                   "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "x"}}}),
             "UNIT_MISMATCH:price"),
            (record("SYNTH_SCAN_A", good, **{"price": {"value": "100", "unit": "VND", "currency": "VND", "price_date": VDATE,
                                                      "available_at": AVAIL, "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "x"}}}),
             "UNIT_MISMATCH:price"),
            (record("SYNTH_SCAN_A", good, **{"price": {"value": "100", "unit": "VND_PER_SHARE", "currency": "VND",
                                                      "price_date": "2026-06-29", "available_at": AVAIL,
                                                      "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "x"}}}), "PERIOD_MISMATCH:price"),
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
        self.assertEqual(res["comparison"]["method_priority_order"], ["SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(res["comparison"]["baseline_priority_order"], ["SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertIs(res["comparison"]["same_order"], True)
        self.assertEqual(res["comparison"]["verdict"], "NO_ADDITIONAL_VALUE_IN_FIXTURE")
        self.assertEqual(res["comparison"]["disagreements"], [])
        self.assertInvariants(res)

    def test_different_order_is_not_evidence_of_advantage(self):
        ids = sorted(O.DIFF_ORDER)
        res = Q.scan(manifest(issuers=ids), [record(i, v) for i, v in O.DIFF_ORDER.items()])
        c = res["comparison"]
        self.assertEqual(c["method_priority_order"], ["SYNTH_SCAN_B", "SYNTH_SCAN_A"])
        self.assertEqual(c["baseline_priority_order"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
        self.assertEqual(c["verdict"], "ORDER_DIFFERS_NOT_EVIDENCE_OF_ADVANTAGE")
        self.assertEqual(c["harmful_false_eligibility"], 0)
        self.assertEqual(c["no_priority_order"], ["SYNTH_SCAN_A", "SYNTH_SCAN_B"])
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


if __name__ == "__main__":
    unittest.main()
