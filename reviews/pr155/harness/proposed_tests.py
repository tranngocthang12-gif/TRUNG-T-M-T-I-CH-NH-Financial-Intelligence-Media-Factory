# Proposed additions for tests/test_decision_support.py (B1/B2). Appended inside DecisionSupportTests for verification only.
    def test_review_nontradable_and_capacity_branches_keep_simulated_capacity_zero(self):
        # B1: assertions on constant fields (execution_available, daily_executable_quantity) cannot detect regressions.
        self.hold(1000, 10000)
        self.case["thesis"]["status"] = "INVALID"
        self.fact("market_tradable")["value"] = 0
        card = self.evaluate()
        self.assertEqual(card["action"], "EXIT")
        self.assertIs(card["simulated_market_tradable"], False)
        self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
        self.assertEqual(card["risk_gate"], "BLOCKED")
        self.setUp()
        self.hold(50, 5000)
        self.case["thesis"]["status"] = "INVALID"
        card = self.evaluate()
        self.assertEqual((card["action"], card["simulated_daily_eligible_quantity"], card["risk_gate"]), ("EXIT", 0, "BLOCKED"))

    def test_review_unbound_fact_with_real_entity_is_rejected(self):
        # B2: a bound fact with a wrong entity is already rejected by FactBook.require; only an extra fact isolates the guard.
        for cited in (True, False):
            with self.subTest(cited=cited):
                self.setUp()
                extra = deepcopy(self.fact("price"))
                extra.update(fact_id="extra_real_entity", entity="REALCO")
                self.case["facts"].append(extra)
                if cited:
                    self.case["thesis"]["evidence_ids"].append("extra_real_entity")
                card = self.evaluate()
                self.assertEqual((card["action"], card["risk_gate"]), ("NEEDS_REVIEW", "BLOCKED"))
                self.assertIn("namespaces required", card["reasons"][0])
