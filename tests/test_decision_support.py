"""Economic-meaning and safety regressions, using fictional data only."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import yaml

from decision_support.decision import evaluate_case
from decision_support.facts import Fact, FactBook
from decision_support.policy import ROOT, PolicyError, load_policy, require_legacy_research
from decision_support.valuation import dcf, expectation_surface, implied_growth


class DecisionSupportTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((ROOT / "examples/decision_case.synthetic.json").read_text())
        self.policy = load_policy()

    def evaluate(self, case=None, evaluated_at=None):
        case = self.case if case is None else case
        return evaluate_case(case, self.policy, evaluated_at=evaluated_at or case["as_of"])

    def set_price(self, price):
        next(f for f in self.case["facts"] if f["metric"] == "last_price")["value"] = price

    def hold(self, quantity, price):
        self.set_price(price)
        self.case["portfolio"]["current_quantity"] = quantity
        self.case["portfolio"]["sector_exposure_value"] = quantity * price

    def test_synthetic_buy_has_risk_limits_and_no_live_rights(self):
        card = self.evaluate()
        self.assertEqual(card["action"], "BUY", card)
        self.assertLessEqual(card["proposed_quantity"] * 5000, card["risk_limits"]["max_position_value"])
        self.assertFalse(card["live_order_authorized"])
        self.assertFalse(card["valuation"]["gap_is_return_forecast"])
        self.assertEqual(card["economic_validation"], "NOT_VALIDATED")

    def test_same_price_waits_without_position_and_holds_existing(self):
        self.set_price(10000)
        self.assertEqual(self.evaluate()["action"], "WAIT")
        self.hold(1000, 10000)
        self.assertEqual(self.evaluate()["action"], "HOLD")

    def test_thesis_exit_is_distinct_from_input_failure(self):
        self.hold(1000, 10000)
        self.case["thesis"]["status"] = "INVALID"
        self.assertEqual(self.evaluate()["action"], "EXIT")
        self.case["facts"][0]["review_status"] = "DRAFT"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")
        self.assertEqual(self.evaluate()["proposed_quantity"], 0)

    def test_broken_semantics_cannot_reuse_matching_number(self):
        self.case["facts"][0]["metric"] = "net_income"
        card = self.evaluate()
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertIn("normalized_fcff", card["reasons"][0])

    def test_unit_scope_and_period_are_part_of_fact_identity(self):
        original = deepcopy(self.case)
        for key, value in (("unit", "thousand_currency"), ("scope", "standalone"), ("period_end", "2024-12-31")):
            with self.subTest(key=key):
                self.case = deepcopy(original)
                self.case["facts"][0][key] = value
                self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_unavailable_future_fact_and_expiry_block_new_risk(self):
        self.case["facts"][0]["available_at"] = "2026-12-02T00:00:00Z"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")
        self.setUp()
        self.assertEqual(self.evaluate(evaluated_at="2026-12-10T00:00:00Z")["action"], "NEEDS_REVIEW")

    def test_stale_market_data_is_not_a_valid_low_price(self):
        self.case["facts"][3]["available_at"] = "2026-10-01T00:00:00Z"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_cash_sector_and_liquidity_can_each_veto_purchase(self):
        for field in ("cash", "sector", "liquidity"):
            with self.subTest(field=field):
                self.setUp()
                if field == "cash":
                    self.case["portfolio"]["available_cash"] = 0
                elif field == "sector":
                    self.case["portfolio"]["sector_exposure_value"] = self.case["portfolio"]["nav"] * .4
                else:
                    self.case["facts"][4]["value"] = 0
                self.assertEqual(self.evaluate()["action"], "WAIT")
                self.assertEqual(self.evaluate()["proposed_quantity"], 0)

    def test_concentration_forces_reduce_even_when_price_is_cheap(self):
        self.hold(50000, 5000)
        self.case["portfolio"]["available_cash"] = 100000000
        self.assertEqual(self.evaluate()["action"], "REDUCE")
        self.case["thesis"]["status"] = "UNCERTAIN"
        card = self.evaluate()
        self.assertEqual(card["action"], "REDUCE")
        self.assertIn("PORTFOLIO_LIMIT_EXCEEDED", card["reasons"])
        self.assertIn("THESIS_REVIEW_REQUIRED_KNOWN_RISK_LIMIT_STILL_APPLIES", card["reasons"])

    def test_nontradable_exit_preserves_intent_without_claiming_fill(self):
        self.hold(1000, 10000)
        self.case["thesis"]["status"] = "INVALID"
        self.case["market_tradable"] = False
        card = self.evaluate()
        self.assertEqual(card["action"], "EXIT")
        self.assertFalse(card["execution_available"])
        self.assertIn("EXIT_INTENT_ONLY_MARKET_NOT_TRADABLE", card["reasons"])

    def test_mixed_real_and_synthetic_facts_fail(self):
        self.case["facts"][0]["review_status"] = "REVIEWED"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_nonfinite_or_boolean_financial_inputs_are_rejected(self):
        self.case["facts"][0]["value"] = True
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")
        self.case["facts"][0]["value"] = float("nan")
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_duplicate_facts_and_missing_thesis_evidence_fail(self):
        self.case["facts"].append(deepcopy(self.case["facts"][0]))
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")
        self.setUp()
        self.case["thesis"]["evidence_ids"] = ["absent"]
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_plain_arithmetic_dcf_and_reverse_consistency(self):
        result = dcf(100, 0, 1, .1, 0, 0, 10)
        self.assertAlmostEqual(result["value_per_share"], 100)
        inverse = implied_growth(100, base_fcff=100, years=1, discount_rate=.1,
                                 terminal_growth=0, net_debt=0, shares=10)
        self.assertAlmostEqual(inverse["growth"], 0, places=10)
        with self.assertRaises(ValueError):
            dcf(100, 0, 1, .02, .03, 0, 10)

    def test_reverse_dcf_reports_conditional_surface_not_one_market_belief(self):
        surface = expectation_surface(100, base_fcff=100, years=5, net_debt=0, shares=10,
                                      discount_rates=[.1, .15], terminal_growths=[0, .02])
        self.assertEqual(len(surface), 4)
        self.assertGreater(len({round(row["growth"], 8) for row in surface}), 1)
        outside = implied_growth(1e20, base_fcff=100, years=5, discount_rate=.1,
                                 terminal_growth=0, net_debt=0, shares=10)
        self.assertIsNone(outside["growth"])

    def test_policy_does_not_allow_live_or_unknown_capabilities(self):
        for capability in ("live_orders", "autonomous_spending", "invented"):
            with self.assertRaises(PolicyError):
                self.policy.require(capability)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(PolicyError):
                load_policy(root)
            (root / "governance").mkdir()
            obj = yaml.safe_load((ROOT / "governance/DECISION_POLICY.yaml").read_text())
            for value in (True, "false"):
                obj["capabilities"]["live_orders"] = value
                (root / "governance/DECISION_POLICY.yaml").write_text(yaml.safe_dump(obj))
                with self.assertRaises(PolicyError):
                    load_policy(root)

    def test_disabled_legacy_research_cannot_be_reopened_by_cli_count(self):
        with self.assertRaises(PolicyError):
            require_legacy_research(ROOT, 1)
        require_legacy_research(ROOT, 0)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "config.yaml").write_text("research:\n  trials_per_cycle: 0\n")
            with self.assertRaises(PolicyError):
                require_legacy_research(root, 1)

    def test_runtime_and_registration_stop_before_read_or_write(self):
        from engine import research, run_cycle
        with mock.patch.object(run_cycle.data, "load_market") as read:
            with self.assertRaises(PolicyError):
                run_cycle.cycle("2026-11-30", trials=1, mode="research")
            read.assert_not_called()
        with mock.patch.object(research, "_registry_rows") as registry:
            with self.assertRaises(PolicyError):
                research.register_trial("SYNTH_FORBIDDEN", "2026-11-30", "random_subset", {}, 1)
            registry.assert_not_called()

    def test_fresh_receipt_cannot_make_ancient_observations_current(self):
        self.case["market_period"] = "2000-01-01"
        for fact in self.case["facts"][3:]:
            fact.update(period_start="2000-01-01", period_end="2000-01-01")
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")
        self.setUp()
        self.case["financial_periods"]["base_fcff"] = "2000-12-31"
        self.case["facts"][0].update(period_start="2000-01-01", period_end="2000-12-31")
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_annual_basis_and_observation_chronology_are_required(self):
        self.case["facts"][0]["period_start"] = "2025-10-01"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")
        self.setUp()
        self.case["facts"][0]["available_at"] = "2025-01-01T00:00:00Z"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_exit_intent_cannot_exceed_daily_liquidity_capacity(self):
        self.hold(50000, 5000)
        self.case["thesis"]["status"] = "INVALID"
        self.case["facts"][4]["value"] = 0
        card = self.evaluate()
        self.assertEqual(card["action"], "EXIT")
        self.assertEqual(card["proposed_quantity"], 50000)
        self.assertEqual(card["daily_executable_quantity"], 0)
        self.assertFalse(card["execution_available"])
        self.assertEqual(card["risk_gate"], "BLOCKED")

    def test_unlevered_cash_and_sector_reconcile(self):
        self.case["portfolio"]["sector_exposure_value"] = 800000000
        self.case["rules"]["max_sector_weight"] = .9
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_synthetic_provenance_cannot_be_laundered_as_real(self):
        self.case["synthetic"] = False
        for fact in self.case["facts"]:
            fact["review_status"] = "REVIEWED"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_derived_numeric_extremes_and_duplicate_json_are_rejected(self):
        from decision_support.__main__ import load_case
        for fcff, shares in ((5e-324, 1), (1e306, 1e-12)):
            with self.assertRaises(ValueError):
                dcf(fcff, -.95 if fcff < 1 else 0, 1, .1, 0, 0, shares)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "case.json"
            path.write_text('{"price":1,"price":2}')
            with self.assertRaises(ValueError):
                load_case(path)

    def test_policy_cannot_be_mutated_or_constructed_in_live_mode(self):
        from decision_support.policy import Policy
        with self.assertRaises(TypeError):
            self.policy.capabilities["legacy_research"] = True
        with self.assertRaises(PolicyError):
            Policy(99, "live", {"conditional_decisions": True})
        capabilities = dict(self.policy.capabilities)
        capabilities["analysis"] = False
        with self.assertRaises(PolicyError):
            Policy(1, "paper", capabilities)

    def test_odd_lot_exit_keeps_intent_without_inventing_supported_execution(self):
        self.hold(50, 5000)
        self.case["thesis"]["status"] = "INVALID"
        card = self.evaluate()
        self.assertEqual(card["action"], "EXIT")
        self.assertEqual(card["proposed_quantity"], 50)
        self.assertEqual(card["daily_executable_quantity"], 0)
        self.assertFalse(card["execution_available"])

    def test_invalid_cross_sensitivity_cell_does_not_invalidate_valid_scenarios(self):
        self.case["valuation_scenarios"] = [
            {"name": "base", "growth": .02, "years": 5, "discount_rate": .10, "terminal_growth": .05},
            {"name": "other", "growth": .02, "years": 5, "discount_rate": .04, "terminal_growth": .03},
        ]
        card = self.evaluate()
        self.assertNotEqual(card["action"], "NEEDS_REVIEW", card["reasons"])
        statuses = [cell["status"] for cell in card["implied_expectations"]]
        self.assertIn("INVALID_ASSUMPTION_COMBINATION", statuses)


if __name__ == "__main__":
    unittest.main()
