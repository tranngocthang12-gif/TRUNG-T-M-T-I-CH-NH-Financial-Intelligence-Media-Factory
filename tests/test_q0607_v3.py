"""Q06/Q07 prototype v3 suite (SYNTHETIC ONLY, NOT production). Round 3: R1-R4.

The 65 v2 tests (48 ported v1 + 17 G) are kept; each carries a "V3:" line: UNCHANGED or
FIXTURE(R3: ...). The only shared fixture change: World.pm (and G14's direct calls) pass the
desk for a replay FROM THE LOCKED RECORD and the retained DecisionLog, because R3 makes a gradable
conclusion require both. Part R holds the new R1-R4 and cross-module tests.
v2 docstring follows.
Q06/Q07 prototype v2 suite (SYNTHETIC ONLY, NOT production). Round 2: G1-G3.

Part M (25) and Part N (23) are the v1 suite ported. v1 docstrings are kept verbatim; the v2
status of each test is in a "V2:" line: UNCHANGED | FIXTURE(Gx: what the fixture must now supply)
| SEMANTIC(Gx: what the expectation now means). Shared fixture changes (helpers below):
  * fresh_store: filing index (DocMeta) logged at each document's recording time; trust dated.
  * verify: one artifact per fact, BOUND to fact/locator/method/dimensions/outcome/verifier.
  * restatement: its document is registered in the filing index (authority attested as of).
  * World.outcome: only the exit OBSERVATION (price, observed-for, known-at, evidence);
    entry/cost/horizon/quantity are read from the locked record.
Part G: new tests for G1-G3 with positive and negative controls and trace assertions.
Run: python -I -B tests/test_q0607_v3.py <v3 proto dir> <archived main dir> [unittest args, e.g. -k R]
"""
from dataclasses import asdict, replace
from decimal import Decimal
import copy
import hashlib
import json
import pathlib
import sys
import unittest
import unittest.mock

# INTEGRATION (Q05-Q07 PR): frozen V3 proto lives byte-exact at decision_support/q0607; only the path setup and
# the import prefix q0607 -> decision_support.q0607 differ from the frozen suite (see docs/Q05Q07_INTEGRATION.md).
ROOT = pathlib.Path(__file__).resolve().parents[1]
PROTO, MAIN = str(ROOT / "decision_support"), str(ROOT)
sys.path[:0] = [MAIN]

from decision_support.decision import evaluate_case          # EXISTING, unchanged
from decision_support.policy import load_policy                # EXISTING, unchanged
from decision_support.q0607.ablation import inject
from decision_support.q0607.constraints import CONFUSER_LIBRARY_VERSION, analyze, confusers, evaluate, interp_from
from decision_support.q0607.facts_v2 import (AmbiguousFact, FactStore, FactVersion, LineItem, Locator, Nl09Evidence, Period,
                            Times, VerificationEvent, sha, ts)
from decision_support.q0607 import paper as paper_module
from decision_support.q0607.hypothesis import validate_for_decision
from decision_support.q0607.kernel import resolve_observations
from decision_support.q0607.registry import ArtifactBinding, DocMeta, DocMetaRegistry
from decision_support.q0607.synth import populate
from decision_support.q0607.hypothesis import (Assumption, Falsifier, HypothesisLedger, HypothesisVersion, TrialRegistry,
                              evaluate_falsifier)
from decision_support.q0607.paper import DecisionLog, Market, PaperDesk, RobustnessSpec, _lookup, robust, qualifies, signature
from decision_support.q0607.paper import resolve_key, cross_report_links, running_code_pins
from decision_support.q0607.view import LineageIndex
from decision_support.q0607.constraints import apply
from decision_support.q0607.postmortem import cut_at, postmortem, prefix, read_cut
from decision_support.q0607.registry import (AcceptanceRegistry, AcceptedChecker, MappingEntry, MappingRegistry, TrustRegistry,
                            TrustedVerifier)
from decision_support.q0607.synth import FIXTURE_TEXT_SHA, MONEY_M, PRINTED, issuer
from decision_support.q0607.units import Quantity, Rounding, Unit, q

FULL = frozenset({"IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE", "ANCHORS", "HEADERS", "FILING", "DOMAIN"})
SEED = 3
DECISION_AT = "2026-04-15T03:00:00+00:00"
VALID_UNTIL = "2026-04-17T03:00:00+00:00"
REVIEW_AT = "2027-05-01T00:00:00+00:00"
FY = ("2025-01-01", "2025-12-31")
POLICY = load_policy(pathlib.Path(MAIN))
TEMPLATE = json.loads((pathlib.Path(MAIN) / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
POLICY_PIN = hashlib.sha256((pathlib.Path(MAIN) / "governance/DECISION_POLICY.yaml").read_bytes()).hexdigest()
CODE_PINS = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pathlib.Path(PROTO, "q0607").glob("*.py"))}
VND = Unit("money", "VND", 0)
VERIFIER = "SYNTH_VERIFIER_OPENAI"


TRUST_KNOWN_AT = "2025-01-01T00:00:00+00:00"   # fixture: verifier trusted before any fixture fact


def trust(known_at=TRUST_KNOWN_AT):
    t = TrustRegistry()
    t.add(TrustedVerifier(VERIFIER, "openai", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC", "synthetic-credential"),
          known_at=known_at)
    return t


def fresh_store(seed=SEED, mutate=None, **kw):
    versions, meta = issuer(seed, **kw)
    if mutate:
        before = {v.version_id: n for n, v in versions.items()}
        mutated, remap = mutate(versions), {}
        for n in versions:                       # dependency order: re-point REPEAT/RESTATEMENT links
            v = mutated.get(n)
            if v is None:
                continue
            if v.relates_to is not None and v.relates_to in remap:
                v = replace(v, relates_to=remap[v.relates_to])
            remap[versions[n].version_id] = v.version_id
            mutated[n] = v
        versions = mutated
    store = FactStore("SYNTHETIC", mapping=meta["mapping"], trust=trust())
    populate(store, versions, meta["docmeta"], meta["docmeta_known_at"])     # V2: filing index logged (G1)
    return store, versions, meta


def bind(v, dims=("LINE_ITEM",), outcome="PASS", method="INDEPENDENT_REEXTRACT", verifier=VERIFIER):
    return ArtifactBinding(v.version_id, sha(asdict(v.locator)), method, tuple(dims), outcome, verifier)


def verify(store, versions, names, at="2026-04-01T00:00:00+00:00", dims=("LINE_ITEM",)):
    for n in names:              # V2: one artifact per fact, bound to exactly this evidence (G1)
        v = versions[n]
        art = store.add_artifact(b"synthetic independent re-extraction of " + v.version_id.encode(), recorded_at=at,
                                 binding=bind(v, dims))
        store.add_event(VerificationEvent(v.version_id, dims, "INDEPENDENT_REEXTRACT", "openai", art, "PASS", at,
                                          verifier_id=VERIFIER))


def key(meta, statement, code, start, end, basis):
    return ("SYNTHETIC", meta["entity"], f"SYN.{statement}.{code}", start, end, basis, "CONSOLIDATED", "money", "VND")


def future_fact(meta, code, value_m, pub, doc_tag):
    return FactVersion("SYNTHETIC", meta["entity"], LineItem("B02", "TT200", code), Period("2026-01-01", "2026-12-31", "FY"),
                       "CONSOLIDATED", Quantity(Decimal(value_m), MONEY_M),
                       Locator(hashlib.sha256(f"SYNTHETIC_FY2026_{doc_tag}".encode()).hexdigest(), 1, "B02_CUR", f"row {code}", code, "B02_CUR"),
                       Times(*pub), f"SYNTHETIC_FY2026_{doc_tag}", "deterministic_tool",
                       canonical_metric=f"SYN.B02.{code}", relation="ORIGINAL", authority="ISSUER", rounding=PRINTED)


def market(price, *, tradable=1, sector=0.0):
    return Market("2026-04-14", "2026-04-14T08:00:00+00:00", price, 5e10, 1e10, 5e9, 0, sector, tradable)


def hypothesis(meta, versions, *, typed=True, created=DECISION_AT, validity=None):
    gp25, rev25, np25 = (versions[n].quantity.base() for n in ("B02_FY25_20", "B02_FY25_10", "B02_FY25_60"))
    fy26 = ("2026-01-01", "2026-12-31", "FY")
    u = VND if typed else None
    return HypothesisVersion(
        "SYNTHETIC", meta["entity"], "Pricing power: gross profit rises faster than revenue (synthetic)",
        ("input cost normalizes", "gross profit FY2026 >= 1.05 x FY2025", "net profit FY2026 >= FY2025"),
        (versions["B02_FY25_20"].version_id, versions["B03_FY25_20"].version_id),
        (Assumption("revenue_fy26", rev25 * Decimal("1.06"), rev25, rev25 * Decimal("1.15"), "JUDGMENT", key(meta, "B02", "10", *fy26)),),
        "implied FCFF growth from expectation_surface (recorded at decision)",
        ("bear: cost shock persists", "competitor price war"),
        (Falsifier("F_MECH_GP", "MECHANISM", key(meta, "B02", "20", *fy26), ">=", gp25 * Decimal("1.05"),
                   "2027-04-30T00:00:00+00:00", "gross profit did not rise", u),
         Falsifier("F_OUT_NP", "OUTCOME", key(meta, "B02", "60", *fy26), ">=", np25,
                   "2027-04-30T00:00:00+00:00", "net profit fell", u))
        + ((Falsifier("F_VALID_REV", "VALIDITY", key(meta, "B02", "10", *fy26), ">=", rev25 * Decimal(validity),
                      "2027-04-30T00:00:00+00:00", "revenue base intact (thesis precondition)", u),) if validity else ()),
        ("B02.20 FY2026", "B02.10 FY2026"), created, "2027-04-30T00:00:00+00:00")


class World:
    def __init__(self, *, gp="1.10", np="1.05", rev="1.06", exit_mult=1.20, late=False, publish=True,
                 tradable=1, sector=0.0, mutate=None, restate=None, verified=True, issuer_kw=None, validity=None):
        self.store, self.versions, self.meta = fresh_store(mutate=mutate, **(issuer_kw or {}))
        if verified:
            verify(self.store, self.versions, ["B03_FY25_20", "B03_FY25_30", "B03_FY25_40"])
        self.log = DecisionLog()
        self.desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, self.store, FULL,       # V2: docmeta is in the store log
                              policy_pin=POLICY_PIN, code_pins=CODE_PINS, record_log=self.log)
        frame = self.desk.frame(DECISION_AT)
        card = self.desk._card(frame, self.meta["entity"], market(1000.0), DECISION_AT, VALID_UNTIL, FY, "CONSOLIDATED")[0]
        self.price = round(card["valuation"]["value_range"][0] * 0.55, 0)   # disclosed fixture calibration
        self.ledger = HypothesisLedger()
        self.h = hypothesis(self.meta, self.versions, validity=validity)
        self.ledger.append(self.h, store=self.store)
        self.kw = dict(entity=self.meta["entity"], market=market(self.price, tradable=tradable, sector=sector),
                       decision_at=DECISION_AT, valid_until=VALID_UNTIL, fy=FY, scope="CONSOLIDATED",
                       hypothesis=self.h, code_identity="proto-q0607-v3")
        self.record = self.desk.decide(**self.kw)
        if self.record["qualified"]:
            self.ledger.lock(self.h.id, self.record["lock_sha256"])
        if restate:
            restate(self)
        if publish:
            pub = (("2027-06-30T09:00:00+07:00", "2027-06-30T10:00:00+07:00", "2027-06-30T11:00:00+07:00", "2027-06-30T11:05:00+07:00")
                   if late else ("2027-03-28T09:00:00+07:00", "2027-03-30T08:00:00+07:00", "2027-03-30T10:00:00+07:00", "2027-03-30T10:05:00+07:00"))
            for code, base, mult in (("10", "B02_FY25_10", rev), ("20", "B02_FY25_20", gp), ("60", "B02_FY25_60", np)):
                self.store.append(future_fact(self.meta, code, (self.versions[base].quantity.value * Decimal(mult)).quantize(Decimal(1)), pub, SEED))
        # V2: only the exit OBSERVATION; terms come from record["outcome_spec"] (G3)
        self.outcome = {"exit_price": self.price * exit_mult, "exit_observed_for": "2027-04-15T08:00:00+00:00",
                        "price_known_at": "2027-04-16T00:00:00+00:00", "price_evidence": "SYNTHETIC_FIXTURE"}

    def pm(self, review_at=REVIEW_AT):
        def replay(at):
            return self.desk._card(self.desk.frame(at), self.meta["entity"], self.kw["market"], DECISION_AT, VALID_UNTIL, FY, "CONSOLIDATED")[0]["action"]
        # V3 FIXTURE(R3): replay from the locked record + the retained DecisionLog
        return postmortem(record=self.record, hypothesis=self.h, store=self.store, review_at=review_at, outcome=self.outcome,
                          replay=replay, historical_replay=lambda: self.desk.verify_lock(self.record, **self.kw),
                          replay_desk=self.desk, retained_log=self.log)


def restatement(w, *, available, recorded, tag, attest=True, attest_at=None):
    base = w.versions["B03_FY25_20"]
    doc = hashlib.sha256(tag.encode()).hexdigest()
    if attest:                   # V2: the ISSUER authority of the restating document is attested as of (G1/G2)
        w.store.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX"), known_at=attest_at or recorded)
    v = replace(base, quantity=Quantity(base.quantity.value / 2, MONEY_M), source_doc_id=f"SYNTHETIC_{tag}_{SEED}",
                locator=replace(base.locator, doc_sha256=doc), relation="RESTATEMENT", relates_to=base.version_id,
                times=Times(available, available, recorded, recorded))
    w.store.append(v)
    return v


