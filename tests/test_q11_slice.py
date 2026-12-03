"""Q11 consumer read-only: fixture 4 issuer + E2E một SYNTH_STEEL thật qua q08q10_slice.analyze/replay — khóa TRƯỚC mã.

Hợp đồng docs/Q11_INTEGRATION.md §6. Kỳ vọng từ tests/_q11_oracle.py (không import mã Q11). Không sửa upstream; U1 (Refuse
lọt qua _baseline_main) bắt ở boundary. market_gate=NOT_INVOKED. Không phải holdout, không phải bằng chứng kinh tế.
"""
import copy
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

import _q11_oracle as O                                                      # noqa: E402
from decision_support import q08q10_slice as S                               # noqa: E402
from decision_support import q11_scan as Q                                   # noqa: E402
from decision_support import q11_slice as C                                  # noqa: E402

DEMO_CARD_SHA_MAIN = "dde1501c90597af67043a609b021e10fb0704940913c76057ddd0c978b023d8f"
Q0607_TREE_SHA256 = "7805959f18e567ff73bbc520ef9364dda319b4f199d74fa9f5e95b6b2028ce72"
FORBIDDEN = {"action", "buy", "sell", "quantity", "order", "trade", "position", "portfolio", "probability", "expected",
             "realized", "recommend", "recommendation", "target", "alpha"}
ALLOWED_EXACT = {"no_trade", "harmful_false_eligibility", "target_enterprise_value", "target_price"}


def P(s):
    return F(s) if "/" in str(s) else F(str(s))


def keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from keys(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from keys(v)


_CACHE = {}


def e2e(price_value):
    if price_value not in _CACHE:
        _CACHE[price_value] = C.analyze_upstream(price_value)
    return copy.deepcopy(_CACHE[price_value])


class FixtureUniverseTests(unittest.TestCase):
    def test_fixture_scan_reproduces_public_oracle(self):
        res = C.scan_fixture()
        rows = {r["issuer_id"]: r for r in res["rows"]}
        for iid, exp in O.PUBLIC.items():
            self.assertEqual(rows[iid]["status"], exp["status"], iid)
            self.assertEqual(None if rows[iid]["score"] is None else P(rows[iid]["score"]), exp["score"])
        self.assertEqual(res["coverage"]["coverage"], "1")
        self.assertEqual(res["manifest"]["universe_id"], C.FIXTURE_UNIVERSE_ID)
        self.assertTrue(all(r["label"] == "TEST_FIXTURE_ONLY" for r in res["rows"]))
        self.assertEqual(Q.verify_result(res)["status"], "RESULT_OK")

    def test_fixture_and_upstream_sources_are_kept_apart(self):
        fx, up = C.scan_fixture(), e2e("12800")
        self.assertNotEqual(fx["manifest"]["universe_id"], up["scan"]["manifest"]["universe_id"])
        self.assertEqual(up["scan"]["manifest"]["issuers"], ["SYNTH_STEEL"])
        self.assertEqual(up["scan"]["rows"][0]["label"], "UPSTREAM_SYNTH_STEEL_CARD")
        self.assertEqual(up["scan"]["manifest"]["provenance"]["kind"], "UPSTREAM_CARD")
        self.assertEqual(fx["manifest"]["provenance"]["kind"], "SYNTHETIC_FIXTURE")


class UpstreamE2ETests(unittest.TestCase):
    def test_three_locked_prices(self):
        for price, status in O.E2E_EXPECT.items():
            with self.subTest(price=int(price)):
                out = e2e(str(int(price)))
                row = out["scan"]["rows"][0]
                want = O.e2e_scores(price)
                self.assertEqual(out["upstream"]["replay"], "REPLAY_MATCH")
                self.assertEqual(out["upstream"]["card_status"], "DIAGNOSTIC_ONLY")
                self.assertEqual(row["status"], status)
                self.assertEqual({k: P(v) for k, v in row["gaps"].items()}, want["gaps"])
                if status == "NEEDS_REVIEW":
                    self.assertIsNone(row["score"])
                    self.assertIsNone(row["rank"])
                    self.assertIsNone(row["baseline_score"])
                    self.assertEqual(P(row["raw_diagnostic"]["gap_min_minus_cost"]), want["min_gap_minus_cost"])
                    self.assertEqual(sorted(row["reasons"]), ["REVERSE_NOT_UNIQUE_OR_UNSTABLE:BASELINE",
                                                              "REVERSE_NOT_UNIQUE_OR_UNSTABLE:S2_DOMESTIC_COMPETITION"])
                else:
                    self.assertEqual(P(row["score"]), want["min_gap_minus_cost"])
                    self.assertEqual(P(row["baseline_score"]), want["baseline"])
                    self.assertEqual(row["rank"], 1 if status == "RESEARCH_PRIORITY" else None)
                self.assertEqual(row["upstream"]["reverse"]["S1_IMPORT_PARITY"]["status"], "UNIQUE_ROOT")

    def test_pins_bytes_and_recompute_are_recorded(self):
        out = e2e("12800")
        up = out["upstream"]
        self.assertRegex(up["card_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(up["card_sha256"], DEMO_CARD_SHA_MAIN)            # giá demo ⇒ chính thẻ demo của main
        self.assertEqual(up["card_schema"], "Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2")
        self.assertEqual(up["code_pins"]["q0607_tree_sha256"], Q0607_TREE_SHA256)
        self.assertEqual(set(up["input_pins"]), {"cutoff", "store_head_at_cutoff", "assumptions_sha256", "price_sha256",
                                                "ledger_sha256"})
        self.assertEqual(up["declared_inputs"]["cost"]["provenance"]["kind"], "SYNTHETIC_ASSUMPTION")
        self.assertEqual(up["declared_inputs"]["adv"]["provenance"]["kind"], "SYNTHETIC_FIXTURE")
        self.assertRegex(up["declared_inputs_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(out["scan"]["rows"][0]["upstream"]["card_sha256"], up["card_sha256"])

    def test_tampered_superseded_and_mismatched_cards_block(self):
        store, a, p, led = S.demo_store(), S.demo_assumptions(), S.demo_price(), S.load_ledger()
        card = S.analyze(store, cutoff=S.DEMO_CUTOFF, assumptions=a, price=p, ledger=led)
        bad = copy.deepcopy(card)
        bad["q09"]["scenarios"]["BASELINE"]["forward"]["value_per_share"] = "99999"
        row = C.scan_card(bad, store=store, assumptions=a, price=p, ledger=led)["scan"]["rows"][0]
        self.assertEqual((row["status"], row["reasons"]), ("BLOCKED", ["UPSTREAM_REPLAY:CARD_HASH_MISMATCH"]))
        old = copy.deepcopy(card)
        old.pop("card_sha256")
        old.update(schema="Q08Q10_SYNTHETIC_ANALYSIS_CARD_v1", adapter_version="q08q10-slice-1")
        old["card_sha256"] = S.jsha(old)
        row = C.scan_card(old, store=store, assumptions=a, price=p, ledger=led)["scan"]["rows"][0]
        self.assertEqual((row["status"], row["reasons"]), ("BLOCKED", ["UPSTREAM_REPLAY:CARD_SCHEMA_SUPERSEDED"]))
        a2 = S.demo_assumptions()
        a2["A_RHO"]["value"] = "0.13"
        row = C.scan_card(card, store=store, assumptions=a2, price=p, ledger=led)["scan"]["rows"][0]
        self.assertEqual((row["status"], row["reasons"]), ("BLOCKED", ["UPSTREAM_REPLAY:INPUT_PIN_MISMATCH"]))
        row = C.scan_card(card, store=store, assumptions=a, price=p, ledger=led, cutoff="2026-04-16T09:00:00+07:00")["scan"]["rows"][0]
        self.assertEqual((row["status"], row["reasons"]), ("BLOCKED", ["CUTOFF_MISMATCH"]))

    def test_blocked_upstream_card_gives_blocked_row(self):
        store, a, led = S.demo_store(), S.demo_assumptions(), S.load_ledger()
        p = dict(S.demo_price(), available_at="2026-04-16T09:00:00+07:00")
        card = S.analyze(store, cutoff=S.DEMO_CUTOFF, assumptions=a, price=p, ledger=led)
        self.assertEqual(card["status"], "BLOCKED")
        row = C.scan_card(card, store=store, assumptions=a, price=p, ledger=led)["scan"]["rows"][0]
        self.assertEqual(row["status"], "BLOCKED")
        self.assertIn("UPSTREAM_BLOCKED:AS_OF_VIOLATION:price", row["reasons"])

    def test_boundary_catches_known_refuse_but_not_system_errors(self):
        for bad in ("NaN", 12800.0, True, "1e400", "Infinity"):
            with self.subTest(bad=bad):
                out = C.analyze_upstream(bad)
                row = out["scan"]["rows"][0]
                self.assertEqual(row["status"], "BLOCKED")
                self.assertTrue(any(x.startswith("PRICE_INVALID") for x in row["reasons"]), row["reasons"])
                self.assertEqual(out["upstream"]["invoked"], False)
        for bad in ("0", "-5"):
            with self.subTest(bad=bad):
                row = C.analyze_upstream(bad)["scan"]["rows"][0]
                self.assertEqual((row["status"], "PRICE_NONPOSITIVE" in row["reasons"]), ("BLOCKED", True))
        out = C.analyze_upstream({"unit": "VND_PER_SHARE"})
        self.assertEqual(out["scan"]["rows"][0]["reasons"], ["PRICE_SHAPE_INVALID"])
        out = C.analyze_upstream(dict(S.demo_price(), value="12800", provenance={"kind": "VERIFIED", "ref": "x"}))
        self.assertEqual(out["scan"]["rows"][0]["status"], "BLOCKED")
        self.assertIn("CLAIM_NOT_ACCEPTED:price", out["scan"]["rows"][0]["reasons"])
        # Refuse thật sự từ upstream (U1) bị bắt ở boundary khi gọi analyze trực tiếp
        out = C.run_upstream(dict(S.demo_price(), value="NaN"), store=S.demo_store(), assumptions=S.demo_assumptions(),
                             ledger=S.load_ledger(), cutoff=S.DEMO_CUTOFF)
        self.assertEqual(out["status"], "UPSTREAM_REFUSE")
        self.assertEqual(out["refuse_status"], "INVALID_INPUT")
        with self.assertRaises((AttributeError, TypeError)):
            C.run_upstream(S.demo_price(), store=None, assumptions=S.demo_assumptions(), ledger=S.load_ledger(),
                           cutoff=S.DEMO_CUTOFF)

    def test_scope_labels_and_no_gate_or_portfolio(self):
        out = e2e("11000")
        lim = out["scan"]["limits"]
        self.assertEqual(lim["market_gate"], "NOT_INVOKED")
        self.assertEqual(lim["q05_k5_e2e"], "NOT_ACCEPTED")
        self.assertEqual(lim["multi_issuer_upstream_e2e"], "NOT_ACCEPTED")
        self.assertEqual((lim["economic_edge"], lim["causal_attribution"]), ("NOT_VALIDATED", "NOT_IDENTIFIED"))
        self.assertIs(lim["execution_available"], False)
        bad = {k for k in keys(out) if k not in ALLOWED_EXACT and FORBIDDEN & set(k.lower().split("_"))}
        self.assertFalse(bad, bad)
        self.assertNotIn("EXIT", json.dumps(out["upstream"]["declared_inputs"]))
        self.assertEqual(out["upstream"]["declared_inputs"]["adv"]["basis"], "DECLARED_SYNTHETIC_FIXTURE")
        self.assertEqual(out["upstream"]["declared_inputs"]["adv"]["derived_from_shares_times_price"], False)

    def test_demo_card_and_frozen_tree_unchanged(self):
        card = S.analyze(S.demo_store(), cutoff=S.DEMO_CUTOFF, assumptions=S.demo_assumptions(), price=S.demo_price(),
                         ledger=S.load_ledger())
        self.assertEqual(card["card_sha256"], DEMO_CARD_SHA_MAIN)
        here = ROOT / "decision_support/q0607"
        digests = "".join(hashlib.sha256((here / n).read_bytes()).hexdigest() + "  " + n + "\n"
                          for n in sorted(p.name for p in here.glob("*.py")))
        self.assertEqual(hashlib.sha256(digests.encode()).hexdigest(), Q0607_TREE_SHA256)
        self.assertEqual(len(list(here.glob("*.py"))), 12)

    def test_results_are_deterministic_and_read_only(self):
        store = S.demo_store()
        n, head = len(store.log), store.chain_head()
        a = C.analyze_upstream("11000", store=store)
        b = C.analyze_upstream("11000", store=store)
        self.assertEqual(a, b)
        self.assertEqual((len(store.log), store.chain_head()), (n, head))


class CliTests(unittest.TestCase):
    def test_demo_entrypoint_is_deterministic(self):
        cmd = [sys.executable, "-m", "decision_support.q11_slice", "--demo"]
        a = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
        b = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        demo = json.loads(a.stdout)
        self.assertEqual(demo["schema"], "Q11_DEMO_v1")
        self.assertEqual(set(demo["e2e"]), {"12800", "11000", "10000"})
        self.assertEqual({k: v["scan"]["rows"][0]["status"] for k, v in demo["e2e"].items()},
                         {"12800": "NO_ROBUST_GAP", "11000": "RESEARCH_PRIORITY", "10000": "NEEDS_REVIEW"})
        self.assertEqual(demo["first_mover"]["sweep"]["counts"], {"positive": 6, "zero": 3, "negative": 3})


if __name__ == "__main__":
    unittest.main()
