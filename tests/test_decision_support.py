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

    def fact(self, name):
        fid = self.case["fact_bindings"][name]
        return next(f for f in self.case["facts"] if f["fact_id"] == fid)

    def set_price(self, price):
        self.fact("price")["value"] = price

    def hold(self, quantity, price):
        self.set_price(price)
        self.fact("current_quantity")["value"] = quantity
        self.fact("sector_exposure_value")["value"] = quantity * price

    def test_synthetic_buy_has_risk_limits_and_no_live_rights(self):
        card = self.evaluate()
        self.assertEqual(card["action"], "BUY", card)
        self.assertLessEqual(card["proposed_quantity"] * 5000, card["risk_limits"]["max_position_value"])
        self.assertFalse(card["live_order_authorized"])
        self.assertFalse(card["market_evidence"]["real_case_authorized"])
        self.assertFalse(card["execution_available"])
        self.assertFalse(card["market_tradable"])
        self.assertTrue(card["simulated_market_tradable"])
        self.assertEqual(card["daily_executable_quantity"], 0)
        self.assertGreater(card["simulated_daily_eligible_quantity"], 0)
        self.assertLessEqual(card["simulated_daily_eligible_quantity"], card["proposed_quantity"])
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
                    self.fact("available_cash")["value"] = 0
                elif field == "sector":
                    self.fact("sector_exposure_value")["value"] = self.fact("nav")["value"] * .4
                else:
                    self.case["facts"][4]["value"] = 0
                self.assertEqual(self.evaluate()["action"], "WAIT")
                self.assertEqual(self.evaluate()["proposed_quantity"], 0)

    def test_concentration_forces_reduce_even_when_price_is_cheap(self):
        self.hold(50000, 5000)
        self.fact("available_cash")["value"] = 100000000
        self.assertEqual(self.evaluate()["action"], "REDUCE")
        self.case["thesis"]["status"] = "UNCERTAIN"
        card = self.evaluate()
        self.assertEqual(card["action"], "REDUCE")
        self.assertIn("PORTFOLIO_LIMIT_EXCEEDED", card["reasons"])
        self.assertIn("THESIS_REVIEW_REQUIRED_KNOWN_RISK_LIMIT_STILL_APPLIES", card["reasons"])

    def test_nontradable_exit_preserves_intent_without_claiming_fill(self):
        self.hold(1000, 10000)
        self.case["thesis"]["status"] = "INVALID"
        self.fact("market_tradable")["value"] = 0
        card = self.evaluate()
        self.assertEqual(card["action"], "EXIT")
        self.assertEqual(card["proposed_quantity"], 1000)
        self.assertFalse(card["execution_available"])
        self.assertIs(card["simulated_market_tradable"], False)
        self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
        self.assertEqual(card["risk_gate"], "BLOCKED")
        self.assertIn("EXIT_INTENT_ONLY_MARKET_NOT_TRADABLE", card["reasons"])

    def test_mixed_real_and_synthetic_facts_fail(self):
        self.case["facts"][0]["review_status"] = "REVIEWED"
        self.assertEqual(self.evaluate()["action"], "NEEDS_REVIEW")

    def test_synthetic_source_and_identity_namespaces_cannot_be_mixed(self):
        original = deepcopy(self.case)
        mutations = (
            ("source_id", "HOSE"), ("source_id", "SYNTHETIC_"),
            ("source_id", "SYNTHETICITY"), ("source_id", " synthetic_FIXTURE"),
            ("source_locator", "https://example.invalid/row"), ("source_locator", "synthetic:"),
            ("source_locator", "synthetic: row"), ("entity", "AAA"),
            ("review_status", "REVIEWED"),
        )
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                case = deepcopy(original)
                case["facts"][0][key] = value
                card = self.evaluate(case)
                self.assertEqual(card["action"], "NEEDS_REVIEW")
                self.assertEqual(card["risk_gate"], "BLOCKED")
                self.assertFalse(card["market_evidence"]["real_case_authorized"])
                self.assertFalse(card["execution_available"])
                self.assertEqual(card["daily_executable_quantity"], 0)
                self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
        for key, value in (("ticker", "AAA"), ("ticker", "SYNTH_"),
                           ("case_id", "AAA"), ("case_id", "SYNTH_"),
                           ("synthetic", False), ("synthetic", 1)):
            with self.subTest(key=key, value=value):
                case = deepcopy(original)
                case[key] = value
                card = self.evaluate(case)
                self.assertEqual(card["action"], "NEEDS_REVIEW")
                self.assertFalse(card["market_evidence"]["real_case_authorized"])
                self.assertFalse(card["execution_available"])
        for key in ("portfolio_id", "sector_id"):
            with self.subTest(key=key):
                case = deepcopy(original)
                previous = case["portfolio"][key]
                case["portfolio"][key] = "REAL_ID"
                for fact in case["facts"]:
                    for field in ("scope", "entity"):
                        if fact[field] == previous:
                            fact[field] = "REAL_ID"
                card = self.evaluate(case)
                self.assertEqual(card["action"], "NEEDS_REVIEW")
                self.assertFalse(card["execution_available"])

    def test_unbound_fact_entity_namespace_is_checked_independent_of_bindings(self):
        # A bound fact's wrong entity is already rejected by FactBook.require.
        # Use an extra fact to isolate the new guard; keep a clean positive control.
        for cited in (True, False):
            with self.subTest(cited=cited):
                self.setUp()
                extra = deepcopy(self.fact("price"))
                extra.update(fact_id="extra_entity", entity="SYNTH_OTHER")
                self.case["facts"].append(extra)
                if cited:
                    self.case["thesis"]["evidence_ids"].append("extra_entity")
                clean = self.evaluate()
                self.assertEqual((clean["action"], clean["risk_gate"]), ("BUY", "PASS"))
                self.assertEqual(clean["market_evidence"]["status"], "SYNTHETIC_ONLY")
                # Only the extra entity changes; neither binding nor citation changes.
                extra["entity"] = "REALCO"
                card = self.evaluate()
                self.assertEqual((card["action"], card["risk_gate"]), ("NEEDS_REVIEW", "BLOCKED"))
                self.assertIn("extra_entity: synthetic entity, source and locator namespaces required",
                              card["reasons"][0])
                self.assertEqual(card["market_evidence"]["status"], "UNVALIDATED")
                self.assertFalse(card["market_evidence"]["real_case_authorized"])
                self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
                self.assertFalse(card["execution_available"])

    def test_exit_simulation_capacity_matches_independent_lot_boundaries(self):
        # Integer arithmetic is a separate oracle for the chosen exact participation 1/4.
        # Cover zero, sub-lot, exact lot, liquidity-capped and fully eligible exits.
        price, lot = 5000, 100
        for tradable in (0, 1):
            for quantity in (50, 100, 250, 1000):
                for adv in (0, 1999999, 2000000, 4000000, 20000000):
                    with self.subTest(tradable=tradable, quantity=quantity, adv=adv):
                        self.setUp()
                        self.hold(quantity, price)
                        self.case["thesis"]["status"] = "INVALID"
                        self.case["rules"].update(lot_size=lot, max_adv_participation=.25)
                        self.fact("adv")["value"] = adv
                        self.fact("market_tradable")["value"] = tradable
                        expected = min(quantity // lot, adv // (4 * price * lot)) * lot if tradable else 0
                        card = self.evaluate()
                        self.assertEqual(card["action"], "EXIT", card)
                        self.assertEqual(card["proposed_quantity"], quantity)
                        self.assertIs(card["simulated_market_tradable"], bool(tradable))
                        self.assertEqual(card["simulated_daily_eligible_quantity"], expected)
                        self.assertEqual(card["risk_gate"], "PASS" if expected else "BLOCKED")
                        self.assertEqual(card["daily_executable_quantity"], 0)
                        self.assertIs(card["market_tradable"], False)
                        self.assertIs(card["execution_available"], False)
                        self.assertIs(card["live_order_authorized"], False)
                        self.assertIs(card["market_evidence"]["real_case_authorized"], False)

    def test_cli_json_distinguishes_simulation_from_executable_quantity(self):
        import subprocess
        import sys
        commands = [["--demo"],
                    ["--case", str(ROOT / "examples/decision_case.synthetic.json"),
                     "--evaluated-at", self.case["as_of"]]]
        for args in commands:
            with self.subTest(args=args[0]):
                proc = subprocess.run([sys.executable, "-B", "-m", "decision_support", *args],
                                      cwd=ROOT, check=True, capture_output=True, text=True)
                payload = json.loads(proc.stdout)
                cards = payload["decisions"] if args[0] == "--demo" else [payload]
                self.assertTrue(any(c["simulated_daily_eligible_quantity"] > 0 for c in cards))
                for card in cards:
                    self.assertFalse(card["market_evidence"]["real_case_authorized"])
                    self.assertFalse(card["live_order_authorized"])
                    self.assertFalse(card["execution_available"])
                    self.assertFalse(card["market_tradable"])
                    self.assertEqual(card["daily_executable_quantity"], 0)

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
        self.assertIs(card["simulated_market_tradable"], True)
        self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
        self.assertEqual(card["risk_gate"], "BLOCKED")

    def test_unlevered_cash_and_sector_reconcile(self):
        self.fact("sector_exposure_value")["value"] = 800000000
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
        self.assertIs(card["simulated_market_tradable"], True)
        self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
        self.assertEqual(card["risk_gate"], "BLOCKED")

    def test_invalid_cross_sensitivity_cell_does_not_invalidate_valid_scenarios(self):
        self.case["valuation_scenarios"] = [
            {"name": "base", "growth": .02, "years": 5, "discount_rate": .10, "terminal_growth": .05},
            {"name": "other", "growth": .02, "years": 5, "discount_rate": .04, "terminal_growth": .03},
        ]
        card = self.evaluate()
        self.assertNotEqual(card["action"], "NEEDS_REVIEW", card["reasons"])
        statuses = [cell["status"] for cell in card["implied_expectations"]]
        self.assertIn("INVALID_ASSUMPTION_COMBINATION", statuses)

    def test_missing_policy_and_external_data_policy_cannot_open_legacy(self):
        from decision_support import policy
        obj = yaml.safe_load((ROOT / "governance/DECISION_POLICY.yaml").read_text())
        obj["capabilities"]["legacy_research"] = True
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            root, data = Path(tmp), Path(other)
            for path in (root, data):
                (path / "config.yaml").write_text("research:\n  trials_per_cycle: 6\n")
            with self.assertRaisesRegex(PolicyError, "not enabled: legacy_research"):
                require_legacy_research(data, 1)
            for path in (root, data):
                (path / "governance").mkdir()
            (data / "governance/DECISION_POLICY.yaml").write_text(yaml.safe_dump(obj))
            with self.assertRaisesRegex(PolicyError, "not enabled: legacy_research"):
                require_legacy_research(data, 1)
            with mock.patch.object(policy, "ROOT", root):
                with self.assertRaisesRegex(PolicyError, "Missing or unreadable"):
                    require_legacy_research(data, 1)
                (root / "governance/DECISION_POLICY.yaml").write_text(yaml.safe_dump(obj))
                require_legacy_research(data, 1)
                (data / "governance/DECISION_POLICY.yaml").unlink()
                with self.assertRaisesRegex(PolicyError, "Missing or unreadable"):
                    require_legacy_research(data, 1)

    def test_policy_ambiguous_duplicate_and_bad_encoding_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "governance").mkdir()
            path = root / "governance/DECISION_POLICY.yaml"
            original = (ROOT / "governance/DECISION_POLICY.yaml").read_text()
            path.write_text(original + "\nversion: 1\n")
            with self.assertRaisesRegex(PolicyError, "Duplicate"):
                load_policy(root)
            path.write_bytes(b"\xff")
            with self.assertRaisesRegex(PolicyError, "Missing or unreadable"):
                load_policy(root)

    def test_singular_dcf_is_math_but_not_a_qualified_decision(self):
        math_only = dcf(100, .2, 10, .0500001, .05, 0, 1)
        self.assertGreater(math_only["value_per_share"], 1e9)
        self.assertGreater(math_only["pv_terminal_fraction"], .999)
        self.case["valuation_scenarios"] = [
            dict(name=name, growth=.2, years=10, discount_rate=.0500001, terminal_growth=.05)
            for name in ("base", "bear")
        ]
        for quantity in (0, 1000):
            self.hold(quantity, 5000)
            card = self.evaluate()
            self.assertEqual(card["action"], "NEEDS_REVIEW")
            self.assertEqual(card["risk_gate"], "BLOCKED")
            self.assertEqual(card["proposed_quantity"], 0)
            self.assertIn("spread below", card["reasons"][0])
            self.assertNotIn("valuation", card)

    def test_terminal_dominance_guard_and_nonpositive_equity_label(self):
        self.case["valuation_scenarios"] = [
            dict(name=name, growth=2, years=1, discount_rate=.06, terminal_growth=.05)
            for name in ("base", "bear")
        ]
        card = self.evaluate()
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertIn("terminal value dominance", card["reasons"][0])
        self.assertTrue(dcf(100, 0, 1, .1, 0, 1e9, 10)["equity_nonpositive"])

    def test_validity_clamped_by_quotes_and_risk_and_report_age(self):
        from decision_support.facts import instant
        self.case["valid_until"] = "2027-11-30T09:00:00Z"
        self.case["rules"]["max_quote_age_hours"] = 1
        for name in ("price", "adv", "nav", "available_cash", "current_quantity",
                     "sector_exposure_value", "market_tradable"):
            self.fact(name)["available_at"] = "2026-11-30T08:30:00Z"
        card = self.evaluate()
        self.assertEqual(card["action"], "BUY", card)
        self.assertEqual(instant(card["valid_until"]), instant("2026-11-30T09:30:00Z"))
        self.assertEqual(card["wait_conditions"]["review_on"], card["valid_until"])
        stale = self.evaluate(evaluated_at="2026-11-30T11:00:00Z")
        self.assertEqual(stale["action"], "NEEDS_REVIEW")
        self.assertIsNone(stale["valid_until"])
        self.case["rules"]["max_quote_age_hours"] = 72
        self.case["rules"]["max_market_age_days"] = 0
        card = self.evaluate()
        self.assertEqual(instant(card["valid_until"]), instant("2026-11-30T16:59:59.999999Z"))
        self.case["rules"]["max_market_age_days"] = 4
        self.case["rules"]["max_financial_age_days"] = 334
        card = self.evaluate()
        self.assertEqual(instant(card["valid_until"]), instant("2026-11-30T16:59:59.999999Z"))

    def test_risk_inputs_are_typed_bound_and_cited(self):
        original = deepcopy(self.case)
        for name in ("nav", "available_cash", "current_quantity", "sector_exposure_value", "market_tradable", "adv"):
            with self.subTest(name=name):
                self.case = deepcopy(original)
                del self.case["fact_bindings"][name]
                self.assertEqual(self.evaluate()["risk_gate"], "BLOCKED")
                self.case = deepcopy(original)
                self.fact(name)["source_sha256"] = ""
                self.assertEqual(self.evaluate()["risk_gate"], "BLOCKED")
                self.case = deepcopy(original)
                self.case["thesis"]["evidence_ids"].remove(self.case["fact_bindings"][name])
                self.assertEqual(self.evaluate()["risk_gate"], "BLOCKED")
        self.case = deepcopy(original)
        self.case["thesis"]["evidence_ids"] = ["price"]
        self.assertIn("does not cover", self.evaluate()["reasons"][0])
        self.case = deepcopy(original)
        self.fact("sector_exposure_value")["entity"] = "OTHER_SECTOR"
        self.assertEqual(self.evaluate()["risk_gate"], "BLOCKED")
        self.case = deepcopy(original)
        self.fact("nav")["available_at"] = "2026-12-01T08:00:00Z"
        self.assertEqual(self.evaluate()["risk_gate"], "BLOCKED")
        self.case = deepcopy(original)
        self.case["portfolio"]["nav"] = 1
        self.assertEqual(self.evaluate()["risk_gate"], "BLOCKED")

    def test_blocked_card_diagnostics_are_not_actionable(self):
        self.fact("sector_exposure_value")["value"] = 800000000
        self.case["rules"]["max_sector_weight"] = .9
        card = self.evaluate()
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertTrue(card["valuation"]["diagnostic_only"])
        self.assertIsNone(card["valid_until"])
        self.assertNotIn("wait_conditions", card)


if __name__ == "__main__":
    unittest.main()