# ============================================================ Part M: v0 tests ported
class M_Q06FactTests(unittest.TestCase):
    def test_M01_clean_issuer_no_contradiction_no_untainted_survivor(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: SEMANTIC(D-Q06-4/9) - 'full identification' now = no untainted survivor;
        same-pass-only cases are reported separately (see N23)."""
        store, versions, meta = fresh_store()
        frame = {v.version_id: interp_from(v.version_id, v) for v in versions.values()}
        r = analyze(frame, FULL, docmeta=meta["docmeta"])
        self.assertEqual(r["contradicted"], {})
        self.assertEqual(r["survivors"], [])

    def test_M02_revenue_profit_swap_contradicted(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: API (inject returns meta)."""
        frame, ids, meta = inject("SWAP_DISTINCT", SEED)
        r = analyze(frame, FULL, focus=ids, docmeta=meta["docmeta"])
        self.assertTrue(all("CONTRADICTED" in r["status"][i] for i in ids))
        self.assertTrue(any(c.startswith("ROW_CODE@") for c in r["contradicted"]))
        self.assertTrue(any(c.startswith("B02_") for c in r["contradicted"]))

    def test_M03_equal_value_swap(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: API."""
        f1, ids1, m1 = inject("SWAP_EQUAL_NO_CODES", SEED)
        r1 = analyze(f1, FULL, focus=ids1, docmeta=m1["docmeta"])
        self.assertEqual(r1["contradicted"], {})
        self.assertIn("LINE_ITEM", r1["status"][ids1[0]]["AMBIGUOUS"])
        f2, ids2, m2 = inject("SWAP_EQUAL_WITH_CODES", SEED)
        self.assertTrue(any(c.startswith("ROW_CODE@") for c in analyze(f2, FULL, focus=ids2, docmeta=m2["docmeta"])["contradicted"]))

    def test_M04_wrong_year_quarter_unit_scope_sign(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: API."""
        for kind in ("WRONG_YEAR_CELL", "WRONG_YEAR_COLUMN", "QUARTER_AS_YTD_CELL", "SCALE_ONE_TABLE",
                     "SCALE_WHOLE_DOC", "SCALE_ALL_DOCS", "SCOPE_SEPARATE_AS_CONSOLIDATED", "SIGN_FLIP"):
            with self.subTest(kind=kind):
                frame, ids, meta = inject(kind, SEED)
                r = analyze(frame, FULL, focus=ids[:6], docmeta=meta["docmeta"])
                self.assertTrue(any("CONTRADICTED" in r["status"][i] for i in ids), kind)

    def test_M05_global_scale_ambiguous_without_anchors(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: API."""
        frame, ids, meta = inject("SCALE_ALL_DOCS", SEED)
        r = analyze(frame, frozenset({"IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE"}), focus=ids[:3])
        self.assertEqual(r["contradicted"], {})
        self.assertIn("SCALE_UNIT", r["status"][ids[0]].get("AMBIGUOUS", {}))
        self.assertNotIn("SCALE_UNIT", r["status"][ids[0]].get("IDENTIFIED", {}))

    def test_M06_consistent_fabrication_not_authentic(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        store, versions, meta = fresh_store()
        st = store.status(versions["B02_FY25_10"].version_id)
        self.assertEqual(st["SOURCE_AUTHENTIC"], "UNCHECKED")
        self.assertEqual(st["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")

    def test_M07_declared_reviewed_and_self_verification(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G1: verify() binds each artifact to fact/locator/method/dims/outcome/verifier)
        """MIGRATION: SEMANTIC(D-Q06-4, A04) - an independent provider name alone no longer
        verifies; the verifier must be trusted, the artifact registered, the method capable."""
        store, versions, meta = fresh_store(mutate=lambda vs: {k: (replace(v, declared_review_status="REVIEWED") if k == "B02_FY25_10" else v) for k, v in vs.items()})
        vid = next(v.version_id for v in store.versions.values() if v.declared_review_status == "REVIEWED")
        self.assertTrue(all(not s.startswith("VERIFIED") for s in store.status(vid).values()))
        store.add_event(VerificationEvent(vid, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai", "a" * 64, "PASS", "2026-04-01T00:00:00+00:00"))
        self.assertEqual(store.status(vid)["LINE_ITEM"], "UNCHECKED")            # v0 expected VERIFIED here
        verify(store, {"x": store.versions[vid]}, ["x"])
        self.assertEqual(store.status(vid)["LINE_ITEM"], "VERIFIED:INDEPENDENT_REEXTRACT")

    def test_M08_nl09_only_counts_when_accepted(self):
        # V3: UNCHANGED
        # V2: SEMANTIC(G1: acceptance must be LOGGED by the evidence time; a late acceptance never validates earlier evidence)
        """MIGRATION: SEMANTIC(A05) - caller flag ignored; acceptance registry + dated evidence."""
        store, versions, meta = fresh_store()
        vid = versions["B02_FY25_10"].version_id
        store.add_nl09(Nl09Evidence(vid, "b" * 64, False, None, "PASS", "2026-04-02T00:00:00+00:00"))
        self.assertEqual(store.status(vid)["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")
        store.add_nl09(Nl09Evidence(vid, "c" * 64, True, "ADR-XXXX (hypothetical)", "PASS", "2026-04-03T00:00:00+00:00"))
        self.assertEqual(store.status(vid)["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")   # v0 expected VERIFIED
        store.acceptance.add(AcceptedChecker("c" * 64, "ADR-SYNTH", "2026-04-01T00:00:00+00:00", "SYNTHETIC"),
                             known_at="2026-04-04T00:00:00+00:00")
        self.assertEqual(store.status(vid)["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")   # V2: logged after the evidence
        store.add_nl09(Nl09Evidence(vid, "c" * 64, False, None, "PASS", "2026-04-05T00:00:00+00:00"))
        self.assertEqual(store.status(vid, at="2026-04-04T12:00:00+00:00")["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")
        self.assertEqual(store.status(vid)["VALUE_TOKEN"], "VERIFIED:NL09_TOKEN")

    def test_M09_source_after_decision_invisible(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED (extraction correction within the same document)."""
        store, versions, meta = fresh_store()
        base = versions["B03_FY25_20"]
        late = replace(base, quantity=Quantity(Decimal(1), MONEY_M),
                       times=Times("2026-04-10T09:00:00+07:00", "2026-04-10T10:00:00+07:00", "2026-04-20T10:00:00+07:00", "2026-04-20T10:05:00+07:00"),
                       supersedes=base.version_id, revision_reason="correction we missed")
        store.append(late)
        self.assertEqual(store.as_known_at(base.key, DECISION_AT).version_id, base.version_id)
        v, label = store.as_public_at(base.key, DECISION_AT)
        self.assertEqual((v.version_id, label), (late.version_id, "RETROSPECTIVE_NOT_DECISION_GRADE"))

    def test_M10_store_rejects_forks_backdating_namespace_mixing(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        store, versions, meta = fresh_store()
        base = versions["B03_FY25_20"]
        with self.assertRaises(ValueError):
            store.append(replace(base, quantity=Quantity(Decimal(2), MONEY_M)))
        with self.assertRaises(ValueError):
            store.append(replace(base, quantity=Quantity(Decimal(3), MONEY_M), supersedes=base.version_id, revision_reason="x",
                                 times=Times("2025-03-01T00:00:00+07:00", "2026-01-01T00:00:00+07:00", "2026-01-01T00:00:00+07:00", "2026-01-01T00:00:00+07:00")))
        with self.assertRaises(ValueError):
            replace(base, namespace="REAL")
        with self.assertRaises(ValueError):
            FactStore("REAL").append(base)


class M_Q07LifecycleTests(unittest.TestCase):
    def test_M11_clean_lifecycle(self):
        # V3: FIXTURE(R3: World.pm replays from the locked record and checks the retained log)
        # V2: FIXTURE(G1 bound verification covers same-pass rows; G3 terms read from the locked record)
        """MIGRATION: SEMANTIC(D-Q07-3) MECHANISM_CONFIRMED_IN_WINDOW -> CONSISTENT_WITH_PREDECLARED_PREDICTIONS;
        SEMANTIC(D-Q06-4) symmetric cash-flow rows need a trusted independent verification (fixture provides it)."""
        w = World()
        self.assertEqual(w.record["q06_gate"]["status"], "PASS", w.record["q06_gate"])
        self.assertEqual((w.record["intent"], w.record["qualified"]), ("BUY", True))
        self.assertEqual(w.record["authority"], {"mode": "paper", "execution_available": False, "live_order_authorized": False})
        self.assertTrue(w.desk.verify_lock(w.record, **w.kw))
        pm = w.pm()
        self.assertIn("CONSISTENT_WITH_PREDECLARED_PREDICTIONS", pm["labels"])
        self.assertTrue(pm["consistent_with_predictions"])
        self.assertEqual(pm["causal_attribution"], "NOT_IDENTIFIED")
        v2 = replace(w.h, parent=w.h.id, change_note="raise GP threshold", created_at="2027-05-02T00:00:00+00:00",
                     expires_at="2028-04-30T00:00:00+00:00",
                     falsifiers=tuple(replace(f, deadline="2028-04-30T00:00:00+00:00",
                                              key=f.key[:3] + ("2027-01-01", "2027-12-31") + f.key[5:]) for f in w.h.falsifiers))
        w.ledger.append(v2, store=w.store)
        self.assertEqual(w.ledger.get(w.h.id), w.h)
        self.assertIn(w.record["lock_sha256"], w.ledger.locked[w.h.id])

    def test_M12_reproducible(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        a, b = World(), World()
        self.assertEqual(a.record["lock_sha256"], b.record["lock_sha256"])
        self.assertEqual(a.pm()["postmortem_sha256"], b.pm()["postmortem_sha256"])

    def test_M13_input_tampered_after_lock(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        w = World()
        t = World(mutate=lambda vs: {k: (replace(v, quantity=Quantity(v.quantity.value + 1, MONEY_M)) if k == "B03_FY25_70" else v) for k, v in vs.items()},
                  verified=True)
        self.assertNotEqual(w.record["lock_sha256"], t.record["lock_sha256"])
        self.assertFalse(w.desk.verify_lock(w.record, **{**w.kw, "code_identity": "other"}))

    def test_M14_contradicted_input_blocks_other_data_does_not(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G1: bound verification for the PASS control)
        """MIGRATION: SEMANTIC(D-Q06-6/D-Q07 binding) - v1 adds the hypothesis' facts (FY2025 income
        statement) to the verification closure. The v0 'unrelated' mutation (9M YTD row 31) now breaks
        PERIOD_AGG for FY2025 row 31, which feeds the net-profit threshold: blocking is intended.
        The no-blanket-block control moves to the FY2024 report, which is outside the closure."""
        bad = World(mutate=lambda vs: {k: (replace(v, quantity=Quantity(-v.quantity.value, MONEY_M)) if k == "B03_FY25_30" else v) for k, v in vs.items()})
        self.assertEqual(bad.record["q06_gate"]["status"], "BLOCKED")
        self.assertTrue(any(r.startswith("DATA_CONTRADICTED") for r in bad.record["q06_gate"]["reasons"]))
        now_related = World(mutate=lambda vs: {k: (replace(v, quantity=Quantity(v.quantity.value + 7, MONEY_M)) if k == "B02_9M25_31" else v) for k, v in vs.items()})
        self.assertEqual(now_related.record["q06_gate"]["status"], "BLOCKED")
        self.assertTrue(any("PERIOD_AGG" in r for r in now_related.record["q06_gate"]["reasons"]))
        ok = World(mutate=lambda vs: {k: (replace(v, quantity=Quantity(v.quantity.value + 7, MONEY_M)) if k == "B02_FY24_31" else v) for k, v in vs.items()})
        self.assertEqual(ok.record["q06_gate"]["status"], "PASS", ok.record["q06_gate"])

    def test_M15_ambiguity_blocks_only_when_decision_relevant(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G1: bound verification for the PASS branch)
        """MIGRATION: SEMANTIC(D-Q06-6) - v1 checks the hypothesis inputs before input robustness;
        with every anchor stripped the block may come from either decision-relevant check.
        Fixture adds trusted verification of B03 rows for the PASS branch."""
        strip = World(mutate=lambda vs: {k: replace(v, locator=replace(v.locator, row_code_on_page=None, period_header=None, scope_header=None)) for k, v in vs.items()},
                      verified=False)
        g = strip.record["q06_gate"]
        self.assertEqual(g["status"], "BLOCKED")
        self.assertTrue(g["reasons"] and all(r.startswith(("SEMANTIC_AMBIGUITY_DECISION_RELEVANT", "HYPOTHESIS_INPUT_NOT_IDENTIFIED"))
                                             for r in g["reasons"]), g["reasons"])
        b01 = World(mutate=lambda vs: {k: (replace(v, locator=replace(v.locator, row_code_on_page=None)) if k.startswith("B01_") else v) for k, v in vs.items()})
        g2 = b01.record["q06_gate"]
        self.assertEqual(g2["status"], "PASS", g2)
        self.assertGreater(g2["alternatives_considered"], 0)
        self.assertTrue(any(n.startswith("ROBUST_WITHIN_CONSIDERED_CONFUSERS") for n in g2["notes"]))

    def test_M16_attractive_but_risk_veto(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        w = World(tradable=0)
        self.assertFalse(w.record["qualified"])
        self.assertIn("RISK", w.record["vetoes"])
        self.assertEqual(w.record["eligible_quantity"], 0)

    def test_M17_thesis_right_loss_after_cost(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G3: exit observation states observed-for time and evidence)
        """MIGRATION: SEMANTIC(D-Q07-3) DECISION_INEFFICIENT_THESIS_RIGHT -> PREDICTIONS_SUPPORTED_PNL_NONPOSITIVE."""
        pm = World(exit_mult=1.005).pm()
        self.assertIn("PREDICTIONS_SUPPORTED_PNL_NONPOSITIVE", pm["labels"])
        self.assertNotIn("MECHANISM_PREDICTION_REFUTED", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])

    def test_M18_profit_with_refuted_mechanism_not_confirmation(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G3: exit observation states observed-for time and evidence)
        """MIGRATION: SEMANTIC(D-Q07-3) labels renamed to prediction language."""
        pm = World(gp="0.90", np="0.95", exit_mult=1.30).pm()
        self.assertIn("MECHANISM_PREDICTION_REFUTED", pm["labels"])
        self.assertIn("PNL_POSITIVE_WITH_REFUTED_PREDICTION_NOT_CONFIRMATION", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])

    def test_M19_late_mechanism(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G3: exit observation states observed-for time and evidence)
        """MIGRATION: SEMANTIC(D-Q07-3) TIMING_ERROR -> PREDICTION_SUPPORTED_LATE; PROFIT_UNATTRIBUTED -> PNL_NOT_ATTRIBUTABLE."""
        pm = World(late=True).pm(review_at="2027-07-15T00:00:00+00:00")
        self.assertIn("PREDICTION_SUPPORTED_LATE", pm["labels"])
        self.assertIn("PNL_NOT_ATTRIBUTABLE", pm["labels"])
        self.assertNotIn("PNL_POSITIVE_WITH_REFUTED_PREDICTION_NOT_CONFIRMATION", pm["labels"])

    def test_M20_undetermined_before_evidence(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        pm = World(publish=False).pm()
        self.assertIn("UNDETERMINED", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])

    def test_M21_multi_label(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: SEMANTIC(D-Q07-3) label names."""
        pm = World(rev="0.80", gp="0.85", np="0.80", exit_mult=0.7).pm()
        self.assertIn("ASSUMPTION_OUTSIDE_RANGE", pm["labels"])
        self.assertIn("MECHANISM_PREDICTION_REFUTED", pm["labels"])

    def test_M22_restatement_after_decision(self):
        # V3: UNCHANGED
        # V2: SEMANTIC(G1/G2: the restating document's ISSUER authority must be attested by the filing index as of review)
        """MIGRATION: SEMANTIC(D-Q06-7) the restatement must DECLARE its relation and authority."""
        w = World(restate=lambda w: restatement(w, available="2026-08-01T10:00:00+07:00", recorded="2026-08-01T11:05:00+07:00", tag="RESTATEMENT"))
        self.assertTrue(w.desk.verify_lock(w.record, **w.kw))
        pm = w.pm()
        self.assertIn("RESTATED_AFTER_DECISION", pm["labels"])
        self.assertNotIn("FACT_ERROR_KNOWABLE_AT_DECISION", pm["labels"])
        self.assertFalse(pm["evidence"]["COUNTERFACTUAL_CORRECTED_DATA_HINDSIGHT"]["grades_decision"])
        self.assertTrue(pm["evidence"]["HISTORICAL_REPLAY_REPRODUCES_RECORD"])

    def test_M23_correction_public_before_decision_missed(self):
        # V3: UNCHANGED
        # V2: SEMANTIC(G1/G2: as M22)
        """MIGRATION: SEMANTIC(D-Q06-7) declared relation."""
        pm = World(restate=lambda w: restatement(w, available="2026-04-01T10:00:00+07:00", recorded="2026-05-01T11:05:00+07:00", tag="CORRECTION")).pm()
        self.assertIn("FACT_ERROR_KNOWABLE_AT_DECISION", pm["labels"])

    def test_M24_hypothesis_needs_mechanism_falsifier_and_competitors(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        store, versions, meta = fresh_store()
        h = hypothesis(meta, versions)
        with self.assertRaises(ValueError):
            replace(h, falsifiers=tuple(f for f in h.falsifiers if f.kind != "MECHANISM"))
        with self.assertRaises(ValueError):
            replace(h, competing_scenarios=())
        with self.assertRaises(ValueError):
            replace(h, parent="x")

    def test_M25_real_case_still_blocked(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        """MIGRATION: UNCHANGED."""
        case = copy.deepcopy(TEMPLATE)
        case.update(synthetic=False, ticker="ABC", case_id="REAL1")
        self.assertIn("REAL_CASE_PIT_ADAPTER_NOT_READY", evaluate_case(case, POLICY, evaluated_at=case["as_of"])["reasons"][0])


# ============================================================ Part N: new tests
T, T2, T3, T4 = "2026-04-01T01:00:00Z", "2026-04-02T01:00:00Z", "2026-04-03T01:00:00Z", "2026-04-04T01:00:00Z"
P = Period("2025-01-01", "2025-12-31", "FY")


def mk(value="100", doc="SYNTHETIC_D1", t=T, docbytes="a", **kw):
    d = dict(namespace="SYNTHETIC", entity="SYNTH_A", line=LineItem("B02", "TT200", "10"), period=P, scope="CONSOLIDATED",
             quantity=q(value, "money", "VND"), locator=Locator(docbytes * 64, 1, "t", "r", "10", "FY2025"),
             times=Times(t, t, t, t), source_doc_id=doc, extractor_provider="anthropic")
    d.update(kw)
    return FactVersion(**d)


class N_DecisionTests(unittest.TestCase):
    def test_N01_A01_invalid_dates_rejected(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        for bad in (("2025-99-01", "2025-99-02"), ("2025-02-30", "2025-03-01"), ("20250101", "2025-12-31")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Period(bad[0], bad[1], "FY")

    def test_N02_A02_D_Q06_3_regime_identity_and_mapping(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        a = mk(); b = replace(a, line=LineItem("B02", "TT99", "10"))
        self.assertNotEqual(a.key, b.key)                      # unmapped regimes never collide
        reg = MappingRegistry()
        reg.add(MappingEntry("TT200", "B02", "10", "IFRS_LIKE.NET_REVENUE", "2015-01-01", "2025-12-31", FIXTURE_TEXT_SHA, "SYNTHETIC_FIXTURE"))
        reg.add(MappingEntry("TT99", "B02", "10", "IFRS_LIKE.NET_REVENUE", "2026-01-01", None, FIXTURE_TEXT_SHA, "SYNTHETIC_FIXTURE"))
        with self.assertRaises(ValueError):                    # conflicting mapping in an overlapping window
            reg.add(MappingEntry("TT200", "B02", "10", "OTHER", "2020-01-01", None, FIXTURE_TEXT_SHA, "SYNTHETIC_FIXTURE"))
        s = FactStore("SYNTHETIC", mapping=reg)
        s.append(replace(a, canonical_metric="IFRS_LIKE.NET_REVENUE"))
        with self.assertRaises(ValueError):                    # TT99 mapping not effective for a 2025 period
            s.append(replace(b, canonical_metric="IFRS_LIKE.NET_REVENUE", locator=replace(a.locator, doc_sha256="b" * 64), source_doc_id="SYNTHETIC_D2"))
        with self.assertRaises(ValueError):                    # self-declared canonical metric without registry
            FactStore("SYNTHETIC").append(replace(a, canonical_metric="IFRS_LIKE.NET_REVENUE"))

    def test_N03_A03_mixed_provenance_rejected(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        for kw in (dict(namespace="REAL", entity="REAL_A", source_doc_id="SYNTHETIC_D1"),
                   dict(namespace="REAL", entity="SYNTH_A", source_doc_id="REAL_D1"),
                   dict(namespace="SYNTHETIC", entity="REAL_A")):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                mk(**kw)

    def test_N04_A04_D_Q06_4_evidence_trust(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G1: the artifact is bound to the evidence it supports)
        s = FactStore("SYNTHETIC", trust=trust()); vid = s.append(mk())
        s.add_event(VerificationEvent(vid, ("SOURCE_AUTHENTIC", "AVAILABILITY"), "INDEPENDENT_REEXTRACT", "openai", "not-a-hash", "PASS", T2))
        st = s.status(vid, at=T2)
        self.assertEqual((st["SOURCE_AUTHENTIC"], st["AVAILABILITY"]), ("UNCHECKED", "TIMESTAMPED_UNANCHORED"))
        art = s.add_artifact(b"bytes", binding=bind(s.versions[vid], dims=("SOURCE_AUTHENTIC", "LINE_ITEM")))
        s.add_event(VerificationEvent(vid, ("SOURCE_AUTHENTIC", "LINE_ITEM"), "INDEPENDENT_REEXTRACT", "openai", art, "PASS", T3, verifier_id=VERIFIER))
        st = s.status(vid, at=T3)
        self.assertEqual(st["SOURCE_AUTHENTIC"], "UNCHECKED")            # method cannot establish authenticity
        self.assertEqual(st["LINE_ITEM"], "VERIFIED:INDEPENDENT_REEXTRACT")
        self.assertIn("METHOD_CANNOT_ESTABLISH_DIMENSION", s.claims_not_counted(vid, at=T3)["SOURCE_AUTHENTIC"])
        self.assertEqual(s.status(vid, at=T2)["LINE_ITEM"], "UNCHECKED")    # as-of: later evidence invisible
        with self.assertRaises(ValueError):
            TrustRegistry().add(TrustedVerifier("X", "openai", frozenset({"PAGE_REVIEW"}), "REAL", "c"))

    def test_N05_A05_nl09_backdate_and_acceptance_time(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        s = FactStore("SYNTHETIC"); vid = s.append(mk()); head = s.chain_head()
        s.add_nl09(Nl09Evidence(vid, "d" * 64, True, "fake ADR", "PASS"))
        self.assertNotEqual(s.chain_head(), head)                        # logged, not side-channel
        self.assertEqual(s.status(vid)["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")   # undated never counts
        s.acceptance.add(AcceptedChecker("d" * 64, "ADR-SYNTH", T3, "SYNTHETIC"))
        s.add_nl09(Nl09Evidence(vid, "d" * 64, False, None, "PASS", T2))       # before acceptance
        self.assertEqual(s.status(vid)["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")
        s.add_nl09(Nl09Evidence(vid, "d" * 64, False, None, "PASS", T4))
        self.assertEqual(s.status(vid, at=T3)["VALUE_TOKEN"], "GAP_NL09_NOT_ACCEPTED")
        self.assertEqual(s.status(vid, at=T4)["VALUE_TOKEN"], "VERIFIED:NL09_TOKEN")
        with self.assertRaises(ValueError):
            AcceptanceRegistry().add(AcceptedChecker("d" * 64, "ADR", T, "REAL"))

    def test_N06_A06_conflicts_not_overwritten(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G1: one bound artifact per outcome; an artifact attests one outcome)
        s = FactStore("SYNTHETIC", trust=trust()); vid = s.append(mk())
        s.acceptance.add(AcceptedChecker("e" * 64, "ADR-SYNTH", T, "SYNTHETIC"))
        s.add_nl09(Nl09Evidence(vid, "e" * 64, True, "x", "FAIL", T2))
        s.add_nl09(Nl09Evidence(vid, "e" * 64, True, "x", "PASS", T3))
        self.assertEqual(s.status(vid)["VALUE_TOKEN"], "CONFLICTED")
        for res, t in (("PASS", T3), ("FAIL", T4)):
            art = s.add_artifact(b"a-" + res.encode(), recorded_at=t, binding=bind(s.versions[vid], outcome=res))
            s.add_event(VerificationEvent(vid, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai", art, res, t, verifier_id=VERIFIER))
        self.assertEqual(s.status(vid)["LINE_ITEM"], "CONFLICTED")

    def test_N07_A07_D_Q06_7_relation_resolution(self):
        # V3: UNCHANGED
        # V2: UNCHANGED (vendor case now AMBIGUOUS because neither authority is attested; attested variant in G08)
        x = mk()
        cases = {
            "undeclared_conflict": [mk("80", "SYNTHETIC_R", T2, "c")],
            "declared_restatement": [mk("80", "SYNTHETIC_R", T2, "c", relation="RESTATEMENT", relates_to=x.version_id)],
            "stale_repeat": [mk("80", "SYNTHETIC_R", T2, "c", relation="RESTATEMENT", relates_to=x.version_id),
                             mk("100", "SYNTHETIC_O", T3, "d", relation="REPEAT", relates_to=x.version_id)],
            "unclassified_late": [mk("80", "SYNTHETIC_R", T2, "c", relation="RESTATEMENT", relates_to=x.version_id),
                                  mk("100", "SYNTHETIC_O", T3, "d")],
            "vendor_cannot_restate_issuer": [mk("80", "SYNTHETIC_V", T2, "c", relation="RESTATEMENT", relates_to=x.version_id, authority="VENDOR")],
            "equal_duplicate": [mk("100", "SYNTHETIC_DUP", T2, "c")],
        }
        expect = {"undeclared_conflict": "AMBIGUOUS", "declared_restatement": ("RESOLVED", "80"), "stale_repeat": ("RESOLVED", "80"),
                  "unclassified_late": "AMBIGUOUS", "vendor_cannot_restate_issuer": "AMBIGUOUS", "equal_duplicate": ("RESOLVED", "100")}
        for name, later in cases.items():
            with self.subTest(case=name):
                s = FactStore("SYNTHETIC")
                s.append(replace(x, authority="ISSUER") if name == "vendor_cannot_restate_issuer" else x)
                if name == "vendor_cannot_restate_issuer":
                    later = [replace(later[0], relates_to=s.heads[next(iter(s.heads))])]
                for v in later:
                    s.append(v)
                r = s.resolve(x.key, T4)
                if expect[name] == "AMBIGUOUS":
                    self.assertEqual(r["status"], "AMBIGUOUS")
                    with self.assertRaises(AmbiguousFact):
                        s.as_known_at(x.key, T4)
                else:
                    self.assertEqual((r["status"], str(r["head"].quantity.value)), expect[name])
        with self.assertRaises(ValueError):                    # same bytes under another id = alias
            s = FactStore("SYNTHETIC"); s.append(x); s.append(mk("80", "SYNTHETIC_OTHER", T2, "a"))

    def test_N08_A08_full_key_lookup(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        s = FactStore("SYNTHETIC")
        x = mk(line=LineItem("B03", "TT200", "20"))
        y = mk("999", "SYNTHETIC_FOREIGN", T2, "e", entity="SYNTH_B", scope="SEPARATE", quantity=q("999", "money", "USD"), line=LineItem("B03", "TT200", "20"))
        s.append(x); s.append(y)
        f = {v.version_id: interp_from(v.version_id, v) for v in (x, y)}
        with self.assertRaises(ValueError):
            _lookup(f, ("B03", "20", "FY"), "2025-12-31", T4, s)
        self.assertEqual(_lookup(f, ("B03", "20", "FY"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "VND")[1], x.version_id)
        with self.assertRaises(LookupError):
            _lookup(f, ("B03", "20", "FY"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "USD")

    def test_N09_A09_comparative_only_for_repeat(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        a = mk(rounding=Rounding("EXACT"))
        cases = {"unclassified": (dict(), {}), "restatement": (dict(relation="RESTATEMENT", relates_to=a.version_id), {}),
                 "repeat_mismatch": (dict(relation="REPEAT", relates_to=a.version_id), False)}
        for name, (kw, want) in cases.items():
            with self.subTest(case=name):
                b = mk("80", "SYNTHETIC_B", T2, "b", rounding=Rounding("EXACT"), **kw)
                s = FactStore("SYNTHETIC"); s.append(a); s.append(b)
                cs = evaluate({v.version_id: interp_from(v.version_id, v) for v in (a, b)}, frozenset({"COMPARATIVE"}))
                if want == {}:
                    self.assertEqual(cs, {})
                else:
                    self.assertEqual([ok for ok, _ in cs.values()], [False])

    def test_N10_A10_lock_payload_and_replay(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        w = World()
        for field, val in (("intent", "TAMPERED"), ("eligible_quantity", 1), ("card", None)):
            with self.subTest(field=field):
                self.assertFalse(w.desk.verify_lock({**w.record, field: val}, **w.kw))
        self.assertFalse(w.desk.verify_lock(w.record, **{**w.kw, "market": market(w.price + 1)}))
        self.assertTrue(w.desk.verify_lock(w.record, **w.kw))

    def test_N11_A11_A12_outcome_and_horizon(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G3: exit observation states observed-for time and evidence)
        w = World(np="0.50", exit_mult=1.30)          # mechanism supported, outcome refuted, profit
        pm = w.pm()
        self.assertIn("OUTCOME_PREDICTION_REFUTED", pm["labels"])
        self.assertIn("PNL_POSITIVE_WITH_REFUTED_PREDICTION_NOT_CONFIRMATION", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])
        w2 = World(); w2.outcome["price_known_at"] = "2027-04-01T00:00:00+00:00"   # exit seen before horizon end
        pm2 = w2.pm()
        self.assertIn("OUTCOME_CENSORED_HORIZON_OPEN_OR_EXIT_UNKNOWN", pm2["labels"])
        self.assertFalse(pm2["consistent_with_predictions"])
        pm3 = World().pm(review_at="2027-04-10T00:00:00+00:00")                   # horizon not closed
        self.assertFalse(pm3["consistent_with_predictions"])

    def test_N12_D_Q06_5_missing_rounding_is_unknown(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        store, versions, meta = fresh_store(mutate=lambda vs: {k: (replace(v, rounding=None) if k == "B02_FY25_10" else v) for k, v in vs.items()})
        frame = {v.version_id: interp_from(v.version_id, v) for v in versions.values()}
        base = evaluate(frame, frozenset({"IDENTITY"}))
        vid = versions["B02_FY25_10"].version_id
        unknown = [c for c, (ok, ids) in base.items() if vid in ids and ok is None]
        self.assertTrue(unknown)
        self.assertFalse(any(ok is False for c, (ok, ids) in base.items() if vid in ids))

    def test_N13_D_Q06_8_par_is_a_fact(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        missing = fresh_store(mutate=lambda vs: {k: v for k, v in vs.items() if k != "NOTE_PAR_25"})[1]
        f = {v.version_id: interp_from(v.version_id, v) for v in missing.values()}
        self.assertFalse(any(c.startswith("PAR@") for c in evaluate(f, frozenset({"ANCHORS"}))))
        wrong = fresh_store(mutate=lambda vs: {k: (replace(v, quantity=replace(v.quantity, value=Decimal(5000))) if k == "NOTE_PAR_25" else v) for k, v in vs.items()})[1]
        f2 = {v.version_id: interp_from(v.version_id, v) for v in wrong.values()}
        self.assertTrue(any(c.startswith("PAR@") and ok is False for c, (ok, _) in evaluate(f2, frozenset({"ANCHORS"})).items()))

    def test_N14_D_Q06_9_library_version_tainted_and_resource_limit(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        store, versions, meta = fresh_store()
        frame = {v.version_id: interp_from(v.version_id, v) for v in versions.values()}
        r = analyze(frame, FULL, docmeta=meta["docmeta"], max_confusers=50)
        self.assertEqual(r["library"], CONFUSER_LIBRARY_VERSION)
        self.assertGreater(r["skipped_resource_limit"], 0)
        limited = [st for st in r["status"].values() if st.get("UNKNOWN_RESOURCE_LIMIT")]
        self.assertTrue(limited)
        self.assertTrue(all(not set(st["UNKNOWN_RESOURCE_LIMIT"]) & set(st.get("IDENTIFIED", {})) for st in limited))
        cfg_no_index = FULL - {"FILING"}
        r2 = analyze(frame, cfg_no_index, docmeta=meta["docmeta"])
        same_pass = sum(1 for st in r2["status"].values() if "PERIOD" in st.get("IDENTIFIED_SAME_PASS_ONLY", {}))
        self.assertGreater(same_pass, 0)      # absolute period rests on same-pass headers without the index

    def test_N15_D_Q06_6_robustness_beyond_action(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        spec = RobustnessSpec()
        base = {"action": "BUY", "risk_gate": "PASS", "eligible_quantity": 100, "valid_until": "x",
                "value_range": [Decimal(10), Decimal(12)], "gap_after_cost": Decimal("0.5")}
        self.assertTrue(robust(base, dict(base), spec))
        for change in ({"eligible_quantity": 101}, {"value_range": [Decimal(10), Decimal("12.1")]},
                       {"gap_after_cost": Decimal("0.4")}, {"valid_until": "y"}, {"risk_gate": "BLOCKED"}):
            with self.subTest(change=change):
                self.assertFalse(robust(base, {**base, **change}, spec))
        self.assertTrue(robust(base, {**base, "value_range": [Decimal(10), Decimal("12.1")]}, RobustnessSpec(value_rel_tol="0.05")))

    def test_N16_D_Q06_4_same_pass_only_needs_trusted_verification(self):
        # V3: UNCHANGED
        # V2: FIXTURE(G1: bound verification)
        blocked = World(verified=False)
        self.assertEqual(blocked.record["q06_gate"]["status"], "BLOCKED")
        self.assertTrue(any("same-pass anchor only" in r for r in blocked.record["q06_gate"]["reasons"]))
        ok = World(verified=True)
        self.assertEqual(ok.record["q06_gate"]["status"], "PASS")
        self.assertTrue(any(n.startswith("SAME_PASS_ONLY_COVERED_BY_TRUSTED_VERIFICATION") for n in ok.record["q06_gate"]["notes"]))
        self.assertIn("ROBUSTNESS_IS_NOT_VERIFICATION", ok.record["q06_gate"]["notes"])

    def test_N17_D_Q07_1_record_log_pin(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        w = World()
        pin = w.log.export_pin()
        self.assertEqual(pin["count"], 1)
        self.assertEqual(pin["note"], "hash is not a timestamp")
        self.assertEqual(w.record["policy_pin"], POLICY_PIN)
        self.assertEqual(w.record["hypothesis_payload_sha256"], sha(asdict(w.h)))
        self.assertTrue(w.desk.verify_lock(w.record, **w.kw))
        self.assertEqual(w.log.export_pin()["count"], 1)           # replay does not append

    def test_N18_D_Q07_2_typed_nontrivial_censored_falsifiers(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        store, versions, meta = fresh_store()
        led = HypothesisLedger()
        untyped = hypothesis(meta, versions, typed=False)
        hid = led.append(untyped, store=store)
        with self.assertRaises(ValueError):
            led.lock(hid, "x")
        trivial = replace(hypothesis(meta, versions), falsifiers=(replace(hypothesis(meta, versions).falsifiers[0],
                          key=key(meta, "B02", "20", "2025-01-01", "2025-12-31", "FY")),) + hypothesis(meta, versions).falsifiers[1:])
        with self.assertRaises(ValueError):
            led.append(trivial, store=store)
        late_deadline = replace(hypothesis(meta, versions), falsifiers=tuple(replace(f, deadline="2028-01-01T00:00:00+00:00") for f in hypothesis(meta, versions).falsifiers))
        with self.assertRaises(ValueError):
            led.append(late_deadline, store=store)
        f = hypothesis(meta, versions).falsifiers[0]
        self.assertEqual(evaluate_falsifier(f, store, "2027-05-01T00:00:00+00:00")[0], "CENSORED")
        self.assertEqual(evaluate_falsifier(f, store, "2026-05-01T00:00:00+00:00")[0], "NOT_YET_KNOWN")
        mism = replace(f, unit=Unit("money", "USD", 0))
        w = World()
        self.assertEqual(evaluate_falsifier(mism, w.store, REVIEW_AT)[0], "UNIT_MISMATCH")

    def test_N19_D_Q07_3_no_causal_claim_and_hindsight_label(self):
        # V3: UNCHANGED
        # V2: SEMANTIC(G1/G2: as M22)
        w = World(restate=lambda w: restatement(w, available="2026-08-01T10:00:00+07:00", recorded="2026-08-01T11:05:00+07:00", tag="RESTATEMENT"))
        pm = w.pm()
        self.assertEqual(pm["causal_attribution"], "NOT_IDENTIFIED")
        self.assertFalse(pm["evidence"]["COUNTERFACTUAL_CORRECTED_DATA_HINDSIGHT"]["grades_decision"])
        self.assertTrue(pm["evidence"]["HISTORICAL_REPLAY_REPRODUCES_RECORD"])
        self.assertTrue(all("CAUSE" not in l and "ERROR_MECHANISM" not in l for l in pm["labels"]))

    def test_N20_D_Q07_4_trial_registry(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        reg = TrialRegistry()
        reg.register("h1", "pricing_power", "ECONOMIC_TRIAL", selected=True, exposure="paper BUY")
        reg.register("h1v2", "pricing_power", "TECHNICAL_ITERATION", selected=False, exposure="none")
        reg.register("h2", "pricing_power", "ECONOMIC_TRIAL", selected=False, exposure="evaluated, not selected")
        self.assertEqual(reg.counts(), {("pricing_power", "ECONOMIC_TRIAL"): 2, ("pricing_power", "TECHNICAL_ITERATION"): 1})
        with self.assertRaises(ValueError):
            reg.register("h3", "f", "LEGACY", selected=True, exposure="")

    def test_N21_D_Q07_5_conditional_display(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        w = World()
        d = w.record["display"]
        self.assertFalse(d["point_estimate_certain"])
        lo, hi = map(Decimal, d["value_range_conditional"])
        self.assertLessEqual(lo, hi)
        self.assertIn("conditional", d["basis"])

    def test_N22_D_Q06_2_real_namespace_blocked(self):
        # V3: UNCHANGED
        # V2: SEMANTIC(G3: every veto is reported; the REAL block stays first and the card is never computed)
        real = FactStore("REAL")
        desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, real, FULL)
        store, versions, meta = fresh_store()
        rec = desk.decide(entity="REAL_X", market=market(1000.0), decision_at=DECISION_AT, valid_until=VALID_UNTIL, fy=FY,
                          scope="CONSOLIDATED", hypothesis=hypothesis(meta, versions), code_identity="v1")
        reasons = rec["q06_gate"]["reasons"]
        self.assertEqual(reasons[0], "REAL_CASE_PIT_ADAPTER_NOT_READY")
        self.assertTrue(all(r.startswith("HYPOTHESIS_DEPENDENCY:") for r in reasons[1:]), reasons)
        self.assertIn("HYPOTHESIS_DEPENDENCY:NAMESPACE_MISMATCH:SYNTHETIC!=REAL", reasons)
        self.assertIsNone(rec["card"])
        self.assertIsNone(rec["outcome_spec"])
        self.assertFalse(rec["qualified"])

    def test_N23_negative_control_clean_issuers(self):
        # V3: UNCHANGED
        # V2: UNCHANGED
        for seed in (1, 2, 3, 4, 5):
            with self.subTest(seed=seed):
                store, versions, meta = fresh_store(seed)
                names = {v.version_id: n for n, v in versions.items()}
                frame = {v.version_id: interp_from(v.version_id, v) for v in versions.values()}
                r = analyze(frame, FULL, docmeta=meta["docmeta"])
                self.assertEqual((r["contradicted"], r["unknown_constraints"], r["survivors"]), ({}, [], []))
                inherent = {"B01_25_270", "B01_25_440", "B03_FY25_20", "B03_FY25_30", "B03_FY25_40", "NOTE_SHARES_25", "NOTE_SHARES_ISSUED_25"}
                spo = {names[f] for f, st in r["status"].items() if st.get("IDENTIFIED_SAME_PASS_ONLY")}
                self.assertTrue(spo <= inherent, spo - inherent)


# ============================================================ Part G: round-2 decisions G1-G3 (new)
TV = TrustedVerifier(VERIFIER, "openai", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC", "synthetic-credential")
EV = lambda vid, art, t, res="PASS": VerificationEvent(vid, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai", art, res, t, verifier_id=VERIFIER)


def one_fact_store(**kw):
    s = FactStore("SYNTHETIC", **kw)
    x = mk(line=LineItem("B03", "TT200", "20"))
    return s, x, s.append(x)        # recorded at T


class G1_AsOfEvidenceTests(unittest.TestCase):
    def test_G01_claim_needs_trust_and_artifact_logged_by_claim_time(self):
        # V3: UNCHANGED
        s, x, vid = one_fact_store()                                   # positive control
        s.trust.add(TV, known_at=T)
        art = s.add_artifact(b"evidence", recorded_at=T, binding=bind(x))
        s.add_event(EV(vid, art, T2))
        self.assertEqual(s.status(vid, at=T2)["LINE_ITEM"], "VERIFIED:INDEPENDENT_REEXTRACT")
        self.assertEqual(s.status(vid, at=T)["LINE_ITEM"], "UNCHECKED")
        for late, why in (("artifact", "ARTIFACT_NOT_KNOWN_AS_OF"), ("trust", "VERIFIER_NOT_TRUSTED_AS_OF")):
            with self.subTest(late=late):
                s, x, vid = one_fact_store()
                if late == "trust":
                    art = s.add_artifact(b"evidence", recorded_at=T, binding=bind(x))
                else:
                    s.trust.add(TV, known_at=T)
                    art = hashlib.sha256(b"evidence").hexdigest()
                s.add_event(EV(vid, art, T2))
                history, head = s.status(vid, at=T2), s.chain_head()
                if late == "trust":
                    s.trust.add(TV, known_at=T3)
                else:
                    s.add_artifact(b"evidence", recorded_at=T3, binding=bind(x))
                self.assertNotEqual(s.chain_head(), head)              # the registration is a logged entry
                self.assertEqual(s.status(vid, at=T2), history)         # history unchanged
                self.assertEqual(s.status(vid, at=T4)["LINE_ITEM"], "UNCHECKED")   # and never validates the old claim
                self.assertIn(why, s.claims_not_counted(vid, at=T4)["LINE_ITEM"])

    def test_G02_artifact_must_be_bound_to_this_evidence(self):
        # V3: UNCHANGED
        s0, x0, _ = one_fact_store()
        good = bind(x0)
        cases = {"unbound": None, "other_fact": replace(good, fact_version_id="f" * 64),
                 "other_locator": replace(good, locator_sha256="0" * 64), "other_method": replace(good, method="PAGE_REVIEW"),
                 "dimension_not_covered": replace(good, dimensions=("PERIOD",)), "outcome_differs": replace(good, outcome="FAIL"),
                 "other_verifier": replace(good, verifier_id="SOMEONE_ELSE"), "control_bound": good}
        for name, b in cases.items():
            with self.subTest(case=name):
                s, x, vid = one_fact_store()
                s.trust.add(TV, known_at=T)
                art = s.add_artifact(b"evidence", recorded_at=T, binding=b)
                s.add_event(EV(vid, art, T2))
                st = s.status(vid, at=T2)["LINE_ITEM"]
                if name == "control_bound":
                    self.assertEqual(st, "VERIFIED:INDEPENDENT_REEXTRACT")
                else:
                    self.assertEqual(st, "UNCHECKED")
                    self.assertIn("ARTIFACT_NOT_BOUND_TO_THIS_EVIDENCE", s.claims_not_counted(vid, at=T2)["LINE_ITEM"])

    def test_G03_real_store_refuses_synthetic_trust_and_acceptance(self):
        # V3: UNCHANGED
        with self.assertRaises(ValueError):
            FactStore("REAL", trust=trust())                           # pre-filled synthetic registry cannot bind to REAL
        real = FactStore("REAL")
        for bad in (lambda: real.trust.add(TV), lambda: real.trust.add(replace(TV, namespace="REAL")),
                    lambda: real.acceptance.add(AcceptedChecker("d" * 64, "ADR", T, "SYNTHETIC")),
                    lambda: real.acceptance.add(AcceptedChecker("d" * 64, "ADR", T, "REAL"))):
            with self.assertRaises(ValueError):
                bad()
        rx = mk(namespace="REAL", entity="REAL_A", source_doc_id="REAL_D1")
        rv = real.append(rx)
        art = real.add_artifact(b"x", recorded_at=T, binding=bind(rx))
        real.add_event(EV(rv, art, T2))
        self.assertEqual(real.status(rv)["LINE_ITEM"], "UNCHECKED")
        self.assertIn("VERIFIER_NOT_TRUSTED_AS_OF", real.claims_not_counted(rv)["LINE_ITEM"])

    def test_G04_undated_entry_known_only_when_a_later_dated_entry_bounds_it(self):
        # V3: UNCHANGED
        s, x, vid = one_fact_store()
        s.trust.add(TV)                                                  # undated, after the fact
        art = s.add_artifact(b"evidence", binding=bind(x))               # undated
        self.assertIsNone(s.trust.get(VERIFIER, as_of=T4))               # nothing bounds it yet
        s.add_event(EV(vid, art, T2))                                    # dated entry bounds both
        self.assertIsNone(s.trust.get(VERIFIER, as_of=T))
        self.assertIsNotNone(s.trust.get(VERIFIER, as_of=T2))
        self.assertEqual(s.status(vid, at=T2)["LINE_ITEM"], "VERIFIED:INDEPENDENT_REEXTRACT")
        s, x, vid = one_fact_store()                                     # negative: registered after the claim
        s.trust.add(TV, known_at=T)
        art = hashlib.sha256(b"evidence").hexdigest()
        s.add_event(EV(vid, art, T2))
        s.add_artifact(b"evidence", binding=bind(x))                     # undated, after the claim
        s.append(mk("5", "SYNTHETIC_D5", T3, "5"))                       # bounds it at T3 > claim time
        self.assertIsNotNone(s.artifact_registry.get(art, as_of=T3))
        self.assertEqual(s.status(vid, at=T4)["LINE_ITEM"], "UNCHECKED")

    def test_G05_record_pins_registry_snapshot_and_replay_ignores_later_registrations(self):
        # V3: UNCHANGED
        w = World()
        snap = w.record["registry_snapshot_at_lock"]
        self.assertEqual(set(snap), {"mapping", "trust", "acceptance", "docmeta", "artifacts"})
        self.assertEqual(snap, w.store.registry_snapshot(DECISION_AT))
        late = "2027-08-01T00:00:00+00:00"
        w.store.trust.add(TrustedVerifier("LATE", "google", frozenset({"PAGE_REVIEW"}), "SYNTHETIC", "c"), known_at=late)
        w.store.docmeta.add(DocMeta("9" * 64, "2025-12-31", "CONSOLIDATED", "LATE_INDEX"), known_at=late)
        w.store.acceptance.add(AcceptedChecker("9" * 64, "ADR-LATE", late, "SYNTHETIC"), known_at=late)
        w.store.add_artifact(b"late", recorded_at=late)
        self.assertEqual(w.store.registry_snapshot(DECISION_AT), snap)
        self.assertNotEqual(w.store.registry_snapshot(late), snap)
        self.assertTrue(w.desk.verify_lock(w.record, **w.kw))
        self.assertFalse(w.desk.verify_lock({**w.record, "registry_snapshot_at_lock": {**snap, "trust": "0" * 64}}, **w.kw))

    def test_G06_mapping_known_at_recording_time_and_dimension_checked(self):
        # V3: UNCHANGED
        s = FactStore("SYNTHETIC")
        early = mk(canonical_metric="SYN.B02.10", t=T2)
        with self.assertRaises(ValueError):                              # mapping not yet known when recorded
            s.append(early)
        s.mapping.add(MappingEntry("TT200", "B02", "10", "SYN.B02.10", "2015-01-01", None, FIXTURE_TEXT_SHA,
                                   "SYNTHETIC_FIXTURE", dim="money"), known_at=T3)
        with self.assertRaises(ValueError):                              # still recorded before the mapping time
            s.append(early)
        later = mk(canonical_metric="SYN.B02.10", t=T4, docbytes="b", doc="SYNTHETIC_D2")
        s.append(later)                                                  # control
        s2 = FactStore("SYNTHETIC")
        s2.mapping.add(MappingEntry("TT200", "B02", "10", "SYN.B02.10", "2015-01-01", None, FIXTURE_TEXT_SHA,
                                    "SYNTHETIC_FIXTURE", dim="shares"), known_at=T)
        with self.assertRaises(ValueError):                              # money row against a shares template
            s2.append(replace(later, times=Times(T2, T2, T2, T2)))

    def test_G07_filing_index_as_of_decides_restatement_authority(self):
        # V3: UNCHANGED
        def run(attest_at):
            store, versions, meta = fresh_store()
            verify(store, versions, ["B03_FY25_20", "B03_FY25_30", "B03_FY25_40"])
            base = versions["B03_FY25_20"]
            doc = hashlib.sha256(b"RESTATE_PRE_DECISION").hexdigest()
            rec_at = "2026-04-10T11:05:00+07:00"
            if attest_at == "before":
                store.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX"), known_at=rec_at)
            r = replace(base, quantity=Quantity(base.quantity.value / 2, MONEY_M), source_doc_id="SYNTHETIC_RESTATE_PRE",
                        locator=replace(base.locator, doc_sha256=doc), relation="RESTATEMENT", relates_to=base.version_id,
                        times=Times(rec_at, rec_at, rec_at, rec_at))
            store.append(r)
            if attest_at == "after":
                store.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX"), known_at="2026-05-01T00:00:00+00:00")
            desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, store, FULL)
            rec = desk.decide(entity=meta["entity"], market=market(1000.0), decision_at=DECISION_AT, valid_until=VALID_UNTIL,
                              fy=FY, scope="CONSOLIDATED", hypothesis=hypothesis(meta, versions), code_identity="g07", log=False)
            return store, base, r, rec
        store, base, r, rec = run("after")
        self.assertEqual(store.resolve(base.key, DECISION_AT)["status"], "AMBIGUOUS")
        self.assertTrue(any("RESTATEMENT_AUTHORITY_NOT_ATTESTED" in x for x in store.resolve(base.key, DECISION_AT)["reasons"]))
        self.assertEqual(store.resolve(base.key, "2026-05-02T00:00:00+00:00")["head"], r)
        self.assertTrue(any(x.startswith("AMBIGUOUS_INPUT:B03:20") for x in rec["q06_gate"]["reasons"]), rec["q06_gate"]["reasons"])
        self.assertFalse(rec["qualified"])
        store, base, r, rec = run("before")                              # control: attested before the decision
        self.assertEqual(store.resolve(base.key, DECISION_AT)["head"], r)
        self.assertFalse(any(x.startswith(("AMBIGUOUS_INPUT", "DATA_CONTRADICTED")) for x in rec["q06_gate"]["reasons"]),
                         rec["q06_gate"]["reasons"])
        self.assertIn(r.version_id, rec["fact_version_ids"])


class G2_OneSemanticPathTests(unittest.TestCase):
    def test_G08_store_and_desk_lookup_agree_through_one_kernel(self):
        # V3: UNCHANGED
        src = __import__("inspect").getsource(paper_module)
        self.assertIn("resolve_observations", src)
        self.assertNotIn("AUTHORITY_RANK", src)                          # no private restatement subset in the desk
        x = replace(mk(), authority="ISSUER")
        dm = lambda v, role: DocMeta(v.locator.doc_sha256, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX", True, role)
        scen = {
            "clean": [],
            "undeclared_conflict": [mk("80", "SYNTHETIC_R", T2, "c")],
            "declared_restatement_unattested": [mk("80", "SYNTHETIC_R", T2, "c", relation="RESTATEMENT", relates_to=x.version_id, authority="ISSUER")],
            "declared_restatement_attested": [mk("80", "SYNTHETIC_R", T2, "c", relation="RESTATEMENT", relates_to=x.version_id, authority="ISSUER")],
            "vendor_over_issuer_attested": [mk("80", "SYNTHETIC_V", T2, "c", relation="RESTATEMENT", relates_to=x.version_id, authority="VENDOR")],
            "valid_repeat": [mk("100", "SYNTHETIC_O", T3, "d", relation="REPEAT", relates_to=x.version_id)],
            "repeat_mismatch": [mk("90", "SYNTHETIC_O", T3, "d", relation="REPEAT", relates_to=x.version_id)],
        }
        want = {"clean": "100", "undeclared_conflict": "AMB", "declared_restatement_unattested": "AMB",
                "declared_restatement_attested": "80", "vendor_over_issuer_attested": "AMB", "valid_repeat": "100",
                "repeat_mismatch": "AMB"}
        for name, later in scen.items():
            with self.subTest(case=name):
                s = FactStore("SYNTHETIC")
                if name.endswith("attested") and not name.endswith("unattested"):
                    s.docmeta.add(dm(x, "ISSUER"), known_at=T)
                s.append(x)
                for v in later:
                    if name.endswith("attested") and not name.endswith("unattested"):
                        s.docmeta.add(dm(v, v.authority), known_at=v.times.recorded_at)
                    s.append(v)
                frame = {v.version_id: interp_from(v.version_id, v) for v in [x] + later}
                r = s.resolve(x.key, T4)
                try:
                    got = str(_lookup(frame, ("B02", "10", "FY"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "VND")[0])
                except AmbiguousFact:
                    got = "AMB"
                store_view = "AMB" if r["status"] == "AMBIGUOUS" else str(r["head"].quantity.base())
                self.assertEqual((store_view, got), (want[name], want[name]))
                if name == "vendor_over_issuer_attested":
                    self.assertTrue(any(z.startswith("INVALID_RESTATEMENT_AUTHORITY_OR_ORDER") for z in r["reasons"]))
                    from decision_support.q0607.hypothesis import evaluate_falsifier as ef
                    f = Falsifier("X", "MECHANISM", x.key, ">=", Decimal(1), T4, "m", VND)
                    self.assertEqual(ef(f, s, T4)[0], "UNDETERMINED_AMBIGUOUS")   # falsifiers use the same kernel

    def test_G09_dimension_currency_and_period_window(self):
        # V3: UNCHANGED
        s = FactStore("SYNTHETIC")
        mps = mk(quantity=q("100", "money_per_share", "VND"), line=LineItem("B03", "TT200", "20")); s.append(mps)
        sh = mk("5", "SYNTHETIC_S", T, "e", quantity=q("5", "shares"), line=LineItem("NOTE_SHARES", "TT200", "SHARES_OUT"),
                period=Period("2025-12-31", "2025-12-31", "INSTANT")); s.append(sh)
        f = {v.version_id: interp_from(v.version_id, v) for v in (mps, sh)}
        with self.assertRaisesRegex(LookupError, "DIMENSION_OR_CURRENCY_MISMATCH"):
            _lookup(f, ("B03", "20", "FY"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "VND")
        self.assertEqual(_lookup(f, ("B03", "20", "FY"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "VND", dim="money_per_share")[1], mps.version_id)
        with self.assertRaisesRegex(ValueError, "DIMENSION_REQUIRED"):
            _lookup(f, ("NOTE_SHARES", "SHARES_OUT", "INSTANT"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "NONE")
        with self.assertRaises(ValueError):
            _lookup(f, ("NOTE_SHARES", "SHARES_OUT", "INSTANT"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "VND", dim="shares")
        self.assertEqual(_lookup(f, ("NOTE_SHARES", "SHARES_OUT", "INSTANT"), "2025-12-31", T4, s, "SYNTH_A", "CONSOLIDATED", "NONE", dim="shares")[0], Decimal(5))
        for bad in (("2025-04-01", "2025-12-31", "FY"), ("2025-01-01", "2025-06-30", "Q"), ("2025-01-01", "2026-06-30", "TTM")):
            with self.subTest(window=bad), self.assertRaises(ValueError):
                Period(*bad)
        Period("2025-10-01", "2025-12-31", "Q")                          # control
        with self.assertRaises(LookupError):                             # pinned window must match exactly
            _lookup(f, ("B03", "20", "FY"), ("2024-12-31", "2025-12-31"), T4, s, "SYNTH_A", "CONSOLIDATED", "VND", dim="money_per_share")


    def test_G17_filing_period_keeps_valid_amendment_and_comparative(self):
        # V3: UNCHANGED
        """v2 (G2, keep valid reports): an amended filing may restate its OWN period; a comparative
        REPEAT still needs a later report; nothing may restate a period after its document."""
        a = mk(rounding=Rounding("EXACT"))
        doc = "c" * 64
        def check(relation, doc_period_end, p=P):
            kw = dict(relation=relation, relates_to=a.version_id) if relation != "ORIGINAL" else dict(relation="ORIGINAL")
            b = mk("80", "SYNTHETIC_B", T2, "c", rounding=Rounding("EXACT"), period=p, **kw)
            meta = [DocMeta(doc, doc_period_end, "CONSOLIDATED", "SYNTHETIC_FILING_INDEX")]
            frame = {v.version_id: interp_from(v.version_id, v) for v in (a, b)}
            return evaluate(frame, frozenset({"FILING"}), meta)[f"FILING_PERIOD@{b.version_id}"][0]
        self.assertTrue(check("RESTATEMENT", "2025-12-31"))              # amended FY2025 filing
        self.assertTrue(check("RESTATEMENT", "2026-12-31"))              # FY2026 report restating FY2025
        self.assertFalse(check("RESTATEMENT", "2025-09-30"))             # cannot restate a later period
        self.assertTrue(check("REPEAT", "2026-12-31"))                   # comparative column
        self.assertFalse(check("REPEAT", "2025-12-31"))                  # unchanged v1 rule (comparative shift detector)
        self.assertTrue(check("ORIGINAL", "2025-12-31"))
        self.assertFalse(check("ORIGINAL", "2026-12-31"))


class G3_DependencyAndVetoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = World()

    def test_G10_hypothesis_dependencies_each_reported(self):
        # V3: UNCHANGED
        store, versions, meta = fresh_store()
        verify(store, versions, ["B03_FY25_20", "B03_FY25_30", "B03_FY25_40"])
        other = mk("7", "SYNTHETIC_OTHER", "2026-04-02T00:00:00+00:00", "7", entity="SYNTH_OTHER")
        store.append(other)
        base = versions["B02_FY25_10"]          # not cited by the control hypothesis
        rdoc = hashlib.sha256(b"G10_RESTATE").hexdigest()
        store.docmeta.add(DocMeta(rdoc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX"), known_at="2026-04-10T00:00:00+00:00")
        store.append(replace(base, quantity=Quantity(base.quantity.value + 1, MONEY_M), source_doc_id="SYNTHETIC_G10R",
                             locator=replace(base.locator, doc_sha256=rdoc), relation="RESTATEMENT", relates_to=base.version_id,
                             times=Times(*["2026-04-10T00:00:00+00:00"] * 4)))
        fut = future_fact(meta, "11", "1", ("2027-03-28T09:00:00+07:00",) * 4, "G10")
        store.append(fut)
        h = hypothesis(meta, versions)
        fy25 = ("2025-01-01", "2025-12-31", "FY")
        f0 = h.falsifiers[0]
        cases = {
            "control": (h, []),
            "missing_support": (replace(h, supporting_fact_ids=h.supporting_fact_ids + ("absent-id",)), ["SUPPORTING_FACT_NOT_FOUND:absent-id"]),
            "other_entity_support": (replace(h, supporting_fact_ids=(other.version_id,)), ["SUPPORTING_FACT_OTHER_ENTITY"]),
            "support_not_yet_known": (replace(h, supporting_fact_ids=(fut.version_id,)), ["SUPPORTING_FACT_NOT_KNOWN_AT_DECISION"]),
            "support_superseded": (replace(h, supporting_fact_ids=(base.version_id,)), ["SUPPORTING_FACT_NOT_CURRENT_AT_DECISION"]),
            "no_support": (replace(h, supporting_fact_ids=()), ["NO_SUPPORTING_FACT"]),
            "created_after_decision": (replace(h, created_at="2026-04-16T00:00:00+00:00"), ["HYPOTHESIS_CREATED_AFTER_DECISION"]),
            "expired": (replace(h, created_at="2026-04-01T00:00:00+00:00", expires_at="2026-04-10T00:00:00+00:00"), ["HYPOTHESIS_EXPIRED_AT_DECISION"]),
            "untyped": (hypothesis(meta, versions, typed=False), ["FALSIFIER_UNTYPED:F_MECH_GP", "FALSIFIER_UNTYPED:F_OUT_NP"]),
            "unit_key_mismatch": (replace(h, falsifiers=(replace(f0, unit=Unit("money", "USD", 0)),) + h.falsifiers[1:]), ["FALSIFIER_UNIT_KEY_MISMATCH:F_MECH_GP"]),
            "deadline_before_decision": (replace(h, falsifiers=(replace(f0, deadline="2026-04-10T00:00:00+00:00"),) + h.falsifiers[1:]), ["FALSIFIER_DEADLINE_OUTSIDE_DECISION_EXPIRY:F_MECH_GP"]),
            "deadline_after_expiry": (replace(h, falsifiers=(replace(f0, deadline="2028-01-01T00:00:00+00:00"),) + h.falsifiers[1:]), ["FALSIFIER_DEADLINE_OUTSIDE_DECISION_EXPIRY:F_MECH_GP"]),
            "falsifier_already_known": (replace(h, falsifiers=(replace(f0, key=key(meta, "B02", "60", *fy25)),) + h.falsifiers[1:]), ["FALSIFIER_ALREADY_KNOWN:F_MECH_GP"]),
            "validity_already_refuted": (replace(h, falsifiers=h.falsifiers + (Falsifier("F_V", "VALIDITY", key(meta, "B02", "10", *fy25), ">=", Decimal(10) ** 15, "2027-04-30T00:00:00+00:00", "v", VND),)), ["VALIDITY_ALREADY_REFUTED:F_V:REFUTED"]),
            "assumption_realized": (replace(h, assumptions=(replace(h.assumptions[0], realized_key=key(meta, "B02", "10", *fy25)),)), ["ASSUMPTION_ALREADY_REALIZED_AT_DECISION:revenue_fy26"]),
            "assumption_range": (replace(h, assumptions=(replace(h.assumptions[0], value=h.assumptions[0].high + 1),)), ["ASSUMPTION_RANGE_INVALID:revenue_fy26"]),
            "namespace": (replace(h, namespace="REAL"), ["NAMESPACE_MISMATCH:REAL!=SYNTHETIC"]),
        }
        for name, (hv, expected) in cases.items():
            with self.subTest(case=name):
                issues = validate_for_decision(hv, store, DECISION_AT, meta["entity"])
                if not expected:
                    self.assertEqual(issues, [])
                for e in expected:
                    self.assertTrue(any(i.startswith(e) for i in issues), (e, issues))
        rec = self.w.desk.decide(**{**self.w.kw, "hypothesis": replace(self.w.h, supporting_fact_ids=self.w.h.supporting_fact_ids + ("absent-id",))}, log=False)
        self.assertFalse(rec["qualified"])
        self.assertIn("HYPOTHESIS_DEPENDENCY:SUPPORTING_FACT_NOT_FOUND:absent-id", rec["q06_gate"]["reasons"])
        self.assertEqual(self.w.record["q06_gate"]["hypothesis_issues"], [])
        self.assertTrue(self.w.record["qualified"])

    def test_G11_confuser_coverage_never_silently_robust(self):
        # V3: UNCHANGED
        g = self.w.record["q06_gate"]
        self.assertEqual(g["coverage"]["skipped"], 0)
        self.assertGreater(g["coverage"]["considered"], 0)
        original = paper_module.analyze
        variants = {
            "budget_zero": (lambda fr, en, **kw: original(fr, en, max_confusers=0, **kw), "CONFUSER_COVERAGE_INCOMPLETE"),
            "budget_partial": (lambda fr, en, **kw: original(fr, en, max_confusers=5, **kw), "CONFUSER_COVERAGE_INCOMPLETE"),
            "report_without_coverage": (lambda fr, en, **kw: {k: v for k, v in original(fr, en, **kw).items() if k not in ("considered", "skipped_resource_limit")}, "CONFUSER_COVERAGE_UNKNOWN"),
        }
        for name, (fn, reason) in variants.items():
            with self.subTest(case=name), unittest.mock.patch.object(paper_module, "analyze", fn):
                rec = self.w.desk.decide(**self.w.kw, log=False)
                self.assertFalse(rec["qualified"])
                self.assertTrue(any(r.startswith(reason) for r in rec["q06_gate"]["reasons"]), rec["q06_gate"]["reasons"])
                self.assertFalse(any(n.startswith("ROBUST_WITHIN") for n in rec["q06_gate"]["notes"]))
        empty = lambda fr, en, **kw: {**original(fr, en, **kw), "survivors": [], "tainted_survivors": [], "considered": 0, "skipped_resource_limit": 0,
                                      "status": {f: {} for f in fr}}
        with unittest.mock.patch.object(paper_module, "analyze", empty):
            rec = self.w.desk.decide(**self.w.kw, log=False)
        self.assertTrue(rec["qualified"])                                # control: no applicable confuser is named, not "robust"
        self.assertTrue(any(n.startswith("NO_APPLICABLE_CONFUSER_IN_LIBRARY") for n in rec["q06_gate"]["notes"]))
        self.assertFalse(any(n.startswith("ROBUST_WITHIN") for n in rec["q06_gate"]["notes"]))

    def test_G12_same_qualification_test_for_base_and_alternative(self):
        # V3: UNCHANGED
        base = {"action": "BUY", "risk_gate": "PASS", "eligible_quantity": 100, "valid_until": "x",
                "value_range": [Decimal(10), Decimal(12)], "gap_after_cost": Decimal("0.5")}
        self.assertTrue(qualifies(base))
        self.assertFalse(qualifies({**base, "risk_gate": "BLOCKED"}))
        self.assertFalse(qualifies(None))
        self.assertFalse(robust(base, None, RobustnessSpec()))
        self.assertFalse(robust(base, {**base, "risk_gate": "BLOCKED"}, RobustnessSpec()))
        self.assertTrue(robust({**base, "risk_gate": "BLOCKED"}, {**base, "risk_gate": "BLOCKED"}, RobustnessSpec()))

    def test_G13_validity_is_a_live_condition(self):
        # V3: FIXTURE(R3: as M11)
        ok = World(validity="1.02", rev="1.06").pm()                      # control
        self.assertTrue(ok["consistent_with_predictions"], ok["labels"])
        bad = World(validity="1.02", rev="1.00").pm()                     # mechanism + outcome supported, profit, validity refuted
        self.assertEqual({k: v[1] for k, v in bad["evidence"]["PREDICTIONS"].items()},
                         {"F_MECH_GP": "SUPPORTED", "F_OUT_NP": "SUPPORTED", "F_VALID_REV": "REFUTED"})
        self.assertIn("THESIS_VALIDITY_REFUTED", bad["labels"])
        self.assertIn("PNL_POSITIVE_WITH_REFUTED_PREDICTION_NOT_CONFIRMATION", bad["labels"])
        self.assertFalse(bad["consistent_with_predictions"])
        self.assertNotIn("ASSUMPTION_OUTSIDE_RANGE", bad["labels"])       # not confounded by the assumption
        open_ = World(validity="1.02", publish=False).pm()
        self.assertIn("UNDETERMINED", open_["labels"])
        self.assertFalse(open_["consistent_with_predictions"])

    def test_G14_outcome_terms_come_from_the_locked_record(self):
        # V3: FIXTURE(R3: the gradable control passes replay_desk and retained_log)
        w = self.w
        spec = w.record["outcome_spec"]
        self.assertEqual((spec["entry_price"], spec["round_trip_cost"], spec["quantity"]),
                         (str(w.price), "0.01", w.record["eligible_quantity"]))
        self.assertEqual(spec["horizon_end"], (ts(DECISION_AT) + __import__("datetime").timedelta(days=365)).isoformat())
        pm = postmortem(record=w.record, hypothesis=w.h, store=w.store, review_at=REVIEW_AT, outcome=w.outcome,
                        replay_desk=w.desk, retained_log=w.log)          # V3 FIXTURE(R3)
        self.assertTrue(pm["consistent_with_predictions"])
        lied = postmortem(record=w.record, hypothesis=w.h, store=w.store, review_at=REVIEW_AT,
                          outcome={**w.outcome, "entry_price": w.price / 2, "round_trip_cost": 0, "horizon_end": "2027-01-01T00:00:00+00:00"},
                          replay_desk=w.desk, retained_log=w.log)        # V3 FIXTURE(R3)
        self.assertEqual(lied["evidence"]["NET_PAPER_RETURN_AFTER_COST"], pm["evidence"]["NET_PAPER_RETURN_AFTER_COST"])
        self.assertEqual(lied["evidence"]["CALLER_OUTCOME_TERMS_IGNORED"], ["entry_price", "horizon_end", "round_trip_cost"])
        unlocked = {k: v for k, v in w.record.items() if k not in ("outcome_spec", "lock_sha256")}
        unlocked["lock_sha256"] = sha(unlocked)
        pm2 = postmortem(record=unlocked, hypothesis=w.h, store=w.store, review_at=REVIEW_AT, outcome={**w.outcome, "entry_price": w.price, "round_trip_cost": 0.01})
        self.assertIn("OUTCOME_UNKNOWN:OUTCOME_TERMS_NOT_LOCKED", pm2["labels"])
        self.assertFalse(pm2["consistent_with_predictions"])
        tampered = {**w.record, "outcome_spec": {**spec, "entry_price": "1"}}
        pm3 = postmortem(record=tampered, hypothesis=w.h, store=w.store, review_at=REVIEW_AT, outcome=w.outcome)
        self.assertEqual(pm3["evidence"]["RECORD_INTEGRITY"], "PAYLOAD_UNVERIFIED")
        self.assertFalse(pm3["consistent_with_predictions"])

    def test_G15_exit_observation_time_and_evidence(self):
        # V3: UNCHANGED
        w = self.w
        cases = {"unverified": ({"price_evidence": "UNVERIFIED"}, "PRICE_EVIDENCE_NOT_ACCEPTED:UNVERIFIED"),
                 "claimed_verified_without_verifier": ({"price_evidence": "VERIFIED"}, "PRICE_EVIDENCE_NOT_ACCEPTED:VERIFIED"),
                 "observed_for_missing": ({"exit_observed_for": None}, "EXIT_OBSERVATION_INCOMPLETE"),
                 "observed_before_horizon": ({"exit_observed_for": "2027-04-15T02:00:00+00:00"}, "EXIT_NOT_OBSERVED_AFTER_HORIZON"),
                 "known_after_review": ({"price_known_at": "2027-06-01T00:00:00+00:00"}, "EXIT_NOT_OBSERVED_AFTER_HORIZON"),
                 "review_before_horizon": ({}, "HORIZON_OPEN")}
        for name, (change, expect) in cases.items():
            with self.subTest(case=name):
                outcome = {k: v for k, v in {**w.outcome, **change}.items() if v is not None}
                review = "2027-04-10T00:00:00+00:00" if name == "review_before_horizon" else REVIEW_AT
                pm = postmortem(record=w.record, hypothesis=w.h, store=w.store, review_at=review, outcome=outcome)
                self.assertTrue(any(l.startswith("OUTCOME_UNKNOWN:" + expect) for l in pm["labels"]), pm["labels"])
                self.assertFalse(pm["consistent_with_predictions"])
                self.assertNotIn("NET_PAPER_RETURN_AFTER_COST", pm["evidence"])

    def test_G16_entry_price_must_be_known_at_decision(self):
        # V3: UNCHANGED
        w = self.w
        m = replace(w.kw["market"], available_at="2026-04-16T00:00:00+00:00")
        rec = w.desk.decide(**{**w.kw, "market": m}, log=False)
        self.assertFalse(rec["qualified"])
        self.assertTrue(any(r == "ENTRY_PRICE_NOT_KNOWN_AT_DECISION" for r in rec["q06_gate"]["reasons"]) or rec["card"] is None
                        or rec["card"]["risk_gate"] != "PASS", rec["q06_gate"]["reasons"])
        self.assertIn("ENTRY_PRICE_NOT_KNOWN_AT_DECISION", rec["q06_gate"]["reasons"])


# ============================================================ Part R: round-3 decisions R1-R4 (new)
EXACT_R = Rounding("EXACT")
GOOGLE = "SYNTH_VERIFIER_GOOGLE"
LOOKUP = (("B02", "10", "FY"), "2025-12-31")


def attested(s, v, role="ISSUER", at=None, amends=None):
    s.docmeta.add(DocMeta(v.locator.doc_sha256, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX", True, role, amends=amends),
                  known_at=at or v.times.recorded_at)


def revision_world():
    """Doc 1: OCR value 1000 at T, corrected in the SAME document to 100 (recorded T2, available T).
    Doc 2 (T3, ISSUER attested) restates 90 and points at the FIRST id of the doc-1 lineage."""
    s = FactStore("SYNTHETIC")
    raw = mk("1000", "SYNTHETIC_D1", T, "a", authority="ISSUER", rounding=EXACT_R)
    attested(s, raw, at=T)
    s.append(raw)
    fix = replace(raw, quantity=q("100", "money", "VND"), times=Times(T, T, T2, T2), supersedes=raw.version_id,
                  revision_reason="OCR correction")
    s.append(fix)
    rest = mk("90", "SYNTHETIC_D2", T3, "b", relation="RESTATEMENT", relates_to=raw.version_id, authority="ISSUER", rounding=EXACT_R)
    attested(s, rest, at=T3)
    s.append(rest)
    return s, raw, fix, rest


def both_paths(s, key, at):
    """Store path and desk path on THE SAME as-of view; returns comparable tuples."""
    r1 = s.resolve(key, at)
    frame = {v.version_id: interp_from(v.version_id, v) for v in s.known_observations(at)}
    r2 = resolve_key(frame, LOOKUP[0], LOOKUP[1], at, s, "SYNTH_A", "CONSOLIDATED", "VND")
    norm = lambda r, hid: (r["status"], hid, tuple(r["candidates"]), tuple(r["reasons"]))
    return norm(r1, r1["head"].version_id if r1["head"] else None), norm(r2, r2["head"].fid if r2["head"] else None)


class R1_SharedSemanticContextTests(unittest.TestCase):
    def test_R01_restatement_of_superseded_extraction_id_agrees_across_cutoffs(self):
        s, raw, fix, rest = revision_world()
        f = Falsifier("F", "MECHANISM", raw.key, ">=", Decimal(95), "2026-04-30T00:00:00Z", "m", VND)
        expect = {T: (raw, "SUPPORTED"), T2: (fix, "SUPPORTED"), T4: (rest, "REFUTED")}   # 1000, 100, 90 vs >= 95
        for at, (head, fstat) in expect.items():
            with self.subTest(at=at):
                store_view, desk_view = both_paths(s, raw.key, at)
                self.assertEqual(store_view, desk_view)                       # same head, candidates, reasons
                self.assertEqual(store_view[:2], ("RESOLVED", head.version_id))
                st, vid = evaluate_falsifier(f, s, at)
                self.assertEqual((st, vid), (fstat, head.version_id))         # falsifier: same kernel, same view

    def test_R02_authority_order_fork_and_missing_target_fail_closed_on_both_paths(self):
        cases = {}
        s, raw, fix, _ = revision_world()                                     # vendor over issuer (attested)
        s2 = FactStore("SYNTHETIC")
        r0 = mk("1000", "SYNTHETIC_D1", T, "a", authority="ISSUER"); attested(s2, r0, at=T); s2.append(r0)
        f0 = replace(r0, quantity=q("100", "money", "VND"), times=Times(T, T, T2, T2), supersedes=r0.version_id, revision_reason="ocr")
        s2.append(f0)
        v = mk("80", "SYNTHETIC_V", T3, "c", relation="RESTATEMENT", relates_to=r0.version_id, authority="VENDOR")
        attested(s2, v, role="VENDOR", at=T3); s2.append(v)
        cases["vendor_over_issuer"] = (s2, r0, "INVALID_RESTATEMENT_AUTHORITY_OR_ORDER")
        s3 = FactStore("SYNTHETIC")                                           # fork: one restatement per revision id
        r1 = mk("1000", "SYNTHETIC_D1", T, "a", authority="ISSUER"); attested(s3, r1, at=T); s3.append(r1)
        f1 = replace(r1, quantity=q("100", "money", "VND"), times=Times(T, T, T2, T2), supersedes=r1.version_id, revision_reason="ocr")
        s3.append(f1)
        for val, doc, byte, tgt, t in (("90", "SYNTHETIC_R1", "b", r1, T3), ("85", "SYNTHETIC_R2", "c", f1, T4)):
            x = mk(val, doc, t, byte, relation="RESTATEMENT", relates_to=tgt.version_id, authority="ISSUER")
            attested(s3, x, at=t); s3.append(x)
        cases["fork_via_two_revision_ids"] = (s3, r1, "CONFLICTING_UNRESOLVED_OBSERVATIONS")
        s4 = FactStore("SYNTHETIC")                                           # restatement older than its target
        a = mk("100", "SYNTHETIC_D1", T2, "a", authority="ISSUER"); attested(s4, a, at=T2); s4.append(a)
        b = mk("90", "SYNTHETIC_R1", T3, "b", relation="RESTATEMENT", relates_to=a.version_id, authority="ISSUER",
               times=Times(T, T, T3, T3))
        attested(s4, b, at=T3); s4.append(b)
        cases["order_restatement_not_later"] = (s4, a, "INVALID_RESTATEMENT_AUTHORITY_OR_ORDER")
        for name, (st, k, reason) in cases.items():
            with self.subTest(case=name):
                store_view, desk_view = both_paths(st, k.key, "2026-04-05T00:00:00Z")
                self.assertEqual(store_view, desk_view)
                self.assertEqual(store_view[0], "AMBIGUOUS")
                self.assertTrue(any(r.startswith(reason) for r in store_view[3]), store_view)
        # missing target in the frame being read: fail closed, never fall back to the store value
        s, raw, fix, rest = revision_world()
        frame = {v.version_id: interp_from(v.version_id, v) for v in s.known_observations(T4) if v.version_id != fix.version_id}
        r = resolve_key(frame, LOOKUP[0], LOOKUP[1], T4, s, "SYNTH_A", "CONSOLIDATED", "VND")
        self.assertEqual(r["status"], "AMBIGUOUS")
        self.assertTrue(any(x.startswith("RESTATEMENT_TARGET_NOT_KNOWN") for x in r["reasons"]))

    def test_R03_alternatives_read_targets_in_the_transformed_view(self):
        s, raw, fix, rest = revision_world()
        frame = {v.version_id: interp_from(v.version_id, v) for v in s.known_observations(T4)}
        scaled = apply(frame, {rest.version_id: {"scale_exp": 3}})          # the restating doc read x1000
        r = resolve_key(scaled, LOOKUP[0], LOOKUP[1], T4, s, "SYNTH_A", "CONSOLIDATED", "VND")
        self.assertEqual((r["status"], r["head"].fid, r["head"].base()), ("RESOLVED", rest.version_id, Decimal(90000)))
        shifted = apply(frame, {fix.version_id: {"p_start": "2024-01-01", "p_end": "2024-12-31"}})   # target read as FY2024
        r = resolve_key(shifted, LOOKUP[0], LOOKUP[1], T4, s, "SYNTH_A", "CONSOLIDATED", "VND")
        self.assertEqual(r["status"], "AMBIGUOUS")                          # no fallback to the untransformed target
        self.assertTrue(any(x.startswith("RELATION_TARGET_KEY_MISMATCH") for x in r["reasons"]), r["reasons"])
        before = {v.version_id: interp_from(v.version_id, v) for v in s.known_observations(T2)}   # cutoff before doc 2
        r = resolve_key(before, LOOKUP[0], LOOKUP[1], T2, s, "SYNTH_A", "CONSOLIDATED", "VND")
        self.assertEqual((r["status"], r["head"].fid), ("RESOLVED", fix.version_id))      # never a future revision

    def test_R04_repeat_of_superseded_id_resolves_and_comparative_uses_the_same_context(self):
        s = FactStore("SYNTHETIC")
        raw = mk("1000", "SYNTHETIC_D1", T, "a", authority="ISSUER", rounding=EXACT_R); attested(s, raw, at=T); s.append(raw)
        fix = replace(raw, quantity=q("100", "money", "VND"), times=Times(T, T, T2, T2), supersedes=raw.version_id, revision_reason="ocr")
        s.append(fix)
        rep = mk("100", "SYNTHETIC_D3", T3, "c", relation="REPEAT", relates_to=raw.version_id, rounding=EXACT_R)
        s.append(rep)
        store_view, desk_view = both_paths(s, raw.key, T4)
        self.assertEqual(store_view, desk_view)
        self.assertEqual(store_view[:2], ("RESOLVED", fix.version_id))
        frame = {v.version_id: interp_from(v.version_id, v) for v in s.known_observations(T4)}
        with_ctx = evaluate(frame, frozenset({"COMPARATIVE"}), lineage=LineageIndex(s, T4))
        self.assertEqual(with_ctx, {f"COMPARATIVE@{fix.version_id}|{rep.version_id}": (True, (fix.version_id, rep.version_id))})
        self.assertEqual(evaluate(frame, frozenset({"COMPARATIVE"})), {})  # v2 lookup by id cannot see the target
        bad = apply(frame, {rep.version_id: {"value_written": Decimal(95)}})
        self.assertEqual(list(evaluate(bad, frozenset({"COMPARATIVE"}), lineage=LineageIndex(s, T4)).values())[0][0], False)

    def test_R05_desk_decision_reads_inputs_through_the_shared_context(self):
        store, versions, meta = fresh_store()
        verify(store, versions, ["B03_FY25_20", "B03_FY25_30", "B03_FY25_40"])
        frame = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(DECISION_AT)}
        for name in ("B03_FY25_20", "B01_25_110"):
            v = versions[name]
            k = (v.line.statement, v.line.row_code, v.period.basis)
            r = resolve_key(frame, k, (v.period.start, v.period.end), DECISION_AT, store, meta["entity"], "CONSOLIDATED", "VND", dim="money")
            st = store.resolve(v.key, DECISION_AT)
            self.assertEqual((r["status"], r["head"].fid, r["candidates"], r["reasons"]),
                             (st["status"], st["head"].version_id, st["candidates"], st["reasons"]))


    def test_R21_context_cache_is_per_store_and_invalidated_by_appends(self):
        """The shared context is cached ON the store (never by id(), which Python reuses) and keyed by
        the log state: two stores with equal log length and cut never share an index; an append
        yields a fresh index."""
        from decision_support.q0607.paper import lineage_index
        a, raw_a, fix_a, rest_a = revision_world()
        b = FactStore("SYNTHETIC")
        x = mk("7", "SYNTHETIC_D9", T, "9", authority="ISSUER")
        attested(b, x, at=T)
        b.append(x)
        for k in range(len(a.log) - len(b.log)):                       # same log length as store a
            b.trust.add(TrustedVerifier(f"V{k}", "openai", frozenset({"PAGE_REVIEW"}), "SYNTHETIC", "c"))
        self.assertEqual(len(a.log), len(b.log))
        ia, ib = lineage_index(a, T4), lineage_index(b, T4)
        self.assertIsNot(ia, ib)
        self.assertNotIn(x.version_id, ia.lineage)
        self.assertIn(x.version_id, ib.lineage)
        self.assertIs(lineage_index(a, T4), ia)                        # cached for the same log state
        later = "2026-04-08T00:00:00Z"
        rest2 = replace(rest_a, quantity=q("91", "money", "VND"), times=Times(T3, T3, later, later), supersedes=rest_a.version_id,
                        revision_reason="typo")
        a.append(rest2)
        self.assertIsNot(lineage_index(a, "2026-04-09T00:00:00Z"), ia)
        frame = {v.version_id: interp_from(v.version_id, v) for v in a.known_observations("2026-04-09T00:00:00Z")}
        r = resolve_key(frame, LOOKUP[0], LOOKUP[1], "2026-04-09T00:00:00Z", a, "SYNTH_A", "CONSOLIDATED", "VND")
        self.assertEqual((r["status"], r["head"].fid), ("RESOLVED", rest2.version_id))


def amended_world(*, amends=True, dims=("LINE_ITEM", "PERIOD", "SCALE_UNIT"), rows=("20", "30", "40", "50", "60", "70"),
                  verify_at="2026-04-10T09:00:00+07:00", bind_to_original=False, revoke_at=None, conflict=False,
                  change_70=0, restate_b01_outside=False, conflicting_index=False):
    """Same generator as the suite (seed 3). A full B03 FY2025 amendment (6 rows, restated, ISSUER)."""
    store, versions, meta = fresh_store()
    verify(store, versions, ["B03_FY25_20", "B03_FY25_30", "B03_FY25_40"])
    doc = hashlib.sha256(b"SYNTHETIC_R2_AMENDMENT").hexdigest()
    rt = "2026-04-10T09:00:00+07:00"
    if conflict:
        store.trust.add(TrustedVerifier(GOOGLE, "google", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC", "c"), known_at=rt)
    store.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX", True, "ISSUER",
                              amends=meta["docs"]["FY2025"] if amends else None), known_at=rt)
    if conflicting_index:
        store.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "OTHER_INDEX", True, "ISSUER", amends=None), known_at=rt)
    new = {}
    for code in ("20", "30", "40", "50", "60", "70"):
        o = versions[f"B03_FY25_{code}"]
        delta = {"20": 1000, "40": -1000, "70": change_70, "60": change_70}.get(code, 0)   # B03_70 = 50 + 60 still holds
        rv = replace(o, quantity=Quantity(o.quantity.value + delta, MONEY_M), locator=replace(o.locator, doc_sha256=doc),
                     times=Times(rt, rt, rt, rt), source_doc_id="SYNTHETIC_R2_AMENDMENT", relation="RESTATEMENT",
                     relates_to=o.version_id, authority="ISSUER")
        store.append(rv)
        new[code] = rv
    if conflict:
        rv = new["20"]
        art = store.add_artifact(b"google-fail", recorded_at=rt, binding=bind(rv, ("PERIOD",), "FAIL", verifier=GOOGLE))
        store.add_event(VerificationEvent(rv.version_id, ("PERIOD",), "INDEPENDENT_REEXTRACT", "google", art, "FAIL", rt, verifier_id=GOOGLE))
    for code in rows:
        rv = new[code]
        target = versions[f"B03_FY25_{code}"] if bind_to_original else rv
        art = store.add_artifact(f"r2-{code}".encode(), recorded_at=verify_at, binding=bind(target, dims))
        store.add_event(VerificationEvent(rv.version_id, tuple(dims), "INDEPENDENT_REEXTRACT", "openai", art, "PASS", verify_at,
                                          verifier_id=VERIFIER))
    if revoke_at:
        store.trust.revoke(VERIFIER, "credential compromised (fixture)", known_at=revoke_at)
    if restate_b01_outside:
        b = versions["B01_25_110"]
        odoc = hashlib.sha256(b"SYNTHETIC_R2_OTHER_FILING").hexdigest()
        t = "2026-04-11T09:00:00+07:00"
        store.docmeta.add(DocMeta(odoc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX"), known_at=t)
        store.append(replace(b, locator=replace(b.locator, doc_sha256=odoc), times=Times(t, t, t, t), source_doc_id="SYNTHETIC_R2_OTHER",
                             relation="RESTATEMENT", relates_to=b.version_id, authority="ISSUER"))
    desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, store, FULL)
    h = replace(hypothesis(meta, versions), supporting_fact_ids=(versions["B02_FY25_20"].version_id, new["20"].version_id))
    rec = desk.decide(entity=meta["entity"], market=market(1000.0), decision_at=DECISION_AT, valid_until=VALID_UNTIL, fy=FY,
                      scope="CONSOLIDATED", hypothesis=h, code_identity="r2", log=False)
    return rec, new, store


class R2_CrossReportEvidenceTests(unittest.TestCase):
    def test_R06_positive_full_evidence_and_cohort_is_not_rejected_by_the_algorithm(self):
        rec, new, store = amended_world()
        g = rec["q06_gate"]
        self.assertEqual((g["status"], g["reasons"]), ("PASS", []), g["reasons"])
        self.assertTrue(any(t.startswith(f"XREPORT_LINKED:{new['70'].version_id[:12]}") for t in g["cross_report"]["trace"]))
        self.assertTrue(g["evidence_refuted_alternatives"])                  # traced, per alternative
        self.assertTrue(any(n.startswith("ALTERNATIVE_REFUTED_BY_TRUSTED_EVIDENCE:SCALE") or n.startswith("SAME_PASS_ONLY_COVERED")
                            for n in g["notes"]))
        self.assertIn(new["20"].version_id, rec["fact_version_ids"])
        self.assertEqual(g["hypothesis_issues"], [])

    def test_R07_negatives_block_or_unknown_when_decision_relevant(self):
        cases = {
            "no_cohort_evidence": (dict(amends=False), "CROSS_REPORT_CONSISTENCY_UNKNOWN"),
            "conflicting_index_entries": (dict(conflicting_index=True), "CROSS_REPORT_CONSISTENCY_UNKNOWN"),
            "effective_cash_restated_outside_cohort": (dict(restate_b01_outside=True), "CROSS_REPORT_CONSISTENCY_UNKNOWN"),
            "line_item_only_evidence": (dict(dims=("LINE_ITEM",)), "SEMANTIC_AMBIGUITY_DECISION_RELEVANT"),
            "three_rows_only": (dict(rows=("20", "30", "40")), "SEMANTIC_AMBIGUITY_DECISION_RELEVANT"),
            "future_binding": (dict(verify_at="2026-04-20T00:00:00+00:00"), "SEMANTIC_AMBIGUITY_DECISION_RELEVANT"),
            "revoked_verifier": (dict(revoke_at="2026-04-12T00:00:00+00:00"), "SEMANTIC_AMBIGUITY_DECISION_RELEVANT"),
            "conflicted_period_evidence": (dict(conflict=True), "SEMANTIC_AMBIGUITY_DECISION_RELEVANT"),
            "binding_to_wrong_fact": (dict(bind_to_original=True), "SEMANTIC_AMBIGUITY_DECISION_RELEVANT"),
            "closing_cash_changed_without_b01": (dict(change_70=500), "DATA_CONTRADICTED:CASH_LINK_XREPORT"),
        }
        for name, (kw, reason) in cases.items():
            with self.subTest(case=name):
                rec, new, store = amended_world(**kw)
                g = rec["q06_gate"]
                self.assertEqual(g["status"], "BLOCKED")
                self.assertFalse(rec["qualified"])
                self.assertTrue(any(r.startswith(reason) for r in g["reasons"]), g["reasons"])

    def test_R08_original_h16_fixture_shape_stays_blocked(self):
        """Arbitration: H16 raw (LINE_ITEM on 3 rows, no cohort evidence) must not be forced to PASS."""
        rec, new, store = amended_world(amends=False, dims=("LINE_ITEM",), rows=("20", "30", "40"))
        self.assertEqual(rec["q06_gate"]["status"], "BLOCKED")
        self.assertFalse(rec["qualified"])

    def test_R09_one_verified_dimension_is_not_a_pass_for_another(self):
        rec, new, store = amended_world(dims=("LINE_ITEM", "SCALE_UNIT"))     # PERIOD missing
        self.assertTrue(any(r.startswith("SEMANTIC_AMBIGUITY_DECISION_RELEVANT:PERIOD") for r in rec["q06_gate"]["reasons"]))
        self.assertEqual(store.status(new["20"].version_id, at=DECISION_AT)["PERIOD"], "UNCHECKED")   # nothing marked verified

    def test_R10_revocation_is_as_of_and_never_rewrites_history(self):
        s, x, vid = one_fact_store()
        s.trust.add(TV, known_at=T)
        art = s.add_artifact(b"evidence", recorded_at=T, binding=bind(x))
        s.add_event(EV(vid, art, T2))
        s.trust.revoke(VERIFIER, "fixture revocation", known_at=T3)
        self.assertEqual(s.status(vid, at=T2)["LINE_ITEM"], "VERIFIED:INDEPENDENT_REEXTRACT")
        self.assertEqual(s.status(vid, at=T4)["LINE_ITEM"], "UNCHECKED")
        self.assertIn("VERIFIER_REVOKED_AS_OF", s.claims_not_counted(vid, at=T4)["LINE_ITEM"])
        with self.assertRaises(ValueError):
            s.trust.revoke(VERIFIER, "")

    def test_R11_cohort_evidence_rules(self):
        reg = FactStore("SYNTHETIC").docmeta
        o, a1, a2, x = "1" * 64, "2" * 64, "3" * 64, "4" * 64
        reg.add(DocMeta(o, "2025-12-31", "CONSOLIDATED", "IDX"), known_at=T)
        reg.add(DocMeta(a1, "2025-12-31", "CONSOLIDATED", "IDX", amends=o), known_at=T2)
        reg.add(DocMeta(a2, "2025-12-31", "CONSOLIDATED", "IDX", amends=a1), known_at=T3)
        reg.add(DocMeta(x, "2025-09-30", "CONSOLIDATED", "IDX", amends=o), known_at=T3)
        self.assertEqual(reg.cohort(a2, T4)[0], frozenset({o, a1, a2}))
        self.assertEqual(reg.cohort(a2, T2), (None, "DOC_NOT_IN_INDEX_AS_OF"))          # as of: a2 not known yet
        self.assertEqual(reg.cohort(o, T2)[0], frozenset({o, a1}))
        self.assertEqual(reg.cohort(x, T4), (None, "AMENDMENT_PERIOD_OR_SCOPE_MISMATCH"))
        reg2 = FactStore("SYNTHETIC").docmeta
        reg2.add(DocMeta(a1, "2025-12-31", "CONSOLIDATED", "IDX", amends=o), known_at=T)
        self.assertEqual(reg2.cohort(a1, T2), (None, "DOC_NOT_IN_INDEX_AS_OF"))         # amended filing not indexed
        reg2.add(DocMeta(o, "2025-12-31", "CONSOLIDATED", "IDX", amends=a1), known_at=T)
        self.assertEqual(reg2.cohort(a1, T2), (None, "AMENDMENT_CYCLE"))
        reg3 = FactStore("SYNTHETIC").docmeta
        reg3.add(DocMeta(o, "2025-12-31", "CONSOLIDATED", "IDX", role="VENDOR"), known_at=T)
        self.assertEqual(reg3.cohort(o, T2), (None, "DOC_NOT_IN_INDEX_AS_OF"))          # only independent ISSUER entries


class R2b_EvidenceAdjudicationTests(unittest.TestCase):
    """R22 targets two branches that no natural fixture exercised (found by the mutation check):
    adjudication of an UNTAINTED survivor that makes a hypothesis input AMBIGUOUS, and a multi-
    dimensional survivor whose FIRST dimension alone is verified. The real World and the real
    analyzer are used; a thin wrapper only ADDS one surviving alternative from the real confuser
    library to the analyzer report (disclosed unit-level injection, like B07/B08)."""

    def _world_and_pick(self, dim):
        w = World(publish=False)
        frame = w.desk.frame(DECISION_AT)
        fid = w.versions["B03_FY25_20"].version_id                   # a hypothesis input
        c = next(c for c in confusers(frame) if c[1] == dim and fid in c[2])
        return w, c

    def _decide_with(self, w, c):
        original = paper_module.analyze
        cid, dim, ids = c[0], c[1], tuple(c[2])

        def injected(frame, enabled, **kw):
            r = copy.deepcopy(original(frame, enabled, **kw))
            r["survivors"] = list(r["survivors"]) + [(cid, dim, ids)]
            for f in ids:
                if f in r["status"]:
                    for d in dim.split("+"):
                        r["status"][f].setdefault("AMBIGUOUS", {}).setdefault(d, []).append(cid)
            return r
        with unittest.mock.patch.object(paper_module, "analyze", injected):
            return w.desk.decide(**w.kw, log=False)

    def _verify(self, w, ids, dims, closure):
        vs = {f: w.store.versions[f] for f in ids if f in closure}
        verify(w.store, vs, list(vs), at="2026-04-02T00:00:00+00:00", dims=dims)

    def test_R22_untainted_and_multidimensional_alternatives_are_adjudicated_by_evidence(self):
        w, c = self._world_and_pick("SCALE_UNIT")
        rec = self._decide_with(w, c)                                  # (a) no SCALE_UNIT evidence
        self.assertIn("HYPOTHESIS_INPUT_NOT_IDENTIFIED", rec["q06_gate"]["reasons"])
        self.assertNotIn(c[0], rec["q06_gate"]["evidence_refuted_alternatives"])
        closure = rec["fact_version_ids"]
        w2, c2 = self._world_and_pick("SCALE_UNIT")                    # (c) one affected fact only
        one = [f for f in c2[2] if f in closure][:1]
        self._verify(w2, one, ("SCALE_UNIT",), closure)
        rec = self._decide_with(w2, c2)
        self.assertIn("HYPOTHESIS_INPUT_NOT_IDENTIFIED", rec["q06_gate"]["reasons"])
        w3, c3 = self._world_and_pick("SCALE_UNIT")                    # (b) every affected fact, the changed dimension
        self._verify(w3, c3[2], ("SCALE_UNIT",), closure)
        rec = self._decide_with(w3, c3)
        self.assertIn(c3[0], rec["q06_gate"]["evidence_refuted_alternatives"])
        self.assertNotIn("HYPOTHESIS_INPUT_NOT_IDENTIFIED", rec["q06_gate"]["reasons"])
        self.assertEqual((rec["q06_gate"]["status"], rec["qualified"]), ("PASS", True), rec["q06_gate"]["reasons"])
        w4, c4 = self._world_and_pick("SCALE_UNIT+PERIOD")             # (d) joint: first dimension only
        self._verify(w4, c4[2], ("SCALE_UNIT",), closure)
        rec = self._decide_with(w4, c4)
        self.assertNotIn(c4[0], rec["q06_gate"]["evidence_refuted_alternatives"])
        self.assertIn("HYPOTHESIS_INPUT_NOT_IDENTIFIED", rec["q06_gate"]["reasons"])
        w5, c5 = self._world_and_pick("SCALE_UNIT+PERIOD")             # (d') joint: both dimensions
        self._verify(w5, c5[2], ("SCALE_UNIT", "PERIOD"), closure)
        rec = self._decide_with(w5, c5)
        self.assertIn(c5[0], rec["q06_gate"]["evidence_refuted_alternatives"])
        self.assertNotIn("HYPOTHESIS_INPUT_NOT_IDENTIFIED", rec["q06_gate"]["reasons"])


class R3_PostmortemAuthenticityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = World()
        w = cls.w
        cls.easy = replace(w.h, falsifiers=(replace(w.h.falsifiers[0], threshold_base=Decimal(1)),) + w.h.falsifiers[1:])

    def pm(self, record=None, hypothesis=None, **kw):
        w = self.w
        return postmortem(record=record or w.record, hypothesis=hypothesis or w.h, store=w.store, review_at=REVIEW_AT,
                          outcome=w.outcome, **kw)

    @staticmethod
    def rehash(rec, **changes):
        r = copy.deepcopy(rec)
        r.update(changes)
        r["lock_sha256"] = sha({k: v for k, v in r.items() if k != "lock_sha256"})
        return r

    def test_R12_positive_control_replay_verified_and_retained(self):
        pm = self.pm(replay_desk=self.w.desk, retained_log=self.w.log, retained_pin=self.w.log.export_pin())
        a = pm["evidence"]["RECORD_AUTHENTICITY"]
        self.assertEqual((a["content_hash"], a["hypothesis_binding"], a["retained_lock"], a["replay"]),
                         ("MATCH", "MATCH", "VERIFIED", "VERIFIED"))
        self.assertTrue(pm["grading_eligible"] and pm["consistent_with_predictions"])
        self.assertIn("CONSISTENT_WITH_PREDECLARED_PREDICTIONS", pm["labels"])
        self.assertEqual(pm["causal_attribution"], "NOT_IDENTIFIED")

    def test_R13_direct_mismatch_and_id_only_rehash_are_vetoed(self):
        pm = self.pm(hypothesis=self.easy, replay_desk=self.w.desk, retained_log=self.w.log)
        self.assertEqual(pm["evidence"]["RECORD_AUTHENTICITY"]["hypothesis_binding"], "HYPOTHESIS_ID_MISMATCH")
        self.assertEqual(pm["evidence"]["RECORD_INTEGRITY"], "HYPOTHESIS_MISMATCH")
        self.assertFalse(pm["consistent_with_predictions"])
        forged = self.rehash(self.w.record, hypothesis_id=self.easy.id)
        pm = self.pm(record=forged, hypothesis=self.easy, replay_desk=self.w.desk, retained_log=self.w.log)
        a = pm["evidence"]["RECORD_AUTHENTICITY"]
        self.assertEqual((a["content_hash"], a["hypothesis_binding"]), ("MATCH", "HYPOTHESIS_PAYLOAD_MISMATCH"))
        self.assertEqual(a["replay"], "MISMATCH")
        self.assertIn("RECORD_AUTHENTICITY_VETO:hypothesis_binding", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])
        self.assertGreater(Decimal(pm["evidence"]["NET_PAPER_RETURN_AFTER_COST"]), 0)     # positive P&L does not override

    def test_R14_full_payload_rehash_is_caught_only_by_retention(self):
        forged = self.rehash(self.w.record, hypothesis_id=self.easy.id, hypothesis_payload_sha256=sha(asdict(self.easy)))
        pm = self.pm(record=forged, hypothesis=self.easy, replay_desk=self.w.desk, retained_log=self.w.log)
        a = pm["evidence"]["RECORD_AUTHENTICITY"]
        self.assertEqual((a["content_hash"], a["hypothesis_binding"], a["replay"]), ("MATCH", "MATCH", "VERIFIED"))
        self.assertEqual(a["retained_lock"], "LOCK_NOT_IN_RETAINED_LOG")
        self.assertFalse(pm["consistent_with_predictions"])
        pm = self.pm(record=forged, hypothesis=self.easy, replay_desk=self.w.desk)               # no retention given
        self.assertFalse(pm["consistent_with_predictions"])
        self.assertTrue(pm["diagnostic_consistency"]["value"])                                  # conditional only
        self.assertIn("GRADING_NOT_ELIGIBLE:retained_lock:NOT_PROVIDED", pm["labels"])

    def test_R15_replay_false_error_missing_inconclusive(self):
        w = self.w
        pm = self.pm(historical_replay=lambda: False, replay_desk=w.desk, retained_log=w.log)
        self.assertIn("RECORD_AUTHENTICITY_VETO:caller_declared_replay", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])
        pm = self.pm(historical_replay=lambda: 1 / 0, replay_desk=w.desk, retained_log=w.log)
        self.assertTrue(str(pm["evidence"]["RECORD_AUTHENTICITY"]["caller_declared_replay"]).startswith("ERROR"))
        self.assertFalse(pm["consistent_with_predictions"])

        class Boom(PaperDesk):
            def decide(self, **kw):
                raise RuntimeError("replay failure (fixture)")
        boom = Boom(evaluate_case, POLICY, TEMPLATE, w.store, FULL, policy_pin=POLICY_PIN, code_pins=CODE_PINS)
        pm = self.pm(replay_desk=boom, retained_log=w.log)
        self.assertEqual(pm["evidence"]["RECORD_AUTHENTICITY"]["replay"], "ERROR")
        self.assertFalse(pm["consistent_with_predictions"])
        pm = self.pm(retained_log=w.log)                                                        # missing replay
        self.assertEqual(pm["evidence"]["RECORD_AUTHENTICITY"]["replay"], "NOT_PERFORMED")
        self.assertFalse(pm["consistent_with_predictions"])
        self.assertTrue(pm["diagnostic_consistency"]["value"])
        pm = self.pm(historical_replay=lambda: True, retained_log=w.log)                        # caller says True
        self.assertFalse(pm["consistent_with_predictions"])                                     # never counted as replay
        for drop, why in (("decision_context", "NO_LOCKED_DECISION_CONTEXT"), ("running_code_pins", "RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS")):
            with self.subTest(inconclusive=drop):
                rec = self.rehash({k: v for k, v in w.record.items() if k != drop})
                log = DecisionLog()
                log.append(rec)
                pm = self.pm(record=rec, replay_desk=w.desk, retained_log=log)
                a = pm["evidence"]["RECORD_AUTHENTICITY"]
                self.assertEqual((a["replay"], a["replay_detail"]), ("INCONCLUSIVE", why))
                self.assertFalse(pm["consistent_with_predictions"])
        rec = self.rehash(w.record, evaluator_pin="0" * 64)
        log = DecisionLog()
        log.append(rec)
        self.assertEqual(self.pm(record=rec, replay_desk=w.desk, retained_log=log)["evidence"]["RECORD_AUTHENTICITY"]["replay_detail"],
                         "EVALUATOR_DIFFERS_FROM_LOCKED_PIN")

    def test_R16_retention_log_and_pin_tamper(self):
        w = self.w
        pin = w.log.export_pin()
        bad_pin = {**pin, "chain": "0" * 64}
        self.assertIn("RECORD_AUTHENTICITY_VETO:retained_lock", self.pm(replay_desk=w.desk, retained_log=w.log, retained_pin=bad_pin)["labels"])
        fake = DecisionLog()
        fake.entries = list(w.log.entries) + ["f" * 64]                                     # chain not updated
        fake.chain = w.log.chain
        pm = self.pm(replay_desk=w.desk, retained_log=fake)
        self.assertEqual(pm["evidence"]["RECORD_AUTHENTICITY"]["retained_lock"], "RETAINED_LOG_INCONSISTENT")
        self.assertFalse(pm["consistent_with_predictions"])
        later = DecisionLog()
        later.append({"lock_sha256": "e" * 64})
        early_pin = later.export_pin()
        later.append(w.record)                                                              # lock added after the pin
        self.assertEqual(later.retained_status(w.record["lock_sha256"], early_pin), "LOCK_NOT_IN_RETAINED_LOG")
        self.assertEqual(later.retained_status(w.record["lock_sha256"]), "VERIFIED")

    def test_R17_hindsight_restatement_does_not_regrade_history(self):
        w = World(restate=lambda w: restatement(w, available="2026-08-01T10:00:00+07:00", recorded="2026-08-01T11:05:00+07:00", tag="R17_RESTATEMENT"))
        pm = w.pm()
        a = pm["evidence"]["RECORD_AUTHENTICITY"]
        self.assertEqual((a["replay"], a["retained_lock"]), ("VERIFIED", "VERIFIED"))           # historical replay as of decision
        self.assertIn("RESTATED_AFTER_DECISION", pm["labels"])
        self.assertFalse(pm["evidence"]["COUNTERFACTUAL_CORRECTED_DATA_HINDSIGHT"]["grades_decision"])
        self.assertEqual(pm["causal_attribution"], "NOT_IDENTIFIED")

    def test_R18_record_schema_locks_the_replay_context(self):
        rec = self.w.record
        self.assertEqual(rec["schema"], "Q07_PAPER_DECISION_v3")
        self.assertEqual(rec["decision_context"]["decision_at"], rec["decided_at"])
        self.assertEqual(rec["running_code_pins"], running_code_pins())
        self.assertIsNotNone(rec["evaluator_pin"])
        self.assertEqual(self.w.desk.replay_from_record(rec, self.w.h), ("VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"))
        status, diff = self.w.desk.replay_from_record(self.rehash(rec, eligible_quantity=1), self.w.h)
        self.assertEqual((status, diff), ("MISMATCH", ["eligible_quantity", "lock_sha256"]))


class R4_CurrentSupportByIdTests(unittest.TestCase):
    def _h(self, fid, fut_key, created=T):
        return HypothesisVersion("SYNTHETIC", "SYNTH_A", "m", ("s",), (fid,), (), "e", ("c",),
                                 (Falsifier("FM", "MECHANISM", fut_key, ">=", Decimal(1), "2026-04-30T00:00:00Z", "m", VND),),
                                 (), created, "2026-04-30T00:00:00Z")

    def test_R19_equal_number_revisions_do_not_validate_an_old_id(self):
        fut = ("SYNTHETIC", "SYNTH_A", "UNMAPPED:TT200:B02:10", "2026-01-01", "2026-12-31", "FY", "CONSOLIDATED", "money", "VND")
        variants = {
            "rounding_only": lambda v: dict(rounding=EXACT_R),
            "locator_only": lambda v: dict(locator=replace(v.locator, page=2)),
        }
        for name, change in variants.items():
            with self.subTest(case=name):
                s = FactStore("SYNTHETIC")
                v1 = mk("100", "SYNTHETIC_D1", T, "a", authority="ISSUER", rounding=Rounding("HALF_UP", 0)); attested(s, v1, at=T); s.append(v1)
                v2 = replace(v1, times=Times(T, T, T2, T2), supersedes=v1.version_id, revision_reason=name, **change(v1))
                s.append(v2)
                self.assertTrue(any(i.startswith("SUPPORTING_FACT_NOT_CURRENT_AT_DECISION") for i in validate_for_decision(self._h(v1.version_id, fut), s, T3, "SYNTH_A")))
                self.assertEqual(validate_for_decision(self._h(v2.version_id, fut), s, T3, "SYNTH_A"), [])      # current control
                self.assertEqual(validate_for_decision(self._h(v1.version_id, fut), s, "2026-04-01T12:00:00Z", "SYNTH_A"), [])  # before the revision
        s = FactStore("SYNTHETIC")                                           # restatement, same number, by authority
        v1 = mk("100", "SYNTHETIC_D1", T, "a", authority="ISSUER"); attested(s, v1, at=T); s.append(v1)
        v2 = mk("100", "SYNTHETIC_D2", T2, "b", relation="RESTATEMENT", relates_to=v1.version_id, authority="ISSUER"); attested(s, v2, at=T2); s.append(v2)
        v3 = mk("80", "SYNTHETIC_D3", T3, "c", relation="RESTATEMENT", relates_to=v2.version_id, authority="ISSUER"); attested(s, v3, at=T3); s.append(v3)
        self.assertTrue(any(i.startswith("SUPPORTING_FACT_NOT_CURRENT") for i in validate_for_decision(self._h(v1.version_id, fut), s, "2026-04-02T12:00:00Z", "SYNTH_A")))
        self.assertTrue(any(i.startswith("SUPPORTING_FACT_NOT_CURRENT") for i in validate_for_decision(self._h(v2.version_id, fut), s, T4, "SYNTH_A")))
        self.assertEqual(validate_for_decision(self._h(v3.version_id, fut), s, T4, "SYNTH_A"), [])
        s = FactStore("SYNTHETIC")                                           # explicit policy: a REPEAT is support, not head
        a = mk("100", "SYNTHETIC_D1", T, "a"); s.append(a)
        rep = mk("100", "SYNTHETIC_D3", T2, "c", relation="REPEAT", relates_to=a.version_id); s.append(rep)
        self.assertTrue(any(i.startswith("SUPPORTING_FACT_NOT_CURRENT") for i in validate_for_decision(self._h(rep.version_id, fut), s, T3, "SYNTH_A")))

    def test_R20_revision_of_hypothesis_and_future_revision_keep_history(self):
        w = World(publish=False)
        b = w.versions["B02_FY25_20"]
        t = "2026-05-01T00:00:00+00:00"                                       # extraction correction AFTER the decision
        w.store.append(replace(b, rounding=Rounding("EXACT", 0), times=Times(b.times.published_at, b.times.available_at, t, t),
                               supersedes=b.version_id, revision_reason="rounding confirmed"))
        self.assertEqual(w.desk.replay_from_record(w.record, w.h)[0], "VERIFIED")            # history unaffected
        later = "2026-05-02T00:00:00+00:00"
        self.assertTrue(any(i.startswith("SUPPORTING_FACT_NOT_CURRENT") for i in validate_for_decision(
            replace(w.h, created_at=later), w.store, later, w.meta["entity"])))
        head = w.store.as_known_at(b.key, later)
        h2 = replace(w.h, supporting_fact_ids=(head.version_id,) + w.h.supporting_fact_ids[1:], parent=w.h.id,
                     change_note="cite the revised extraction", created_at=later)
        self.assertEqual(validate_for_decision(h2, w.store, later, w.meta["entity"]), [])
        w.ledger.append(h2, store=w.store)
        self.assertIn(h2.id, w.ledger.children[w.h.id])


# ============================================================ ADR-0043: same-doc CASH_LINK maintenance (new tests only)
class A43_SameDocCashLinkTests(unittest.TestCase):
    """ADR-0043 §§2-4 (maintenance, SYNTHETIC ONLY): a same-doc CASH_LINK pair matched on the EXISTING key
    (entity, regime, doc, closing date, scope, currency) is compared by _close only when both readings are money,
    B03.70 is on a native flow basis (FY/Q/YTD/TTM) and B01.110 is an INSTANT at that closing date. Any other keyed
    pair is UNKNOWN with ordered participants (b03_fid, b01_fid): never TRUE/FALSE from equal/unequal numbers, never
    deleted. Out-of-key pairs still create no instance; XREPORT, analyze and PaperDesk.decide are unchanged."""

    FY_P = Period("2025-01-01", "2025-12-31", "FY")
    CLOSE = Period("2025-12-31", "2025-12-31", "INSTANT")
    CS = frozenset({"CROSS_STATEMENT"})

    @staticmethod
    def fact(statement, code, period, value, dim="money", currency="VND", scale_exp=6, rounding=PRINTED, **kw):
        table = f"{statement}_T"
        d = dict(line=LineItem(statement, kw.pop("regime", "TT200"), code), period=period,
                 quantity=q(value, dim, currency, scale_exp), rounding=rounding,
                 locator=Locator(kw.pop("docbytes", "c") * 64, 1, table, f"row {code}", code, table))
        d.update(kw)
        return mk(**d)

    def pair(self, b03, b01, *, changes=None):
        fr = {v.version_id: interp_from(v.version_id, v) for v in (b03, b01)}
        if changes:
            fr = apply(fr, {b01.version_id: changes})
        cid = f"CASH_LINK@{b03.version_id}|{b01.version_id}"
        return fr, evaluate(fr, self.CS), cid

    @staticmethod
    def decoy(delta_printed, *, keep_money_b01=True):
        def mutate(vs):                       # #7595972473 E1/E2: UNMAPPED B01.110 money_per_share in the FY2025 doc
            out = dict(vs)
            b110 = out["B01_25_110"] if keep_money_b01 else out.pop("B01_25_110")
            loc = replace(b110.locator, table_id="B01_NOTE_MPS", row_label="row 110 per share note", col_label="B01_NOTE_MPS")
            out["B01_25_110_DECOY_MPS"] = replace(
                b110, canonical_metric=None, locator=loc,
                quantity=Quantity(b110.quantity.value + Decimal(delta_printed), Unit("money_per_share", "VND", 6)))
            return out
        return mutate

    def test_A43_01_comparable_money_pairs_keep_declared_rounding_scale_and_basis(self):
        f, exact = self.fact, Rounding("EXACT", 0)
        cases = {   # name: (b03, b01, expected bool)
            "C1_fy_equal": (f("B03", "70", self.FY_P, "95190"), f("B01", "110", self.CLOSE, "95190"), True),
            "fy_unequal": (f("B03", "70", self.FY_P, "95190"), f("B01", "110", self.CLOSE, "95290"), False),
            "scale_differs_base_equal": (f("B03", "70", self.FY_P, "95", scale_exp=9, rounding=exact),
                                         f("B01", "110", self.CLOSE, "95000000", scale_exp=3, rounding=exact), True),
            "rounding_boundary_inside": (f("B03", "70", self.FY_P, "95", scale_exp=9), f("B01", "110", self.CLOSE, "95500.5"), True),
            "rounding_boundary_outside": (f("B03", "70", self.FY_P, "95", scale_exp=9), f("B01", "110", self.CLOSE, "95500.6"), False),
        }
        q3 = Period("2025-09-30", "2025-09-30", "INSTANT")
        for basis, period in (("Q", Period("2025-07-01", "2025-09-30", "Q")), ("YTD", Period("2025-01-01", "2025-09-30", "YTD")),
                              ("TTM", Period("2024-10-01", "2025-09-30", "TTM"))):
            cases[f"{basis}_equal"] = (f("B03", "70", period, "64000"), f("B01", "110", q3, "64000"), True)
            cases[f"{basis}_unequal"] = (f("B03", "70", period, "64000"), f("B01", "110", q3, "64050"), False)
        for name, (b03, b01, want) in cases.items():
            with self.subTest(case=name):
                _, ev, cid = self.pair(b03, b01)
                self.assertEqual(ev[cid], (want, (b03.version_id, b01.version_id)))
        for side in ("b03", "b01"):            # compatible money pair, undeclared rounding: UNKNOWN as before
            with self.subTest(missing_rounding=side):
                b03 = f("B03", "70", self.FY_P, "95190", rounding=None if side == "b03" else PRINTED)
                b01 = f("B01", "110", self.CLOSE, "95190", rounding=None if side == "b01" else PRINTED)
                _, ev, cid = self.pair(b03, b01)
                self.assertEqual(ev[cid], (None, (b03.version_id, b01.version_id)))

    def test_A43_02_incomparable_keyed_pairs_are_unknown_with_ordered_ids_not_contradictions(self):
        f = self.fact
        b03_fy = f("B03", "70", self.FY_P, "95190")
        cases = {   # name: (b03, b01, Interp-level changes on b01 or None)
            "C2_cross_dim_equal": (b03_fy, f("B01", "110", self.CLOSE, "95190", dim="money_per_share"), None),
            "cross_dim_unequal": (b03_fy, f("B01", "110", self.CLOSE, "95290", dim="money_per_share"), None),
            "cross_dim_unequal_reversed": (f("B03", "70", self.FY_P, "95190", dim="money_per_share"),
                                           f("B01", "110", self.CLOSE, "95290"), None),
            "both_mps_equal": (f("B03", "70", self.FY_P, "12500", dim="money_per_share", scale_exp=0),
                               f("B01", "110", self.CLOSE, "12500", dim="money_per_share", scale_exp=0), None),
            "both_mps_unequal": (f("B03", "70", self.FY_P, "12500", dim="money_per_share", scale_exp=0),
                                 f("B01", "110", self.CLOSE, "12600", dim="money_per_share", scale_exp=0), None),
            "both_shares_equal": (f("B03", "70", self.FY_P, "1000", dim="shares", currency=None, scale_exp=0),
                                  f("B01", "110", self.CLOSE, "1000", dim="shares", currency=None, scale_exp=0), None),
            "both_shares_unequal": (f("B03", "70", self.FY_P, "1000", dim="shares", currency=None, scale_exp=0),
                                    f("B01", "110", self.CLOSE, "2000", dim="shares", currency=None, scale_exp=0), None),
            "b01_fy_basis_equal": (b03_fy, f("B01", "110", self.FY_P, "95190"), None),
            "b01_q_basis_unequal": (b03_fy, f("B01", "110", Period("2025-10-01", "2025-12-31", "Q"), "95290"), None),
            "b03_instant_equal": (f("B03", "70", self.CLOSE, "95190"), f("B01", "110", self.CLOSE, "95190"), None),
            "b03_instant_unequal": (f("B03", "70", self.CLOSE, "95290"), f("B01", "110", self.CLOSE, "95190"), None),
            # native Period rejects such an INSTANT; the window rule is also held on the evaluated (Interp) frame
            "b01_wrong_instant_window_equal": (b03_fy, f("B01", "110", self.CLOSE, "95190"), {"p_start": "2025-01-01"}),
            "b01_wrong_instant_window_unequal": (b03_fy, f("B01", "110", self.CLOSE, "95190"),
                                                 {"p_start": "2025-01-01", "value_written": Decimal("95290")}),
        }
        with self.assertRaises(ValueError):
            Period("2025-01-01", "2025-12-31", "INSTANT")
        for name, (b03, b01, changes) in cases.items():
            with self.subTest(case=name):
                fr, ev, cid = self.pair(b03, b01, changes=changes)
                self.assertEqual(ev[cid], (None, (b03.version_id, b01.version_id)))      # instance kept, ordered ids
                self.assertEqual(set(fr), {b03.version_id, b01.version_id})               # no fact removed
                rep = analyze(fr, self.CS)
                self.assertIn(cid, rep["unknown_constraints"])
                self.assertNotIn(cid, rep["contradicted"])

    def test_A43_03_out_of_key_pairs_still_create_no_same_doc_instance(self):
        f = self.fact
        b03 = f("B03", "70", self.FY_P, "95190")
        others = {
            "entity": f("B01", "110", self.CLOSE, "95190", entity="SYNTH_B"),
            "regime": f("B01", "110", self.CLOSE, "95190", regime="TT99"),
            "doc": f("B01", "110", self.CLOSE, "95190", docbytes="d"),
            "closing_date": f("B01", "110", Period("2024-12-31", "2024-12-31", "INSTANT"), "95190"),
            "scope": f("B01", "110", self.CLOSE, "95190", scope="SEPARATE"),
            "currency": f("B01", "110", self.CLOSE, "95190", currency="USD"),
        }
        for name, b01 in others.items():
            with self.subTest(differs=name):
                _, ev, _ = self.pair(b03, b01)
                self.assertEqual([c for c in ev if c.startswith("CASH_LINK")], [])

    def test_A43_04_wrong_dim_equal_number_decoy_gives_no_fake_identification(self):
        store, vs, meta = fresh_store(mutate=self.decoy(0, keep_money_b01=False))
        fr = {v.version_id: interp_from(v.version_id, v) for v in vs.values()}
        rep = analyze(fr, FULL, docmeta=meta["docmeta"])
        b70, dec = vs["B03_FY25_70"].version_id, vs["B01_25_110_DECOY_MPS"].version_id
        cid = f"CASH_LINK@{b70}|{dec}"
        self.assertEqual(evaluate(fr, self.CS)[cid], (None, (b70, dec)))
        self.assertIn(cid, rep["unknown_constraints"])
        self.assertNotIn(cid, rep["contradicted"])
        scale = sorted(c for c, d, _ in rep["survivors"]
                       if c.startswith(f"SCALE_TABLE:{meta['docs']['FY2025']}:B03_CUR:") and d == "SCALE_UNIT")
        self.assertEqual(len(scale), 3, scale)          # k in {-6,-3,+3}: no longer eliminated by a number match
        self.assertIn("SCALE_UNIT", rep["status"][b70].get("AMBIGUOUS", {}))
        self.assertNotIn("SCALE_UNIT", rep["status"][b70].get("IDENTIFIED", {}))

    def test_A43_05_decide_E1_E2_only_the_fake_cash_contradiction_is_removed(self):
        clean = World(publish=False)
        derived = lambda w: sorted(x for d in paper_module.derive_inputs(w.desk.frame(DECISION_AT), w.store, DECISION_AT, FY,
                                                                          w.meta["entity"], "CONSOLIDATED").values()
                                   for x in d["inputs"])
        self.assertEqual((clean.record["q06_gate"]["status"], clean.record["intent"], clean.record["qualified"]),
                         ("PASS", "BUY", True))
        outcomes = {}
        for name, delta in (("E1_equal", 0), ("E2_plus_100", 100)):
            with self.subTest(case=name):
                w = World(publish=False, mutate=self.decoy(delta))
                b70, b110 = w.versions["B03_FY25_70"].version_id, w.versions["B01_25_110"].version_id
                dec = w.versions["B01_25_110_DECOY_MPS"].version_id
                ev = evaluate(w.desk.frame(DECISION_AT), self.CS)
                self.assertEqual(ev[f"CASH_LINK@{b70}|{b110}"], (True, (b70, b110)))     # real monetary link still checked
                self.assertEqual(ev[f"CASH_LINK@{b70}|{dec}"], (None, (b70, dec)))       # decoy pair: UNKNOWN, kept
                rec, g = w.record, w.record["q06_gate"]
                self.assertIn(dec, rec["fact_version_ids"])                             # still in the closure
                self.assertEqual(derived(w), derived(clean))                            # same selected inputs
                self.assertNotIn(dec, derived(w))
                self.assertEqual((rec["case_sha256"], rec["hypothesis_id"], rec["card"]["risk_gate"], w.price),
                                 (clean.record["case_sha256"], clean.record["hypothesis_id"], "PASS", clean.price))
                self.assertFalse(any(r.startswith("DATA_CONTRADICTED:CASH_LINK@") for r in g["reasons"]), g["reasons"])
                self.assertEqual((g["status"], g["reasons"], rec["intent"], rec["qualified"], rec["eligible_quantity"]),
                                 ("PASS", [], "BUY", True, clean.record["eligible_quantity"]))
                outcomes[name] = (g["status"], g["reasons"], g["alternatives_considered"], rec["intent"], rec["qualified"],
                                  rec["eligible_quantity"])
        self.assertEqual(outcomes["E1_equal"], outcomes["E2_plus_100"])             # the decoy number no longer matters

    def test_A43_06_real_comparable_unequal_cash_still_contradicts_and_vetoes(self):
        def unequal(vs):                       # B03.70 = 50 + 60 still holds; B01.110 money differs by 100M
            out = dict(vs)
            for k in ("B03_FY25_60", "B03_FY25_70"):
                out[k] = replace(vs[k], quantity=Quantity(vs[k].quantity.value + Decimal(100), vs[k].quantity.unit))
            return out
        w = World(publish=False, mutate=unequal)
        b70, b110 = w.versions["B03_FY25_70"].version_id, w.versions["B01_25_110"].version_id
        cid = f"CASH_LINK@{b70}|{b110}"
        self.assertEqual(evaluate(w.desk.frame(DECISION_AT), self.CS)[cid], (False, (b70, b110)))
        g = w.record["q06_gate"]
        self.assertEqual(g["status"], "BLOCKED")
        self.assertIn(f"DATA_CONTRADICTED:{cid}", g["reasons"])
        self.assertIn("DATA_QUALITY", w.record["vetoes"])
        self.assertEqual((w.record["intent"], w.record["qualified"], w.record["eligible_quantity"]), ("NEEDS_REVIEW", False, 0))

    def test_A43_07_missing_selected_monetary_cash_is_still_refused(self):
        cases = {"absent": (lambda vs: {k: v for k, v in vs.items() if k != "B01_25_110"}, "NOT_AVAILABLE_AT_DECISION:B01:110:"),
                 "money_per_share_only": (self.decoy(0, keep_money_b01=False), "DIMENSION_OR_CURRENCY_MISMATCH:B01:110:")}
        for name, (mutate, token) in cases.items():
            with self.subTest(case=name):
                store, versions, meta = fresh_store(mutate=mutate)
                verify(store, versions, ["B03_FY25_20", "B03_FY25_30", "B03_FY25_40"])
                desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, store, FULL, policy_pin=POLICY_PIN, code_pins=CODE_PINS,
                                 record_log=DecisionLog())
                h = hypothesis(meta, versions)
                HypothesisLedger().append(h, store=store)
                rec = desk.decide(entity=meta["entity"], market=market(3827.0), decision_at=DECISION_AT,
                                  valid_until=VALID_UNTIL, fy=FY, scope="CONSOLIDATED", hypothesis=h,
                                  code_identity="proto-q0607-v3")
                self.assertEqual(rec["q06_gate"]["status"], "BLOCKED")
                self.assertTrue(any(r.startswith(token) for r in rec["q06_gate"]["reasons"]), rec["q06_gate"]["reasons"])
                self.assertIsNone(rec["card"])
                self.assertFalse(rec["qualified"])

    def test_A43_08_independent_vetoes_with_the_E2_decoy_are_kept_never_forced_to_buy(self):
        risk = World(publish=False, tradable=0, mutate=self.decoy(100))
        g = risk.record["q06_gate"]
        self.assertEqual((g["status"], g["reasons"]), ("PASS", []))
        self.assertEqual(risk.record["card"]["risk_gate"], "BLOCKED")
        self.assertIn("RISK", risk.record["vetoes"])
        self.assertEqual((risk.record["intent"], risk.record["qualified"], risk.record["eligible_quantity"]), ("WAIT", False, 0))
        amb = World(publish=False, verified=False, mutate=self.decoy(100))
        g = amb.record["q06_gate"]
        self.assertEqual(g["status"], "BLOCKED")
        self.assertTrue(g["reasons"] and all(r.startswith("SEMANTIC_AMBIGUITY_DECISION_RELEVANT:") for r in g["reasons"]), g["reasons"])
        self.assertGreater(g["alternatives_considered"], 0)                     # robustness actually ran
        self.assertEqual((amb.record["intent"], amb.record["qualified"], amb.record["eligible_quantity"]), ("NEEDS_REVIEW", False, 0))


class A46_XReportIdentityTests(unittest.TestCase):
    """ADR-0046 (maintenance, SYNTHETIC ONLY): the R2(a) cross-document obligation of each selected B01.110 is met only by
    the pair (exact B03.70 lineage head of the direct anchors' identity, exact selected cash) established from as-of
    cohort evidence and the kernel resolution, and only when that pair is evaluated. The no-roster helper keeps its
    historical pairs; XREPORT compares money with money, in the same currency, across two documents only."""

    AMEND = hashlib.sha256(b"SYNTHETIC_R2_AMENDMENT").hexdigest()
    LATE = "2026-04-11T09:00:00+07:00"

    def decide(self, store, versions, meta, b03_20, enabled=FULL):
        desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, store, enabled)
        h = replace(hypothesis(meta, versions), supporting_fact_ids=(versions["B02_FY25_20"].version_id, b03_20.version_id))
        return desk.decide(entity=meta["entity"], market=market(1000.0), decision_at=DECISION_AT, valid_until=VALID_UNTIL, fy=FY,
                           scope="CONSOLIDATED", hypothesis=h, code_identity="a46", log=False)

    def amended(self, **kw):
        rec, new, store = amended_world(**kw)
        versions, meta = issuer(SEED)
        return rec, new, store, versions, meta

    def append_in_amendment(self, store, base, **kw):
        loc = replace(base.locator, doc_sha256=self.AMEND, **kw.pop("loc", {}))
        v = replace(base, locator=loc, times=Times(self.LATE, self.LATE, self.LATE, self.LATE), source_doc_id="SYNTHETIC_R2_AMENDMENT",
                    relation="ORIGINAL", relates_to=None, **kw)
        return store.append(v)

    @staticmethod
    def gate(rec):
        g = rec["q06_gate"]
        return g["status"], g["reasons"], g["cross_report"]["links"]

    def test_A46_01_same_doc_wrong_dimension_decoy_no_longer_hides_the_cross_document_obligation(self):
        clean, new, store, versions, meta = self.amended()
        b70, b110 = new["70"].version_id, versions["B01_25_110"].version_id
        self.assertEqual(self.gate(clean), ("PASS", [], [[b70, b110]]))
        dec = self.append_in_amendment(store, versions["B01_25_110"], canonical_metric=None,
                                       quantity=Quantity(versions["B01_25_110"].quantity.value, Unit("money_per_share", "VND", 6)))
        rec = self.decide(store, versions, meta, new["20"])
        frame = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(DECISION_AT)}
        self.assertEqual(cross_report_links(frame, store, DECISION_AT)[0], [])           # historical helper: unchanged
        self.assertEqual(self.gate(rec), ("PASS", [], [[b70, b110]]))                      # the obligation's own pair
        self.assertNotIn(dec, rec["fact_version_ids"])
        for k in ("fact_version_ids", "case_sha256", "card", "intent", "qualified", "eligible_quantity"):
            self.assertEqual(rec[k], clean[k], k)
        for k in ("coverage", "alternatives_considered", "evidence_refuted_alternatives"):
            self.assertEqual(rec["q06_gate"][k], clean["q06_gate"][k], k)
        self.assertTrue(any(t.startswith(f"XREPORT_OBLIGATION_LINKED:{self.AMEND[:12]}:{b70[:12]}->{b110[:12]}")
                            for t in rec["q06_gate"]["cross_report"]["trace"]))

    def test_A46_02_a_genuine_closing_cash_difference_still_vetoes_with_the_decoy(self):
        _, new, store, versions, meta = self.amended(change_70=500)
        self.append_in_amendment(store, versions["B01_25_110"], canonical_metric=None,
                                 quantity=Quantity(versions["B01_25_110"].quantity.value, Unit("money_per_share", "VND", 6)))
        status, reasons, links = self.gate(self.decide(store, versions, meta, new["20"]))
        b70, b110 = new["70"].version_id, versions["B01_25_110"].version_id
        self.assertEqual((status, links), ("BLOCKED", [[b70, b110]]))
        self.assertIn(f"DATA_CONTRADICTED:CASH_LINK_XREPORT@{b70}|{b110}", reasons)
        self.assertFalse(any(r.startswith("CROSS_REPORT_CONSISTENCY_UNKNOWN:") for r in reasons), reasons)

    def test_A46_03_closing_row_is_chosen_by_anchor_identity_never_by_presence_or_number(self):
        cases = {   # name: (extra B03.70 in the amendment doc, expected reason suffix for the amendment doc or None)
            "second_head_same_identity": (dict(canonical_metric=None, loc=dict(table_id="B03_NOTE_70", col_label="B03_NOTE_70")),
                                          "MULTIPLE_B03_70_HEADS_FOR_ANCHOR_IDENTITY"),
            "other_regime_head_is_ignored": (dict(canonical_metric=None, line=LineItem("B03", "TT99", "70"),
                                                  loc=dict(table_id="B03_TT99", col_label="B03_TT99")), None),
        }
        for name, (extra, why) in cases.items():
            with self.subTest(case=name):
                _, new, store, versions, meta = self.amended()
                self.append_in_amendment(store, new["70"], **extra)
                status, reasons, links = self.gate(self.decide(store, versions, meta, new["20"]))
                if why is None:
                    self.assertEqual((status, reasons), ("PASS", []))
                    self.assertIn([new["70"].version_id, versions["B01_25_110"].version_id], links)
                else:
                    self.assertEqual(status, "BLOCKED")
                    self.assertIn(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{self.AMEND[:12]}:{why}", reasons)

    def test_A46_04_direct_anchors_of_two_identities_in_one_document_fail_closed(self):
        _, new, store, versions, meta = self.amended()
        tt99 = replace(new["20"], canonical_metric=None, line=LineItem("B03", "TT99", "20"),
                       locator=replace(new["20"].locator, table_id="B03_TT99_20", col_label="B03_TT99_20"), relation="ORIGINAL",
                       relates_to=None)
        store.append(tt99)
        desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, store, FULL)
        h = replace(hypothesis(meta, versions), supporting_fact_ids=(versions["B02_FY25_20"].version_id, new["20"].version_id,
                                                                     tt99.version_id))
        rec = desk.decide(entity=meta["entity"], market=market(1000.0), decision_at=DECISION_AT, valid_until=VALID_UNTIL, fy=FY,
                          scope="CONSOLIDATED", hypothesis=h, code_identity="a46", log=False)
        self.assertEqual(rec["q06_gate"]["status"], "BLOCKED")
        self.assertIn(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{self.AMEND[:12]}:B03_ANCHOR_IDENTITY_CONFLICT", rec["q06_gate"]["reasons"])
        self.assertFalse(rec["qualified"])

    def test_A46_05_disabled_group_or_effective_cash_outside_the_cohort_is_never_a_pass(self):
        _, new, store, versions, meta = self.amended()
        status, reasons, links = self.gate(self.decide(store, versions, meta, new["20"], enabled=FULL - {"CROSS_STATEMENT"}))
        self.assertEqual((status, reasons), ("BLOCKED", [f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{self.AMEND[:12]}:LINK_NOT_EVALUATED"]))
        self.assertEqual(links, [[new["70"].version_id, versions["B01_25_110"].version_id]])
        rec, _, _, _, _ = self.amended(restate_b01_outside=True)
        self.assertIn(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{self.AMEND[:12]}:EFFECTIVE_B01_110_OUTSIDE_COHORT", rec["q06_gate"]["reasons"])
        self.assertEqual(rec["q06_gate"]["cross_report"]["links"], [])

    def test_A46_06_xreport_predicate_is_money_only_and_across_two_documents(self):
        f, cs = A43_SameDocCashLinkTests.fact, frozenset({"CROSS_STATEMENT"})
        fy, close = A43_SameDocCashLinkTests.FY_P, A43_SameDocCashLinkTests.CLOSE

        def ev(b03, b01):
            fr = {v.version_id: interp_from(v.version_id, v) for v in (b03, b01)}
            return evaluate(fr, cs, links=[(b03.version_id, b01.version_id)])[f"CASH_LINK_XREPORT@{b03.version_id}|{b01.version_id}"][0]
        self.assertIs(ev(f("B03", "70", fy, "95190"), f("B01", "110", close, "95190", docbytes="d")), True)
        self.assertIs(ev(f("B03", "70", fy, "95190"), f("B01", "110", close, "95290", docbytes="d")), False)
        for name, (b03, b01) in {
            "same_document": (f("B03", "70", fy, "95190"), f("B01", "110", close, "95190")),
            "both_money_per_share": (f("B03", "70", fy, "12500", dim="money_per_share", scale_exp=0),
                                     f("B01", "110", close, "12500", dim="money_per_share", scale_exp=0, docbytes="d")),
            "both_shares": (f("B03", "70", fy, "1000", dim="shares", currency=None, scale_exp=0),
                            f("B01", "110", close, "2000", dim="shares", currency=None, scale_exp=0, docbytes="d")),
            "money_vs_money_per_share": (f("B03", "70", fy, "95190"), f("B01", "110", close, "95190", dim="money_per_share",
                                                                      docbytes="d")),
        }.items():
            with self.subTest(case=name):
                self.assertIsNone(ev(b03, b01))


class Q06Time56Tests(unittest.TestCase):
    # ADR-0056 / Q06_TIME_US_1 (#148/8003297261). Expectations follow the public contract, not the running code.
    # Domains stay apart: history, direct and as-of use SYNTH_US_01; registry and atomic use SYNTH_REGISTRY_56.
    def test_56_clock(self):
        from datetime import datetime, timedelta, timezone
        from decision_support.q0607 import kernel
        cut = datetime(2026, 4, 16, 2, 0, tzinfo=timezone.utc)                       # 2026-04-16T09:00:00+07:00
        accepted = {"2026-04-16T09:00:00+07:00": 0, "2026-04-16T02:00:00Z": 0, "2026-04-16T02:00:00+00:00": 0,
                    "2026-04-15T23:00:00-03:00": 0, "2026-04-17T01:59:00+23:59": 0, "2026-04-15T02:01:00-23:59": 0,
                    "2026-04-16T09:00:00.0+07:00": 0, "2026-04-16T09:00:00.000000000+07:00": 0,
                    "2026-04-16T09:00:00.000001+07:00": 1, "2026-04-16T09:00:00.000001000+07:00": 1,
                    "2026-04-16T02:00:00.00000100Z": 1, "2026-04-16T08:59:59.999999+07:00": -1,
                    "2026-04-16T09:00:00.9999990+07:00": 999999}
        refused = {"2026-04-16T09:00:00.0000001+07:00": "PRECISION", "2026-04-16T09:00:00.000000001+07:00": "PRECISION",
                   "2026-04-16T09:00:00.000000999+07:00": "PRECISION", "2026-04-16T02:00:00.100000900Z": "PRECISION",
                   "0001-01-01T00:00:00.0000001+07:00": "PRECISION", "0001-01-01T00:00:00+07:00": "UTC_RANGE",
                   "9999-12-31T23:59:59-01:00": "UTC_RANGE", "2026-04-16 09:00:00+07:00": "FORMAT",
                   "2026-04-16T09:00:00-00:00": "FORMAT", "2026-04-16T09:00:00+24:00": "FORMAT",
                   "2026-04-16T09:00:60Z": "FORMAT", "2025-02-29T11:00:00Z": "FORMAT",
                   "2025-02-29T11:00:00.0000001Z": "FORMAT", "2026-04-16T02:00:00Z\n": "FORMAT",
                   "2026-04-16T09:00:00.0000000000+07:00": "FORMAT", "2026-04-16T09:00:00": "FORMAT",
                   "2026-04-16T09:00:00z": "FORMAT", "2026-04-16T09:00:00,5+07:00": "FORMAT", "": "FORMAT",
                   None: "FORMAT", 0: "FORMAT"}
        for reader in (ts, kernel._ts):
            for text, micro in accepted.items():
                got = reader(text)
                self.assertEqual((type(got), got.tzinfo, got), (datetime, timezone.utc, cut + timedelta(microseconds=micro)), text)
            self.assertEqual((reader("0001-01-01T00:00:00Z"), reader("9999-12-31T23:59:59.999999000Z")),
                             (datetime(1, 1, 1, tzinfo=timezone.utc), datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=timezone.utc)))
            for text, code in refused.items():
                with self.assertRaises(ValueError, msg=text) as caught:
                    reader(text)
                self.assertEqual((caught.exception.code, str(caught.exception).split(":")[0]), (code, code), text)
        self.assertEqual((ts.__name__, kernel._ts.__name__), ("ts", "_ts"))

    def test_56_history(self):
        fact = lambda value, available, recorded, parent=None: FactVersion(
            "SYNTHETIC", "SYNTH_US_01", LineItem("B02", "TEST", "01"), Period("2025-01-01", "2025-12-31", "FY"), "CONSOLIDATED",
            q(value, "money", "VND", 9), Locator("a" * 64, 1, "B02", "test", "01", "2025"),
            Times(available, available, available, recorded), "SYNTHETIC_US_01", "deterministic_tool",
            parent, "revision" if parent else None, relation="ORIGINAL")
        s = FactStore("SYNTHETIC")
        v1 = fact(120, "2026-05-31T16:59:58.000000Z", "2026-05-31T23:59:59.000000+07:00")
        v2 = fact(104, "2026-06-01T00:00:00.000110+07:00", "2026-05-31T17:00:00.000310Z", s.append(v1))
        v3 = fact(104, "2026-05-31T17:00:00.000400Z", "2026-06-01T00:00:00.000700+07:00", s.append(v2))
        s.append(v3)
        at699, at700 = "2026-06-01T00:00:00.000699+07:00", "2026-06-01T00:00:00.000700+07:00"
        self.assertEqual((len({v1.version_id, v2.version_id, v3.version_id}), v2.quantity.base(), v3.quantity.base()),
                         (3, Decimal(104000000000), Decimal(104000000000)))                    # two versions, one amount
        self.assertEqual([s.as_known_at(v1.key, x).version_id for x in (at699, at700, "2026-05-31T17:00:00.000700Z")],
                         [v2.version_id, v3.version_id, v3.version_id])
        self.assertEqual(([row["recorded_at"] for row in s.log], s.head_at(at700) == s.chain_head(), s.head_at(at699) == s.chain_head()),
                         ([v.times.recorded_at for v in (v1, v2, v3)], True, False))             # the log keeps the source text
        self.assertEqual((fact(104, at699, at700).version_id == fact(104, at699, "2026-05-31T17:00:00.000700Z").version_id,
                          ts(at700) == ts("2026-05-31T17:00:00.000700Z")), (False, True))
        log = list(s.log)
        for recorded in ("2026-05-31T17:00:00.000700Z", "2026-05-31T17:00:00.000699Z", "2026-05-31T17:00:00.0007001Z"):
            with self.assertRaises(ValueError, msg=recorded):                                   # equal, earlier, below a microsecond
                s.append(fact(104, "2026-05-31T17:00:00.000400Z", recorded, v3.version_id))
        self.assertEqual((s.log, len(s.versions)), (log, 3))
        v4 = fact(104, "2026-05-31T17:00:00.000400Z", "2026-05-31T17:00:00.000701Z", v3.version_id)
        s.append(v4)
        self.assertEqual([s.as_known_at(v1.key, x).version_id for x in (at700, "2026-05-31T17:00:00.000701Z")],
                         [v3.version_id, v4.version_id])

    def test_56_direct(self):
        from types import SimpleNamespace
        t, z, c, sub = ("2026-06-01T00:00:00+07:00", "2026-05-31T17:00:00Z", "2026-05-31T17:00:00.000001Z",
                        "2026-05-31T17:00:00.0000001Z")
        obs = lambda oid, available, recorded, relation="ORIGINAL", relates_to=None, entity="SYNTH_US_01": SimpleNamespace(
            oid=oid, available_at=available, recorded_at=recorded, relation=relation, relates_to=relates_to, authority="UNKNOWN",
            dim="money", currency="VND", econ_key=lambda: (entity, "money", "VND"), value_base=lambda: Decimal(104000000000))
        run = lambda item, target, backed=True: resolve_observations(
            [obs("v1", t, t), item], backed=lambda o: backed, target_of=lambda oid: target)
        view = lambda r: (r["status"], getattr(r["head"], "oid", None), r["reasons"])
        self.assertEqual(view(run(obs("v2", c, c, "RESTATEMENT", "v1"), obs("v1", t, t))), ("RESOLVED", "v2", []))
        self.assertEqual(view(run(obs("v2", c, c, "REPEAT", "v1"), obs("v1", t, t))), ("RESOLVED", "v1", []))
        self.assertEqual(view(run(obs("v2", z, c, "RESTATEMENT", "v1"), obs("v1", t, t))),
                         ("AMBIGUOUS", None, ["INVALID_RESTATEMENT_AUTHORITY_OR_ORDER:v2"]))    # same instant: order rule unchanged
        self.assertEqual(view(run(obs("v2", c, c, "REPEAT", "v1"), obs("v1", t, t, entity="SYNTH_OTHER"))),
                         ("AMBIGUOUS", None, ["RELATION_TARGET_KEY_MISMATCH:v2"]))
        self.assertEqual(view(run(obs("v2", c, c, "RESTATEMENT", "v1"), obs("v1", t, t), backed=False)),
                         ("AMBIGUOUS", None, ["RESTATEMENT_AUTHORITY_NOT_ATTESTED:v2"]))
        for relation in ("RESTATEMENT", "REPEAT"):
            for field in ("available_at", "recorded_at"):
                item, target = obs("v2", c, c, relation, "v1"), obs("v1", t, t)
                setattr(item, field, sub)
                with self.assertRaises(ValueError, msg=(relation, "observation", field)) as caught:
                    run(item, target)
                self.assertEqual(caught.exception.code, "PRECISION")
                item, target = obs("v2", c, c, relation, "v1"), obs("v1", t, t)
                setattr(target, field, sub)
                with self.assertRaises(ValueError, msg=(relation, "target", field)) as caught:
                    run(item, target)
                self.assertEqual(caught.exception.code, "PRECISION")
        with self.assertRaises(ValueError) as caught:                                           # read before the key is compared
            run(obs("v2", c, c, "REPEAT", "v1"), obs("v1", t, "bad", entity="SYNTH_OTHER"))
        self.assertEqual(caught.exception.code, "FORMAT")
        with self.assertRaises(ValueError) as caught:                                           # read before the authority is judged
            run(obs("v2", c, c, "RESTATEMENT", "v1"), obs("v1", sub, t), backed=False)
        self.assertEqual(caught.exception.code, "PRECISION")

    def test_56_registry(self):
        a, t, z, c = ("2026-05-14T10:59:59.999999+07:00", "2026-05-14T11:00:00+07:00", "2026-05-14T04:00:00Z",
                      "2026-05-14T11:00:00.000001+07:00")
        bad, doc = "2026-05-14T11:00:00.0000001+07:00", "a" * 64
        index = DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_R56")
        s = FactStore("SYNTHETIC")
        empty = (s.mapping, s.trust, s.acceptance, s.docmeta, s.artifact_registry)
        reads = [lambda r=r: r.snapshot(bad) for r in empty] + [
            lambda: s.registry_snapshot(bad), lambda: s.registry_snapshot(None),
            lambda: s.mapping.lookup("R56", "B02", "01", "2025-12-31", as_of=t, pending=bad),
            lambda: s.mapping._known(c, bad), lambda: s.trust.get("R56", as_of=bad), lambda: s.backed(doc, "UNKNOWN", bad),
            lambda: s.docmeta.cohort(doc, bad), lambda: s.head_at(bad), lambda: s.known_observations(bad)]
        for n, read in enumerate(reads):
            with self.assertRaises(ValueError, msg=n):                                          # refused although nothing is stored
                read()
        self.assertEqual((s.log, [r._rows for r in empty]), ([], [[], [], [], [], []]))
        snap = s.registry_snapshot(t)
        self.assertEqual((sorted(snap), snap == s.registry_snapshot(z), [s.backed(doc, x, t) for x in ("UNKNOWN", "ISSUER")],
                          s.mapping.lookup("R56", "B02", "01", "2025-12-31", as_of=t, pending=c)),
                         (["acceptance", "artifacts", "docmeta", "mapping", "trust"], True, [True, False], None))
        detached = DocMetaRegistry()
        writes = [lambda: detached.add(index, known_at=bad), lambda: detached.add(index, known_at="bad"),
                  lambda: s.docmeta.add(index, known_at=bad), lambda: s.trust.revoke("R56", "fixture", bad),
                  lambda: s.add_artifact(b"R56", recorded_at=bad),
                  lambda: AcceptanceRegistry().add(AcceptedChecker("b" * 64, "SYNTHETIC_R56", bad, "SYNTHETIC"), known_at=a),
                  lambda: s.acceptance.add(AcceptedChecker("b" * 64, "SYNTHETIC_R56", bad, "SYNTHETIC"), known_at=a)]
        for n, write in enumerate(writes):
            with self.assertRaises(ValueError, msg=n) as caught:
                write()
            self.assertEqual(caught.exception.code, "FORMAT" if n == 1 else "PRECISION", n)
        self.assertEqual((s.log, detached._rows, [r._rows for r in empty]), ([], [], [[], [], [], [], []]))
        s.docmeta.add(index, known_at=z)                                                        # equal to T: known at T, not before
        self.assertEqual(([len(s.docmeta._known(x)) for x in (a, t, c, None)], s.log[0]["recorded_at"], s.head_at(t) == s.chain_head(),
                          [s.backed(doc, "ISSUER", x) for x in (a, t)]), ([0, 1, 1, 1], z, True, [False, True]))
        vid = s.append(FactVersion("SYNTHETIC", "SYNTH_REGISTRY_56", LineItem("B02", "R56", "01"), Period("2025-01-01", "2025-12-31", "FY"),
                                   "CONSOLIDATED", q(104, "money", "VND", 9), Locator(doc, 1, "B02", "synthetic", "01", "2025"),
                                   Times(c, c, c, c), "SYNTHETIC_R56", "deterministic_tool", relation="ORIGINAL"))
        for read in (lambda: s.status(vid, at=bad), lambda: s.claims_not_counted(vid, at=bad)):
            with self.assertRaises(ValueError):                                                 # no event, no evidence: still refused
                read()
        self.assertEqual((s.status(vid)["VALUE_TOKEN"], s.claims_not_counted(vid), s.status(vid, at=c)["VALUE_TOKEN"], len(s.log)),
                         ("GAP_NL09_NOT_ACCEPTED", {}, "GAP_NL09_NOT_ACCEPTED", 2))

    def test_56_atomic(self):
        a, t, z, c = ("2026-05-14T10:59:59.999999+07:00", "2026-05-14T11:00:00+07:00", "2026-05-14T04:00:00Z",
                      "2026-05-14T11:00:00.000001+07:00")
        bad, doc = "2026-05-14T11:00:00.0000001+07:00", "a" * 64
        for mode in ("valid", "old_row", "second_row", "order", "duplicate", "other_owner"):
            m, tr, ac, d = MappingRegistry(), TrustRegistry(), AcceptanceRegistry(), DocMetaRegistry()
            m.add(MappingEntry("R56", "B02", "01", "SALES", "2025-01-01", None, doc, "SYNTHETIC_FIXTURE"), known_at=a)
            tr.add(TrustedVerifier("R56", "google", frozenset({"PAGE_REVIEW"}), "SYNTHETIC", "SYNTHETIC_R56"), known_at=t)
            ac.add(AcceptedChecker("b" * 64, "SYNTHETIC_R56", a, "SYNTHETIC"), known_at=a if mode == "order" else z)
            d.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_R56"), known_at=c)
            other = FactStore("SYNTHETIC", docmeta=d) if mode == "other_owner" else None
            if mode == "old_row":
                ac._rows[0]["known_at"] = bad                                                   # a historical row, set before the image
            if mode == "second_row":
                d.add(DocMeta("c" * 64, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_R56"), known_at=c)
                d._rows[1]["known_at"] = "not-an-instant"
            slots = dict(mapping=m, trust=tr, acceptance=ac, docmeta=tr if mode == "duplicate" else d)
            if mode == "valid":
                s = FactStore("SYNTHETIC", **slots)
                self.assertEqual(([[e["kind"], e["recorded_at"]] for e in s.log], [r._rows[0]["seq"] for r in (m, tr, ac, d)],
                                  all(r._store is s for r in (m, tr, ac, d))),
                                 ([["MAPPING", a], ["TRUST", t], ["ACCEPTANCE", z], ["DOCMETA", c]], [0, 1, 2, 3], True))
                continue
            before = copy.deepcopy([(r._rows, r._store is None) for r in (m, tr, ac, d)])
            with self.assertRaises(ValueError, msg=mode):
                FactStore("SYNTHETIC", **slots)
            self.assertEqual(([(r._rows, r._store is None) for r in (m, tr, ac, d)], other is None or [e["kind"] for e in other.log]),
                             (before, other is None or ["DOCMETA"]), mode)                     # no link, seq or log entry changed
            reuse = FactStore("SYNTHETIC", mapping=m)                                           # the valid registry is still usable
            self.assertEqual((reuse.mapping is m, m._store is reuse, len(reuse.log), m._rows[0]["seq"], reuse.log[0]["recorded_at"]),
                             (True, True, 1, 0, a), mode)
        s = FactStore("SYNTHETIC")
        vid = s.append(FactVersion("SYNTHETIC", "SYNTH_REGISTRY_56", LineItem("B02", "R56", "01"), Period("2025-01-01", "2025-12-31", "FY"),
                                   "CONSOLIDATED", q(104, "money", "VND", 9), Locator(doc, 1, "B02", "synthetic", "01", "2025"),
                                   Times(a, a, a, c), "SYNTHETIC_R56", "deterministic_tool", relation="ORIGINAL"))
        head = s.chain_head()
        writes = [lambda: s.add_artifact(b"late", recorded_at=t), lambda: s.add_artifact(b"sub", recorded_at=bad),
                  lambda: s.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_R56"), known_at=z),
                  lambda: s.add_event(VerificationEvent(vid, ("VALUE_TOKEN",), "PAGE_REVIEW", "google", doc, "PASS", bad, "R56")),
                  lambda: s.add_nl09(Nl09Evidence(vid, "b" * 64, False, None, "PASS", bad)),
                  lambda: s.add_nl09(Nl09Evidence(vid, "b" * 64, False, None, "PASS", t))]
        for n, write in enumerate(writes):
            with self.assertRaises(ValueError, msg=n):                                          # a single refused write logs nothing
                write()
        self.assertEqual((s.chain_head(), len(s.log), s.events, s.nl09, s.docmeta._rows, s.artifact_registry._rows),
                         (head, 1, [], [], [], []))
        s.add_nl09(Nl09Evidence(vid, "b" * 64, False, None, "PASS", c))                         # control: in order and in domain
        self.assertEqual((len(s.log), len(s.nl09), s.log[1]["recorded_at"]), (2, 1, c))

    def test_56_asof(self):
        a, t, z, c, sub = ("2026-05-31T16:59:58.000000Z", "2026-06-01T00:00:00+07:00", "2026-05-31T17:00:00Z",
                           "2026-05-31T17:00:00.000001Z", "2026-05-31T17:00:00.0000001Z")
        fact = lambda available, recorded: FactVersion(
            "SYNTHETIC", "SYNTH_US_01", LineItem("B02", "TEST", "01"), Period("2025-01-01", "2025-12-31", "FY"), "CONSOLIDATED",
            q(104, "money", "VND", 9), Locator("a" * 64, 1, "B02", "test", "01", "2025"),
            Times(available, available, available, recorded), "SYNTHETIC_US_01", "deterministic_tool", relation="ORIGINAL")
        for available, recorded, known, public in ((a, z, True, True), (a, c, False, True), (c, c, False, False)):
            s = FactStore("SYNTHETIC")
            v = fact(available, recorded)
            vid = s.append(v)
            head, (retro, label) = s.as_known_at(v.key, t), s.as_public_at(v.key, t)
            self.assertEqual((head.version_id if head else None, retro.version_id if retro else None, label,
                              vid in LineageIndex(s, t).lineage, vid in LineageIndex(s, t, require_recorded=False).lineage,
                              s.resolve(v.key, t)["status"], s.head_at(t) == s.chain_head(), s.as_known_at(v.key, c).version_id),
                             (vid if known else None, vid if public else None, "RETROSPECTIVE_NOT_DECISION_GRADE",
                              known, public, "RESOLVED" if known else "NONE", known, vid), (available, recorded))
            for read in (lambda: s.as_known_at(v.key, sub), lambda: s.as_public_at(v.key, sub), lambda: s.resolve(v.key, sub),
                         lambda: LineageIndex(s, sub), lambda: s.head_at(sub)):
                with self.assertRaises(ValueError, msg=(available, recorded)) as caught:        # both paths refuse the cut
                    read()
                self.assertEqual(caught.exception.code, "PRECISION")
        with self.assertRaises(ValueError):
            fact(a, sub)


class Q06RepeatCycle57Tests(unittest.TestCase):
    """ADR-0057. A cycle can contradict a head but cannot supply one."""
    cycle = "REPEAT_CYCLE"
    conflict = "CONFLICTING_UNRESOLVED_OBSERVATIONS"

    def test_current_revision_closes_then_reopens_cycle_without_rewriting_history(self):
        s = FactStore("SYNTHETIC")
        before, at, after = ("2026-04-15T03:00:00" + us + "Z" for us in ("", ".000001", ".000002"))
        a = FactVersion("SYNTHETIC", "SYNTH_CYCLE", LineItem("B03", "TT200", "02"), Period(*FY, "FY"),
                        "CONSOLIDATED", q("100", "money", "VND", 0), Locator(sha("A"), 1, "CUR", "row02", "02", "FY2025"),
                        Times(*([before] * 4)), "SYNTHETIC_A", "deterministic_tool", relation="ORIGINAL", authority="UNKNOWN")
        b = replace(a, locator=replace(a.locator, doc_sha256=sha("B")), source_doc_id="SYNTHETIC_B",
                    relation="REPEAT", relates_to=s.append(a))
        a1 = replace(a, relation="REPEAT", relates_to=s.append(b), supersedes=a.version_id,
                     revision_reason="SYNTHETIC_CORRECTION", times=replace(a.times, recorded_at=at))
        s.append(a1)
        blocked = dict(status="AMBIGUOUS", head=None, candidates=[], reasons=[self.cycle])
        self.assertEqual(s.resolve(a.key, at), blocked)
        prefix = s.head_at(at)
        a2 = replace(a, supersedes=a1.version_id, revision_reason="RESTORE", times=replace(a.times, recorded_at=after))
        s.append(a2)
        self.assertEqual(s.resolve(a.key, before)["head"], a)
        self.assertEqual(s.resolve(a.key, "2026-04-15T10:00:00.000001+07:00"), blocked)
        self.assertEqual(s.head_at(at), prefix)
        self.assertEqual(s.resolve(a.key, after)["head"], a2)

    @staticmethod
    def obs(oid, ref=None, value=100, *, correct=False):
        from types import SimpleNamespace
        return SimpleNamespace(oid=oid, relates_to=ref, value_base=lambda: value, econ_key=lambda: "key",
                               dim="money", currency="VND", authority="ISSUER",
                               relation="RESTATEMENT" if correct else "REPEAT" if ref else "ORIGINAL",
                               available_at=VALID_UNTIL if correct else DECISION_AT, recorded_at=VALID_UNTIL)

    def check(self, rows, head, candidates, reasons, *, denied=()):
        by_id = {o.oid: o for o in rows}
        expected = dict(status="RESOLVED" if head else "AMBIGUOUS" if rows else "NONE",
                        head=by_id.get(head), candidates=sorted(candidates), reasons=reasons)
        for seq in (rows, rows[::-1]):
            actual = resolve_observations(seq, backed=lambda o: o.oid not in denied, target_of=by_id.get)
            self.assertEqual(actual, expected)

    def test_empty_closed_and_independent_heads(self):
        o = self.obs
        self.check([], None, [], [])
        for n in (1, 2, 3, 7):
            ring = [o(str(i), str((i + 1) % n)) for i in range(n)]
            self.check(ring, None, [], [self.cycle])
            self.check(ring + [o("C")], "C", ["C"], [self.cycle])
            self.check(ring + [o("C", value=90)], None, ["C"], [self.cycle, self.conflict])

    def test_only_correction_of_member_can_retire_its_cycle(self):
        o = self.obs
        rows = [o("A", "B"), o("B", "A"), o("D", "B")]
        self.check(rows + [o("R", "D", 80, correct=True)], None, ["R"], [self.cycle, self.conflict])
        fixed = rows + [o("R", "A", 80, correct=True)]
        self.check(fixed, "R", ["R"], [self.cycle, "STALE_REPEAT_IGNORED:B"])
        self.check(fixed, None, ["R"], [self.cycle, "RESTATEMENT_AUTHORITY_NOT_ATTESTED:R", self.conflict],
                   denied={"R"})
        self.check(fixed + [o("S", "B", 90, correct=True)], None, ["R", "S"],
                   [self.cycle, "STALE_REPEAT_IGNORED:A", "STALE_REPEAT_IGNORED:B", "STALE_REPEAT_IGNORED:D",
                    self.conflict])

    def test_separate_cycles_even_at_same_value(self):
        o = self.obs
        first = [o("A", "B"), o("B", "A")]
        for value in (90, 100):
            rings = first + [o("X", "Y", value), o("Y", "X", value)]
            self.check(rings, None, [], [self.cycle] + ([self.conflict] if value != 100 else []))
            self.check(rings + [o("R", "A", 80, correct=True)], None, ["R"],
                       [self.cycle, "STALE_REPEAT_IGNORED:B", self.conflict])

    def test_mismatch_and_restatement_are_not_repeat_edges(self):
        o = self.obs
        self.check([o("A", "B", 101), o("B", "A")], None, ["A", "B"],
                   ["REPEAT_MISMATCH:A", "REPEAT_MISMATCH:B", self.conflict])
        self.check([o("A", "B"), o("B", "A", correct=True)], "B", ["B"], [])
        self.check([o("A"), o("B", "A"), o("C", value=90)], None, ["A", "C"], [self.conflict])

    def test_only_follow_checked_targets_in_this_frame(self):
        o = self.obs
        a, b, c = o("A", "B"), o("B", "old-A"), o("C", value=90)
        for frame, reasons in (([b, c], []), ([a, b, c], [self.cycle, self.conflict])):
            targets = {"old-A": a, "B": b}
            r = resolve_observations(frame, backed=lambda _: True, target_of=targets.pop)
            self.assertEqual(r["reasons"], reasons)
            self.assertEqual(r["candidates"], ["C"])
            self.assertIs(r["head"], None if reasons else c)
        a.recorded_at = "2026-04-15T03:00:00.0000001Z"
        with self.assertRaises(ValueError) as caught:
            resolve_observations([b, c], backed=lambda _: True, target_of=lambda _: a)
        self.assertEqual(caught.exception.code, "PRECISION")

    def test_long_branch_is_neither_a_head_nor_a_member(self):
        o = self.obs
        n = sys.getrecursionlimit() + 5
        branch = [o(str(i), str(i + 1)) for i in range(n)]
        ring = [o(str(n), "B"), o("B", str(n))]
        self.check(branch + ring + [o("R", "0", 80, correct=True)], None, ["R"], [self.cycle, self.conflict])


class Q07ReviewRightsTests(unittest.TestCase):
    checker = hashlib.sha256(b"review checker").hexdigest()
    before = "2027-04-30T23:59:59.999999Z"
    after = "2027-05-01T00:00:00.000001Z"

    def admit(self, w):
        w.store.acceptance.add(AcceptedChecker(self.checker, "SYNTHETIC_TEST", self.before, "SYNTHETIC"),
                               known_at=self.before)

    def reject(self, w, v, at=REVIEW_AT, result="FAIL"):
        w.store.add_nl09(Nl09Evidence(v.version_id, self.checker, False, None, result, at))

    def test_exact_cut_both_directions_and_independent_result(self):
        for gp, original in (("1.10", "SUPPORTED"), ("1.00", "REFUTED")):
            w = World(gp=gp)
            self.admit(w)
            f = w.h.falsifiers[0]
            v = w.store.as_known_at(f.key, REVIEW_AT)
            past = w.pm(self.before)
            self.reject(w, v)
            self.assertEqual(w.pm(self.before), past)
            self.assertEqual(past["evidence"]["PREDICTIONS"][f.id][1], original)
            for cut in (REVIEW_AT, self.after):
                pm = w.pm(cut)
                e = pm["evidence"]
                state = ("UNDETERMINED_EVIDENCE:CONTRADICTED:VALUE_TOKEN", None)
                self.assertEqual(evaluate_falsifier(f, w.store, cut), state)
                self.assertEqual(e["PREDICTIONS"][f.id][1:], state)
                self.assertEqual(e["PREDICTIONS"]["F_OUT_NP"][1], "SUPPORTED")
                self.assertNotIn(v.version_id, json.dumps(pm))
                self.assertEqual(e["RECORD_AUTHENTICITY"]["replay"], "VERIFIED")
                self.assertGreater(Decimal(e["NET_PAPER_RETURN_AFTER_COST"]), 0)
                self.assertFalse(pm["confirmation_eligible"] or pm["diagnostic_consistency"]["value"])
                self.assertNotIn("MECHANISM_PREDICTION_REFUTED", pm["labels"])

    def test_conflict_affects_assumption_and_validity_not_mechanism(self):
        w = World(validity="1", rev="0.95")
        v = w.store.as_known_at(w.h.assumptions[0].realized_key, REVIEW_AT)
        self.reject(w, v, self.before)
        self.admit(w)
        # Same-time registry admission is visible at that instant under Q06.
        self.reject(w, v, result="PASS")
        pm = w.pm()
        e = pm["evidence"]
        self.assertIn("CONFLICTED", e["PREDICTIONS"]["F_VALID_REV"][1])
        self.assertEqual(e["PREDICTIONS"]["F_MECH_GP"][1], "SUPPORTED")
        self.assertNotIn("ASSUMPTION_OUTSIDE_RANGE", e)
        self.assertNotIn("THESIS_VALIDITY_REFUTED", pm["labels"])
        self.assertTrue(any(x.startswith("EVIDENCE_WITHHELD:ASSUMPTION:") for x in pm["labels"]))

    def test_unaccepted_fail_is_not_a_veto_and_new_id_inherits_nothing(self):
        w = World()
        f = w.h.falsifiers[1]
        v = w.store.as_known_at(f.key, REVIEW_AT)
        self.reject(w, v, "2027-04-29T00:00:00Z")
        self.admit(w)
        self.assertTrue(w.pm()["consistent_with_predictions"])
        self.reject(w, v)
        self.assertFalse(w.pm()["grading_eligible"])
        revised = replace(v, supersedes=v.version_id, revision_reason="RELOAD",
                          times=replace(v.times, recorded_at=self.after))
        w.store.append(revised)
        self.assertIsNone(evaluate_falsifier(f, w.store, REVIEW_AT)[1])
        self.assertEqual(evaluate_falsifier(f, w.store, self.after), ("LATE_SUPPORTED", revised.version_id))

    def test_locked_and_replacement_are_checked_before_even_equal_values(self):
        for old in (False, True):
            w = World()
            self.admit(w)
            a = w.versions["B03_FY25_20"]
            b = replace(a, supersedes=a.version_id, revision_reason="RELOAD",
                        times=replace(a.times, recorded_at=self.before))
            w.store.append(b)
            self.reject(w, a if old else b)
            pm = w.pm()
            self.assertFalse(pm["consistent_with_predictions"])
            self.assertNotIn("RESTATED_AFTER_DECISION", pm["labels"])
            role = "LOCKED_INPUT" if old else "CURRENT_INPUT"
            self.assertTrue(any(x.startswith("EVIDENCE_WITHHELD:" + role) for x in pm["labels"]))
            self.assertTrue(all(v[1] == "SUPPORTED" for v in pm["evidence"]["PREDICTIONS"].values()))

    def test_all_dimensions_reported_on_same_observation(self):
        w = World()
        f = w.h.falsifiers[1]
        v = w.store.as_known_at(f.key, REVIEW_AT)
        for dim, verdict in (("SIGN", "FAIL"), ("PERIOD", "PASS"), ("PERIOD", "FAIL")):
            art = w.store.add_artifact((dim + verdict).encode(), recorded_at=REVIEW_AT,
                                       binding=bind(v, (dim,), verdict))
            w.store.add_event(VerificationEvent(v.version_id, (dim,), "INDEPENDENT_REEXTRACT", "openai", art,
                                                verdict, REVIEW_AT, verifier_id=VERIFIER))
        pm = w.pm()
        row = next(i for i, e in enumerate(w.store.log) if e["id"] == v.version_id)
        warning, = [x for x in pm["labels"] if "F_OUT_NP" in x]
        for note in ("CONTRADICTED:SIGN", "CONFLICTED:PERIOD", f"Q06_LOG_INDEX={row}"):
            self.assertIn(note, warning)
        self.assertNotIn(v.version_id, json.dumps(pm))
        self.assertIsNone(evaluate_falsifier(f, w.store, REVIEW_AT)[1])
        self.assertFalse(pm["consistent_with_predictions"])

    def test_revocation_is_loss_not_contradiction(self):
        w = World()
        w.store.trust.revoke(VERIFIER, "SYNTHETIC_WITHDRAWAL", known_at=REVIEW_AT)
        self.assertTrue(w.pm(self.before)["grading_eligible"])
        pm = w.pm()
        self.assertTrue(any("VERIFICATION_LOST" in x for x in pm["labels"]))
        self.assertNotIn("CONTRADICTED", str(pm["labels"]))
        self.assertFalse(pm["grading_eligible"])

    def test_publication_is_separate_from_local_recording(self):
        w = World(restate=lambda w: restatement(w, available="2026-04-01T10:00:00+07:00",
                  recorded="2026-05-01T11:05:00+07:00", tag="CORRECTION"))
        pm = w.pm()
        self.assertIn("PUBLIC_BUT_NOT_RECORDED_AT_DECISION", pm["labels"])
        self.assertIn("RESTATED_AFTER_DECISION", pm["labels"])
        self.assertFalse(pm["evidence"]["COUNTERFACTUAL_CORRECTED_DATA_HINDSIGHT"]["grades_decision"])

    def test_history_clone_divergent_tail_incomplete_and_changed_during_read(self):
        w = World()
        def run(s, hook=None):
            return postmortem(record=w.record, hypothesis=w.h, store=s, review_at=REVIEW_AT, outcome=w.outcome,
                              replay_desk=w.desk, retained_log=w.log, historical_replay=hook)
        s = copy.deepcopy(w.store)
        self.assertEqual(run(s), run(w.store))
        v = s.as_known_at(w.h.falsifiers[0].key, REVIEW_AT)
        def change():
            s.add_nl09(Nl09Evidence(v.version_id, self.checker, False, None, "FAIL", REVIEW_AT))
            return True
        for expected, hook in (("HISTORY_CHANGED_DURING_REVIEW", change), ("REVIEW_HISTORY_MISMATCH", None),
                               ("LOCKED_VERSION_MISSING", None)):
            if expected == "LOCKED_VERSION_MISSING":
                del s.versions[w.record["fact_version_ids"][0]]
            pm = run(s, hook)
            self.assertIn("REVIEW_WITHHELD:" + expected, pm["labels"])
            self.assertEqual(pm["evidence"]["PREDICTIONS"], {})
            self.assertFalse(pm["grading_eligible"] or pm["consistent_with_predictions"])


    def _review_against(self, w, other, at=REVIEW_AT, hook=None):
        return postmortem(record=w.record, hypothesis=w.h, store=other, review_at=at, outcome=w.outcome,
                          replay_desk=w.desk, retained_log=w.log, historical_replay=hook)

    def _assert_history_veto(self, pm, reason):
        self.assertEqual(pm["evidence"]["RECORD_AUTHENTICITY"]["replay"], "VERIFIED")
        self.assertIn("REVIEW_WITHHELD:" + reason, pm["labels"])
        self.assertEqual(pm["evidence"]["PREDICTIONS"], {})
        self.assertFalse(pm["grading_eligible"] or pm["consistent_with_predictions"])

    def test_review_binding_differs_despite_identical_artifact_bytes_and_event(self):
        w = World()
        v = w.store.as_known_at(w.h.falsifiers[0].key, REVIEW_AT)
        binding = bind(v, ("SIGN",), "FAIL")
        missing, changed = copy.deepcopy(w.store), copy.deepcopy(w.store)
        for store, b in ((w.store, binding), (missing, None), (changed, replace(binding, outcome="PASS"))):
            art = store.add_artifact(b"same bytes", recorded_at=REVIEW_AT, binding=b)
            store.add_event(VerificationEvent(v.version_id, ("SIGN",), "INDEPENDENT_REEXTRACT", "openai",
                                              art, "FAIL", REVIEW_AT, verifier_id=VERIFIER))
        self.assertEqual(w.store.status(v.version_id, at=REVIEW_AT)["SIGN"], "CONTRADICTED")
        direct = self._review_against(w, w.store)
        self.assertEqual(self._review_against(w, copy.deepcopy(w.store)), direct)
        self.assertIn("CONTRADICTED:SIGN", str(direct["labels"]))
        for branch in (missing, changed):
            self.assertEqual(w.store.log, branch.log)
            self.assertEqual(w.store.registry_snapshot(REVIEW_AT), branch.registry_snapshot(REVIEW_AT))
            self.assertTrue(self._review_against(w, branch, self.before)["grading_eligible"])
            self._assert_history_veto(self._review_against(w, branch), "REVIEW_HISTORY_MISMATCH")

    def test_decision_binding_differs_even_if_later_revocation_equalizes_status(self):
        w = World()
        other, versions, _ = fresh_store()
        at = "2026-04-01T00:00:00+00:00"
        for name in ("B03_FY25_20", "B03_FY25_30", "B03_FY25_40"):
            vid = versions[name].version_id
            art = other.add_artifact(b"synthetic independent re-extraction of " + vid.encode(), recorded_at=at)
            other.add_event(VerificationEvent(vid, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai",
                                               art, "PASS", at, verifier_id=VERIFIER))
        for row in w.store.log[len(other.log):]:
            other.append(w.store.versions[row["id"]])
        for store in (w.store, other):
            store.trust.revoke(VERIFIER, "SYNTHETIC_WITHDRAWAL", known_at=REVIEW_AT)
        self.assertEqual(w.store.log, other.log)
        self.assertNotEqual(w.store.status(vid, at=DECISION_AT), other.status(vid, at=DECISION_AT))
        self.assertEqual(w.store.status(vid, at=REVIEW_AT), other.status(vid, at=REVIEW_AT))
        self._assert_history_veto(self._review_against(w, other), "DECISION_HISTORY_MISMATCH")

    def test_artifact_divergence_during_review_vetoes_dependent_results(self):
        w = World()
        other = copy.deepcopy(w.store)
        v = w.versions["B03_FY25_20"]

        def change():
            w.store.add_artifact(b"later", recorded_at=REVIEW_AT, binding=bind(v))
            other.add_artifact(b"later", recorded_at=REVIEW_AT)
            return True

        self._assert_history_veto(self._review_against(w, other, hook=change), "HISTORY_CHANGED_DURING_REVIEW")

    def test_ambiguous_locked_ids_are_disclosed_individually_only_when_permitted(self):
        def mix(w):
            at = "2026-08-01T11:05:00+07:00"
            restatement(w, available=at, recorded=at, tag="UNATTESTED", attest=False)
            if two_keys:
                v = w.versions["B03_FY25_30"]
                w.store.append(replace(v, quantity=replace(v.quantity, value=v.quantity.value / 2),
                                       source_doc_id="SYNTHETIC_OTHER", relation="UNCLASSIFIED",
                                       locator=replace(v.locator, doc_sha256=hashlib.sha256(b"OTHER").hexdigest()),
                                       times=Times(at, at, at, at)))

        for two_keys in (False, True):
            for conflict in (False, True):
                w = World(restate=mix)
                self.admit(w)
                a, b = w.versions["B03_FY25_20"], w.versions["B03_FY25_30"]
                if conflict:
                    self.reject(w, a, result="PASS")
                self.reject(w, a)
                key = "DATA_AMBIGUOUS_AT_REVIEW"
                self.assertIn(a.version_id, w.pm(self.before)["evidence"][key])
                pm = w.pm()
                self.assertIn(key, pm["labels"])
                self.assertIn("CONFLICTED" if conflict else "CONTRADICTED", str(pm["labels"]))
                self.assertNotIn(a.version_id, json.dumps(pm))
                self.assertEqual(pm["evidence"].get(key, []), [b.version_id] if two_keys else [])
                self.assertFalse(pm["grading_eligible"] or pm["consistent_with_predictions"])
                for fid in ("F_MECH_GP", "F_OUT_NP"):
                    self.assertEqual(pm["evidence"]["PREDICTIONS"][fid][1], "SUPPORTED")

class G2_HistoryCutTests(unittest.TestCase):
    """G2 (ADR-0069): mốc lịch sử Q06 của đường lịch phải thu. Mốc là VỊ TRÍ trong nhật ký, không phải giờ."""

    def test_G2_tien_to_dung_lai_dung_tung_dong(self):
        store = World().store
        for count in {0, 1, 2, len(store.log) // 3, len(store.log) // 2, len(store.log) - 1, len(store.log)}:
            self.assertEqual(prefix(store, count).log, store.log[:count], count)

    def test_G2_moc_khoa_khong_doi_khi_so_dai_them_va_bat_moi_cho_sua(self):
        w = World(publish=False)
        cut, snapshot = cut_at(w.store, DECISION_AT)
        self.assertEqual([cut["count"], cut["chain"]], [len(snapshot.log), snapshot.chain_head()])
        w.store.add_artifact(b"SYNTH_LATE", recorded_at=DECISION_AT)              # cùng giờ nhưng ghi sau
        again, why = read_cut(w.store, cut)
        self.assertEqual([why, again.log], [None, snapshot.log])
        self.assertEqual(cut_at(w.store, DECISION_AT)[0]["count"], cut["count"] + 1)
        self.assertEqual(read_cut(w.store, {**cut, "view_sha256": "0" * 64}), (None, "SNAPSHOT"))
        for bad in ({**cut, "count": cut["count"] + 1}, {**cut, "count": cut["count"] - 1}, {**cut, "count": True}, {**cut, "count": -1},
                    {**cut, "count": 10 ** 9}, {**cut, "chain": "0" * 64}, {**cut, "at": "2020-01-01T00:00:00+00:00"}, {**cut, "at": 5},
                    {**cut, "note": "x"}, {k: v for k, v in cut.items() if k != "at"}, None, [], "cut"):
            self.assertEqual(read_cut(w.store, bad), (None, "PREFIX"), bad)

    def test_G2_dau_mo_dun_phu_du_duong_quyet_dinh(self):
        pins = paper_module.module_pins()
        self.assertEqual(len(pins), 26)
        self.assertEqual({n.rsplit("/", 1)[1]: d for n, d in pins.items() if "/q0607/" in n}, running_code_pins())
        self.assertEqual(pins, {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in pins})

    def test_G2_duong_cu_khong_them_truong_va_log_false_khong_ghi(self):
        w = World()
        record = w.record
        self.assertEqual(record["schema"], "Q07_PAPER_DECISION_v3")
        self.assertEqual(set(record) & {"q07", "audit", "route", "decision_cut", "module_pins", "schedule_context"}, set())
        self.assertNotIn("receivable_schedule", record["card"])
        before = len(w.desk.record_log.entries)
        self.assertEqual(w.desk.replay_from_record(record, w.h)[0], "VERIFIED")
        self.assertEqual(len(w.desk.record_log.entries), before)


if __name__ == "__main__":
    unittest.main()
