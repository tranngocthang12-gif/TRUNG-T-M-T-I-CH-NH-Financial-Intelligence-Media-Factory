"""Economic-meaning and safety regressions, using fictional data only."""
from copy import deepcopy
from datetime import date, timedelta
from fractions import Fraction
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock

import yaml

from decision_support.decision import evaluate_case
from decision_support.facts import Fact, FactBook
from decision_support.policy import ROOT, PolicyError, load_policy, require_legacy_research
from decision_support.valuation import (anniversary, cash_path_exact, dcf, dcf_exact, exact, exact_order, exact_text,
                                        expectation_surface, horizons, implied_growth, implied_growth_exact)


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


class BH15WorkingCapitalTests(unittest.TestCase):
    """BH-15 (Q10): inventory, trade receivables and net revenue. Minimal public SYNTHETIC cases only.

    Expected numbers are recomputed here from the public figures (1000 -> 1200, 200 -> 300, 100 -> 150), never read
    from the module under test. New imports stay local to this class.
    """

    T0 = "2026-04-15T09:00:00+07:00"
    T1 = "2026-04-16T09:00:00+07:00"
    FIELDS = ("revenue_growth", "inventory_growth", "ar_growth", "inventory_vs_revenue", "ar_vs_revenue",
              "sold_cost", "cash_received", "sold_fraction", "collected_fraction", "sale_at_target", "reason")
    USABLE = ["AR24.v1", "AR25.v1", "INV24.v1", "INV25.v1", "REV24.v1", "REV25.v1"]

    @staticmethod
    def make_request(cutoff, events=(), **facts):
        rows = (("REV24", "REV", 2024, "1000"), ("REV25", "REV", 2025, "1200"), ("INV24", "INV", 2024, "200"),
                ("INV25", "INV", 2025, "300"), ("AR24", "AR", 2024, "100"), ("AR25", "AR", 2025, "150"))
        book = {alias: {"metric": metric, "year": year, "amount": amount, "currency": "VND", "scale_exp": 9,
                        "scope": "CONSOLIDATED", "version": 1} for alias, metric, year, amount in rows}
        for alias, change in facts.items():
            book[alias].update(change)
        return {"cutoff": cutoff, "facts": book, "revisions": [], "events": list(events)}

    @classmethod
    def followup(cls, kind, **change):
        sale = kind == "SALE"
        event = {"event": kind, "available_at": cls.T1, "recorded_at": cls.T1, "entity": "SYNTH_MFG_BOOK_01",
                 "scope": "CONSOLIDATED", "period_end": "2025-12-31", "unit": "VND_BN",
                 "cohort": "INV25_LOT" if sale else "AR25_OLD", "measure": "COST" if sale else "CASH",
                 "amount": "270" if sale else "140", "base_amount": "300" if sale else "150",
                 "base_measure": "COST" if sale else "CLAIM",
                 "ref": "SYNTHETIC_SALE_DOC" if sale else "SYNTHETIC_CASH_DOC"}
        if sale:
            event["at_target"] = True
        event.update(change)
        return event

    @staticmethod
    def digest(event):
        import hashlib
        return hashlib.sha256(json.dumps(event, ensure_ascii=False, sort_keys=True,
                                         separators=(",", ":")).encode("utf-8")).hexdigest()

    def run_case(self, request=None, raw=None):
        import io
        from decision_support import q10_working_capital as wc
        body = json.dumps(request, ensure_ascii=False).encode("utf-8") if raw is None else raw
        out, err = io.BytesIO(), io.BytesIO()
        code = wc.main(["--public-case"], stdin=io.BytesIO(body), stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def record(self, request):
        code, out, err = self.run_case(request)
        self.assertEqual(code, 0, err.decode("utf-8", "replace"))
        return json.loads(out)

    def test_bh15_rates_comparisons_and_controls_come_from_q06_and_the_ledger(self):
        from fractions import Fraction
        import hashlib
        from decision_support import q10_working_capital as wc
        row = self.record(self.make_request(self.T0))
        self.assertEqual(set(row), {"controls", "values", "trace", "question", "owner_text", "next_evidence",
                                    "analysis_status", "code_sha256"})
        self.assertEqual(sorted(row["values"]), sorted(self.FIELDS))
        rate = lambda end, base: str(Fraction(end, base) - 1)
        self.assertEqual([row["values"][key] for key in self.FIELDS],
                         [rate(1200, 1000), rate(300, 200), rate(150, 100), "GT", "GT",
                          None, None, None, None, None, "NO_FOLLOWUP"])
        self.assertEqual(row["analysis_status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(row["code_sha256"], hashlib.sha256(Path(wc.__file__).read_bytes()).hexdigest())
        ledger = (ROOT / "library/kinh_nghiem/SO_KINH_NGHIEM.md").read_bytes()
        lines = [line for line in ledger.decode("utf-8").splitlines() if line.startswith("| BH-15 |")]
        self.assertEqual(len(lines), 1)
        cells = [cell.strip() for cell in lines[0].strip().strip("|").split("|")]
        self.assertEqual(row["controls"], {
            "lesson_id": "BH-15", "source_tier": cells[-1], "claimed_sources": [cells[1].split(", ", 1)],
            "ledger_sha256": hashlib.sha256(ledger).hexdigest(),
            "row_sha256": hashlib.sha256(lines[0].encode("utf-8")).hexdigest(),
            "attribution_status": "UNVERIFIED", "profitability_status": "UNTESTED",
            "financial_fact_verified": False, "execution_authorized": False, "probability_adjustment": "NONE",
            "decision_effect": "NONE", "cause": "UNKNOWN", "provision_change": None,
            "inventory_loss": "UNKNOWN", "receivables_loss": "UNKNOWN"})
        self.assertEqual(row["question"], cells[3])
        trace = row["trace"]
        self.assertEqual(set(trace), {"cutoff", "q06_head", "usable", "known_events", "used_followups"})
        self.assertEqual((trace["cutoff"], sorted(trace["usable"])), (self.T0, self.USABLE))
        self.assertEqual((trace["known_events"], trace["used_followups"]), ([], []))
        for digest in [trace["q06_head"], *trace["usable"].values()]:
            self.assertRegex(digest, "^[0-9a-f]{64}$")
        for key in ("question", "owner_text", "next_evidence"):
            self.assertTrue(isinstance(row[key], str) and row[key].strip(), key)

    def test_bh15_followups_use_their_own_base_and_replay_matches_the_earlier_view(self):
        sale, cash = self.followup("SALE"), self.followup("RECEIPT")
        later = self.make_request(self.T1, [sale, cash])
        row = self.record(later)
        values = row["values"]
        self.assertEqual([values[key] for key in self.FIELDS[5:]], ["270", "140", "9/10", "14/15", True, "OBSERVED"])
        self.assertEqual(row["trace"]["known_events"], [self.digest(sale), self.digest(cash)])
        self.assertEqual(row["trace"]["used_followups"], [self.digest(sale), self.digest(cash)])
        # Replay: the full later history read at the earlier cutoff equals the view that never held the documents.
        before = self.run_case(self.make_request(self.T0))
        replay = self.run_case(dict(later, cutoff=self.T0))
        self.assertEqual(before[0], 0)
        self.assertEqual(replay, before)
        self.assertNotEqual(replay[1], self.run_case(later)[1])
        # One second before the documents are known they stay invisible; the five rate fields do not depend on them.
        early = self.record(dict(later, cutoff="2026-04-16T08:59:59+07:00"))
        self.assertEqual((early["trace"]["known_events"], early["values"]["reason"]), ([], "NO_FOLLOWUP"))
        for key in self.FIELDS[:5]:
            self.assertEqual(values[key], early["values"][key], key)

    def test_bh15_lost_basis_withdraws_only_the_dependent_computation(self):
        base = self.record(self.make_request(self.T0))
        cases = (
            ({"AR25": {"scope": "SEPARATE"}}, "AR_SCOPE", ("ar_growth", "ar_vs_revenue"), "AR25.v1"),
            ({"INV25": {"metric": "CHANGE_INV"}}, "NOT_BALANCE", ("inventory_growth", "inventory_vs_revenue"),
             "INV25.v1"),
            ({"REV24": {"amount": "0"}}, "ZERO_REVENUE_BASE",
             ("revenue_growth", "inventory_vs_revenue", "ar_vs_revenue"), None),
            ({"AR24": {"amount": "0"}}, "ZERO_AR_BASE", ("ar_growth", "ar_vs_revenue"), None),
        )
        for change, reason, withdrawn, dropped in cases:
            with self.subTest(reason=reason):
                row = self.record(self.make_request(self.T0, **change))
                self.assertEqual(row["values"]["reason"], reason)
                for key in self.FIELDS[:-1]:
                    expected = None if key in withdrawn else base["values"][key]
                    self.assertEqual(row["values"][key], expected, key)
                self.assertEqual(sorted(row["trace"]["usable"]), [name for name in self.USABLE if name != dropped])
                self.assertNotEqual(row["question"], base["question"])
        partial = self.make_request(self.T0)
        del partial["facts"]["AR25"]
        values = self.record(partial)["values"]
        self.assertEqual((values["ar_growth"], values["ar_vs_revenue"], values["inventory_vs_revenue"],
                          values["reason"]), (None, None, "GT", "AR_MISSING"))

    def test_bh15_rejected_documents_stay_known_and_keep_the_independent_document(self):
        own = {"SALE": ("sold_cost", "sold_fraction", "sale_at_target"),
               "RECEIPT": ("cash_received", "collected_fraction")}
        observed = self.record(self.make_request(self.T1, [self.followup("SALE"), self.followup("RECEIPT")]))["values"]
        cases = (("SALE", {"cohort": "INV26_NEW"}, "LOT_MISMATCH"),
                 ("RECEIPT", {"cohort": "AR26_NEW"}, "COHORT_MISMATCH"),
                 ("SALE", {"measure": "SALES_VALUE"}, "NOT_COST"),
                 ("RECEIPT", {"measure": "OFFSET"}, "NOT_CASH"))
        for kind, change, reason in cases:
            with self.subTest(reason=reason):
                events = [self.followup(k, **(change if k == kind else {})) for k in ("SALE", "RECEIPT")]
                row = self.record(self.make_request(self.T1, events))
                self.assertEqual(row["values"]["reason"], reason)
                self.assertEqual(row["trace"]["known_events"], [self.digest(e) for e in events])
                self.assertEqual(row["trace"]["used_followups"],
                                 [self.digest(e) for e in events if e["event"] != kind])
                for key in self.FIELDS[:-1]:
                    expected = None if key in own[kind] else observed[key]
                    self.assertEqual(row["values"][key], expected, key)
        bare = [self.followup(k, base_amount=None, base_measure=None) for k in ("SALE", "RECEIPT")]
        row = self.record(self.make_request(self.T1, bare))
        self.assertEqual([row["values"][key] for key in self.FIELDS[5:]],
                         ["270", "140", None, None, True, "MISSING_COHORT_BASE"])
        self.assertEqual(row["trace"]["used_followups"], [self.digest(e) for e in bare])
        small = [self.followup("SALE", amount="30", at_target=None), self.followup("RECEIPT", amount="10")]
        values = self.record(self.make_request(self.T1, small))["values"]
        self.assertEqual([values[key] for key in self.FIELDS[5:]], ["30", "10", "1/10", "1/15", None, "OBSERVED"])

    def test_bh15_cli_reads_one_object_and_refuses_malformed_input(self):
        import subprocess
        import sys
        request = self.make_request(self.T0)
        good = json.dumps(request).encode("utf-8")
        withdraw = self.make_request(self.T1, [self.followup("SALE", event="WITHDRAW")])
        malformed = {
            "duplicate key": good[:-1] + b', "cutoff": "' + self.T0.encode("ascii") + b'"}',
            "float amount": json.dumps(self.make_request(self.T0, REV24={"amount": 1000.0})).encode("utf-8"),
            "nan constant": good.replace(b'"1000"', b"NaN", 1),
            "case code": json.dumps(dict(request, case="C1")).encode("utf-8"),
            "missing key": json.dumps({k: v for k, v in request.items() if k != "events"}).encode("utf-8"),
            "not an object": b"[]",
            "two objects": good + b"\n" + good,
            "naive cutoff": json.dumps(dict(request, cutoff="2026-04-15T09:00:00")).encode("utf-8"),
            "unknown event": json.dumps(withdraw).encode("utf-8"),
        }
        for name, raw in malformed.items():
            with self.subTest(name=name):
                code, out, err = self.run_case(raw=raw)
                self.assertEqual((code, out), (2, b""))
                self.assertIn(b"INPUT_REFUSED", err)
        proc = subprocess.run([sys.executable, "-B", "-m", "decision_support.q10_working_capital", "--public-case"],
                              input=good + b"\n", cwd=ROOT, capture_output=True, timeout=300)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, self.run_case(request)[1])
        self.assertEqual(proc.stdout.count(b"\n"), 1)

    def test_bh15_fix1_followup_dated_before_the_close_is_known_but_not_used(self):
        own = {"SALE": ("sold_cost", "sold_fraction", "sale_at_target"),
               "RECEIPT": ("cash_received", "collected_fraction")}
        moved = {"available_at": "2025-12-30T09:00:00+07:00", "recorded_at": "2025-12-30T09:00:00+07:00"}
        observed = self.record(self.make_request(self.T1, [self.followup("SALE"), self.followup("RECEIPT")]))["values"]
        for index, kind in enumerate(("SALE", "RECEIPT")):
            with self.subTest(kind=kind):
                events = [self.followup(k, **(moved if k == kind else {})) for k in ("SALE", "RECEIPT")]
                code, out, err = self.run_case(self.make_request(self.T1, events))
                self.assertEqual(code, 0, err.decode("utf-8", "replace"))
                row, log = json.loads(out), json.loads(err)
                # The document is known at the cutoff, so its digest stays; it is not used and only its own group goes.
                self.assertEqual(row["trace"]["known_events"], [self.digest(e) for e in events])
                self.assertEqual(row["trace"]["used_followups"],
                                 [self.digest(e) for e in events if e["event"] != kind])
                self.assertEqual(row["values"]["reason"], "FOLLOWUP_TIME_MISMATCH")
                for key in self.FIELDS[:-1]:
                    expected = None if key in own[kind] else observed[key]
                    self.assertEqual(row["values"][key], expected, key)
                # The separate log names the rejected document, its kind and the specific reason.
                self.assertEqual(log["followups"]["rejected"], [
                    {"kind": kind, "sha256": self.digest(events[index]), "reason": "FOLLOWUP_TIME_MISMATCH"}])
                self.assertEqual(list(log["followups"]["documents"]), ["RECEIPT" if kind == "SALE" else "SALE"])
                self.assertEqual(log["main_reason"], "FOLLOWUP_TIME_MISMATCH")

    def test_bh15_fix1_close_boundary_is_compared_as_instants_in_utc_plus_seven(self):
        first = "2026-01-01T00:00:00+07:00"
        cases = (
            ("first instant after the closing day, +07", first, first, True),
            ("the same instant written in UTC", "2025-12-31T17:00:00Z", "2025-12-31T17:00:00+00:00", True),
            ("one second earlier, +07", "2025-12-31T23:59:59+07:00", "2025-12-31T23:59:59+07:00", False),
            ("one second earlier, UTC", "2025-12-31T16:59:59Z", "2025-12-31T16:59:59Z", False),
            ("available before the close, recorded after", "2025-12-30T09:00:00+07:00", self.T1, False),
            ("available on the closing day, recorded after", "2025-12-31T09:00:00+07:00", first, False),
            ("available earlier than recorded, both after", "2026-01-05T09:00:00+07:00", self.T1, True),
            ("recorded earlier than available, both after", self.T1, "2026-01-05T09:00:00+07:00", False),
        )
        for index, kind in enumerate(("SALE", "RECEIPT")):
            number = "sold_cost" if kind == "SALE" else "cash_received"
            for name, available, recorded, usable in cases:
                with self.subTest(kind=kind, name=name):
                    moved = {"available_at": available, "recorded_at": recorded}
                    events = [self.followup(k, **(moved if k == kind else {})) for k in ("SALE", "RECEIPT")]
                    row = self.record(self.make_request(self.T1, events))
                    target = self.digest(events[index])
                    self.assertIn(target, row["trace"]["known_events"])
                    self.assertEqual(target in row["trace"]["used_followups"], usable)
                    self.assertEqual(row["values"][number] is not None, usable)
                    self.assertEqual(row["values"]["reason"], "OBSERVED" if usable else "FOLLOWUP_TIME_MISMATCH")

    def test_bh15_fix1_older_causes_keep_priority_and_unknown_documents_leave_no_trace(self):
        moved = {"available_at": "2025-12-30T09:00:00+07:00", "recorded_at": "2025-12-30T09:00:00+07:00"}
        # Inside one document the older causes are still examined first.
        events = [self.followup("SALE", cohort="INV26_NEW", **moved), self.followup("RECEIPT")]
        self.assertEqual(self.record(self.make_request(self.T1, events))["values"]["reason"], "LOT_MISMATCH")
        # A cause on a fact still comes before a cause on a document; the independent parts stay.
        events = [self.followup("SALE", **moved), self.followup("RECEIPT")]
        values = self.record(self.make_request(self.T1, events, AR25={"scope": "SEPARATE"}))["values"]
        kept = ("reason", "inventory_vs_revenue", "ar_vs_revenue", "sold_cost", "cash_received")
        self.assertEqual([values[key] for key in kept], ["AR_SCOPE", "GT", None, None, "140"])
        # A document not yet recorded at the cutoff is unknown whatever its availability date says: no trace at all.
        late = self.followup("SALE", available_at="2025-12-30T09:00:00+07:00")
        silent = self.run_case(self.make_request(self.T0, [late]))
        self.assertEqual(silent, self.run_case(self.make_request(self.T0)))
        self.assertNotIn(self.digest(late).encode("ascii"), silent[1] + silent[2])

    def test_bh15_fix1_wording_keeps_price_apart_from_turnover_and_leaves_the_remainder_open(self):
        def read(request):
            row = self.record(request)
            return row["owner_text"], row["next_evidence"], row["values"]

        # Documents used: they confirm only what they measure; the price flag says nothing about turnover speed.
        owner, evidence, values = read(self.make_request(self.T1, [self.followup("SALE"), self.followup("RECEIPT")]))
        self.assertEqual([values[key] for key in ("sold_fraction", "collected_fraction", "sale_at_target")],
                         ["9/10", "14/15", True])
        for phrase in ("bác giả thuyết", "chưa có chứng từ bán", "chưa thu (", "khả năng thu"):
            self.assertNotIn(phrase, owner + " " + evidence, phrase)
        for phrase in ("giá bán", "luân chuyển", "điều kiện cần", "chưa được các chứng từ đang đọc xác nhận",
                       "1/10 giá vốn", "1/15 số nợ"):
            self.assertIn(phrase, owner, phrase)
        for phrase in ("lịch giao", "tuổi hàng", "trả lại", "kỳ hạn", "bù trừ", "dự phòng",
                       "chưa được các chứng từ đang đọc xác nhận"):
            self.assertIn(phrase, evidence, phrase)
        # Both rates fall: LT compares signed rates and is never worded as "slower".
        falling = self.make_request(self.T0, REV25={"amount": "900"}, INV25={"amount": "180"}, AR25={"amount": "80"})
        owner, evidence, values = read(falling)
        self.assertEqual([values[key] for key in ("revenue_growth", "ar_growth", "ar_vs_revenue")],
                         ["-1/10", "-1/5", "LT"])
        self.assertNotIn("chậm hơn", owner + " " + evidence)
        for phrase in ("giảm 20%", "giảm 10%", "tốc độ có dấu"):
            self.assertIn(phrase, owner, phrase)
        self.assertIn("tốc độ có dấu", evidence)
        # A document rejected for its dates lends no number to the explanation, which asks for the real event date.
        moved = {"available_at": "2025-12-30T09:00:00+07:00", "recorded_at": "2025-12-30T09:00:00+07:00"}
        owner, evidence, values = read(self.make_request(self.T1, [self.followup("SALE", **moved),
                                                                    self.followup("RECEIPT")]))
        self.assertEqual((values["sold_cost"], values["cash_received"]), (None, "140"))
        self.assertNotIn("270", owner + " " + evidence)
        self.assertIn("140", owner)
        self.assertIn("ngày khóa sổ", owner)
        self.assertIn("ngày bán thực tế", evidence)

    def test_bh15_r2_revision_refuses_available_at_and_other_extra_keys(self):
        rev = {"supersedes": "INV25.v1", "amount": "240", "recorded_at": self.T1,
               "revision_reason": "correct extraction", "version": 2}
        # Even the original document's own availability is not a field of a correction.
        dates = ("2025-06-01T00:00:00+07:00", "2026-04-10T08:00:00+07:00",
                 "2026-04-12T09:00:00+07:00", self.T0, self.T1, None)
        cases = [[dict(rev, available_at=stamp)] for stamp in dates]
        cases.append([rev, dict(rev, supersedes="AR25.v1", amount="130", extra=True)])
        for revisions in cases:
            with self.subTest(revisions=revisions):
                code, out, err = self.run_case(dict(self.make_request(self.T1), revisions=revisions))
                self.assertEqual((code, out), (2, b""))
                log = json.loads(err)
                self.assertEqual((log["status"], log["code"], log["detail"]),
                                 ("INPUT_REFUSED", "INVALID_REVISION", f"revisions[{len(revisions) - 1}]"))

    def test_bh15_r2_revision_replays_original_until_recorded_at(self):
        rev = {"supersedes": "INV25.v1", "amount": "240", "recorded_at": self.T1,
               "revision_reason": "correct extraction", "version": 2}
        before = (self.T0, "2026-04-16T08:59:59.999999+07:00")
        for cutoff in (*before, self.T1, "2026-04-16T09:00:00.000001+07:00"):
            with self.subTest(cutoff=cutoff):
                request = self.make_request(cutoff)
                replay = self.run_case(dict(request, revisions=[rev]))
                self.assertEqual(replay[0], 0, replay[2])
                if cutoff in before:
                    self.assertEqual(replay, self.run_case(request))
                    version, rate, relation = "INV25.v1", "1/2", "GT"
                else:
                    version, rate, relation = "INV25.v2", "1/5", "EQ"
                row, log = json.loads(replay[1]), json.loads(replay[2])
                self.assertEqual(log["facts"]["INV:2025"]["version"], version)
                expected = [version if k == "INV25.v1" else k for k in self.USABLE]
                self.assertEqual(sorted(row["trace"]["usable"]), expected)
                values = row["values"]
                self.assertEqual((values["inventory_growth"], values["inventory_vs_revenue"]), (rate, relation))


class G2ExactArithmeticTests(unittest.TestCase):
    """G2 (ADR-0069): số hữu tỷ của đường lịch phải thu, đối chiếu với cách tính thẳng từng ngày, từng bước."""

    def test_G2_chi_nhan_so_thap_phan_viet_day_du(self):
        for text, value in (("0", 0), ("0.10", Fraction(1, 10)), ("-3.5", Fraction(-7, 2)), ("9" * 1001, 10 ** 1001 - 1),
                            ("0." + "0" * 4999 + "1", Fraction(1, 10 ** 5000)), ("9" * 5000, 10 ** 5000 - 1)):
            self.assertEqual(exact(text, "x"), value)
        for bad in (1, 1.0, True, None, [], "", "1e3", "-0", "-0.00", "+1", "01", ".5", "1.", " 1", "1\n", "\u0661", "1/2", "NaN", "9" * 5000 + "x"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                exact(bad, "x")
        self.assertEqual([exact_text(Fraction(4, 6)), exact_text(Fraction(-6, 3)), exact_text(0)], ["2/3", "-2", "0"])
        self.assertEqual(exact_text(Fraction(10 ** 5000)), "1" + "0" * 5000)          # quá trần đổi số thành chữ của Python
        third = Fraction(1, 3 * 10 ** 5000)
        self.assertEqual([exact_order(exact_text(v)) for v in (third, Fraction(-7, 2), Fraction(5))], [third, Fraction(-7, 2), 5])

    def test_G2_ngay_ky_niem_va_ky_dinh_gia(self):
        self.assertEqual([anniversary(date(2032, 2, 29), k) for k in (1, 4)], [date(2033, 2, 28), date(2036, 2, 29)])
        rows = [{"name": "bear", "years": 2}, {"name": "base", "years": 30}]
        self.assertEqual(horizons(rows), [2, 30])
        for bad in (rows[:1], [*rows, rows[0]], [rows[0], {"name": "late", "years": 5}], [rows[0], {"name": "base", "years": 1}],
                    [rows[0], {"name": "base", "years": 31}], [rows[0], {"name": "base", "years": True}], "base", None):
            self.assertIsNone(horizons(bad), bad)

    @staticmethod
    def by_day(opening, original, amount, due, flows, today, origin):
        """Chạy đúng từng ngày: trả hết khoản chi và phần âm rải đều trước, kiểm số dư, rồi mới nhận khoản thu."""
        balance, day, low, first, closings = opening, today + timedelta(days=1), None, None, []
        flows = [(max(d, day), v) for d, v in flows]
        for k, planned in enumerate(original, 1):
            window = []
            while day <= anniversary(origin, k):
                window.append(day)
                day += timedelta(days=1)
            known = sum((v for d, v in flows if d in window), Fraction(0))
            gap = min(Fraction(0), planned - (amount if k == 1 else 0) - known)
            for d in window:
                balance += gap / len(window) + sum(v for x, v in flows if x == d and v < 0)
                low = balance if low is None else min(low, balance)
                first = d if first is None and balance < 0 else first
                balance += sum(v for x, v in flows if x == d and v > 0) + (amount if d == due else 0)
            closings.append(balance)
        return low, first, closings

    def test_G2_tien_tung_ngay_bang_cach_chay_dung_tung_ngay(self):
        rng, seen = random.Random(69), set()
        for _ in range(60):
            today = date(2031, 1, 7) + timedelta(days=rng.randrange(60))
            origin = today + timedelta(days=rng.randrange(2))
            amount, due = Fraction(rng.randrange(1, 60)), anniversary(origin, rng.randrange(1, 3))
            flows = [(origin + timedelta(days=rng.randrange(-30, 800)), Fraction(rng.randrange(-40, 40) or 1)) for _ in range(rng.randrange(5))]
            case = dict(opening=Fraction(rng.randrange(0, 40)), original=[Fraction(rng.randrange(-30, 90)) for _ in range(2)],
                        amount=amount, due=due, flows=flows, today=today, origin=origin)
            got = cash_path_exact(**case)
            self.assertEqual((got["minimum"], got["first_negative"], [y["closing"] for y in got["years"]]), self.by_day(**case), case)
            seen.add(got["first_negative"] is None)
        self.assertEqual(seen, {True, False})

    def test_G2_doi_khoan_thu_khong_vao_gia_tri_cuoi_va_do_nguoc_dung(self):
        terms = dict(base_fcff=Fraction(100), years=2, discount_rate=Fraction(1, 4), terminal_growth=Fraction(0), net_debt=Fraction(0),
                     shares=Fraction(10))
        kept, moved = (dcf_exact(growth=Fraction(0), moved=m, **terms) for m in (Fraction(0), Fraction(50)))
        self.assertEqual([kept["forecast_fcff"], moved["forecast_fcff"]], [[100, 100], [50, 150]])
        self.assertEqual([kept["terminal"], moved["terminal"]], [400, 400])             # năm cuối là năm nhận tiền dời, vẫn lấy dòng gốc
        self.assertEqual([kept["value_per_share"], moved["value_per_share"]], [40, Fraction(196, 5)])
        rng = random.Random(70)
        for _ in range(12):
            case = {**terms, "years": rng.randrange(2, 6), "discount_rate": Fraction(rng.randrange(10, 40), 100),
                    "terminal_growth": Fraction(rng.randrange(-5, 6), 100), "net_debt": Fraction(rng.randrange(-50, 50)),
                    "moved": Fraction(rng.randrange(0, 60))}
            price, lo, hi = Fraction(rng.randrange(10, 90)), Fraction(-4, 5), Fraction(1)
            cell = implied_growth_exact(price, **case)
            ends = [dcf_exact(growth=g, **case)["value_per_share"] for g in (lo, hi)]
            if not ends[0] <= price <= ends[1]:
                self.assertEqual([cell["status"], cell["growth"]], ["OUTSIDE_SEARCH_RANGE", None])
                continue
            for _ in range(100):
                middle = (lo + hi) / 2
                lo, hi = (middle, hi) if dcf_exact(growth=middle, **case)["value_per_share"] < price else (lo, middle)
            self.assertEqual([cell["growth"], cell["price_bounds"]], [(lo + hi) / 2, ends])


if __name__ == "__main__":
    unittest.main()
