"""Scenario arithmetic, horizons and rejection of economically ambiguous inputs."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from decision_support.scenarios import TransmissionEdge, propagate


def edge(source, target, coefficient=1.0, input_unit="pp", output_unit="pp", lag=0):
    return TransmissionEdge(
        source=source, target=target, coefficient=coefficient,
        input_unit=input_unit, output_unit=output_unit, lag_days=lag,
        mechanism=f"Assumed response from {source} to {target}",
        evidence_refs=(f"SYNTHETIC:{source}-to-{target}",),
    )


class MacroScenarioTests(unittest.TestCase):
    def test_opposing_exposures_are_summed_with_both_paths_preserved(self):
        edges = [
            edge("fx", "export_revenue", 2, "pct", "VND", 5),
            edge("fx", "import_cost", 1.5, "pct", "VND", 10),
            edge("export_revenue", "profit", 1, "VND", "VND", 5),
            edge("import_cost", "profit", -1, "VND", "VND", 5),
        ]
        result = propagate({"fx": {"value": 2, "unit": "pct"}}, edges, 20)
        self.assertEqual(result["aggregate_impacts"]["profit"], {
            "value": 1.0, "unit": "VND", "path_count": 2,
        })
        paths = [p for p in result["path_contributions"] if p["target"] == "profit"]
        self.assertEqual({p["value"] for p in paths}, {4.0, -3.0})
        self.assertTrue(all(len(p["evidence_refs"]) == 2 for p in paths))
        self.assertTrue(all(len(p["mechanisms"]) == 2 for p in paths))
        self.assertIn("additive assumption", result["warnings"][0])
        self.assertIn("not an identified causal forecast", result["caveat"])
        self.assertEqual(result["status"], "ASSUMPTION")
        json.dumps(result, allow_nan=False)

    def test_cumulative_lag_not_each_individual_edge_controls_horizon(self):
        edges = [edge("rate", "funding", lag=20), edge("funding", "profit", lag=20)]
        shocks = {"rate": {"value": 1, "unit": "pp"}}
        short = propagate(shocks, edges, 30)
        self.assertIn("funding", short["aggregate_impacts"])
        self.assertNotIn("profit", short["aggregate_impacts"])
        self.assertEqual(short["excluded_paths"][0]["cumulative_lag_days"], 40)
        boundary = propagate(shocks, edges, 40)
        self.assertEqual(boundary["aggregate_impacts"]["profit"]["value"], 1)

    def test_converging_paths_keep_their_own_arrival_times_downstream(self):
        edges = [
            edge("shock", "fast", 2, lag=5),
            edge("shock", "slow", 3, lag=20),
            edge("fast", "margin", lag=5),
            edge("slow", "margin", lag=5),
            edge("margin", "cash", lag=10),
        ]
        result = propagate({"shock": {"value": 1, "unit": "pp"}}, edges, 30)
        self.assertEqual(result["aggregate_impacts"]["margin"]["value"], 5)
        self.assertEqual(result["aggregate_impacts"]["cash"]["value"], 2)

    def test_rejects_cycles_even_when_cycle_is_not_reached_by_a_shock(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            propagate({"x": {"value": 1, "unit": "pp"}}, [
                edge("x", "y"), edge("a", "b"), edge("b", "a"),
            ], 30)

    def test_rejects_duplicate_and_self_edges(self):
        with self.assertRaisesRegex(ValueError, "self-loop"):
            edge("a", "a")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            propagate({"a": {"value": 1, "unit": "pp"}}, [
                edge("a", "b"), edge("a", "b", 2),
            ], 10)

    def test_rejects_unknown_missing_and_endogenous_shock_sources(self):
        cases = [
            ({"z": {"value": 1, "unit": "pp"}}, [edge("a", "b")], "unknown"),
            ({"a": {"value": 1, "unit": "pp"}}, [edge("a", "b"), edge("c", "b")], "missing"),
            ({"a": {"value": 1, "unit": "pp"}, "b": {"value": 1, "unit": "pp"}},
             [edge("a", "b")], "also a graph target"),
        ]
        for shocks, edges, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                propagate(shocks, edges, 30)

    def test_rejects_mismatched_shock_chain_and_converging_units(self):
        cases = [
            ({"a": {"value": 1, "unit": "pct"}}, [edge("a", "b")]),
            ({"a": {"value": 1, "unit": "pp"}},
             [edge("a", "b"), edge("b", "c", input_unit="VND")]),
            ({"a": {"value": 1, "unit": "pp"}, "c": {"value": 1, "unit": "pp"}},
             [edge("a", "b"), edge("c", "b", output_unit="VND")]),
        ]
        for shocks, edges in cases:
            with self.subTest(edges=edges), self.assertRaisesRegex(ValueError, "unit mismatch"):
                propagate(shocks, edges, 30)

    def test_rejects_nonfinite_bool_and_non_numeric_values(self):
        for value in (float("nan"), float("inf"), -float("inf"), True, "1.0"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    edge("a", "b", value)
                with self.assertRaises(ValueError):
                    propagate({"a": {"value": value, "unit": "pp"}}, [edge("a", "b")], 10)
        with self.assertRaises(ValueError):
            propagate({"a": {"value": 1e308, "unit": "pp"}}, [edge("a", "b", 2)], 10)

    def test_rejects_invalid_lags_horizons_and_unlabeled_assumptions(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    edge("a", "b", lag=value)
                with self.assertRaises(ValueError):
                    propagate({"a": {"value": 1, "unit": "pp"}}, [edge("a", "b")], value)
        for unit in ("", " ", None):
            with self.subTest(unit=unit), self.assertRaises(ValueError):
                edge("a", "b", input_unit=unit)
        with self.assertRaisesRegex(ValueError, "evidence_refs"):
            TransmissionEdge("a", "b", 1, "pp", "pp", 1, "Assumption", ())

    def test_input_order_does_not_change_result_and_inputs_are_unchanged(self):
        edges = [edge("b", "impact", -1), edge("a", "impact", 2)]
        shocks = {"b": {"value": 3, "unit": "pp"}, "a": {"value": 2, "unit": "pp"}}
        before = json.dumps(shocks)
        result = propagate(shocks, edges, 0)
        reordered = propagate(dict(reversed(list(shocks.items()))), list(reversed(edges)), 0)
        self.assertEqual(result, reordered)
        self.assertEqual(json.dumps(shocks), before)


if __name__ == "__main__":
    unittest.main()
