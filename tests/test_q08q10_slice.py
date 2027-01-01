"""Lát cắt Q06 -> Q08 -> Q09 -> Q10 (SYNTHETIC ONLY, diagnostic_only) — khóa TRƯỚC mã thực thi.

Hợp đồng: docs/Q08Q10_INTEGRATION.md. Kỳ vọng số học từ oracle độc lập `tests/_q08q10_oracle.py` (Fraction, không import
mã thực thi) và số tính tay của seed cầu thống nhất #148/7351845835. Ca dương/âm/tamper/as-of/replay. Không phải holdout.
"""
import copy
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import _q08q10_oracle as O                                                   # noqa: E402
from decision_support import macro_bridge as M                               # noqa: E402
from decision_support import q08q10_slice as S                               # noqa: E402
from decision_support import valuation_constrained as V                      # noqa: E402
from decision_support.q0607.facts_v2 import Times                            # noqa: E402
from decision_support.q0607.registry import DocMeta                          # noqa: E402
from decision_support.q0607.units import Quantity, Unit                      # noqa: E402

CUTOFF = "2026-04-15T09:00:00+07:00"
FORBIDDEN = {"mean", "average", "avg", "point", "recommend", "recommendation", "action", "buy", "sell", "target",
             "quantity", "order", "trade"}
ALLOWED_TARGET_KEYS = {"target_enterprise_value", "target_price", "implied_growth_quantity"}   # lệnh 12
Q0607_PINS = {
    "__init__.py": "d1a344b6ab6a9c1499323c7a2063872f559987983b4d3bf67537fd550e23a4a6",
    "ablation.py": "1a3709ab0c30e9ab5d534873c86e2df9f991a3d256a167bfd0c78616b308a229",
    "constraints.py": "63b78940c1b3b7fdc81936359997288ed03baa693e59c8e014ceea4ef3e4ebeb",
    "facts_v2.py": "b232f084ba24b6c745c444b339efab224e2b32bc5d952da66c125d12206febfb",
    "hypothesis.py": "8c45e0dd8b23185fd5267d58b2e7fc7cf456267232c152b257da382470613165",
    "kernel.py": "759bfeaeefc75f9f522e3daa1f91af673ddd1bd675bf39415e98421df2a7bde2",
    "paper.py": "e78d3c290c6fa194307fd70343dbc07f3aaa481bb3a498b9435cd013937c7690",
    "postmortem.py": "54053bbd799e46ff5966ab300488e8d098f8c3bb81d38b9f39877e4f51f4bd62",
    "registry.py": "d949b0a5b741f092b89db76084c189a1d22493650a540254b8503e5feece1601",
    "synth.py": "93ac37e5745f4662b7dc91beb7b1cf0e98584b529f931aa9e05d25557de9fb37",
    "units.py": "10563978677fe0e98dedbef8478c766e65aa329618959a26c65f721c37b702f5",
    "view.py": "ff49b21e54d5ca65242780c6399d4c7db2263ec6efd4101b82909acb4f09ad01",
}
# ADR-0043 (same-doc CASH_LINK maintenance): the historical V3 literal above is kept as recorded; the running tree is pinned
# by this separate map, same 12 modules, exactly one changed digest (constraints.py), the 11 others byte-identical.
Q0607_PINS_ADR0043_MAINTENANCE = {**Q0607_PINS,
                                  "constraints.py": "52dbd62b7eb59e20953e1fa8cf0ca4eee0531eb53d06f97f7d08e2f78ec843e7"}
# ADR-0046 (XREPORT identity maintenance): both maps above stay as recorded; the running tree is pinned by this third map,
# same 12 modules, exactly two digests changed against ADR-0043 (constraints.py, paper.py), the 10 others byte-identical.
Q0607_PINS_ADR0046_MAINTENANCE = {**Q0607_PINS_ADR0043_MAINTENANCE,
                                  "constraints.py": "313f8e17cd61a17bc8fc23659371cecfe02dc2f64ca5d73606e4cdf55783305d",
                                  "paper.py": "4430b3e926586fe3abd578fc27cf3a3c9d72a487f1a74d392e666200a797586a"}
Q0607_PINS_ADR0056_MAINTENANCE = {
    **Q0607_PINS_ADR0046_MAINTENANCE,
    "facts_v2.py": "980154a8de82022ee996f43a6d3dfc07ff9711ed8b892f71f10efba56e65ef77",
    "kernel.py": "417e3cd403f1162367064a226543f8cd00b72ec44ca339f6da22cc031a449896",
    "registry.py": "9bce63483d7d31b5a1d957a42e62911ebb76dbbb63e152f06fbc9513515d2438",
}
Q0607_PINS_ADR0057_MAINTENANCE = {
    **Q0607_PINS_ADR0056_MAINTENANCE,
    "kernel.py": "e8d8a5e97144622d038911a7b639c23ba9d5ec3dbec6ef048c1877f4e64b38e4",
}
Q0607_PINS_ADR0058_MAINTENANCE = {
    **Q0607_PINS_ADR0057_MAINTENANCE,
    "hypothesis.py": "997d360c1909eb1c6fcf1b68014e6cbd80d42a1dcbf33968cd6c3d60731ca26d",
    "postmortem.py": "4f4303f29c3dba4879b85c3ba800824ebd558ece52a462d9a4f9b4a260270d02",
}
# G2 (ADR-0069, receivable schedule): every map above stays as recorded; the running tree is pinned by this map,
# same 12 modules, exactly two digests changed against ADR-0058 (paper.py, postmortem.py), the 10 others byte-identical.
Q0607_PINS_ADR0069_G2 = {
    **Q0607_PINS_ADR0058_MAINTENANCE,
    "paper.py": "ed81241925ffa6344733ae79a95f3bd798640a5adab5c61fd5b688bedd169360",
    "postmortem.py": "2ee8124e87236e5e516ca10e3173c69d489e7fa1764c766b0e85d8e07fb76cd2",
}
X = O.exact_str
P = O.parse_exact


def keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from keys(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from keys(v)


_CACHE = {}


def demo_card():
    if "card" not in _CACHE:
        store = S.demo_store()
        _CACHE["card"] = S.analyze(store, cutoff=CUTOFF, assumptions=S.demo_assumptions(), price=S.demo_price(),
                                   ledger=S.load_ledger())
    return copy.deepcopy(_CACHE["card"])


def run(versions=None, docmeta=None, known=None, *, cutoff=CUTOFF, assumptions=None, price=None):
    v0, d0, k0 = S.steel_fixture()
    store = S.build_store(v0 if versions is None else versions, d0 if docmeta is None else docmeta,
                          k0 if known is None else known)
    return S.analyze(store, cutoff=cutoff, assumptions=S.demo_assumptions() if assumptions is None else assumptions,
                     price=S.demo_price() if price is None else price, ledger=S.load_ledger())


class AcceptanceSeedTests(unittest.TestCase):
    """#148/7351845835: kiểm cầu, không phải NOPAT_1."""

    def test_unified_bridge_seed(self):
        base = {"ebit": F(10000), "da": F(5000), "capex": F(9000), "delta_nwc": F(1500)}
        delta = {"ebit": F(-1000), "da": F(0), "capex": F(200), "delta_nwc": F(100)}
        out = M.period_bridge(base, delta, F(1, 5))
        self.assertEqual((out["base"]["nopat"], out["base"]["fcff"]), (F(8000), F(2500)))
        self.assertEqual((out["scenario"]["nopat"], out["scenario"]["fcff"]), (F(7200), F(1400)))
        self.assertEqual((out["delta"]["nopat"], out["delta"]["fcff"]), (F(-800), F(-1100)))
        self.assertEqual(out, O.bridge(base, delta, F(1, 5)))

    def test_missing_delta_is_not_zero(self):
        base = {"ebit": F(10000), "da": F(5000), "capex": F(9000), "delta_nwc": F(1500)}
        with self.assertRaises(V.Refuse) as cm:
            M.period_bridge(base, {"ebit": F(-1000), "capex": F(200), "delta_nwc": F(100)}, F(1, 5))
        self.assertEqual(cm.exception.status, "MISSING_INPUT")
        for bad in (float("nan"), 0.5, True, None):
            with self.subTest(bad=bad), self.assertRaises(V.Refuse) as cm:
                M.period_bridge(base, {"ebit": bad, "da": F(0), "capex": F(0), "delta_nwc": F(0)}, F(1, 5))
            self.assertIn(cm.exception.status, {"INVALID_INPUT", "MISSING_INPUT"})


class DemoCardTests(unittest.TestCase):
    def test_card_identity_and_limits(self):
        card = demo_card()
        self.assertEqual(card["schema"], "Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2")       # lệnh 12: đổi ngữ nghĩa ⇒ v2
        self.assertEqual(card["adapter_version"], "q08q10-slice-2")
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        lim = card["limits"]
        self.assertEqual((lim["economic_edge"], lim["real_case"], lim["causal_attribution"]),
                         ("NOT_VALIDATED", "REAL_CASE_PIT_ADAPTER_NOT_READY", "NOT_IDENTIFIED"))
        self.assertIs(lim["real_case_authorized"], False)
        self.assertIs(lim["decision_authorized"], False)
        self.assertIs(lim["diagnostic_only"], True)
        self.assertEqual(lim["q07_gate"], "NOT_INVOKED_UNCHANGED")
        bad = {k for k in keys(card) if k not in ALLOWED_TARGET_KEYS and FORBIDDEN & set(k.lower().split("_"))}
        self.assertFalse(bad, bad)
        json.dumps(card, allow_nan=False)

    def test_q06_facts_resolved_as_of_with_lineage_and_no_trust_upgrade(self):
        card = demo_card()
        facts = card["q06"]["facts"]
        self.assertEqual(set(facts), set(O.FACTS) | {"interest_expense"})
        for name, f in facts.items():
            with self.subTest(name=name):
                self.assertEqual(f["resolution"], "RESOLVED")
                self.assertRegex(f["version_id"], r"^[0-9a-f]{64}$")
                self.assertRegex(f["doc_sha256"], r"^[0-9a-f]{64}$")
                self.assertLessEqual(V_ts(f["available_at"]), V_ts(CUTOFF))
                self.assertLessEqual(V_ts(f["recorded_at"]), V_ts(CUTOFF))
                self.assertEqual(f["key"][0], "SYNTHETIC")
                self.assertEqual(f["key"][1], "SYNTH_STEEL")
                self.assertEqual(f["evidence_label"], "SYNTHETIC_UNVERIFIED")
                self.assertFalse(any(str(s).startswith("VERIFIED") for s in f["evidence_status"].values()))
                if name in O.FACTS:
                    self.assertEqual(P(f["value"]), O.FACTS[name])

    def test_base_bridge_matches_oracle_and_names_formulas(self):
        card = demo_card()
        base = card["q08"]["base_bridge"]
        want = O.base_bridge()
        for k in ("ebit", "nopat", "da", "capex", "delta_nwc", "fcff", "net_reinvestment"):
            self.assertEqual(P(base[k]), want[k], k)
        d = card["q06"]["derived"]
        for k in ("ebit", "capex", "delta_nwc", "gross_debt", "diluted_shares", "nwc_ratio", "domestic_allocation"):
            self.assertTrue(d[k]["formula"] and d[k]["inputs"], k)
        self.assertEqual(P(d["nwc_ratio"]["value"]), O.nwc_ratio())
        self.assertNotIn("fcff_proxy", json.dumps(card))                  # không đổi tên proxy V3 thành FCFF

    def test_q08_periodized_deltas_match_oracle(self):
        card = demo_card()
        for sid in O.SCENARIOS:
            sc = card["q08"]["scenarios"][sid]
            self.assertEqual(sc["status"], "OK")
            want = O.scenario_periods(sid)
            for per in O.PERIODS:
                with self.subTest(sid=sid, per=per):
                    got = sc["periods"][per]
                    for part, v in want[per]["contributions"].items():
                        self.assertEqual(got["contributions"][part], X(v), part)
                    self.assertEqual(sum(P(v) for v in got["contributions"].values()), P(got["bridge"]["delta"]["ebit"]))
                    for level in ("base", "delta", "scenario"):
                        for k, v in want[per]["bridge"][level].items():
                            self.assertEqual(got["bridge"][level][k], X(v), (level, k))
                    self.assertEqual(got["delta_revenue"], X(want[per]["delta_revenue"]))
                    self.assertEqual(got["bridge"]["level_basis"], "FY2025_STRUCTURE_HELD")

    def test_competing_mechanisms_give_opposite_signs_conditionally(self):
        card = demo_card()
        s1 = P(card["q08"]["scenarios"]["S1_IMPORT_PARITY"]["periods"]["FY2027"]["bridge"]["delta"]["ebit"])
        s2 = P(card["q08"]["scenarios"]["S2_DOMESTIC_COMPETITION"]["periods"]["FY2027"]["bridge"]["delta"]["ebit"])
        self.assertEqual((s1, s2), (F("458.475"), F("-912.3")))
        self.assertGreater(s1, 0)
        self.assertLess(s2, 0)
        s1p = card["q08"]["scenarios"]["S1_IMPORT_PARITY"]["periods"]
        self.assertEqual(s1p["FY2026"]["contributions"]["commercial_pass_through"], "0")       # trễ 1 kỳ
        self.assertEqual(s1p["FY2026"]["contributions"]["hedge_settlement"], "600")            # phòng hộ chỉ FY2026
        self.assertEqual(s1p["FY2027"]["contributions"]["hedge_settlement"], "0")
        self.assertEqual(card["q08"]["causal_status"], "CONDITIONAL_SCENARIO_NOT_CAUSAL")
        for sid in ("S1_IMPORT_PARITY", "S2_DOMESTIC_COMPETITION"):
            self.assertTrue(card["q08"]["scenarios"][sid]["refutation_conditions"])

    def test_interest_is_separate_from_fcff_and_wacc(self):
        card = demo_card()
        sched = card["q08"]["interest_schedule"]
        for per, rows in O.interest_schedule().items():
            for k, v in rows.items():
                self.assertEqual(sched["periods"][per][k], X(v), (per, k))
        self.assertIs(sched["included_in_fcff"], False)
        self.assertEqual(sched["wacc_link"], "NONE_WACC_IS_SEPARATE_SCENARIO_ASSUMPTION")
        a = S.demo_assumptions()
        a["A_RATE_SHOCK"]["value"] = "0"
        card0 = run(assumptions=a)
        for sid in O.SCENARIOS:
            for per in O.PERIODS:
                self.assertEqual(card0["q08"]["scenarios"][sid]["periods"][per]["bridge"]["delta"]["fcff"],
                                 card["q08"]["scenarios"][sid]["periods"][per]["bridge"]["delta"]["fcff"])
        self.assertEqual(card0["q08"]["interest_schedule"]["periods"]["FY2027"]["delta"], "0")

    def test_periodized_propagate_baseline_comparison(self):
        card = demo_card()
        comp = card["q08"]["propagate_comparison"]
        self.assertEqual(comp["baseline_function"], "decision_support.scenarios.propagate")
        for sid in ("S1_IMPORT_PARITY", "S2_DOMESTIC_COMPETITION"):
            for per in O.PERIODS:
                row = comp["scenarios"][sid][per]
                first, inter = P(row["linear_terms_exact"]), P(row["interaction_exact"])
                self.assertEqual(first + inter, P(card["q08"]["scenarios"][sid]["periods"][per]["bridge"]["delta"]["ebit"]))
                self.assertLessEqual(abs(F(row["propagate_delta_ebit"]) - first), F(1, 10 ** 6))
                self.assertEqual(row["horizon_days"], {"FY2026": 365, "FY2027": 730}[per])
        self.assertTrue(comp["value_added_note"])

    def test_q09_uses_q06_and_q08_through_nopat1(self):
        card = demo_card()
        q9 = card["q09"]
        for sid in O.SCENARIOS:
            sc = q9["scenarios"][sid]
            with self.subTest(sid=sid):
                self.assertEqual(sc["nopat_next"]["value"], X(O.nopat_next(sid)))
                self.assertEqual(sc["nopat_next"]["provenance"]["kind"], "DERIVED_FROM_BRIDGE")
                self.assertEqual(sc["forward"]["status"], "OK")
                self.assertEqual(P(sc["forward"]["enterprise_value"]), O.ev_two_stage(O.nopat_next(sid), O.G_FWD)[0])
                self.assertEqual(P(sc["reconciliation"]["reconciliation_enterprise_value"]), O.reconciliation(sid))
                self.assertEqual(sc["reconciliation"]["role"], "RECONCILIATION_ONLY_NOT_ADDED")
                rv = sc["reverse"]
                self.assertEqual(rv["status"], "UNIQUE_ROOT")
                want = O.roots_by_scan(lambda g: O.ev_two_stage(O.nopat_next(sid), g)[0] - O.target_ev(),
                                       *O.REVERSE_DOMAIN, steps=200)
                self.assertLessEqual(abs(P(rv["roots"][0]["g_mid"]) - want[0]), F(1, 10 ** 12))
                self.assertEqual(P(rv["target_enterprise_value"]), O.target_ev())
        self.assertNotEqual(q9["scenarios"]["S1_IMPORT_PARITY"]["forward"]["enterprise_value"],
                            q9["scenarios"]["S1_IMPORT_PARITY"]["reconciliation"]["reconciliation_enterprise_value"])
        self.assertEqual(q9["primary_method"], "Q09_TWO_STAGE_LEAD_FROM_Q08_NOPAT1")
        self.assertEqual(q9["interpretation_guard"], "NO_ROOT_AVERAGING_ROOTS_ARE_NOT_MARKET_BELIEF")

    def test_sensitivity_region_not_a_single_answer(self):
        card = demo_card()
        grid = card["q09"]["sensitivity"]
        self.assertEqual(len(grid["cells"]), 3 * 3 * 3)
        for cell in grid["cells"]:
            self.assertIn(cell["status"], {"UNIQUE_ROOT", "MULTIPLE_ROOTS", "NO_ROOT_PROVEN", "ROOT_CONTINUUM",
                                           "NEEDS_REVIEW", "OUTSIDE_DOMAIN"})
            self.assertLessEqual(P(cell["domain"][1]), P(cell["roic_new"]))      # miền tự tài trợ khai báo
        self.assertEqual(grid["rule"], "DOMAIN_G_HI_CAPPED_AT_ROIC_NEW_DECLARED_MODEL_DOMAIN")

    def test_q10_three_lessons_used_without_promotion(self):
        card = demo_card()
        q10 = card["q10"]
        self.assertRegex(q10["ledger_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(q10["ledger_sha256"], hashlib.sha256(
            (ROOT / "library/kinh_nghiem/SO_KINH_NGHIEM.md").read_bytes()).hexdigest())
        les = q10["lessons"]
        self.assertEqual(set(les), {"BH-21", "BH-25", "BH-48"})
        self.assertEqual(les["BH-21"]["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(les["BH-25"]["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(les["BH-25"]["base_rate"], "UNKNOWN")
        self.assertIs(les["BH-25"]["prior_created"], False)
        self.assertEqual(les["BH-48"]["status"], "APPLICABLE_FOR_RESEARCH")
        for lid, row in les.items():
            with self.subTest(lid=lid):
                self.assertEqual(row["source_tier"], "NHỚ")
                self.assertEqual(row["attribution_status"], "UNVERIFIED")
                self.assertEqual(row["profitability_status"], "UNTESTED")
                self.assertEqual(row["probability_adjustment"], "NONE")
                self.assertEqual(row["decision_effect"], "NONE")
                self.assertTrue(row["falsifiable_question"] and row["effect_on_analysis"] and row["conditions"])
        self.assertEqual(q10["completeness"], "PARTIAL_3_LESSONS_NOT_Q10_COMPLETE")

    def test_q0607_tree_untouched_and_pinned_in_trace(self):
        here = ROOT / "decision_support/q0607"
        pins = Q0607_PINS_ADR0046_MAINTENANCE              # ADR-0046: running tree; ADR-0043 map and V3 literal kept as recorded
        self.assertEqual(set(pins), set(Q0607_PINS))
        self.assertEqual(set(Q0607_PINS_ADR0043_MAINTENANCE), set(Q0607_PINS))
        self.assertEqual({n for n in Q0607_PINS_ADR0043_MAINTENANCE if Q0607_PINS_ADR0043_MAINTENANCE[n] != Q0607_PINS[n]},
                         {"constraints.py"})
        self.assertEqual({n for n in pins if pins[n] != Q0607_PINS_ADR0043_MAINTENANCE[n]}, {"constraints.py", "paper.py"})
        pins = Q0607_PINS_ADR0056_MAINTENANCE
        self.assertEqual(set(pins), set(Q0607_PINS))
        self.assertEqual({n for n in pins if pins[n] != Q0607_PINS_ADR0046_MAINTENANCE[n]},
                         {"facts_v2.py", "kernel.py", "registry.py"})
        pins = Q0607_PINS_ADR0057_MAINTENANCE
        self.assertEqual(set(pins), set(Q0607_PINS))
        self.assertEqual({n for n in pins if pins[n] != Q0607_PINS_ADR0056_MAINTENANCE[n]}, {"kernel.py"})
        pins = Q0607_PINS_ADR0058_MAINTENANCE
        self.assertEqual(set(pins), set(Q0607_PINS))
        self.assertEqual({n for n in pins if pins[n] != Q0607_PINS_ADR0057_MAINTENANCE[n]},
                         {"hypothesis.py", "postmortem.py"})
        pins = Q0607_PINS_ADR0069_G2
        self.assertEqual(set(pins), set(Q0607_PINS))
        self.assertEqual({n for n in pins if pins[n] != Q0607_PINS_ADR0058_MAINTENANCE[n]}, {"paper.py", "postmortem.py"})
        self.assertEqual({p.name for p in here.glob("*.py")}, set(Q0607_PINS))
        for name, digest in pins.items():
            self.assertEqual(hashlib.sha256((here / name).read_bytes()).hexdigest(), digest, name)
        self.assertEqual(demo_card()["trace"]["code_pins"]["q0607"], pins)


def V_ts(value):
    from decision_support.q0607.facts_v2 import ts
    return ts(value)


class GateTests(unittest.TestCase):
    """Cổng Q06/as-of/đơn vị/miền: fail closed, không tính Q08/Q09 khi thiếu điều kiện."""

    def assertBlocked(self, card, token):
        self.assertEqual(card["status"], "BLOCKED")
        self.assertTrue(any(token in r for r in card["blocked_reasons"]), card["blocked_reasons"])
        self.assertNotIn("q09", card)
        self.assertIs(card["limits"]["decision_authorized"], False)

    def test_missing_fact(self):
        v, d, k = S.steel_fixture()
        del v["import_cost_usd"]
        self.assertBlocked(run(v, d, k), "NOT_AVAILABLE:import_cost_usd")

    def test_stale_cutoff_does_not_fall_back(self):
        self.assertBlocked(run(cutoff="2026-03-01T09:00:00+07:00"), "NOT_AVAILABLE:")

    def test_ambiguous_observation(self):
        v, d, k = S.steel_fixture()
        orig = v["import_cost"]
        doc = hashlib.sha256(b"SYNTHETIC_STEEL_PRESS_2026").hexdigest()
        t = Times("2026-04-01T09:00:00+07:00", "2026-04-01T10:00:00+07:00", "2026-04-01T11:00:00+07:00",
                  "2026-04-01T11:05:00+07:00")
        v["import_cost_press"] = replace(orig, quantity=Quantity(Decimal(31000), orig.quantity.unit),
                                         locator=replace(orig.locator, doc_sha256=doc), times=t,
                                         source_doc_id="SYNTHETIC_STEEL_PRESS_2026")
        self.assertBlocked(run(v, d, k), "AMBIGUOUS:import_cost")

    def test_unit_and_currency_mismatch(self):
        v, d, k = S.steel_fixture()
        f = v["revenue_export_usd"]
        v["revenue_export_usd"] = replace(f, quantity=Quantity(f.quantity.value, Unit("money", "VND", 6)))
        self.assertBlocked(run(v, d, k), "UNIT_MISMATCH:revenue_export_usd")

    def test_exposure_inconsistent_with_declared_fx(self):
        v, d, k = S.steel_fixture()
        f = v["revenue_export_usd"]
        v["revenue_export_usd"] = replace(f, quantity=Quantity(Decimal(700), f.quantity.unit))
        self.assertBlocked(run(v, d, k), "EXPOSURE_INCONSISTENT")

    def test_segment_sum_mismatch(self):
        v, d, k = S.steel_fixture()
        f = v["revenue_domestic"]
        v["revenue_domestic"] = replace(f, quantity=Quantity(Decimal(41000), f.quantity.unit))
        self.assertBlocked(run(v, d, k), "SEGMENT_SUM_MISMATCH")

    def test_period_basis_mismatch(self):
        v, d, k = S.steel_fixture()
        f = v["revenue_export_usd"]
        from decision_support.q0607.facts_v2 import Period
        v["revenue_export_usd"] = replace(f, period=Period("2025-10-01", "2025-12-31", "Q"))
        self.assertBlocked(run(v, d, k), "NOT_AVAILABLE:revenue_export_usd")

    def test_future_price_and_future_assumption_dates(self):
        p = S.demo_price()
        p["available_at"] = "2026-04-16T09:00:00+07:00"
        self.assertBlocked(run(price=p), "AS_OF_VIOLATION")

    def test_macro_inputs_must_be_assumptions_bh48(self):
        a = S.demo_assumptions()
        a["A_FX_SHOCK"]["kind"] = "Q06_RESOLVED_SYNTHETIC"
        self.assertBlocked(run(assumptions=a), "MACRO_INPUT_NOT_ASSUMPTION:A_FX_SHOCK")
        a = S.demo_assumptions()
        a["A_RATE_SHOCK"]["kind"] = "FORECAST"
        self.assertBlocked(run(assumptions=a), "MACRO_INPUT_NOT_ASSUMPTION:A_RATE_SHOCK")

    def test_nonfinite_assumptions_are_structured(self):
        for bad in ("NaN", "Infinity", 0.1, True, "1e400"):
            a = S.demo_assumptions()
            a["A_FX_SHOCK"]["value"] = bad
            with self.subTest(bad=bad):
                self.assertBlocked(run(assumptions=a), "INVALID_INPUT:A_FX_SHOCK")

    def test_missing_elasticity_is_unknown_not_zero(self):
        a = S.demo_assumptions()
        del a["scenarios"]["S2_DOMESTIC_COMPETITION"]["demand_elasticity"]
        card = run(assumptions=a)
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        s2 = card["q08"]["scenarios"]["S2_DOMESTIC_COMPETITION"]
        self.assertEqual(s2["status"], "UNKNOWN")
        self.assertEqual(s2["missing"], ["demand_elasticity"])
        self.assertNotIn("periods", s2)
        self.assertEqual(card["q09"]["scenarios"]["S2_DOMESTIC_COMPETITION"]["status"], "NOT_COMPUTED_Q08_UNKNOWN")
        self.assertEqual(card["q09"]["scenarios"]["S1_IMPORT_PARITY"]["forward"]["status"], "OK")
        a = S.demo_assumptions()
        a["scenarios"]["S2_DOMESTIC_COMPETITION"]["demand_elasticity"]["value"] = "0"     # 0 khai rõ là hợp lệ
        card = run(assumptions=a)
        self.assertEqual(card["q08"]["scenarios"]["S2_DOMESTIC_COMPETITION"]["status"], "OK")
        self.assertEqual(card["q08"]["scenarios"]["S2_DOMESTIC_COMPETITION"]["periods"]["FY2026"]["contributions"]
                         ["demand_volume"], "0")

    def test_zero_shock_gives_exact_zero_deltas(self):
        a = S.demo_assumptions()
        a["A_FX_SHOCK"]["value"] = "0"
        a["A_RATE_SHOCK"]["value"] = "0"
        card = run(assumptions=a)
        base = card["q09"]["scenarios"]["BASELINE"]["nopat_next"]["value"]
        for sid in O.SCENARIOS:
            for per in O.PERIODS:
                self.assertTrue(all(v == "0" for v in card["q08"]["scenarios"][sid]["periods"][per]["bridge"]["delta"].values()))
            self.assertEqual(card["q09"]["scenarios"][sid]["nopat_next"]["value"], base)


class ReplayAndAsOfTests(unittest.TestCase):
    def test_deterministic_and_read_only(self):
        store = S.demo_store()
        a, p, led = S.demo_assumptions(), S.demo_price(), S.load_ledger()
        a0, p0 = copy.deepcopy(a), copy.deepcopy(p)
        n, head = len(store.log), store.chain_head()
        c1 = S.analyze(store, cutoff=CUTOFF, assumptions=a, price=p, ledger=led)
        c2 = S.analyze(store, cutoff=CUTOFF, assumptions=a, price=p, ledger=led)
        self.assertEqual(c1, c2)
        self.assertEqual((len(store.log), store.chain_head()), (n, head))
        self.assertEqual((a, p), (a0, p0))
        self.assertRegex(c1["card_sha256"], r"^[0-9a-f]{64}$")

    def test_replay_match_and_tamper(self):
        store = S.demo_store()
        kw = dict(assumptions=S.demo_assumptions(), price=S.demo_price(), ledger=S.load_ledger())
        card = S.analyze(store, cutoff=CUTOFF, **kw)
        self.assertEqual(S.replay(card, store, **kw)["status"], "REPLAY_MATCH")
        bad = copy.deepcopy(card)
        bad["q08"]["scenarios"]["S1_IMPORT_PARITY"]["periods"]["FY2026"]["bridge"]["delta"]["ebit"] = "-1"
        self.assertEqual(S.replay(bad, store, **kw)["status"], "CARD_HASH_MISMATCH")
        a = S.demo_assumptions()
        a["A_RHO"]["value"] = "0.13"
        self.assertEqual(S.replay(card, store, **dict(kw, assumptions=a))["status"], "INPUT_PIN_MISMATCH")

    def test_future_restatement_does_not_change_as_of_card(self):
        v, d, k = S.steel_fixture()
        orig = v["import_cost"]
        doc = hashlib.sha256(b"SYNTHETIC_STEEL_FY2025_RESTATED").hexdigest()
        t = Times("2026-06-28T09:00:00+07:00", "2026-06-30T08:00:00+07:00", "2026-06-30T10:00:00+07:00",
                  "2026-06-30T10:05:00+07:00")
        restated = replace(orig, quantity=Quantity(Decimal(30500), orig.quantity.unit),
                           locator=replace(orig.locator, doc_sha256=doc), times=t,
                           source_doc_id="SYNTHETIC_STEEL_FY2025_RESTATED", relation="RESTATEMENT",
                           relates_to=orig.version_id)
        d2 = list(d) + [DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX", amends=d[0].doc_sha256)]
        k2 = dict(k, **{doc: t.recorded_at})
        before = run()
        v2 = dict(v, import_cost_restated=restated)
        after_same_cutoff = run(v2, d2, k2)
        self.assertEqual(after_same_cutoff["card_sha256"], before["card_sha256"])
        later = run(v2, d2, k2, cutoff="2026-07-01T09:00:00+07:00",
                    price=dict(S.demo_price(), price_date="2026-06-30", available_at="2026-06-30T15:30:00+07:00"))
        self.assertEqual(later["status"], "BLOCKED")          # trị mới phá đối chiếu tỷ giá ngầm định khai báo
        self.assertTrue(any("EXPOSURE_INCONSISTENT" in r for r in later["blocked_reasons"]))
        self.assertEqual(later["q06"]["facts"]["import_cost"]["value"], "30500")
        self.assertEqual(later["q06"]["facts"]["import_cost"]["version_id"], restated.version_id)


class BaselineMainComparisonTests(unittest.TestCase):
    """Bổ sung SAU khóa (công khai, không thuộc bộ ca khóa trước mã): baseline main thật trên cùng input."""

    def test_baseline_main_is_unchanged_main_function_on_same_inputs(self):
        from decision_support.valuation import implied_growth
        b = demo_card()["q09"]["baseline_main"]
        self.assertEqual(b["status"], "COMPUTED")
        want = implied_growth(12800.0, base_fcff=2500.0, years=5, discount_rate=0.10, terminal_growth=0.03,
                              net_debt=20000.0, shares=6.15)
        self.assertEqual((b["implied_growth_status"], b["implied_fcff_growth"]), (want["status"], want["growth"]))
        self.assertEqual(P(b["base_fcff_fy2025"]), F(2500))
        # lệnh 12 (E163-2): g của FCFF không suy ra RR bắt buộc; ánh xạ chỉ là phản thực tế có điều kiện
        self.assertEqual(b["counterfactual_mapping"]["label"], "COUNTERFACTUAL_ONLY_NOT_A_REQUIREMENT")
        self.assertIn("không kết luận", b["reading"])


# ----------------------------------------------------------------------------- M1 (08/12/2026): bảo trì Q08–Q09
# 14 ca và kỳ vọng chép nguyên từ khóa công khai độc lập GROK_Q08_NATIVE_MAINTENANCE_PRECODE_20261208 (ZIP SHA-256
# 512323829e332eb3e4313a625a3d4f4864837c92afd33c19b45221948d664b73: probes/test_q08q09_lock.py,
# probes/independent_expected.py; #148/7515087204, #7515572704). Không suy lại kỳ vọng từ mã đã sửa. Trên base e035def
# và CPython 3.12.3: 8 xanh, 6 đỏ (KeyError 'reinvestment_rate' tại dòng 533; ngày không chính tắc lọt cổng giá).
M1_RR_STATUS = "UNDEFINED_NONPOSITIVE_NOPAT"
M1_Q09_UNSUPPORTED = {"status": "UNSUPPORTED", "reason": "NOPAT kỳ gốc không dương: ngoài miền value-driver"}
M1_FCFF_FLAG = "BASE_FCFF_NONPOSITIVE: dcf() của main không nhận; mô hình ràng buộc dùng NOPAT/ROIC"
M1_MALFORMED = {"status": "BLOCKED", "blocked_reasons": ["METADATA_INVALID:price"], "stub": None, "q08": False,
                "q09": False}
M1_ASOF = {"status": "BLOCKED", "blocked_reasons": ["AS_OF_VIOLATION:price_date"], "stub": None, "q08": False,
           "q09": False}
M1_CONCEALED = {"status": "BLOCKED", "blocked_reasons": ["METADATA_INVALID:price", "MISSING_INPUT:A_WACC"], "stub": None,
                "q08": False, "q09": False}
M1_LIMITS = {"economic_edge": "NOT_VALIDATED", "real_case_authorized": False,
             "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY", "decision_authorized": False, "diagnostic_only": True,
             "causal_attribution": "NOT_IDENTIFIED", "ledger_written": False}


def m1_store_opex(value):
    v, d, k = S.steel_fixture()
    f = v["other_cash_opex"]
    v["other_cash_opex"] = replace(f, quantity=Quantity(Decimal(str(value)), f.quantity.unit))
    return S.build_store(v, d, k)


def m1_price(price_date, available_at="2026-04-14T15:30:00+07:00"):
    p = S.demo_price()
    p.update(price_date=price_date, available_at=available_at)
    return p


def m1_gate(card):
    return {"status": card.get("status"), "blocked_reasons": card.get("blocked_reasons"),
            "stub": (card.get("as_of") or {}).get("stub_days_not_modeled"), "q08": "q08" in card, "q09": "q09" in card}


class M1MaintenanceLockTests(unittest.TestCase):
    """RR không xác định khi NOPAT <= 0 (null + đúng một trường trạng thái), ngày giá chính tắc ở cổng giá, lý do ghép,
    ưu tiên miền Q08 có sẵn. Giữ schema v2 / adapter q08q10-slice-2 và thẻ lãi."""

    def card(self, store, assumptions=None, price=None):
        a = S.demo_assumptions() if assumptions is None else assumptions
        p = S.demo_price() if price is None else price
        a0, p0, head = copy.deepcopy(a), copy.deepcopy(p), store.head_at(CUTOFF)
        card = S.analyze(store, cutoff=CUTOFF, assumptions=a, price=p, ledger=S.load_ledger())
        self.assertEqual((a, p, store.head_at(CUTOFF)), (a0, p0, head))                  # read-only
        self.assertFalse({k for k in keys(card) if k not in ALLOWED_TARGET_KEYS and FORBIDDEN & set(k.lower().split("_"))})
        self.assertEqual((card["schema"], card["adapter_version"]), ("Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2", "q08q10-slice-2"))
        for k, v in M1_LIMITS.items():
            self.assertEqual(card["limits"][k], v, k)
        return card

    def assert_profit(self, card, stub):
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(card["as_of"]["stub_days_not_modeled"], stub)
        bb = card["q08"]["base_bridge"]
        self.assertEqual((bb["ebit"], bb["nopat"], bb["net_reinvestment"], bb["fcff"]), ("10000", "8000", "5500", "2500"))
        self.assertEqual(P(bb["reinvestment_rate"]), F(11, 16))
        self.assertEqual(bb["reinvestment_rate"], "0.6875")                                # serializer không đổi
        self.assertNotIn("reinvestment_rate_status", bb)
        self.assertEqual(bb["flags"], [])
        for sid in S.SCENARIO_IDS:
            self.assertEqual(card["q09"]["scenarios"][sid]["status"], "COMPUTED")
            self.assertIn("forward", card["q09"]["scenarios"][sid])
        self.assertEqual(card["q09"]["baseline_main"]["status"], "COMPUTED")

    def assert_nonpositive_nopat(self, opex, ebit, nopat, fcff):
        card = self.card(m1_store_opex(opex))
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        bb = card["q08"]["base_bridge"]
        self.assertEqual((bb["ebit"], bb["nopat"], bb["net_reinvestment"], bb["fcff"]), (ebit, nopat, "5500", fcff))
        self.assertIsNone(bb["reinvestment_rate"])                                         # không 0, không chia
        self.assertEqual(bb["reinvestment_rate_status"], M1_RR_STATUS)
        self.assertEqual(bb["flags"], [M1_FCFF_FLAG])
        for sid in S.SCENARIO_IDS:
            self.assertEqual(card["q08"]["scenarios"][sid]["status"], "OK")
            self.assertIn("periods", card["q08"]["scenarios"][sid])
            self.assertEqual(card["q09"]["scenarios"][sid], M1_Q09_UNSUPPORTED)
        self.assertEqual(card["q09"]["sensitivity"]["cells"], [])
        b = card["q09"]["baseline_main"]
        self.assertEqual(b["status"], "BASELINE_REJECTS_NONPOSITIVE_FCFF")
        self.assertIsNone(b["base_reinvestment_rate_fy2025"])
        self.assertNotIn("forward_value_per_share", b)
        self.assertEqual(b["base_fcff_fy2025"], fcff)
        return card

    def test_profit_canonical_interior_date(self):
        self.assert_profit(self.card(m1_store_opex(15000)), 104)

    def test_profit_date_equal_base_end(self):
        card = self.card(m1_store_opex(15000), price=m1_price("2025-12-31", "2025-12-31T16:00:00+07:00"))
        self.assert_profit(card, 0)
        self.assertNotIn("blocked_reasons", card)

    def test_profit_date_equal_cutoff_day(self):
        self.assert_profit(self.card(m1_store_opex(15000), price=m1_price("2026-04-15", "2026-04-15T08:00:00+07:00")), 105)

    def test_canonical_before_base_end_and_after_cutoff(self):
        for d, avail in (("2025-12-30", "2025-12-30T16:00:00+07:00"), ("2026-04-16", "2026-04-15T08:00:00+07:00")):
            with self.subTest(price_date=d):
                self.assertEqual(m1_gate(self.card(S.demo_store(), price=m1_price(d, avail))), M1_ASOF)

    def test_noncanonical_price_date_is_metadata_invalid_at_price_gate(self):
        for d in ("2026-02-31", "2026-04-14\n", "20260414", "20250601", "2026-W16-2"):
            with self.subTest(price_date=d):
                self.assertEqual(m1_gate(self.card(S.demo_store(), price=m1_price(d))), M1_MALFORMED)

    def test_date_error_not_concealed_by_independent_assumption_error(self):
        a = S.demo_assumptions()
        del a["A_WACC"]
        self.assertEqual(m1_gate(self.card(S.demo_store(), assumptions=a, price=m1_price("20250601"))), M1_CONCEALED)

    def test_ordinary_q08_domain_refusal_precedes_q09(self):
        a = S.demo_assumptions()
        a["A_FX_SHOCK"]["value"] = "0.25"
        sc = a["scenarios"]["S1_IMPORT_PARITY"]
        sc["pass_through"]["value"], sc["demand_elasticity"]["value"], sc["pass_through_lag_periods"]["value"] = "1", "-10", 0
        card = self.card(m1_store_opex(15000), assumptions=a)
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        blocked = card["q08"]["scenarios"]["S1_IMPORT_PARITY"]
        self.assertEqual(blocked["status"], "OUTSIDE_DOMAIN")
        self.assertNotIn("periods", blocked)
        self.assertEqual([r["period"] for r in blocked["violations"]], ["FY2026", "FY2027"])
        for r in blocked["violations"]:
            self.assertEqual((r["rule"], P(r["p"]), P(r["v"])), ("VOLUME_LEVEL_FACTOR_NONPOSITIVE", F(1, 8), F(-5, 4)))
        refused = card["q09"]["scenarios"]["S1_IMPORT_PARITY"]
        self.assertEqual((refused["status"], refused["source_status"]), ("NOT_COMPUTED_Q08_OUTSIDE_DOMAIN", "OUTSIDE_DOMAIN"))
        for absent in ("forward", "reverse", "reconciliation", "nopat_next"):
            self.assertNotIn(absent, refused)
        self.assertEqual(card["q09"]["scenarios"]["BASELINE"]["status"], "COMPUTED")
        self.assertEqual(card["q08"]["scenarios"]["BASELINE"]["status"], "OK")
        self.assertEqual(P(card["q08"]["base_bridge"]["reinvestment_rate"]), F(11, 16))

    def test_breakeven_opex_25000(self):
        self.assert_nonpositive_nopat(25000, "0", "0", "-5500")

    def test_loss_opex_26000(self):
        self.assert_nonpositive_nopat(26000, "-1000", "-800", "-6300")

    def test_nonpositive_nopat_card_replays_and_detects_tamper(self):
        store = m1_store_opex(26000)
        kw = dict(assumptions=S.demo_assumptions(), price=S.demo_price(), ledger=S.load_ledger())
        card = S.analyze(store, cutoff=CUTOFF, **kw)
        self.assertEqual(S.replay(card, store, **kw)["status"], "REPLAY_MATCH")
        bad = copy.deepcopy(card)
        bad["q08"]["base_bridge"]["reinvestment_rate"] = "0"
        self.assertEqual(S.replay(bad, store, **kw)["status"], "CARD_HASH_MISMATCH")

    def test_status_only_when_nopat_nonpositive(self):
        base = {"ebit": F(0), "tax_rate": F(1, 5), "nopat": F(0), "da": F(5000), "capex": F(9000), "delta_nwc": F(1500),
                "fcff": F(-5500), "net_reinvestment": F(5500), "flags": [], "bridge_digest": "d"}
        view = S._base_bridge_view(base)
        self.assertEqual((view["reinvestment_rate"], view["reinvestment_rate_status"]), (None, M1_RR_STATUS))
        with self.assertRaises(KeyError):                       # thiếu RR mà NOPAT > 0: trái hợp đồng cầu, không gắn nhãn
            S._base_bridge_view(dict(base, nopat=F(1)))


class CliTests(unittest.TestCase):
    def test_demo_entrypoint_is_deterministic(self):
        cmd = [sys.executable, "-m", "decision_support.q08q10_slice", "--demo"]
        a = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
        b = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        card = json.loads(a.stdout)
        self.assertEqual((card["schema"], card["status"]), ("Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2", "DIAGNOSTIC_ONLY"))


class BH14ProfitCashTests(unittest.TestCase):
    """#148/7982564473 · BH-14: LNST trừ CFO FY2023–FY2025 trên ca công khai tối thiểu (SYNTHETIC, chỉ chẩn đoán).

    Kiểm phép tính, mất căn cứ, phát lại theo mốc và phần không bị ảnh hưởng. Ba dấu dưới đây là số công khai của
    MFG_PUBLIC_1 cho đúng lịch sử gốc; lớp tự dựng đầu vào, không đọc gói đề và chạy được khi không có gói đề."""
    T0, T1, T2 = "2026-04-15T09:00:00+07:00", "2026-04-16T09:00:00+07:00", "2026-04-17T09:00:00+07:00"
    HEAD_BASE = "626c0d62278163d32232b1da0d88c8fe81c7998c020aed7a49cff2096fff83f4"
    CFO25_V1 = "3fc223877ca054cca4abe630729bd71f0a93ea5f8b16d17b27b05d076d2141dc"
    WITHDRAW_V1 = "f2cf2277f96b469c83bae2533d1fb8e66db6d58ab1b585d75945332751a8f789"

    @classmethod
    def setUpClass(cls):
        from decision_support import q10_profit_cash as module                # import mới, cục bộ trong lớp
        cls.B = module

    @staticmethod
    def history(cutoff, *, cfo25=None, drop=(), revisions=(), events=()):
        facts = {}
        for metric, amounts in (("NI", ("80", "100", "120")), ("CFO", ("76", "90", "54"))):
            for year, amount in zip((2023, 2024, 2025), amounts):
                facts[f"{metric}{year % 100}"] = {"metric": metric, "year": year, "amount": amount, "currency": "VND",
                                                 "scale_exp": 9, "scope": "CONSOLIDATED", "version": 1}
        facts["CFO25"].update(cfo25 or {})
        for alias in drop:
            del facts[alias]
        return {"cutoff": cutoff, "facts": facts, "revisions": list(revisions), "events": list(events)}

    @staticmethod
    def revision(amount, at):
        return {"metric": "CFO", "year": 2025, "amount": amount, "currency": "VND", "scale_exp": 9,
                "scope": "CONSOLIDATED", "version": 2, "supersedes": "CFO25.v1", "recorded_at": at,
                "revision_reason": "SYNTHETIC_EXTRACTION_CORRECTION"}

    @staticmethod
    def withdrawal(target, at, recorded_at=None):
        return {"event": "WITHDRAW", "available_at": at, "recorded_at": recorded_at or at,
                "entity": "SYNTH_MFG_BOOK_01", "scope": "CONSOLIDATED", "period_end": "2025-12-31", "unit": "VND_BN",
                "target": target, "ref": "SYNTHETIC_WITHDRAW_" + target.rpartition(".")[2].upper(),
                "right": "USE_IN_THIS_EXERCISE_ONLY"}

    def both(self, request):
        return self.B.analyze(self.B.parse_request(json.dumps(request).encode("utf-8")))

    def report(self, request):
        return self.both(request)[0]

    def test_three_years_gap_before_sum_and_contract_keys(self):
        record, log = self.both(self.history(self.T0))
        self.assertEqual(sorted(record), sorted(["controls", "values", "trace", "question", "owner_text",
                                                 "next_evidence", "analysis_status", "code_sha256"]))
        self.assertEqual(record["values"],
                         {"gap_2023": "4", "gap_2024": "10", "gap_2025": "66", "gap_3y": "80", "reason": "OK"})
        self.assertEqual(record["analysis_status"], "DIAGNOSTIC_ONLY")
        module_bytes = (ROOT / "decision_support/q10_profit_cash.py").read_bytes()
        self.assertEqual(record["code_sha256"], hashlib.sha256(module_bytes).hexdigest())
        trace = record["trace"]
        self.assertEqual((trace["cutoff"], trace["q06_head"], trace["known_events"], trace["used_followups"]),
                         (self.T0, self.HEAD_BASE, [], []))
        self.assertEqual(sorted(trace["usable"]),
                         ["CFO23.v1", "CFO24.v1", "CFO25.v1", "NI23.v1", "NI24.v1", "NI25.v1"])
        self.assertEqual(trace["usable"]["CFO25.v1"], self.CFO25_V1)
        self.assertTrue(record["question"].startswith("Câu hỏi nghiên cứu do bộ đánh giá cấp"))
        self.assertEqual(log["formulas"]["gap_2025"], {"expression": "NI_FY2025 - CFO_FY2025", "result": "66",
                                                       "inputs": {"NI_FY2025": "120", "CFO_FY2025": "54"}})

    def test_lesson_controls_come_from_the_live_ledger_row(self):
        record, log = self.both(self.history(self.T0))
        data = (ROOT / "library/kinh_nghiem/SO_KINH_NGHIEM.md").read_bytes()
        row = next(line for line in data.decode("utf-8").split("\n") if line.startswith("| BH-14 |"))
        self.assertEqual(record["controls"], {
            "lesson_id": "BH-14", "source_tier": "NHỚ",
            "claimed_sources": [["Peter Lynch", "One Up on Wall Street"], ["Warren Buffett", "thư gửi cổ đông"]],
            "ledger_sha256": hashlib.sha256(data).hexdigest(),
            "row_sha256": hashlib.sha256(row.encode("utf-8")).hexdigest(),
            "attribution_status": "UNVERIFIED", "profitability_status": "UNTESTED", "financial_fact_verified": False,
            "execution_authorized": False, "probability_adjustment": "NONE", "decision_effect": "NONE",
            "cause": "UNKNOWN"})
        applied = log["experience"]                         # hai quy thuộc, một câu hỏi, không phải hai bằng chứng
        self.assertEqual([e["status"] for e in applied["evaluations"]], ["APPLICABLE_FOR_RESEARCH"] * 2)
        self.assertEqual((applied["research_questions"], applied["independent_confirmations"]), (1, 0))

    def test_withdrawal_removes_only_the_dependent_gap(self):
        base = self.report(self.history(self.T0))
        record, log = self.both(self.history(self.T1, events=[self.withdrawal("CFO25.v1", self.T1)]))
        self.assertEqual(record["values"],
                         {"gap_2023": "4", "gap_2024": "10", "gap_2025": None, "gap_3y": None, "reason": "WITHDRAWN"})
        trace = record["trace"]                             # Q06 không đổi; chỉ quyền dùng của bài đổi
        self.assertEqual((trace["q06_head"], trace["known_events"]), (self.HEAD_BASE, [self.WITHDRAW_V1]))
        kept = {name: vid for name, vid in base["trace"]["usable"].items() if name != "CFO25.v1"}
        self.assertEqual(trace["usable"], kept)
        self.assertIn("NI25.v1", trace["usable"])
        text = " ".join(record[key] for key in ("question", "owner_text", "next_evidence"))
        self.assertNotIn("54", text)                        # số bị rút không hiện như số còn dùng
        self.assertIn("không phải giao dịch rút tiền", record["owner_text"])
        self.assertIn("LNST FY2025 = 120", record["owner_text"])
        self.assertTrue(record["question"].startswith("Câu hỏi để bổ sung thông tin"))
        self.assertEqual({e["status"] for e in log["experience"]["evaluations"]}, {"INSUFFICIENT_EVIDENCE"})
        self.assertIsNone(log["fields"]["Q06:CFO_FY2025"]["value_vnd_bn"])

    def test_revision_is_used_and_both_earlier_cutoffs_replay(self):
        later = dict(revisions=[self.revision("114", self.T2)], events=[self.withdrawal("CFO25.v1", self.T1)])
        now = self.report(self.history(self.T2, **later))
        self.assertEqual(now["values"],
                         {"gap_2023": "4", "gap_2024": "10", "gap_2025": "6", "gap_3y": "20", "reason": "OK"})
        self.assertIn("CFO25.v2", now["trace"]["usable"])   # rút v1 không rút luôn v2
        self.assertNotIn("CFO25.v1", now["trace"]["usable"])
        self.assertNotEqual(now["trace"]["q06_head"], self.HEAD_BASE)
        self.assertEqual(now["trace"]["known_events"], [self.WITHDRAW_V1])
        self.assertNotIn("54", now["owner_text"])
        self.assertEqual(self.report(self.history(self.T0, **later)), self.report(self.history(self.T0)))
        self.assertEqual(self.report(self.history(self.T1, **later)),
                         self.report(self.history(self.T1, events=later["events"])))

    def test_withdrawn_revision_never_falls_back_to_the_old_version(self):
        later = dict(revisions=[self.revision("114", self.T1)], events=[self.withdrawal("CFO25.v2", self.T2)])
        record = self.report(self.history(self.T2, **later))
        self.assertEqual(record["values"],
                         {"gap_2023": "4", "gap_2024": "10", "gap_2025": None, "gap_3y": None, "reason": "WITHDRAWN"})
        self.assertEqual([name for name in record["trace"]["usable"] if name.startswith("CFO25")], [])
        text = " ".join(record[key] for key in ("question", "owner_text", "next_evidence"))
        self.assertNotIn("114", text)
        self.assertNotIn("54", text)
        self.assertEqual(self.report(self.history(self.T1, **later))["values"]["gap_2025"], "6")
        self.assertEqual(self.report(self.history(self.T0, **later)), self.report(self.history(self.T0)))

    def test_same_value_revision_changes_the_basis_not_the_numbers(self):
        base = self.report(self.history(self.T0))
        later = dict(revisions=[self.revision("54", self.T1)])
        record = self.report(self.history(self.T1, **later))
        self.assertEqual(record["values"], base["values"])
        self.assertNotIn("CFO25.v1", record["trace"]["usable"])
        self.assertNotEqual(record["trace"]["usable"]["CFO25.v2"], self.CFO25_V1)
        self.assertNotEqual(record["trace"]["q06_head"], self.HEAD_BASE)
        self.assertEqual(self.report(self.history(self.T0, **later)), base)

    def test_one_second_separates_a_readable_notice_from_a_recorded_one(self):
        after_cutoff = "2026-04-16T09:00:01+07:00"
        notice = self.withdrawal("CFO25.v1", self.T1, recorded_at=after_cutoff)
        before = self.report(self.history(self.T1, events=[notice]))
        self.assertEqual((before["values"]["reason"], before["values"]["gap_2025"], before["trace"]["known_events"]),
                         ("OK", "66", []))
        self.assertEqual(before, self.report(self.history(self.T1)))          # thông báo chưa ghi không để lại dấu
        after = self.report(self.history(after_cutoff, events=[notice]))
        self.assertEqual((after["values"]["reason"], after["values"]["gap_2025"], len(after["trace"]["known_events"])),
                         ("WITHDRAWN", None, 1))
        self.assertEqual(self.report(self.history(self.T0, events=[notice])), self.report(self.history(self.T0)))

    def test_scope_currency_and_missing_year_stay_distinct(self):
        for reason, change, gaps in (("SCOPE", dict(cfo25={"scope": "SEPARATE"}), ("4", "10", None, None)),
                                     ("CURRENCY", dict(cfo25={"currency": "USD"}), ("4", "10", None, None)),
                                     ("MISSING_YEAR", dict(drop=("CFO24",)), ("4", None, "66", None))):
            with self.subTest(reason):
                record = self.report(self.history(self.T0, **change))
                values = record["values"]
                self.assertEqual((values["gap_2023"], values["gap_2024"], values["gap_2025"], values["gap_3y"],
                                  values["reason"]), gaps + (reason,))
                self.assertIn("NI25.v1", record["trace"]["usable"])
                self.assertEqual("CFO25.v1" in record["trace"]["usable"], reason == "MISSING_YEAR")
                self.assertTrue(record["question"].startswith("Câu hỏi để bổ sung thông tin"))

    def test_zero_negative_and_offsetting_gaps_are_numbers_not_gaps_in_data(self):
        for amount, gap, total in (("0", "120", "134"), ("-30", "150", "164"), ("120", "0", "14"), ("134", "-14", "0")):
            with self.subTest(amount):
                values = self.report(self.history(self.T0, cfo25={"amount": amount}))["values"]
                self.assertEqual((values["gap_2025"], values["gap_3y"], values["reason"]), (gap, total, "OK"))
        self.assertIn("ngược dấu", self.report(self.history(self.T0, cfo25={"amount": "134"}))["owner_text"])

    def test_notice_for_another_entity_or_unseen_version_withdraws_nothing(self):
        other_entity = dict(self.withdrawal("CFO25.v1", self.T1), entity="SYNTH_OTHER")
        for notice in (other_entity, self.withdrawal("CFO25.v2", self.T1)):
            with self.subTest(notice["target"]):
                record = self.report(self.history(self.T1, events=[notice]))
                self.assertEqual((record["values"]["reason"], record["values"]["gap_2025"],
                                  len(record["trace"]["known_events"])), ("OK", "66", 1))
                self.assertIn("chưa rút số nào", record["owner_text"])

    def test_fact_order_is_part_of_the_evidence_and_is_not_resorted(self):
        request = self.history(self.T0)
        swapped = dict(request, facts=dict(reversed(list(request["facts"].items()))))
        first, second = self.report(request), self.report(swapped)
        self.assertEqual((first["values"], first["trace"]["usable"]), (second["values"], second["trace"]["usable"]))
        self.assertNotEqual(first["trace"]["q06_head"], second["trace"]["q06_head"])

    def test_structural_errors_are_refused_not_reported_as_missing_facts(self):
        good = json.dumps(self.history(self.T0))
        refused = [good[:-1] + ', "events": []}',                               # khóa trùng
                   good.replace('"54"', "54.0"), good.replace('"54"', "NaN"),   # số ngoài hợp đồng
                   json.dumps(dict(self.history(self.T0), case="B1")),          # không nhận mã ca
                   json.dumps(self.history(self.T0, cfo25={"metric": "EBITDA"})),
                   json.dumps(self.history(self.T2, revisions=[dict(self.revision("114", self.T2), scope="SEPARATE")])),
                   json.dumps(self.history("2026-04-15T09:00:00")), "[]"]
        for number, raw in enumerate(refused):
            with self.subTest(number):
                with self.assertRaises(self.B.InputError):
                    self.B.parse_request(raw.encode("utf-8"))

    def test_cli_reads_one_object_and_keeps_stdout_for_the_report(self):
        cmd = [sys.executable, "-B", "-m", "decision_support.q10_profit_cash", "--public-case"]
        request = self.history(self.T1, events=[self.withdrawal("CFO25.v1", self.T1)])
        body = json.dumps(request).encode("utf-8") + b"\n"
        done = subprocess.run(cmd, cwd=ROOT, input=body, capture_output=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), self.report(request))
        log = json.loads(done.stderr.splitlines()[-1])                         # trạng thái thật nằm ở nhật ký riêng
        self.assertEqual((log["exit_code"], log["reason"]), (0, "WITHDRAWN"))
        cut_short = subprocess.run(cmd, cwd=ROOT, input=body[:-2], capture_output=True, timeout=300)
        self.assertEqual((cut_short.returncode, cut_short.stdout), (2, b""))
        self.assertEqual(json.loads(cut_short.stderr.splitlines()[-1])["error"], "INVALID_INPUT")

    def test_timing_is_a_conditional_check_not_a_promised_reversal(self):
        import re                                                              # import mới, cục bộ (FIX1)
        notice = self.withdrawal("CFO25.v1", self.T1)
        histories = (self.history(self.T0), self.history(self.T1, events=[notice]),
                     self.history(self.T0, cfo25={"scope": "SEPARATE"}), self.history(self.T0, drop=("CFO24",)),
                     self.history(self.T0, cfo25={"amount": "134"}))
        for number, request in enumerate(histories):
            with self.subTest(number):
                record = self.report(request)
                owner, evidence = record["owner_text"], record["next_evidence"]
                for text in (owner, evidence, record["question"]):
                    self.assertNotIn("sẽ đảo", text)                           # không hứa khoản nào đảo ở kỳ sau
                    self.assertNotIn("không đảo lại thì bác", text)            # chưa đảo không tự bác lệch thời điểm
                    self.assertLessEqual(set(re.findall(r"20[0-9][0-9]", text)), {"2023", "2024", "2025", "2026"})
                for needed in ("từng năm", "lịch đến hạn", "đúng khoản", "mới phát sinh", "theo dõi đủ dài"):
                    self.assertIn(needed, evidence)                            # phép kiểm có điều kiện, vẫn theo từng năm
                for needed in ("kỳ kế tiếp", "chưa bác được", "chưa đến hạn", "số dư tổng", "điều chỉnh phi tiền",
                               "cùng góp"):
                    self.assertIn(needed, evidence)                            # bằng chứng nào bác, bằng chứng nào chưa
                for needed in ("UNKNOWN", "cùng góp", "đến hạn", "chưa có trong dữ kiện được cấp"):
                    self.assertIn(needed, owner)                               # nêu cả phần chưa biết

    def test_every_unusable_basis_in_one_cell_is_named_without_its_value(self):
        def texts(record):
            return " ".join(record[key] for key in ("question", "owner_text", "next_evidence"))

        separate = self.history(self.T0, cfo25={"scope": "SEPARATE"})
        foreign = self.history(self.T0, cfo25={"currency": "USD"})
        both = self.history(self.T0, cfo25={"scope": "SEPARATE"})
        both["facts"]["CFO25USD"] = dict(foreign["facts"]["CFO25"])           # bản hợp nhất USD, thêm cuối danh sách facts
        one, other, (two, log) = self.report(separate), self.report(foreign), self.both(both)
        self.assertEqual((two["values"], two["trace"]["usable"]), (one["values"], one["trace"]["usable"]))
        self.assertEqual((two["values"]["reason"], other["values"]["reason"]), ("SCOPE", "CURRENCY"))
        self.assertEqual({e["status"] for e in log["experience"]["evaluations"]}, {"INSUFFICIENT_EVIDENCE"})
        self.assertEqual([(o["name"], o["scope"], o["currency"]) for o in log["fields"]["Q06:CFO_FY2025"]["off_basis"]],
                         [("CFO25.v1", "SEPARATE", "VND"), ("CFO25USD.v1", "CONSOLIDATED", "USD")])
        self.assertNotIn("54", texts(two))                                    # trị số không có quyền không hiện lại
        for needed in ("CFO25.v1", "CFO25USD.v1", "SEPARATE", "USD", "hợp nhất bằng VND", "quy tắc đổi tiền"):
            self.assertIn(needed, two["owner_text"])                          # cả hai căn cứ, đúng cơ sở của từng bản
        self.assertNotIn("chỉ ở phạm vi", two["owner_text"])
        for key in ("question", "next_evidence"):
            for needed in ("CFO25USD.v1", "hợp nhất bằng VND", "quy tắc đổi tiền"):
                self.assertIn(needed, two[key])
        self.assertIn("CFO25.v1", two["next_evidence"])
        for absent in ("USD", "quy tắc đổi tiền", "ngoại tệ"):                 # ca chỉ có số riêng không nhắc đổi tiền
            self.assertNotIn(absent, texts(one))
        self.assertIn("SEPARATE", one["owner_text"])
        self.assertNotIn("SEPARATE", texts(other))                            # ca chỉ có ngoại tệ không nhắc số riêng
        for needed in ("USD", "quy tắc đổi tiền", "hợp nhất bằng VND"):
            self.assertIn(needed, other["owner_text"])
        self.assertIn("quy tắc đổi tiền", other["question"])

    def test_withdrawn_cell_also_names_its_other_unusable_basis(self):
        notice = self.withdrawal("CFO25.v1", self.T1)
        plain = self.report(self.history(self.T1, events=[notice]))
        request = self.history(self.T1, events=[notice])
        request["facts"]["CFO25SEP"] = dict(request["facts"]["CFO25"], scope="SEPARATE")
        record = self.report(request)
        self.assertEqual((record["values"], record["trace"]["usable"], record["trace"]["known_events"]),
                         (plain["values"], plain["trace"]["usable"], plain["trace"]["known_events"]))
        self.assertEqual(record["values"]["reason"], "WITHDRAWN")
        for needed in ("không phải giao dịch rút tiền", "CFO25.v1", "CFO25SEP.v1", "SEPARATE"):
            self.assertIn(needed, record["owner_text"])
        self.assertNotIn("CFO25SEP.v1", plain["owner_text"])
        for key in ("question", "owner_text", "next_evidence"):
            self.assertNotIn("54", record[key])

    def test_cli_rejects_withdrawal_available_one_microsecond_after_recording(self):
        cmd = [sys.executable, "-B", "-m", "decision_support.q10_profit_cash", "--public-case"]
        for cutoff, available in ((self.T0, "2026-04-16T09:00:00.000001+07:00"),
                                  (self.T2, "2026-04-16T02:00:00.000001Z")):
            with self.subTest(cutoff=cutoff):
                notice = self.withdrawal("CFO25.v1", available, recorded_at=self.T1)
                body = json.dumps(self.history(cutoff, events=[notice])).encode("utf-8")
                done = subprocess.run(cmd, cwd=ROOT, input=body, capture_output=True, timeout=300)
                self.assertEqual((done.returncode, done.stdout), (2, b""))
                log = json.loads(done.stderr.splitlines()[-1])
                self.assertEqual((log["error"], log["exit_code"]), ("INVALID_INPUT", 2))
                self.assertIn("$.events[0].available_at", log["detail"])

    def test_notice_one_microsecond_before_revision_never_binds_on_replay(self):
        early = "2026-04-16T01:59:59.999999Z"
        notice = self.withdrawal("CFO25.v2", early)
        digest = hashlib.sha256(json.dumps(notice, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        later = dict(events=[notice], revisions=[self.revision("114", self.T1)])
        self.assertEqual(self.both(self.history(early, **later)), self.both(self.history(early, events=[notice])))
        for cutoff, version, gap, total in ((early, "CFO25.v1", "66", "80"), (self.T1, "CFO25.v2", "6", "20"),
                                            (self.T2, "CFO25.v2", "6", "20")):
            with self.subTest(cutoff=cutoff):
                record, log = self.both(self.history(cutoff, **later))
                self.assertEqual(record["values"],
                                 {"gap_2023": "4", "gap_2024": "10", "gap_2025": gap, "gap_3y": total, "reason": "OK"})
                self.assertIn(version, record["trace"]["usable"])
                self.assertEqual(record["trace"]["known_events"], [digest])
                self.assertEqual(log["events"], [{"sha256": digest, "ref": notice["ref"], "target": "CFO25.v2",
                                                  "version_id": None, "applies": False,
                                                  "basis": "TARGET_NOT_IN_KNOWN_HISTORY"}])
                self.assertEqual(log["fields"]["Q06:CFO_FY2025"]["withdrawn_by"], [])
                if cutoff != early:
                    self.assertIn("lịch sử chưa có CFO25.v2", record["owner_text"])

    def test_withdrawal_at_or_one_microsecond_after_revision_binds_only_v2(self):
        revisions = [self.revision("114", self.T1)]
        before = self.report(self.history(self.T1, revisions=revisions))
        v2 = before["trace"]["usable"]["CFO25.v2"]
        for at in ("2026-04-16T02:00:00Z", "2026-04-16T02:00:00.000001Z"):
            with self.subTest(at=at):
                notice = self.withdrawal("CFO25.v2", self.T1, recorded_at=at)
                record, log = self.both(self.history(at, revisions=revisions, events=[notice]))
                self.assertEqual(record["values"], {"gap_2023": "4", "gap_2024": "10", "gap_2025": None,
                                                    "gap_3y": None, "reason": "WITHDRAWN"})
                self.assertEqual(record["trace"]["usable"],
                                 {k: v for k, v in before["trace"]["usable"].items() if k != "CFO25.v2"})
                event, = log["events"]
                self.assertEqual((event["version_id"], event["applies"], event["basis"]),
                                 (v2, True, "BOUND_TO_NAMED_VERSION"))
                self.assertEqual(log["fields"]["Q06:CFO_FY2025"]["withdrawn_by"], [event["sha256"]])

    def test_early_notice_and_later_recording_are_checked_independently(self):
        revisions = [self.revision("114", self.T2)]
        early = self.withdrawal("CFO25.v2", self.T1)
        late = dict(self.withdrawal("CFO25.v2", self.T1, recorded_at=self.T2), ref="SYNTHETIC_LATE_V2")
        self.assertEqual(self.both(self.history(self.T1, revisions=revisions, events=[early, late])),
                         self.both(self.history(self.T1, events=[early])))
        record, log = self.both(self.history(self.T2, revisions=revisions, events=[early, late]))
        first, second = log["events"]
        self.assertEqual(record["trace"]["known_events"], [first["sha256"], second["sha256"]])
        self.assertEqual((first["basis"], second["basis"]), ("TARGET_NOT_IN_KNOWN_HISTORY", "BOUND_TO_NAMED_VERSION"))
        self.assertEqual(log["fields"]["Q06:CFO_FY2025"]["withdrawn_by"], [second["sha256"]])
        self.assertEqual(record["values"]["reason"], "WITHDRAWN")


if __name__ == "__main__":
    unittest.main()
