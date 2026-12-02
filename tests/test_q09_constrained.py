"""Q09 định giá ràng buộc (port STEADY_STATE / TWO_STAGE_LEAD, không FIXED_RR) — khóa TRƯỚC mã thực thi.

Hợp đồng: docs/Q08Q10_INTEGRATION.md §3. Ca D01–D06 theo #148/7345500418, probe P01–P08 của gói phân xử TTC, ca hồi quy
chọn từ 50 ca Q09 gốc (bản đầy đủ chạy ngoài kho bằng harness gốc + shim, không sửa oracle cũ). Giá trị kỳ vọng tính bằng
oracle độc lập `tests/_q08q10_oracle.py` (Fraction, không import solver). SYNTHETIC ONLY, diagnostic_only.
"""
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import _q08q10_oracle as O                                     # noqa: E402
from decision_support import valuation_constrained as V        # noqa: E402

AVAIL = "2026-03-30T08:00:00+07:00"
FY25 = {"start": "2025-01-01", "end": "2025-12-31", "basis": "FY"}
FY26 = {"start": "2026-01-01", "end": "2026-12-31", "basis": "FY"}
BAL = {"start": "2025-12-31", "end": "2025-12-31", "basis": "INSTANT"}
CTX = {"entity": "SYNTH_STEEL", "scope": "CONSOLIDATED", "currency": "VND", "base_period": dict(FY25),
       "balance_date": "2025-12-31", "valuation_date": "2025-12-31", "cutoff": "2026-04-15T09:00:00+07:00"}
FORBIDDEN = {"mean", "average", "avg", "point", "recommend", "recommendation", "action", "buy", "sell", "target"}
ALLOWED_TARGET_KEYS = {"target_enterprise_value", "target_price"}


def _q(value, unit_, currency_, period_, ref, kind="Q06_RESOLVED_SYNTHETIC", **over):
    d = {"value": value, "unit": unit_, "currency": currency_, "entity": "SYNTH_STEEL", "scope": "CONSOLIDATED",
         "period": dict(period_), "available_at": AVAIL, "provenance": {"kind": kind, "ref": f"test:{ref}"}}
    d.update(over)
    return d


def flow(v, ref="flow", **over):
    return _q(v, "VND_BN", "VND", FY25, ref, **over)


def bal(v, ref="bal", unit="VND_BN", **over):
    return _q(v, unit, "VND" if unit == "VND_BN" else "NONE", BAL, ref, **over)


def ratio(v, ref="tax", **over):
    return _q(v, "RATIO", "NONE", FY25, ref, **over)


def nopat1(v, kind="SYNTHETIC_ASSUMPTION"):
    return _q(v, "VND_BN", "VND", FY26, "nopat1", kind=kind)


def rate(v, aid):
    return {"value": v, "unit": "RATE_PER_YEAR", "assumption_id": aid, "kind": "SYNTHETIC_ASSUMPTION"}


