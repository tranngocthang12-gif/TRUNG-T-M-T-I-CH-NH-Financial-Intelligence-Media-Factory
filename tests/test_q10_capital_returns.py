"""BH05-P1 · Hồi quy giả lập tại chỗ, không cần đọc tệp đề."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from decision_support import q10_capital_returns as cr


CUT = "2026-03-02T10:00:00+07:00"


def request(**data):
    amounts = dict(E=[100] * 6, NCI=[20] * 6, D=[80] * 6,
                   PAT_parent=[16, 16, 8, 20, 24], PAT_group=[18, 18, 10, 22, 26],
                   EBIT=[25, 25, 15, 30, 35], draw=[0] * 5, repay=[0] * 5,
                   issue_cash=[0] * 5, issue_shares=[0] * 5)
    amounts.update(data)
    return dict(spec="BH05-P1", entity="SYNTH_MFG_05", namespace="SYNTHETIC",
                panel="X", scope="CONSOLIDATED", authority="SYNTHETIC_ISSUER",
                money="VND_10^9", shares="COMMON_10^6", years=[2021, 2022, 2023, 2024, 2025],
                assumptions=dict(id="P1", tax="1/5", excess_cash=0, stress_year=2023,
                                 stress_reason="Giả định nhu cầu ngành giảm, cố định trước mọi biến thể.",
                                 fixed_at="2020-12-31T08:00:00+07:00"),
                times_order=["published_at", "available_at", "received_at", "recorded_at"],
                original_times={str(y): f"{y + 1}-03-01T08:00:00+07:00" for y in range(2020, 2026)},
                cutoff=CUT, data=amounts, updates=[])


def update(metric, version, amount, recorded=CUT):
    key = f"X.{metric}.2023.v"
    return dict(id=key + str(version), supersedes=key + str(version - 1), value=amount,
                reason="WITHDRAWN" if amount is None else "RESTATED",
                times=["2026-03-02T09:59:59+07:00"] * 3 + [recorded])


class CapitalReturnsTests(unittest.TestCase):
    def test_research_only(self):
        req = request()
        before = deepcopy(req)
        with patch.object(cr.exp, "evaluate_application", wraps=cr.exp.evaluate_application) as evaluate:
            report = cr.build_report(req)
        self.assertEqual(req, before)
        self.assertEqual(report, json.loads(json.dumps(report, allow_nan=False)))
        evaluate.assert_called_once()
        rule, app = evaluate.call_args.args
        self.assertEqual(rule.lesson_ids, ("BH-5",))
        self.assertEqual(rule.source.tier, "NHỚ")
        self.assertEqual(app.supporting_case_fact_ids, rule.required_fact_ids)
        self.assertEqual(report["application"]["status"], "APPLICABLE_FOR_RESEARCH")
        self.assertIn(rule.question, report["owner_text"])
        expected = dict(tier="NHỚ", verified=False, use="RESEARCH_QUESTION", advantage="UNKNOWN",
                        economic_edge="NOT_VALIDATED", decision_authorized=False,
                        execution_available=False, financial_fact_verified=False, execution_authorized=False)
        self.assertEqual({k: report["controls"][k] for k in expected}, expected)
        with patch.object(cr.Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(ValueError, "sổ"):
                cr.build_report(req)

    def test_same_end_different_stress_and_ties(self):
        first = cr.build_report(request(PAT_parent=[16, 16, 16, 20, 24], EBIT=[25, 25, 25, 30, 35]))
        second = cr.build_report(request(PAT_group=[99] * 5))
        for name in ("roe", "roic"):
            self.assertEqual(first[name][-2:], second[name][-2:])
        self.assertEqual(first["stress_diff"], ["0", "0"])
        self.assertEqual(first["min5_years"], [[2021, 2022, 2023], [2021, 2022, 2023]])
        self.assertEqual(second["roe"], ["4/25", "4/25", "2/25", "1/5", "6/25"])
        self.assertEqual(second["roic"], ["1/10", "1/10", "3/50", "3/25", "7/50"])
        self.assertEqual(second["stress_diff"], ["-2/25", "-1/25"])
        self.assertEqual(second["min5"], ["2/25", "3/50"])
        self.assertNotIn("PAT_group", json.dumps(second["evidence"]))
        self.assertEqual(second["evidence"]["roe"][2],
                         ["X.PAT_parent.2023.v1", "X.E.2022.v1", "X.E.2023.v1"])
        self.assertEqual(len(second["evidence"]["min5"][1]), 23)  # 5 EBIT + 6 * 3 số dư.

    def test_gross_borrowing_and_principal(self):
        req = request(PAT_parent=[16, 16, 16, 20, 24], EBIT=[25, 25, 25, 30, 35],
                      D=[80, 80, 80, 280, 280, 280], draw=[0, 0, 220, 40, 0], repay=[0, 0, 20, 40, 0])
        report = cr.build_report(req)
        self.assertEqual(report["roic"][2:4], ["1/15", "3/50"])
        self.assertEqual(report["min5_years"][1], [2024])
        self.assertEqual(report["stress_diff"][1], "-1/30")
        self.assertEqual(report["pat_change"][2], 4)
        self.assertEqual(report["finance"]["debt_delta"], [0, 0, 200, 0, 0])
        self.assertEqual([report["finance"][k][3] for k in ("draw", "repay")], [40, 40])
        req["data"]["repay"][3] = 39
        with self.assertRaises(ValueError):
            cr.build_report(req)
        req["data"]["repay"][3] = None
        missing = cr.build_report(req)
        self.assertIsNone(missing["finance"]["repay"][3])
        self.assertEqual(missing["finance"]["debt_delta"][3], 0)
        self.assertEqual(missing["roic"], report["roic"])

    def test_issue_requires_separate_evidence(self):
        req = request(E=[100, 100, 100, 200, 200, 200], issue_cash=[0, 0, 100, 0, 0],
                      issue_shares=[0, 0, 10, 0, 0], PAT_parent=[16, 16, 16, 20, 24], EBIT=[25] * 5)
        original = cr.build_report(req)
        self.assertEqual(original["roe"][2], "8/75")
        self.assertEqual(original["roic"][2], "2/25")
        self.assertEqual(original["finance"]["issue_cash"][2], 100)
        for name in ("issue_cash", "issue_shares"):
            req["data"][name][2] = None
        missing = cr.build_report(req)
        self.assertEqual(missing["unknown"], ["X.issue_cash.2023.v1:MISSING", "X.issue_shares.2023.v1:MISSING"])
        self.assertEqual(missing["application"]["status"], "INSUFFICIENT_EVIDENCE")
        for name in ("roe", "roic", "min5", "pat_change"):
            self.assertEqual(missing[name], original[name])

    def test_loss_and_odd_denominator_without_rounding(self):
        report = cr.build_report(request(E=[100, 100, 100, 105, 110, 115],
                                         PAT_parent=[0, 16, -16, 20, 24], EBIT=[25, 25, -25, 30, 35]))
        self.assertEqual(report["roe"][:3], ["0", "4/25", "-32/205"])
        self.assertEqual(report["roic"][2], "-8/81")
        self.assertEqual(report["pat_change"], [16, -32, 36, 4])
        self.assertEqual(report["min5_years"], [[2023], [2023]])
        self.assertEqual(report["evidence"]["finance"]["issue_shares"][2], ["X.issue_shares.2023.v1"])

    def test_debt_missing_is_not_inferred_from_flows(self):
        report = cr.build_report(request(D=[80, 80, 80, None, 80, 80]))
        self.assertEqual(report["finance"]["debt_delta"], [0, 0, None, None, 0])
        self.assertEqual(report["finance"]["draw"], [0] * 5)
        self.assertEqual(report["roic"][2:4], [None, None])
        self.assertEqual(report["roe"][2:4], ["2/25", "1/5"])
        self.assertEqual(report["unknown"], ["X.D.2023.v1:MISSING"])

    def test_withdraw_restore_replay(self):
        req = request()
        times = [CUT, "2026-03-02T10:01:00+07:00", "2026-03-02T10:02:00+07:00",
                 "2026-03-02T10:03:00+07:00"]
        req["updates"] = [update("PAT_parent", 2, None), update("PAT_parent", 3, 6, times[1]),
                          update("NCI", 2, None, times[2]), update("NCI", 3, 24, times[3])]
        early = dict(req, cutoff="2026-03-02T09:59:59.999999+07:00")
        original = cr.build_report(early)
        self.assertEqual(original, cr.build_report(dict(early, updates=[])))
        withdrawn = cr.build_report(req)
        self.assertEqual(withdrawn, cr.build_report(dict(req, stale_summary=original)))
        self.assertEqual(withdrawn["unknown"], ["X.PAT_parent.2023.v2:WITHDRAWN"])
        self.assertEqual(withdrawn["pat_change"], [0, None, None, 4])
        self.assertIsNone(withdrawn["roe"][2])
        self.assertEqual(withdrawn["roic"], original["roic"])
        self.assertEqual(withdrawn["evidence"]["roe"][2], [])
        self.assertNotIn("X.PAT_parent.2023.v1", json.dumps(withdrawn["application"]))
        self.assertEqual(withdrawn["trace"]["history"][-1], req["updates"][0])
        partial = cr.build_report(dict(req, cutoff=times[2]))
        self.assertEqual(partial["min5"], ["3/50", None])
        self.assertEqual(partial["min5_years"], [[2023], None])
        self.assertEqual(partial["pat_change"], [0, -10, 14, 4])
        self.assertEqual(partial["roic"], ["1/10", "1/10", None, None, "7/50"])
        self.assertEqual(partial["prefix"], [r["id"] for r in req["updates"][:3]])
        self.assertNotIn("X.NCI.2023.v3", json.dumps(partial))
        final = cr.build_report(dict(req, cutoff=times[3]))
        self.assertEqual(final["roic"][2:4], ["6/101", "12/101"])
        self.assertEqual(final["stress_diff"], ["-1/10", "-41/1010"])
        for year_index in (2, 3):
            self.assertIn("X.NCI.2023.v3", final["evidence"]["roic"][year_index])
        self.assertEqual(final["unknown"], [])
        self.assertEqual(cr.build_report(early), original)

    def test_equal_amount_different_evidence_and_time(self):
        req = request()
        original = cr.build_report(req)
        req["updates"] = [update("PAT_parent", 2, 8, "2026-03-02T03:00:00.000000000Z")]
        revised = cr.build_report(req)
        self.assertEqual(revised["roe"], original["roe"])
        self.assertIn("X.PAT_parent.2023.v2", revised["evidence"]["stress_diff"][0])
        self.assertEqual(revised["trace"]["history"][-1]["times"], req["updates"][0]["times"])
        req["updates"][0]["times"][-1] = "2026-03-02T03:00:00.000001000Z"
        self.assertEqual(cr.build_report(req), original)
        for axis in range(4):
            bad = deepcopy(req)
            bad["updates"][0]["times"][axis] = "2026-03-02T03:00:00.0000001Z"
            with self.subTest(axis=axis), self.assertRaisesRegex(ValueError, "PRECISION"):
                cr.build_report(bad)

    def test_original_after_cut_and_nonpositive_boundaries(self):
        req = request()
        stamp = "2026-03-02T10:00:00.000001+07:00"
        req["original_times"]["2025"] = stamp
        earlier = cr.build_report(req)
        self.assertNotIn(stamp, json.dumps(earlier))
        self.assertIsNone(earlier["roe"][-1])
        self.assertEqual(earlier["min5"], [None, None])
        self.assertEqual(earlier["stress_diff"], ["-2/25", "-1/25"])
        zero = cr.build_report(request(E=[100, 100, 100, 0, 100, 100]))
        self.assertEqual(zero["roe"][2:4], [None, None])
        self.assertEqual(zero["roic"][2:4], ["2/25", "4/25"])
        self.assertEqual(zero["application"]["status"], "EXCLUDED")
        self.assertEqual(zero["unknown"], ["X.E.2023.v1:NONPOSITIVE_EQUITY_BOUNDARY"])
        ic = cr.build_report(request(NCI=[20, 20, 20, -180, 20, 20]))
        self.assertEqual(ic["roic"][2:4], [None, None])
        self.assertEqual(ic["roe"][2:4], ["2/25", "1/5"])

    def test_refuse_wrong_context_or_chain(self):
        req = request()
        for key, bad in (("namespace", "REAL"), ("scope", "SEPARATE"), ("money", "USD"),
                         ("shares", "COMMON"), ("authority", "OTHER"), ("entity", "SYNTH_MFG_06"),
                         ("times_order", []), ("cutoff", "2026-03-02"), ("years", [2021] * 5),
                         ("id", "arbitrary")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                cr.build_report(dict(req, **{key: bad}))
        for key, bad in (("stress_year", 2024), ("tax", "1/4"), ("excess_cash", False),
                         ("fixed_at", "2025-01-01T00:00:00Z")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                cr.build_report(dict(req, assumptions=dict(req["assumptions"], **{key: bad})))
        for name, bad in (("D", [0] * 5), ("EBIT", [False] * 5), ("PAT_parent", [1.5] * 5),
                          ("draw", [-1] * 5), ("issue_shares", ["1"] * 5)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                cr.build_report(request(**{name: bad}))
        row = update("PAT_parent", 2, None)
        for updates in ([row, row], [dict(row, reason="RESTATED")], [dict(row, times=[CUT])],
                        [dict(row, id="Y.PAT_parent.2023.v2")], [dict(row, supersedes="X.E.2023.v1")],
                        [dict(row, times=row["times"][::-1])], [update("PAT_parent", 3, 1)],
                        [row, update("PAT_parent", 3, 1)], [row, update("D", 2, 80, row["times"][0])]):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                cr.build_report(dict(req, updates=updates))
