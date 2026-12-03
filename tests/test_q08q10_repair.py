"""Vòng sửa một lần theo lệnh 12 (PR #163): B1/E163-1, B1a, N1, B2/E163-2, N2 — khóa TRƯỚC khi sửa.

Hợp đồng bổ sung: docs/Q08Q10_INTEGRATION.md §10. Kỳ vọng từ oracle độc lập `tests/_q08q10_oracle_r1.py` (Fraction,
không import mã thực thi) và hằng tính tay trong phân xử #163/7353792505. Chạy trên module/consumer thật, không shim.
SYNTHETIC ONLY, diagnostic_only; không phải holdout.
"""
import copy
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import _q08q10_oracle as O0                                                  # noqa: E402
import _q08q10_oracle_r1 as O                                                # noqa: E402
from decision_support import macro_bridge as M                               # noqa: E402
from decision_support import q08q10_slice as S                               # noqa: E402
from decision_support import valuation_constrained as V                      # noqa: E402
from decision_support.q0607.units import Quantity                            # noqa: E402

CUTOFF = "2026-04-15T09:00:00+07:00"
FORBIDDEN = {"mean", "average", "avg", "point", "recommend", "recommendation", "action", "buy", "sell", "target",
             "quantity", "order", "trade"}
X, P = O0.exact_str, O0.parse_exact


def keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from keys(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from keys(v)


def mech(pi, eps, lag, h=F(1, 2)):
    return {"pass_through": F(pi), "pass_through_lag_periods": lag, "demand_elasticity": F(eps), "hedge_ratio": h,
            "hedge_periods": ["FY2026"]}


def card_with(s1=None, fx=None, ref=None, versions_mod=None):
    a = S.demo_assumptions()
    if fx is not None:
        a["A_FX_SHOCK"]["value"] = fx
    if ref is not None:
        a["A_RATE_REF_BASE"]["value"] = ref
    if s1 is not None:
        sc = a["scenarios"]["S1_IMPORT_PARITY"]
        sc["pass_through"]["value"], sc["demand_elasticity"]["value"], sc["pass_through_lag_periods"]["value"] = s1
    v, d, k = S.steel_fixture()
    if versions_mod:
        versions_mod(v)
    return S.analyze(S.build_store(v, d, k), cutoff=CUTOFF, assumptions=a, price=S.demo_price(), ledger=S.load_ledger())


def zero_domestic(v):
    for name, val in (("revenue_domestic", 0), ("revenue_export", 60000), ("revenue_export_usd", 2400)):
        f = v[name]
        v[name] = replace(f, quantity=Quantity(Decimal(val), f.quantity.unit))


class GuardMixin(unittest.TestCase):
    def assertNoForbidden(self, card):
        bad = {k for k in keys(card) if k not in ("target_enterprise_value", "target_price", "implied_growth_quantity")
               and FORBIDDEN & set(k.lower().split("_"))}
        self.assertFalse(bad, bad)
        self.assertIs(card["limits"]["decision_authorized"], False)
        self.assertIs(card["limits"]["diagnostic_only"], True)


class MechanismDomainGateTests(GuardMixin):
    """B1/E163-1: 1+p > 0 và 1+v > 0 chính xác, mọi kỳ; biên = 0 là OUTSIDE_DOMAIN; không clamp."""

    def test_locked_gate_cases_match_oracle(self):
        for name, expo, s, pi, eps, lag, want in O.GATE_CASES:
            with self.subTest(case=name):
                out = M.mechanism_deltas(M.exposures(expo, O.FX0), s, mech(pi, eps, lag))
                ref = O.path(expo, s, pi, eps, lag)
                if want:
                    self.assertEqual(out["status"], "OUTSIDE_DOMAIN")
                    self.assertNotIn("periods", out)
                    self.assertEqual([x["period"] for x in out["violations"]], want)
                    for x in out["violations"]:
                        r = ref[x["period"]]
                        self.assertEqual((x["p"], x["v"]), (r["p"], r["v"]))
                        self.assertEqual((x["price_level_factor"], x["volume_level_factor"]),
                                         (r["price_level_factor"], r["volume_level_factor"]))
                        self.assertEqual(x["domestic_revenue_level"], r["domestic_revenue_level"])
                        self.assertTrue(x["rule"])
                    self.assertTrue(out["reason"])
                    self.assertEqual(out["mechanism"]["pass_through"], F(pi))
                else:
                    self.assertEqual(out["status"], "OK")
                    for per, r in ref.items():
                        self.assertEqual(out["periods"][per]["delta_ebit"], r["delta_ebit"])
                        self.assertEqual(out["periods"][per]["domestic_price_change"], r["p"])

    def test_hand_values_of_the_arbitration(self):
        out = M.mechanism_deltas(M.exposures(O.DEMO_EXPO, O.FX0), F(3, 10), mech(1, -10, 0))
        v26 = out["violations"][0]
        self.assertEqual((v26["p"], v26["v"], v26["domestic_revenue_level"]),
                         (O.HAND["s30"]["p"], O.HAND["s30"]["v"], O.HAND["s30"]["domestic_revenue_level"]))
        self.assertIn("VOLUME_LEVEL_FACTOR_NONPOSITIVE", v26["rule"])
        out = M.mechanism_deltas(M.exposures(O.BIG_IMPORT_EXPO, O.FX0), F(-2, 3), mech(1, F(-1, 2), 0))
        self.assertEqual(out["violations"][0]["price_level_factor"], 0)
        self.assertIn("PRICE_LEVEL_FACTOR_NONPOSITIVE", out["violations"][0]["rule"])

    def test_zero_domestic_fails_closed_without_exception(self):
        ex = M.exposures(O.ZERO_DOMESTIC_EXPO, O.FX0)
        out = M.mechanism_deltas(ex, F(1, 10), mech(F(9, 10), F(-1, 2), 1))
        self.assertEqual(out["status"], "UNSUPPORTED")
        self.assertIn("NO_DOMESTIC_REVENUE", out["reason"])
        self.assertNotIn("periods", out)
        base = M.mechanism_deltas(ex, F(1, 10), None)
        self.assertEqual(base["status"], "OK")
        self.assertTrue(all(r["delta_ebit"] == 0 for r in base["periods"].values()))
        cmp_ = M.propagate_comparison(ex, F(1, 10), mech(0, 0, 0), {"status": "OK", "periods": base["periods"]})
        self.assertNotEqual(cmp_["status"], "OK")

    def test_positive_mechanisms_unchanged(self):
        ex = M.exposures(O.DEMO_EXPO, O.FX0)
        for sid, (pi, lag, eps) in (("S1_IMPORT_PARITY", O0.SCENARIOS["S1_IMPORT_PARITY"]),
                                    ("S2_DOMESTIC_COMPETITION", O0.SCENARIOS["S2_DOMESTIC_COMPETITION"])):
            out = M.mechanism_deltas(ex, O0.FX_SHOCK, mech(pi, eps, lag))
            for per in O0.PERIODS:
                parts, _ = O0.contributions(sid, O0.PERIODS.index(per) + 1)
                self.assertEqual(out["periods"][per]["contributions"], parts)


class ConsumerPropagationTests(GuardMixin):
    """N1: lý do Q08 giữ nguyên sang Q09; kịch bản bị chặn không gọi Q09; nhánh độc lập vẫn hợp lệ."""

    def spy_run(self, **kw):
        calls = {"forward": [], "reverse": [], "reconcile": [], "nopat": []}
        real = (V.forward, V.reverse, V.reconcile_explicit_path, V.nopat_next_from_bridge)

        def wrap(name, fn):
            def inner(*a, **k):
                calls[name].append((a, k))
                return fn(*a, **k)
            return inner
        with mock.patch.object(V, "forward", wrap("forward", real[0])), \
                mock.patch.object(V, "reverse", wrap("reverse", real[1])), \
                mock.patch.object(V, "reconcile_explicit_path", wrap("reconcile", real[2])), \
                mock.patch.object(V, "nopat_next_from_bridge", wrap("nopat", real[3])):
            card = card_with(**kw)
        return card, calls

    def assertBlockedScenario(self, card, sid, status):
        q8 = card["q08"]["scenarios"][sid]
        self.assertEqual(q8["status"], status)
        self.assertNotIn("periods", q8)
        q9 = card["q09"]["scenarios"][sid]
        self.assertEqual(q9["status"], f"NOT_COMPUTED_Q08_{status}")
        self.assertEqual(q9["source_status"], status)
        self.assertTrue(q9["source_reason"])
        for k in ("nopat_next", "forward", "reverse", "reconciliation", "readable_decimal"):
            self.assertNotIn(k, q9)
        self.assertFalse([c for c in card["q09"]["sensitivity"]["cells"] if c["scenario"] == sid])
        self.assertEqual(card["q08"]["propagate_comparison"]["scenarios"][sid]["status"], f"NOT_COMPUTED_Q08_{status}")

    def test_outside_domain_scenario_never_reaches_q09(self):
        card, calls = self.spy_run(s1=("1", "-10", 0), fx="0.30")
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        self.assertBlockedScenario(card, "S1_IMPORT_PARITY", "OUTSIDE_DOMAIN")
        viol = card["q08"]["scenarios"]["S1_IMPORT_PARITY"]["violations"]
        self.assertEqual(viol[0]["period"], "FY2026")
        self.assertEqual((P(viol[0]["p"]), P(viol[0]["v"])), (F(15, 100), F(-15, 10)))
        for sid in ("BASELINE", "S2_DOMESTIC_COMPETITION"):
            self.assertEqual(card["q09"]["scenarios"][sid]["status"], "COMPUTED")
            self.assertEqual(card["q09"]["scenarios"][sid]["forward"]["status"], "OK")
        self.assertEqual(len(calls["forward"]), 2)
        self.assertEqual(len(calls["reconcile"]), 2)
        self.assertEqual(len(calls["nopat"]), 2)
        self.assertEqual(len(calls["reverse"]), 2 + 2 * 9)
        ungated_dnopat = O.path(O.DEMO_EXPO, F(3, 10), F(1), F(-10), 0)["FY2026"]["delta_ebit"] * F(4, 5)
        self.assertNotIn(ungated_dnopat, [V.exact(a[2], "d") for a, _ in calls["nopat"]])
        self.assertNoForbidden(card)

    def test_second_period_violation_blocks_whole_scenario(self):
        card, calls = self.spy_run(s1=("1", "-10", 1), fx="0.30")
        self.assertBlockedScenario(card, "S1_IMPORT_PARITY", "OUTSIDE_DOMAIN")
        self.assertEqual([x["period"] for x in card["q08"]["scenarios"]["S1_IMPORT_PARITY"]["violations"]], ["FY2027"])
        self.assertEqual(len(calls["forward"]), 2)

    def test_reproduced_cases_all_blocked_at_consumer(self):
        for fx, pi in (("0.25", "1"), ("0.21", "1"), ("0.20", "1"), ("0.8", "0.3")):
            with self.subTest(fx=fx, pi=pi):
                self.assertBlockedScenario(card_with(s1=(pi, "-10", 0), fx=fx), "S1_IMPORT_PARITY", "OUTSIDE_DOMAIN")
        inside = card_with(s1=("1", "-10", 0), fx="0.1999")
        self.assertEqual(inside["q08"]["scenarios"]["S1_IMPORT_PARITY"]["status"], "OK")      # chỉ kiểm cổng kinh tế

    def test_zero_domestic_consumer_keeps_baseline(self):
        card, calls = self.spy_run(versions_mod=zero_domestic)
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        for sid in ("S1_IMPORT_PARITY", "S2_DOMESTIC_COMPETITION"):
            self.assertBlockedScenario(card, sid, "UNSUPPORTED")
        self.assertEqual(card["q09"]["scenarios"]["BASELINE"]["status"], "COMPUTED")
        self.assertEqual(len(calls["forward"]), 1)

    def test_unknown_stays_distinct_from_outside_domain(self):
        a = S.demo_assumptions()
        del a["scenarios"]["S2_DOMESTIC_COMPETITION"]["demand_elasticity"]
        v, d, k = S.steel_fixture()
        card = S.analyze(S.build_store(v, d, k), cutoff=CUTOFF, assumptions=a, price=S.demo_price(),
                         ledger=S.load_ledger())
        q9 = card["q09"]["scenarios"]["S2_DOMESTIC_COMPETITION"]
        self.assertEqual((q9["status"], q9["source_status"]), ("NOT_COMPUTED_Q08_UNKNOWN", "UNKNOWN"))
        self.assertEqual(q9["missing"], ["demand_elasticity"])


class GrowthSemanticsTests(GuardMixin):
    """B2/E163-2: g của FCFF không phải g của NOPAT; ánh xạ sang RR chỉ là phản thực tế có điều kiện."""

    def test_baseline_block_names_quantities(self):
        from decision_support.valuation import implied_growth
        card = card_with()
        b = card["q09"]["baseline_main"]
        want = implied_growth(12800.0, base_fcff=2500.0, years=5, discount_rate=0.10, terminal_growth=0.03,
                              net_debt=20000.0, shares=6.15)
        self.assertEqual(b["implied_growth_quantity"], "FCFF")
        self.assertEqual((b["implied_growth_status"], b["implied_fcff_growth"]), (want["status"], want["growth"]))
        all_keys = set(keys(card))
        self.assertNotIn("required_roic_at_base_reinvestment_rate", all_keys)
        self.assertNotIn("reinvestment_rate_needed_at_constrained_roic_new", all_keys)
        step = b["nopat_growth_first_step"]
        self.assertEqual(P(step["value"]), O.DEMO_NOPAT_FIRST_STEP_GROWTH)
        self.assertEqual((step["from"]["period"], step["to"]["period"]), ("FY2025", "FY2026"))
        self.assertTrue(step["note"])
        cf = b["counterfactual_mapping"]
        self.assertEqual(cf["label"], "COUNTERFACTUAL_ONLY_NOT_A_REQUIREMENT")
        self.assertTrue(any("g_NOPAT = g_FCFF" in c for c in cf["conditions"]))
        self.assertIs(cf["is_requirement_of_baseline"], False)
        self.assertNoForbidden(card)

    def test_counterexample_flat_nopat_rising_fcff(self):
        c = O.counterexample()
        self.assertEqual((c["fcff_0"], c["fcff_1"], c["g_fcff"], c["g_nopat"]), (F(50), F(64), F(28, 100), F(0)))
        cf = card_with()["q09"]["baseline_main"]["counterfactual_mapping"]
        self.assertIn("64", cf["counterexample_note"])

    def test_zero_base_reinvestment_rate_does_not_divide(self):
        a = {"A_YEARS": 5, "A_G_FORWARD": F(5, 100), "A_WACC": F(1, 10), "A_GT": F(3, 100), "A_ROIC_NEW": F(15, 100),
             "sensitivity": {"wacc": [F(9, 100), F(1, 10), F(11, 100)]}}
        d = {"net_debt": {"value": F(20000)}, "diluted_shares": {"value": F(6150)}}
        b = S._baseline_main({"fcff": F(8000), "nopat": F(8000), "reinvestment_rate": F(0)}, d, S.demo_price(), a,
                             nopat_next_baseline=F(8000))
        cf = b["counterfactual_mapping"]
        self.assertIsNone(cf["roic_if_conditions_hold_at_base_rr"])
        self.assertEqual(cf["roic_if_conditions_hold_at_base_rr_reason"], "BASE_REINVESTMENT_RATE_ZERO")
        self.assertEqual(b["nopat_growth_first_step"]["value"], 0)


class ScopeReductionTests(GuardMixin):
    """B2 residual: omit optional numeric counterfactual ratios, preserve the baseline."""

    def test_numeric_mapping_omitted_for_all_roic_inputs(self):
        a = {"A_YEARS": 5, "A_G_FORWARD": F(5, 100), "A_WACC": F(1, 10), "A_GT": F(3, 100),
             "sensitivity": {"wacc": [F(9, 100), F(1, 10), F(11, 100)]}}
        d = {"net_debt": {"value": F(20000)}, "diluted_shares": {"value": F(6150)}}
        base = {"fcff": F(2500), "nopat": F(8000), "reinvestment_rate": F(11, 16)}
        for roic in (F(15, 100), F(0), F(-1, 10)):
            with self.subTest(roic=roic):
                a["A_ROIC_NEW"] = roic
                b = S._baseline_main(base, d, S.demo_price(), a, nopat_next_baseline=F(8660))
                self.assertEqual(b["status"], "COMPUTED")
                self.assertEqual(b["implied_growth_quantity"], "FCFF")
                self.assertAlmostEqual(b["implied_fcff_growth"], 0.28024602106473206, places=10)
                self.assertEqual(b["nopat_growth_first_step"]["value"], F(33, 400))
                cf = b["counterfactual_mapping"]
                self.assertIs(cf["is_requirement_of_baseline"], False)
                self.assertEqual(cf["numeric_mapping_status"], "NOT_COMPUTED_SCOPE_REDUCED")
                self.assertIsNone(cf["rr_if_conditions_hold_at_roic_new"])
                self.assertIsNone(cf["roic_if_conditions_hold_at_base_rr"])

    def test_nonpositive_roic_consumer_returns_structured_diagnostic(self):
        for value in ("0", "-0.10"):
            with self.subTest(roic=value):
                a = S.demo_assumptions()
                a["A_ROIC_NEW"]["value"] = value
                card = S.analyze(S.demo_store(), cutoff=CUTOFF, assumptions=a, price=S.demo_price(),
                                 ledger=S.load_ledger())
                self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
                for sc in card["q09"]["scenarios"].values():
                    self.assertEqual(sc["forward"]["status"], "UNSUPPORTED")
                b = card["q09"]["baseline_main"]
                self.assertEqual(b["status"], "COMPUTED")
                self.assertEqual(b["counterfactual_mapping"]["numeric_mapping_status"],
                                 "NOT_COMPUTED_SCOPE_REDUCED")
                self.assertIsNone(b["counterfactual_mapping"]["rr_if_conditions_hold_at_roic_new"])
                self.assertNoForbidden(card)


class InterestReconciliationTests(GuardMixin):
    """N2: đối soát lịch lãi kỳ gốc với dữ kiện FY2025 có chênh lệch/trạng thái; không truyền vào FCFF/WACC."""

    def test_consistent_demo_and_mismatch_flagged(self):
        demo = card_with()
        chk = demo["q08"]["interest_schedule"]["fy2025_fact_check"]
        self.assertEqual((P(chk["interest_expense_fact"]["value"]), P(chk["schedule_at_base_rates"]["value"])),
                         (O.INTEREST_FACT_FY2025, O.schedule_at_base(F(5, 100))))
        self.assertEqual((P(chk["difference"]), chk["status"]), (F(0), "CONSISTENT_AT_DECLARED_BASIS"))
        self.assertEqual(chk["interest_expense_fact"]["period"], {"start": "2025-01-01", "end": "2025-12-31", "basis": "FY"})
        self.assertRegex(chk["interest_expense_fact"]["version_id"], r"^[0-9a-f]{64}$")
        self.assertTrue(chk["comparability"])
        self.assertEqual(chk["effect_on_fcff_wacc"], "NONE")
        hi = card_with(ref="0.08")
        chk = hi["q08"]["interest_schedule"]["fy2025_fact_check"]
        self.assertEqual((P(chk["schedule_at_base_rates"]["value"]), P(chk["difference"])), (F(2050), F(300)))
        self.assertEqual(chk["status"], "MISMATCH_NEEDS_REVIEW")
        self.assertEqual(hi["status"], "DIAGNOSTIC_ONLY")
        for sid in O0.SCENARIOS:
            for per in O0.PERIODS:
                self.assertEqual(hi["q08"]["scenarios"][sid]["periods"][per]["bridge"]["delta"]["fcff"],
                                 demo["q08"]["scenarios"][sid]["periods"][per]["bridge"]["delta"]["fcff"])
        self.assertEqual(hi["q09"]["scenarios"]["BASELINE"]["forward"]["enterprise_value"],
                         demo["q09"]["scenarios"]["BASELINE"]["forward"]["enterprise_value"])


class VersionReplayTests(GuardMixin):
    def test_version_bump_and_old_card_not_repinned(self):
        store = S.demo_store()
        kw = dict(assumptions=S.demo_assumptions(), price=S.demo_price(), ledger=S.load_ledger())
        card = S.analyze(store, cutoff=CUTOFF, **kw)
        self.assertEqual((card["schema"], card["adapter_version"]), ("Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2", "q08q10-slice-2"))
        self.assertEqual(card["q08"]["mechanism_version"], "q08-fx-rate-2period-2")
        self.assertEqual(S.replay(card, store, **kw)["status"], "REPLAY_MATCH")
        bad = copy.deepcopy(card)
        bad["q09"]["baseline_main"]["implied_growth_quantity"] = "NOPAT"
        self.assertEqual(S.replay(bad, store, **kw)["status"], "CARD_HASH_MISMATCH")
        old = copy.deepcopy(card)
        old.pop("card_sha256")
        old.update(schema="Q08Q10_SYNTHETIC_ANALYSIS_CARD_v1", adapter_version="q08q10-slice-1")
        old["card_sha256"] = S.jsha(old)
        r = S.replay(old, store, **kw)
        self.assertEqual(r["status"], "CARD_SCHEMA_SUPERSEDED")
        self.assertTrue(r["reasons"])


if __name__ == "__main__":
    unittest.main()