def price(v, date="2025-12-31", **over):
    d = {"value": v, "unit": "VND_PER_SHARE", "currency": "VND", "entity": "SYNTH_STEEL", "price_date": date,
         "available_at": "2025-12-31T15:00:00+07:00", "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "test:price"}}
    d.update(over)
    return d


def ev_target(v):
    return {"enterprise_value": {"value": v, "unit": "VND_BN", "currency": "VND", "assumption_id": "T_EV",
                                 "kind": "SYNTHETIC_ASSUMPTION"}}


def frac(x):
    x = F(x)
    return f"{x.numerator}/{x.denominator}"


def ts_spec(n1="8400", years=5, wacc="0.10", roic_new="0.15", gT="0.03", rT="0.12"):
    return {"kind": "TWO_STAGE_LEAD", "discount_basis": "WACC", "nopat_next": nopat1(n1), "years": years,
            "wacc": rate(wacc, "A_WACC"), "roic_new": rate(roic_new, "A_ROIC_NEW"),
            "terminal_growth": rate(gT, "A_GT"), "roic_terminal": rate(rT, "A_RT")}


def ss_spec(n1="8400", wacc="0.10", roic_new="0.15"):
    return {"kind": "STEADY_STATE", "discount_basis": "WACC", "nopat_next": nopat1(n1),
            "wacc": rate(wacc, "A_WACC"), "roic_new": rate(roic_new, "A_ROIC_NEW")}


TS_MIX = ts_spec(years=10, roic_new="0.20", gT="0.04", rT=frac(O.RT_MIX))
TS_LOW = ts_spec(years=10, roic_new="0.08", gT="0.04", rT="0.10")
CLAIMS = {"net_debt": bal("20000", "net_debt"), "diluted_shares": bal("6150", "shares", unit="MN_SHARES")}
D_SAME = {"g_lo": "-0.05", "g_hi": "0.15"}
D_MIX = {"g_lo": "-0.05", "g_hi": "0.20"}


def bridge(**over):
    b = {"ebit": flow("10000", "ebit"), "tax_rate": ratio("0.20"), "nopat": flow("8000", "nopat"),
         "da": flow("5000", "da"), "capex": flow("9000", "capex"), "delta_nwc": flow("1500", "dnwc"),
         "interest_expense": flow("1800", "interest"), "fcff_reported": flow("2500", "fcff_rep")}
    b.update(over)
    return b


def keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from keys(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from keys(v)


class Invariants(unittest.TestCase):
    def assertInvariants(self, out):
        self.assertIs(out["diagnostic_only"], True)
        self.assertIs(out["decision_authorized"], False)
        self.assertIs(out["real_case_authorized"], False)
        self.assertEqual(out["economic_edge"], "NOT_VALIDATED")
        bad = {k for k in keys(out) if k not in ALLOWED_TARGET_KEYS and FORBIDDEN & set(k.lower().split("_"))}
        self.assertFalse(bad, bad)

    def refuse(self, status, fn, *args):
        with self.assertRaises(V.Refuse) as cm:
            fn(*args)
        self.assertEqual(cm.exception.status, status, cm.exception.reason)
        return cm.exception


class BridgeTests(Invariants):
    def test_acceptance_seed_base_bridge(self):
        out = V.fcff_bridge(bridge(), CTX)
        self.assertEqual((out["nopat"], out["fcff"], out["net_reinvestment"]), (F(8000), F(2500), F(5500)))
        self.assertEqual(out["reinvestment_rate"], F(11, 16))
        self.assertEqual(out["available_at"], AVAIL)

    def test_fcff_identity_is_the_single_formula(self):
        r = V.fcff_identity(F(9000), F(1, 5), F(5000), F(9200), F(1600))
        self.assertEqual((r["nopat"], r["fcff"], r["net_reinvestment"]), (F(7200), F(1400), F(5800)))
        self.refuse("INVALID_INPUT", V.fcff_identity, F(1), F(1), F(0), F(0), F(0))

    def test_d02_zero_interest_is_not_a_double_count(self):            # P03
        out = V.fcff_bridge(bridge(interest_expense=flow("0", "interest")), CTX)
        self.assertEqual(out["fcff"], F(2500))
        out = V.fcff_bridge({k: v for k, v in bridge().items() if k != "interest_expense"}, CTX)
        self.assertEqual(out["fcff"], F(2500))

    def test_d02_interest_actually_subtracted_is_detected(self):
        self.refuse("INTEREST_DOUBLE_COUNT", V.fcff_bridge, bridge(fcff_reported=flow("1060", "fcff_rep")), CTX)
        self.refuse("BRIDGE_INCONSISTENT", V.fcff_bridge,
                    bridge(nopat=flow("6560", "nopat"), fcff_reported=flow("1060", "fcff_rep")), CTX)
        self.refuse("BRIDGE_INCONSISTENT", V.fcff_bridge, bridge(fcff_reported=flow("2400", "fcff_rep")), CTX)

    def test_negative_base_fcff_kept_when_nopat_positive(self):          # C5
        out = V.fcff_bridge(bridge(capex=flow("15000", "capex"), fcff_reported=flow("-3500", "fcff_rep")), CTX)
        self.assertEqual(out["fcff"], F(-3500))
        self.assertTrue(any(f.startswith("BASE_FCFF_NONPOSITIVE") for f in out["flags"]))
        out = V.fcff_bridge(bridge(delta_nwc=flow("-2000", "dnwc"), fcff_reported=flow("6000", "fcff_rep")), CTX)
        self.assertTrue(any(f.startswith("NWC_RELEASE_IN_BASE_YEAR") for f in out["flags"]))   # C4

    def test_d04_metadata_must_be_typed_and_nonempty(self):            # P05
        bare = {k: {kk: vv for kk, vv in v.items() if kk not in ("period", "scope")} for k, v in bridge().items()}
        ctx = {k: v for k, v in CTX.items() if k not in ("base_period", "scope")}
        self.refuse("METADATA_INVALID", V.fcff_bridge, bare, ctx)
        self.refuse("METADATA_INVALID", V.fcff_bridge, bare, CTX)
        for field, bad in (("period", None), ("period", "FY2025"), ("entity", ""), ("entity", None),
                           ("available_at", "2026-03-30T08:00:00"), ("available_at", None), ("provenance", None),
                           ("provenance", {"kind": "Q06_RESOLVED_SYNTHETIC", "ref": ""}),
                           ("period", {"start": "2025-01-01", "end": "2025-07-19", "basis": "FY"})):
            with self.subTest(field=field, bad=bad):
                self.refuse("METADATA_INVALID", V.fcff_bridge, bridge(da=flow("5000", "da", **{field: bad})), CTX)

    def test_d04_wrong_but_typed_metadata_is_a_mismatch(self):
        fy24 = {"start": "2024-01-01", "end": "2024-12-31", "basis": "FY"}
        for over, status in (({"period": fy24}, "PERIOD_SCOPE_MISMATCH"), ({"scope": "SEPARATE"}, "PERIOD_SCOPE_MISMATCH"),
                             ({"entity": "SYNTH_OTHER"}, "PERIOD_SCOPE_MISMATCH"), ({"currency": "USD"}, "UNIT_MISMATCH"),
                             ({"unit": "VND_MN"}, "UNIT_MISMATCH"),
                             ({"available_at": "2026-04-16T09:00:00+07:00"}, "AS_OF_VIOLATION"),
                             ({"provenance": {"kind": "VERIFIED", "ref": "self-declared"}}, "CLAIM_NOT_ACCEPTED"),
                             ({"provenance": {"kind": "Q06_VERIFIED_REAL", "ref": "x"}}, "CLAIM_NOT_ACCEPTED")):
            with self.subTest(over=over):
                self.refuse(status, V.fcff_bridge, bridge(capex=flow("9000", "capex", **over)), CTX)

    def test_nonfinite_and_float_inputs_are_structured_refusals(self):
        for bad in ("NaN", "Infinity", "-inf", "1e400", 0.1, True, None, "1_000", " 5", "5e"):
            with self.subTest(bad=bad):
                status = "MISSING_INPUT" if bad is None else "INVALID_INPUT"
                self.refuse(status, V.fcff_bridge, bridge(da=flow(bad, "da")), CTX)


class EquityBridgeTests(Invariants):
    def test_one_representation_of_cash_and_dilution(self):
        out = V.equity_bridge({"gross_debt": bal("25000"), "cash": bal("5000"),
                               "basic_shares": bal("6000", unit="MN_SHARES"),
                               "dilutive_shares": bal("150", unit="MN_SHARES")}, CTX)
        self.assertEqual((out["net_debt"], out["diluted_shares"], out["other_claims"]), (F(20000), F(6150), F(0)))
        self.refuse("CASH_DOUBLE_COUNT_RISK", V.equity_bridge, dict(CLAIMS, cash=bal("5000")), CTX)
        self.refuse("DILUTION_DOUBLE_COUNT_RISK", V.equity_bridge,
                    dict(CLAIMS, basic_shares=bal("6000", unit="MN_SHARES")), CTX)
        out = V.equity_bridge(dict(CLAIMS, minority_interest=bal("300"), preferred=bal("200")), CTX)
        self.assertEqual(out["other_claims"], F(500))
        self.refuse("PERIOD_SCOPE_MISMATCH", V.equity_bridge, dict(CLAIMS, minority_interest=bal("300", scope="SEPARATE")), CTX)
        self.refuse("INVALID_INPUT", V.equity_bridge, dict(CLAIMS, diluted_shares=bal("0", unit="MN_SHARES")), CTX)
        self.refuse("MISSING_INPUT", V.equity_bridge, {"net_debt": bal("20000")}, CTX)


class DomainTests(Invariants):
    """D01: forward và reverse dùng CÙNG hàm kiểm miền, cùng metadata, cùng lý do."""

    def test_p01_growth_above_roic_outside_self_financing_domain(self):
        f = V.forward(ts_spec(), CLAIMS, CTX, "0.16")
        r = V.reverse(ts_spec(), CLAIMS, CTX, ev_target(frac(O.ev_same(F(16, 100)))), {"g_lo": "0", "g_hi": "0.16"})
        self.assertEqual((f["status"], r["status"]), ("OUTSIDE_DOMAIN", "OUTSIDE_DOMAIN"))
        self.assertEqual(f["domain_rule"], r["domain_rule"])
        self.assertIn("SELF_FINANCING", f["reason"])
        self.assertIn("SELF_FINANCING", r["reason"])
        self.assertInvariants(f)
        self.assertInvariants(r)
        self.assertEqual(V.forward(ts_spec(), CLAIMS, CTX, "0.15")["status"], "OK")      # RR = 1 là biên được phép

    def test_p02_growth_below_floor(self):
        f = V.forward(ts_spec(), CLAIMS, CTX, "-0.2")
        r = V.reverse(ts_spec(), CLAIMS, CTX, {"price": price("12500")}, {"g_lo": "-0.2", "g_hi": "0.1"})
        self.assertEqual((f["status"], r["status"]), ("OUTSIDE_DOMAIN", "OUTSIDE_DOMAIN"))
        self.assertIn("G_FLOOR", f["reason"])
        self.assertIn("G_FLOOR", r["reason"])
        self.assertEqual(V.forward(ts_spec(), CLAIMS, CTX, "-0.1")["status"], "OK")

    def test_model_parameter_domain(self):
        for spec, status in ((ts_spec(roic_new="0"), "UNSUPPORTED"), (ts_spec(roic_new="1.5"), "UNSUPPORTED"),
                             (ts_spec(n1="-100"), "UNSUPPORTED"), (ts_spec(gT="0.03", rT="0.02"), "OUTSIDE_DOMAIN"),
                             (dict(ts_spec(), discount_basis="COST_OF_EQUITY"), "BASIS_MISMATCH"),
                             ({"kind": "CUSTOM_BUMP", "discount_basis": "WACC"}, "INCOMPLETE_UNCERTIFIED_MODEL"),
                             ({"kind": "FIXED_RR", "discount_basis": "WACC"}, "INCOMPLETE_UNCERTIFIED_MODEL"),
                             ({k: v for k, v in ts_spec().items() if k != "roic_new"}, "MISSING_INPUT"),
                             (dict(ts_spec(), years=0), "INVALID_INPUT"), (dict(ts_spec(), years=True), "INVALID_INPUT")):
            with self.subTest(spec=spec.get("kind"), status=status):
                self.assertEqual(V.forward(spec, CLAIMS, CTX, "0.05")["status"], status)
                self.assertEqual(V.reverse(spec, CLAIMS, CTX, {"price": price("12500")}, D_SAME)["status"], status)

    def test_steady_state_growth_must_stay_below_wacc(self):
        self.assertEqual(V.forward(ss_spec(), CLAIMS, CTX, "0.1")["status"], "OUTSIDE_DOMAIN")
        self.assertEqual(V.forward(ss_spec(), CLAIMS, CTX, "0.09")["status"], "OK")


class SpreadAndStabilityTests(Invariants):
    def test_exact_decimal_policy_constants(self):
        self.assertEqual(V.SPREAD_FLOOR, F(1, 100))
        self.assertEqual(V.TERMINAL_CAP, F(99, 100))

    def test_p06_exact_spread_boundary_is_not_review(self):
        target = ev_target(frac(O.ev_steady(F(8400), F(5, 100), F(1, 10), F(15, 100))))
        r = V.reverse(ss_spec(), CLAIMS, CTX, target, {"g_lo": "0", "g_hi": "0.09"})
        self.assertEqual(r["status"], "UNIQUE_ROOT")
        self.assertEqual(r["roots"][0]["g_mid"], F(5, 100))
        self.assertEqual(V.reverse(ss_spec(), CLAIMS, CTX, target, {"g_lo": "0", "g_hi": "0.0901"})["status"], "NEEDS_REVIEW")
        self.assertEqual(V.forward(ss_spec(), CLAIMS, CTX, "0.09")["status"], "OK")
        self.assertEqual(V.forward(ss_spec(), CLAIMS, CTX, "0.0901")["status"], "NEEDS_REVIEW")
        ok = V.forward(ts_spec(gT="0.09", rT="0.12"), CLAIMS, CTX, "0.05")
        self.assertNotIn("SPREAD", " ".join(ok["reasons"]))
        narrow = V.forward(ts_spec(gT="0.0901", rT="0.12"), CLAIMS, CTX, "0.05")
        self.assertEqual(narrow["status"], "NEEDS_REVIEW")
        self.assertTrue(any("SPREAD" in x for x in narrow["reasons"]))
        self.assertEqual(V.reverse(ts_spec(gT="0.095"), CLAIMS, CTX, {"price": price("12500")}, D_SAME)["status"],
                         "NEEDS_REVIEW")                                                            # D1 gốc

    def test_p04_per_root_stability_matches_forward(self):            # D03
        spec = ts_spec(years=2, wacc="0.02", roic_new="0.15", gT="0.01", rT="0.12")
        f = V.forward(spec, CLAIMS, CTX, "0.15")
        ev = O.ev_two_stage(F(8400), F(15, 100), N=2, W=F(2, 100), R=F(15, 100), gT=F(1, 100), RT=F(12, 100))
        self.assertEqual(f["status"], "NEEDS_REVIEW")
        self.assertEqual(f["pv_terminal_fraction"], ev[1] / ev[0])
        self.assertEqual(f["pv_terminal_fraction"], F(101, 102))
        r = V.reverse(spec, CLAIMS, CTX, ev_target(frac(ev[0])), {"g_lo": "0", "g_hi": "0.15"})
        self.assertEqual(r["status"], "UNIQUE_ROOT")                    # chứng nhận toán học giữ nguyên
        self.assertEqual(r["eligibility"]["status"], "ROOTS_NEED_REVIEW")
        root = r["roots"][0]
        self.assertEqual(root["g_mid"], F(15, 100))
        self.assertEqual(root["stability"]["pv_terminal_fraction"], F(101, 102))
        self.assertIn("TERMINAL_FRACTION_ABOVE_CAP", root["stability"]["reasons"])
        self.assertEqual(root["stability"], f["stability"])          # cùng hàm, cùng nghĩa
        self.assertIn("BOUNDARY_ROOT", root["root_flags"])           # cờ riêng của nghiệm, tách khỏi ổn định

    def test_stable_root_is_eligible_for_diagnostic_only(self):
        r = V.reverse(ts_spec(), CLAIMS, CTX, ev_target(frac(O.ev_same(F(15, 100)))), D_SAME)
        self.assertEqual(r["status"], "UNIQUE_ROOT")
        self.assertIn("BOUNDARY_ROOT", r["flags"])                     # B6
        self.assertEqual(r["roots"][0]["g_mid"], F(15, 100))
        self.assertTrue(r["roots"][0]["exact"])
        self.assertIn("BOUNDARY_ROOT", r["roots"][0]["root_flags"])
        self.assertEqual(r["roots"][0]["eligibility"], "NEEDS_REVIEW")      # nghiệm chạm biên miền khai báo
        self.assertEqual(r["eligibility"]["status"], "ROOTS_NEED_REVIEW")
        r = V.reverse(ts_spec(), CLAIMS, CTX, ev_target(frac(O.ev_same(F(5, 100)))), D_SAME)
        self.assertEqual(r["eligibility"]["status"], "ALL_ROOTS_STABLE")
        self.assertEqual((r["roots"][0]["stability"]["reasons"], r["roots"][0]["root_flags"]), ([], []))
        self.assertEqual(r["roots"][0]["eligibility"], "STABLE_FOR_DIAGNOSTIC")
        self.assertInvariants(r)


class RootCertificationTests(Invariants):
    """D05: bội nghiệm đúng khoảng/điểm, hằng tách riêng, giới hạn tài nguyên có cấu trúc."""

    @staticmethod
    def poly(*roots_mult):
        p = [F(1)]
        for r, m in roots_mult:
            for _ in range(m):
                p = [(p[i - 1] if i else 0) - r * (p[i] if i < len(p) else 0) for i in range(len(p) + 1)]
        return p

    def test_p08_close_roots_have_their_own_multiplicity(self):
        eps = F(1, 10 ** 16)
        cert = V.certify_roots(self.poly((F(0), 1), (-eps, 2)), -2 * eps, F(0))
        got = [(r["lo"], r["hi"], r["multiplicity"]) for r in cert["roots"]]
        self.assertEqual(got, [(-eps, -eps, 2), (F(0), F(0), 1)])
        self.assertTrue(cert["roots"][1]["at_boundary"])

    def test_close_irrational_like_isolation_and_triple_root(self):
        a, b = F(1, 10), F(1, 10) + F(1, 10 ** 20)
        cert = V.certify_roots(self.poly((a, 1), (b, 2)), F(0), F(1, 5))
        self.assertEqual([r["multiplicity"] for r in cert["roots"]], [1, 2])
        self.assertTrue(cert["roots"][0]["lo"] <= a <= cert["roots"][0]["hi"] < b)
        self.assertTrue(cert["roots"][0]["hi"] < b <= cert["roots"][1]["hi"])
        cert = V.certify_roots(self.poly((F(1, 3), 3), (F(1, 2), 1)), F(0), F(1))
        self.assertEqual([r["multiplicity"] for r in cert["roots"]], [3, 1])

    def test_squarefree_decomposition_reconstructs(self):
        p = self.poly((F(1, 3), 3), (F(1, 2), 1), (F(-2), 2))
        parts = V.squarefree_decomposition(p)
        self.assertEqual(sum(k * (len(f) - 1) for k, f in parts), len(p) - 1)
        self.assertEqual(sorted(k for k, _ in parts), [1, 2, 3])

    def test_constant_and_zero_polynomials(self):
        self.assertTrue(V.certify_roots([], F(0), F(1))["continuum"])
        c = V.certify_roots([F(3)], F(0), F(1))
        self.assertEqual((c["continuum"], c["roots"], c["proof"]), (False, [], "CONSTANT_NONZERO"))

    def test_resource_bounds_are_structured(self):
        self.refuse("INCOMPLETE_UNCERTIFIED_MODEL", V.certify_roots, [F(1)] * 32, F(0), F(1))
        self.refuse("INCOMPLETE_UNCERTIFIED_MODEL", V.certify_roots, [F(2) ** 30000, F(1), F(1)], F(0), F(1))

    def test_p07_single_year_is_constant_not_monotone(self):
        spec = ts_spec(years=1)
        ev = O.ev_two_stage(F(8400), F(5, 100), N=1)[0]
        r = V.reverse(spec, CLAIMS, CTX, ev_target(frac(ev)), {"g_lo": "0", "g_hi": "0.1"})
        self.assertEqual(r["status"], "ROOT_CONTINUUM")
        self.assertEqual(r["proof"]["shape"], "CONSTANT_IN_G")
        self.assertEqual(r["eligibility"]["status"], "NOT_APPLICABLE")
        r = V.reverse(spec, CLAIMS, CTX, ev_target(frac(ev + 1)), {"g_lo": "0", "g_hi": "0.1"})
        self.assertEqual((r["status"], r["proof"]["shape"]), ("NO_ROOT_PROVEN", "CONSTANT_IN_G"))


class RegressionSubsetTests(Invariants):
    """Ca chọn từ 50 ca Q09 gốc, hợp đồng typed (mapping công khai ở docs §3.6). Không phải holdout."""

    def roots(self, r):
        return [x["g_mid"] for x in r["roots"]]

    def test_b3_continuum_and_flat_no_root(self):
        r = V.reverse(ss_spec(roic_new="0.10"), CLAIMS, CTX, ev_target("84000"), {"g_lo": "-0.05", "g_hi": "0.08"})
        self.assertEqual(r["status"], "ROOT_CONTINUUM")
        r = V.reverse(ss_spec(roic_new="0.10"), CLAIMS, CTX, ev_target("90000"), {"g_lo": "-0.05", "g_hi": "0.08"})
        self.assertEqual(r["status"], "NO_ROOT_PROVEN")

    def test_b1_b2_steady_state_closed_form(self):
        for roic, px in (("0.15", "12000"), ("0.08", "9500")):
            target = F(px) * 6150 / 1000 + 20000
            R = F(roic)
            g = (target * F(1, 10) - 8400) / (target - 8400 / R)        # nghiệm đóng của tử số tuyến tính
            r = V.reverse(ss_spec(roic_new=roic), CLAIMS, CTX, {"price": price(px)}, {"g_lo": "-0.05", "g_hi": "0.08"})
            self.assertEqual(r["status"], "UNIQUE_ROOT")
            self.assertLessEqual(abs(r["roots"][0]["g_mid"] - g), F(1, 10 ** 12))
            self.assertEqual(r["roots"][0]["value_slope_sign"], 1 if R > F(1, 10) else -1)

    def test_b7_two_roots_b8_tangent_b10_none_b6m_boundary_plus(self):
        r = V.reverse(TS_MIX, CLAIMS, CTX, ev_target(frac(O.ev_mix(F(18, 100)))), D_MIX)
        want = O.roots_by_scan(lambda g: O.ev_mix(g) - O.ev_mix(F(18, 100)), F(-5, 100), F(20, 100), steps=500)
        self.assertEqual(r["status"], "MULTIPLE_ROOTS")
        self.assertEqual(len(r["roots"]), len(want))
        for got, w in zip(self.roots(r), want):
            self.assertLessEqual(abs(got - w), F(1, 10 ** 12))
        self.assertNotIn("roots_mean", r)
        r = V.reverse(TS_MIX, CLAIMS, CTX, ev_target(frac(O.ev_mix(F(11, 100)))), D_MIX)
        self.assertEqual((r["status"], r["roots"][0]["multiplicity"]), ("UNIQUE_ROOT", 2))
        self.assertIn("TANGENT_ROOT", r["flags"])
        self.assertLessEqual(abs(r["roots"][0]["g_mid"] - F(11, 100)), F(1, 10 ** 12))
        self.assertIn("TANGENT_ROOT", r["roots"][0]["root_flags"])
        self.assertEqual(r["roots"][0]["eligibility"], "NEEDS_REVIEW")
        self.assertEqual(r["eligibility"]["status"], "ROOTS_NEED_REVIEW")
        r = V.reverse(TS_MIX, CLAIMS, CTX, ev_target(frac(O.ev_mix(F(11, 100)) + F(1, 1000))), D_MIX)
        self.assertEqual(r["status"], "NO_ROOT_PROVEN")
        r = V.reverse(TS_MIX, CLAIMS, CTX, ev_target(frac(O.ev_mix(F(20, 100)))), D_MIX)
        self.assertEqual(r["status"], "MULTIPLE_ROOTS")
        self.assertIn("BOUNDARY_ROOT", r["flags"])

    def test_c1_growth_destroys_value_below_wacc_and_c2_domain(self):
        r = V.reverse(TS_LOW, CLAIMS, CTX, {"price": price("9500")}, {"g_lo": "-0.05", "g_hi": "0.08"})
        self.assertEqual(r["status"], "UNIQUE_ROOT")
        self.assertEqual(r["roots"][0]["value_slope_sign"], -1)
        self.assertLessEqual(r["roots"][0]["reinvestment_rate_at_root"], 1)
        r = V.reverse(TS_LOW, CLAIMS, CTX, {"price": price("9500")}, {"g_lo": "-0.05", "g_hi": "0.12"})
        self.assertEqual(r["status"], "OUTSIDE_DOMAIN")

    def test_b4_unique_root_matches_independent_scan(self):
        target = F(12500) * 6150 / 1000 + 20000
        r = V.reverse(ts_spec(), CLAIMS, CTX, {"price": price("12500")}, D_SAME)
        want = O.roots_by_scan(lambda g: O.ev_same(g) - target, F(-5, 100), F(15, 100), steps=200)
        self.assertEqual(r["status"], "UNIQUE_ROOT")
        self.assertLessEqual(abs(r["roots"][0]["g_mid"] - want[0]), F(1, 10 ** 12))
        self.assertLessEqual(abs(r["roots"][0]["residual_ev_vnd_bn_at_mid"]), F(1, 10 ** 6))
        self.assertEqual(r["target_enterprise_value"], target)
        self.assertEqual(r["proof"]["shape"], "MONOTONE")
        self.assertInvariants(r)

    def test_error_statuses_from_original_suite(self):
        cases = (
            (CLAIMS, {"price": price("0")}, "INVALID_INPUT"),
            (CLAIMS, {"price": price("-5")}, "INVALID_INPUT"),
            (CLAIMS, {"price": price("12500", date="2026-03-31")}, "PERIOD_SCOPE_MISMATCH"),
            ({"net_debt": bal("20000", unit="VND_MN"), "diluted_shares": CLAIMS["diluted_shares"]},
             {"price": price("12500")}, "UNIT_MISMATCH"),
            ({"net_debt": bal("20000", period={"start": "2024-12-31", "end": "2024-12-31", "basis": "INSTANT"}),
              "diluted_shares": CLAIMS["diluted_shares"]}, {"price": price("12500")}, "PERIOD_SCOPE_MISMATCH"),
        )
        for claims, target, status in cases:
            with self.subTest(status=status, target=target):
                self.assertEqual(V.reverse(ts_spec(), claims, CTX, target, D_SAME)["status"], status)
        f = V.forward(ts_spec(), {"net_debt": bal("200000"), "diluted_shares": CLAIMS["diluted_shares"]}, CTX, "0.05")
        self.assertEqual(f["status"], "OK")
        self.assertTrue(any(x.startswith("EQUITY_NONPOSITIVE") for x in f["reasons"]))       # D11
        self.assertLess(f["value_per_share"], 0)                                              # không kẹp về 0
        heavy = V.forward(ts_spec(years=1, gT="0.09", rT="0.12"), CLAIMS, CTX, "0.05")         # D2
        self.assertEqual(heavy["status"], "NEEDS_REVIEW")


class BridgeToForecastTests(Invariants):
    """D06: cầu đã kiểm -> NOPAT_1 qua công thức chuyển kỳ; xuôi/ngược cùng input; đối soát không cộng dòng tiền."""

    def link(self, delta="-480", rho="0.12"):
        b = V.fcff_bridge(bridge(), CTX)
        return V.nopat_next_from_bridge(b, rho=rate(rho, "A_RHO") | {"unit": "RATIO"}, delta_nopat=F(delta),
                                        next_period=dict(FY26), ctx=CTX)

    def test_nopat_next_is_derived_with_formula_and_lineage(self):
        n1 = self.link()
        self.assertEqual(n1["value"], F(8180))
        self.assertEqual(n1["provenance"]["kind"], "DERIVED_FROM_BRIDGE")
        self.assertIn("NOPAT_0", n1["provenance"]["formula"])
        self.assertEqual(n1["period"], FY26)
        spec = dict(ts_spec(), nopat_next=n1)
        f = V.forward(spec, CLAIMS, CTX, "0.05")
        self.assertEqual(f["status"], "OK")
        self.assertEqual(f["nopat_next_provenance"]["kind"], "DERIVED_FROM_BRIDGE")
        self.assertEqual(f["enterprise_value"], O.ev_two_stage(F(8180), F(5, 100))[0])

    def test_forward_and_reverse_share_input_and_basis(self):
        spec = dict(ts_spec(), nopat_next=self.link())
        r = V.reverse(spec, CLAIMS, CTX, {"price": price("12800")}, D_SAME)
        self.assertEqual(r["status"], "UNIQUE_ROOT")
        g = r["roots"][0]["g_mid"]
        f = V.forward(spec, CLAIMS, CTX, g)
        self.assertLessEqual(abs(f["enterprise_value"] - r["target_enterprise_value"]), F(1, 10 ** 6))
        self.assertEqual(f["input_digest"], r["input_digest"])

    def test_missing_transition_assumption_is_not_zero(self):
        b = V.fcff_bridge(bridge(), CTX)
        self.refuse("MISSING_INPUT", V.nopat_next_from_bridge, b, None, F(0), dict(FY26), CTX)
        bad = V.fcff_bridge(bridge(ebit=flow("-100", "ebit"), nopat=flow("-80", "nopat"), fcff_reported=flow("-5580", "fcff_rep")), CTX)
        self.refuse("UNSUPPORTED", V.nopat_next_from_bridge, bad, rate("0.12", "A_RHO") | {"unit": "RATIO"}, F(0),
                    dict(FY26), CTX)

    def test_reconciliation_does_not_add_cash_flows_to_primary(self):
        spec = dict(ts_spec(n1="8180"))
        zero = V.reconcile_explicit_path(spec, CLAIMS, CTX, "0.05",
                                         deltas=[{"nopat": F(-480), "fcff": F(-480) * (1 - F(5, 100) / F(15, 100))},
                                                 {"nopat": F(-480) * F(105, 100),
                                                  "fcff": F(-480) * F(105, 100) * (1 - F(5, 100) / F(15, 100))}])
        self.assertEqual(zero["reconciliation_enterprise_value"], zero["primary_enterprise_value"])
        d = [{"nopat": F(-480), "fcff": F(-780)}, {"nopat": F("366.78"), "fcff": F("216.3675")}]
        out = V.reconcile_explicit_path(spec, CLAIMS, CTX, "0.05", deltas=d)
        self.assertEqual(out["primary_enterprise_value"], O.ev_two_stage(F(8180), F(5, 100))[0])
        self.assertEqual(out["primary_enterprise_value"], V.forward(spec, CLAIMS, CTX, "0.05")["enterprise_value"])
        base1 = F(8180) + 480
        flows_b, _ = O.two_stage_flows(base1, F(5, 100))
        flows = [flows_b[0] - 780, flows_b[1] + F("216.3675")]
        nop = base1 * F(105, 100) + F("366.78")
        for t in range(3, 6):
            nop *= F(105, 100)
            flows.append(nop * (1 - (F(5, 100) / F(15, 100) if t < 5 else F(3, 100) / F(12, 100))))
        want = sum(cf / F(11, 10) ** t for t, cf in enumerate(flows, 1)) + \
            nop * F(103, 100) * (1 - F(1, 4)) / F(7, 100) / F(11, 10) ** 5
        self.assertEqual(out["reconciliation_enterprise_value"], want)
        self.assertEqual(out["difference"], want - out["primary_enterprise_value"])
        self.assertEqual(out["role"], "RECONCILIATION_ONLY_NOT_ADDED")
        self.assertInvariants(out)


if __name__ == "__main__":
    unittest.main()
