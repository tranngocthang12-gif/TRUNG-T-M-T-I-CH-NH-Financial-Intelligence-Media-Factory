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
from decision_support.q0607.postmortem import postmortem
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


if __name__ == "__main__":
    unittest.main()


# ============================================================ Part SR1: Q06 SR1 (ADR-0042) B03 method quarantine slot
# APPENDED to the frozen V3 suite: nothing above this line changed. CI runs this file with pytest, which collects the
# SR1 classes below; a direct `python tests/test_q0607_v3.py` run stops at the unittest.main() above (append-only).
# Writer-side tests: native constructors and repository fixtures only; not the locked public suite, not a grade.
import ast
import dataclasses
import inspect

from decision_support import q08q10_slice as sr1_q8
from decision_support.q0607 import ablation as sr1_ablation
from decision_support.q0607 import constraints as sr1_constraints
from decision_support.q0607.constraints import Interp, ReaderNotAdopted
from decision_support.q0607.paper import derive_inputs
from decision_support.q0607.registry import entry_payload
from decision_support.q0607.synth import MAPPING_KNOWN_AT, fixture_mapping

SR1_METHODS = ("CF_INDIRECT", "CF_DIRECT")
SR1_PREFIX = "METHOD_BEARING_B03_READER_NOT_ADOPTED:"
SR1_REVIEWER = "SYNTH_MEANING_REVIEWER"
SR1_LATER = "2027-05-01T00:00:00+00:00"
# Legacy (presentation omitted) wire of the V3 fixture, measured on base 6efd3c05 before SR1. It must not move.
SR1_LEGACY = {
    "fixture_version_ids_sha256": "b52511b5a24e1299c9b487a5fa1f8c25b9012202834b78c6c93733919dfe2990",
    "fixture_chain_head": "fb90b9fd4ef76ef6d8c43d17cba7e45631e7f47eaaaa0a58ce86de569b047bc6",
    "fixture_registry_snapshot_sha256": "2217b9c2f81761324d806dc12f1e1ffd888ef0b77851110a6c7801d8b606e930",
    "fixture_log_sha256": "696f85ae997e4feae322e27234e7d40294f718a267066a1ea5c6b8d015a19df5",
    "legacy_constraints_sha256": "f9690eb16efe7c3625efd9bc76bd44100c4fb6d4fc423f0aaa23bdec9f5a974a",
    "q07_record_norm_sha256": "a23b5731716364b69263025bf9573209e87e61b575a9ac143e76c35adf64ceaf",
    "q08_card_norm_sha256": "ea042d2e5846aa5df3293b6c2e1dea926c18f3657f80eca70975a160dbda8bc5",
}
# The four approved SR1 modules as pinned before SR1: a record or card locked on them is historical.
SR1_HISTORICAL_PINS = {
    "constraints.py": "63b78940c1b3b7fdc81936359997288ed03baa693e59c8e014ceea4ef3e4ebeb",
    "facts_v2.py": "b232f084ba24b6c745c444b339efab224e2b32bc5d952da66c125d12206febfb",
    "paper.py": "e78d3c290c6fa194307fd70343dbc07f3aaa481bb3a498b9435cd013937c7690",
    "registry.py": "d949b0a5b741f092b89db76084c189a1d22493650a540254b8503e5feece1601",
}


def _sr1_h(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _sr1_text(p, row):
    """Hash of the synthetic reviewed meaning text of one method line (fixture; not an official form text)."""
    return hashlib.sha256(f"SYNTHETIC B03 {p} row {row}: reviewed fixture meaning, not an official form text".encode()).hexdigest()


def _sr1_entry(p="CF_INDIRECT", row="20", *, canonical=None, window=("2015-01-01", None), regime="TT200", dim="money",
               text=None, status="SYNTHETIC_FIXTURE", reviewed_by=SR1_REVIEWER):
    return MappingEntry(regime, "B03", row, canonical or f"SYN.B03.{p}.{row}", window[0], window[1],
                        text or _sr1_text(p, row), status, reviewed_by=reviewed_by, dim=dim, presentation=p)


def _sr1_mapping(*methods):
    reg = fixture_mapping()                                   # the legacy fixture rows, unchanged
    for p in methods:
        for row in ("20", "30", "40", "50", "60", "70"):
            reg.add(_sr1_entry(p, row), known_at=MAPPING_KNOWN_AT)
    return reg


def _sr1_method(v, p, *, mapped=True):
    """The same synthetic B03 line declaring method p (native LineItem), mapped to its own reviewed metric."""
    return replace(v, line=LineItem(v.line.statement, v.line.form_version, v.line.row_code, p),
                   canonical_metric=f"SYN.B03.{p}.{v.line.row_code}" if mapped else None)


def _sr1_store(p="CF_INDIRECT", *, mapped=True, seed=SEED):
    """The V3 issuer fixture whose B03 filing declares method p (every other statement stays legacy)."""
    versions, meta = issuer(seed)
    versions = {n: _sr1_method(v, p, mapped=mapped) if v.line.statement == "B03" else v for n, v in versions.items()}
    store = FactStore("SYNTHETIC", mapping=_sr1_mapping(p) if mapped else meta["mapping"], trust=trust())
    populate(store, versions, meta["docmeta"], meta["docmeta_known_at"])
    return store, versions, meta


def _sr1_state(store):
    """Everything a refused write must leave untouched."""
    return (copy.deepcopy(store.log), dict(store.versions), dict(store.heads), dict(store.doc_ids), store.chain_head(),
            list(store.mapping.entries))


def _sr1_frame(store, at=DECISION_AT, keep=lambda v: True):
    """Test-side diagnostic frame. The only opt-in (presentation_aware=True) is here, never in product code."""
    return {v.version_id: interp_from(v.version_id, v, presentation_aware=True)
            for v in store.known_observations(at) if keep(v)}


def _sr1_event(store, v, result, at="2026-04-01T00:00:00+00:00"):
    art = store.add_artifact(f"synthetic {result} re-extraction of {v.version_id}".encode(), recorded_at=at,
                             binding=bind(v, outcome=result))
    store.add_event(VerificationEvent(v.version_id, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai", art, result, at,
                                      verifier_id=VERIFIER))


def _sr1_later(v, doc_tag, **kw):
    """v observed again in a later synthetic document (an FY2026 report, e.g. its comparative column)."""
    return replace(v, locator=replace(v.locator, doc_sha256=hashlib.sha256(doc_tag.encode()).hexdigest(), table_id="B03_PRIOR"),
                   source_doc_id=f"SYNTHETIC_{doc_tag}",
                   times=Times("2027-03-28T09:00:00+07:00", "2027-03-30T08:00:00+07:00", "2027-03-30T10:00:00+07:00",
                               "2027-03-30T10:05:00+07:00"), **kw)


def _sr1_corrected(v, recorded, **kw):
    """An extraction correction of v (supersedes it; same economic key and document)."""
    return replace(v, rounding=Rounding("EXACT", 0), times=Times(v.times.published_at, v.times.available_at, recorded, recorded),
                   supersedes=v.version_id, revision_reason="SR1 synthetic extraction correction", **kw)


def _sr1_named(out, names, p=None):
    """Constraint results with fact ids replaced by fixture names (and a declared method removed from group anchors)."""
    def n(s):
        for fid, name in names.items():
            s = s.replace(fid, name)
        return s if p is None else s.replace(f", 'money', '{p}')", ")")
    return {n(c): (ok, tuple(names.get(f, f) for f in ids)) for c, (ok, ids) in out.items()}


class SR1_AbiAndWireTests(unittest.TestCase):
    def test_SR1_01_abi_last_optional_field_exact_enum(self):
        for cls in (LineItem, Interp, MappingEntry):
            last = dataclasses.fields(cls)[-1]
            self.assertEqual((last.name, last.default), ("presentation", None), cls.__name__)
        self.assertIsNone(LineItem("B03", "TT200", "20").presentation)        # positional legacy construction
        for p in SR1_METHODS:
            self.assertEqual(LineItem("B03", "TT200", "20", p).presentation, p)
            self.assertEqual(_sr1_entry(p).presentation, p)

        class Str(str):
            pass
        for p in ("", "cf_direct", "CF_DIRECT ", "INDIRECT", "DIRECT", True, False, 0, 1, b"CF_DIRECT", Str("CF_DIRECT")):
            with self.subTest(presentation=p):
                with self.assertRaisesRegex(ValueError, "^B03_PRESENTATION_INVALID"):
                    LineItem("B03", "TT200", "20", p)
                with self.assertRaisesRegex(ValueError, "^B03_PRESENTATION_INVALID"):
                    _sr1_entry(p)
        for st in ("B01", "B02", "NOTE_SHARES"):
            with self.subTest(statement=st):
                with self.assertRaisesRegex(ValueError, "^B03_PRESENTATION_INVALID"):
                    LineItem(st, "TT200", "110", "CF_DIRECT")
                with self.assertRaisesRegex(ValueError, "^B03_PRESENTATION_INVALID"):
                    MappingEntry("TT200", st, "110", "SYN.X", "2015-01-01", None, FIXTURE_TEXT_SHA, "SYNTHETIC_FIXTURE",
                                 presentation="CF_DIRECT")
        _, versions, _ = fresh_store()
        cash, cfo = interp_from("b01", versions["B01_25_110"]), interp_from("b03", versions["B03_FY25_20"])
        with self.assertRaisesRegex(ValueError, "^B03_PRESENTATION_INVALID"):
            replace(cash, presentation="CF_DIRECT")                           # B01 never carries a method
        with self.assertRaisesRegex(ValueError, "^B03_PRESENTATION_INVALID"):
            replace(cfo, presentation="CF_OTHER")
        self.assertEqual(replace(cfo, presentation="CF_DIRECT").presentation, "CF_DIRECT")

    def test_SR1_02_real_fact_may_not_declare_a_method(self):
        base = mk(line=LineItem("B03", "TT200", "20"), namespace="REAL", entity="REAL_A", source_doc_id="REAL_D1")
        self.assertIsNone(base.line.presentation)                             # legacy REAL fact still constructs
        for p in SR1_METHODS:
            with self.subTest(p=p), self.assertRaisesRegex(ValueError, "^B03_METHOD_REAL_NOT_AUTHORIZED"):
                replace(base, line=LineItem("B03", "TT200", "20", p))

    def test_SR1_03_legacy_ids_chain_snapshot_log_and_constraints_unchanged(self):
        store, versions, meta = fresh_store()
        frame = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(DECISION_AT)}
        out = evaluate(frame, FULL, lineage=LineageIndex(store, DECISION_AT))
        got = {"fixture_version_ids_sha256": hashlib.sha256(json.dumps(sorted(v.version_id for v in versions.values())).encode()).hexdigest(),
               "fixture_chain_head": store.chain_head(),
               "fixture_registry_snapshot_sha256": _sr1_h(store.registry_snapshot(DECISION_AT)),
               "fixture_log_sha256": _sr1_h(store.log),
               "legacy_constraints_sha256": _sr1_h(sorted(out.items()))}
        self.assertEqual(got, {k: SR1_LEGACY[k] for k in got})
        self.assertEqual(out, evaluate(frame, FULL, lineage=LineageIndex(store, DECISION_AT), required_constraints=()))
        self.assertEqual({len(v.key) for v in versions.values()}, {9})
        v = versions["B03_FY25_20"]
        self.assertIn("presentation", asdict(v.line))                         # raw asdict is not the canonical wire
        self.assertNotEqual(v.version_id, sha(asdict(v)))
        payload = asdict(v)
        del payload["line"]["presentation"]
        self.assertEqual(v.version_id, sha(payload))

    def test_SR1_04_method_key_lineage_and_version_payload(self):
        legacy = replace(fresh_store()[1]["B03_FY25_20"], canonical_metric=None)
        ids = {legacy.version_id}
        for p in SR1_METHODS:
            v = _sr1_method(legacy, p, mapped=False)
            with self.subTest(p=p):
                self.assertEqual(v.key, legacy.key + (p,))                    # legacy nine in place, method tenth
                self.assertEqual(v.lineage, v.key + (v.locator.doc_sha256,))
                self.assertEqual(asdict(v)["line"]["presentation"], p)
                self.assertEqual(v.version_id, sha(asdict(v)))                # declared: exact string kept in payload
                ids.add(v.version_id)
        self.assertEqual(len(ids), 3)

    def test_SR1_05_registry_payload_log_id_and_snapshot(self):
        e = _sr1_entry("CF_DIRECT")
        legacy = replace(e, presentation=None)
        self.assertEqual(entry_payload(e), asdict(e))
        self.assertEqual(entry_payload(legacy), {k: x for k, x in asdict(legacy).items() if k != "presentation"})
        reg = MappingRegistry()
        s = FactStore("SYNTHETIC", mapping=reg)
        reg.add(legacy, known_at=MAPPING_KNOWN_AT)
        self.assertEqual(s.log[-1]["id"], sha(entry_payload(legacy)))
        self.assertEqual(reg.snapshot(None), sha([sha(entry_payload(legacy))]))
        reg.add(e, known_at=MAPPING_KNOWN_AT)                                  # legacy and method entries never compared
        self.assertEqual(s.log[-1]["id"], sha(asdict(e)))
        self.assertNotEqual(sha(asdict(e)), sha(entry_payload(legacy)))
        self.assertEqual(reg.snapshot(None), sha(sorted([sha(entry_payload(legacy)), sha(asdict(e))])))


class SR1_AppendTests(unittest.TestCase):
    def test_SR1_06_one_b03_profile_per_store_either_order(self):
        store, versions, _ = fresh_store()                                    # legacy B03 profile
        cfo = versions["B03_FY25_20"]
        refused = {"same_filing": replace(_sr1_method(cfo, "CF_INDIRECT", mapped=False), locator=replace(cfo.locator, page=2)),
                   "other_filing": _sr1_later(_sr1_method(cfo, "CF_INDIRECT", mapped=False), "SR1_FY2026"),
                   "unbacked_metric": _sr1_later(_sr1_method(cfo, "CF_DIRECT"), "SR1_FY2026")}
        for name, x in refused.items():
            with self.subTest(order="legacy_then_method", case=name):
                before = _sr1_state(store)
                with self.assertRaisesRegex(ValueError, "^B03_PROFILE_MIXTURE"):
                    store.append(x)                                           # profile first: before cohort/mapping
                self.assertEqual(_sr1_state(store), before)
        mstore, mversions, _ = _sr1_store("CF_DIRECT")                        # method-bearing B03 profile
        for name, x in {"same_filing": replace(cfo, locator=replace(cfo.locator, page=2), canonical_metric=None),
                        "other_filing": _sr1_later(replace(cfo, canonical_metric=None), "SR1_FY2026")}.items():
            with self.subTest(order="method_then_legacy", case=name):
                before = _sr1_state(mstore)
                with self.assertRaisesRegex(ValueError, "^B03_PROFILE_MIXTURE"):
                    mstore.append(x)
                self.assertEqual(_sr1_state(mstore), before)
        other = _sr1_later(_sr1_method(cfo, "CF_INDIRECT", mapped=False), "SR1_FY2026")
        mstore.append(other)                                                  # another filing may declare another method
        self.assertEqual((mversions["B03_FY25_20"].key[-1], other.key[-1]), ("CF_DIRECT", "CF_INDIRECT"))
        self.assertTrue(all(len(v.key) == 9 for v in mversions.values() if v.line.statement != "B03"))

    def test_SR1_07_one_method_per_filing(self):
        store, versions, _ = _sr1_store("CF_INDIRECT")
        cfo = versions["B03_FY25_20"]
        prior = Period("2024-01-01", "2024-12-31", "FY")                      # comparative column of the same filing
        later = Times(cfo.times.published_at, cfo.times.available_at, "2026-05-01T00:00:00+00:00", "2026-05-01T00:00:00+00:00")
        col = lambda p, **kw: replace(_sr1_method(cfo, p, mapped=False), period=prior, relation="UNCLASSIFIED", times=later,
                                      locator=replace(cfo.locator, table_id="B03_PRIOR"), **kw)
        for name, x in {"comparative_column": col("CF_DIRECT"),
                        "unbacked_metric_after_cohort": replace(col("CF_DIRECT"), canonical_metric="SYN.B03.CF_DIRECT.20"),
                        "same_row_after_cohort": replace(cfo, line=LineItem("B03", "TT200", "20", "CF_DIRECT"),
                                                         canonical_metric=None)}.items():
            with self.subTest(case=name):
                before = _sr1_state(store)
                with self.assertRaisesRegex(ValueError, "^B03_COHORT_METHOD_MISMATCH"):
                    store.append(x)
                self.assertEqual(_sr1_state(store), before)
        store.append(col("CF_INDIRECT"))                                     # same method, other period: accepted
        separate = replace(_sr1_method(cfo, "CF_DIRECT", mapped=False), scope="SEPARATE", times=later)
        store.append(separate)                                                # another scope is another filing
        self.assertEqual(separate.key[-1], "CF_DIRECT")

    def test_SR1_08_duplicate_economic_row_and_legal_correction(self):
        store, versions, _ = _sr1_store("CF_INDIRECT")
        cfo = versions["B03_FY25_20"]
        t1, t2, t3 = "2026-05-01T00:00:00+00:00", "2026-05-02T00:00:00+00:00", "2026-05-03T00:00:00+00:00"
        later = Times(cfo.times.published_at, cfo.times.available_at, t1, t1)
        for name, x in {"unmapped_alias": replace(cfo, canonical_metric=None, times=later),    # another lineage, same row
                        "other_value": replace(cfo, quantity=Quantity(cfo.quantity.value + 1, MONEY_M), times=later),
                        "other_scale": replace(cfo, quantity=Quantity(cfo.quantity.value * 1_000_000, Unit("money", "VND", 0)),
                                               times=later)}.items():
            with self.subTest(case=name):
                before = _sr1_state(store)
                with self.assertRaisesRegex(ValueError, "^B03_DUPLICATE_ECONOMIC_ROW"):
                    store.append(x)
                self.assertEqual(_sr1_state(store), before)
        fix = _sr1_corrected(cfo, t1)
        store.append(fix)                                                     # correction of the current head
        stale = _sr1_corrected(cfo, t2, quantity=Quantity(cfo.quantity.value + 2, MONEY_M))
        with self.assertRaisesRegex(ValueError, "^B03_DUPLICATE_ECONOMIC_ROW"):
            store.append(stale)                                               # a correction of a superseded version
        store.append(_sr1_corrected(fix, t3, quantity=Quantity(cfo.quantity.value + 2, MONEY_M)))
        self.assertEqual(len(store.lineage_history(cfo.lineage)), 3)

    def test_SR1_09_relations_stay_within_one_method_comparative_via_corrected_head(self):
        store, versions, _ = _sr1_store("CF_INDIRECT")
        cfo = versions["B03_FY25_20"]
        for rel in ("REPEAT", "RESTATEMENT"):
            with self.subTest(relation=rel):
                x = _sr1_later(_sr1_method(cfo, "CF_DIRECT", mapped=False), f"SR1_X_{rel}", relation=rel,
                               relates_to=cfo.version_id)                   # equal value, other method
                before = _sr1_state(store)
                with self.assertRaisesRegex(ValueError, "^B03_CROSS_METHOD_RELATION"):
                    store.append(x)
                self.assertEqual(_sr1_state(store), before)
        rep = _sr1_later(cfo, "SR1_FY2026", relation="REPEAT", relates_to=cfo.version_id)
        store.append(rep)                                                     # same-method REPEAT: native rules
        fix = _sr1_corrected(cfo, "2027-04-01T00:00:00+07:00")
        store.append(fix)
        frame, index = _sr1_frame(store, SR1_LATER), LineageIndex(store, SR1_LATER)
        cid = f"COMPARATIVE@{fix.version_id}|{rep.version_id}"
        self.assertEqual(evaluate(frame, frozenset({"COMPARATIVE"}), lineage=index)[cid], (True, (fix.version_id, rep.version_id)))
        cross = {**frame, rep.version_id: replace(frame[rep.version_id], presentation="CF_DIRECT")}
        self.assertEqual(evaluate(cross, frozenset({"COMPARATIVE"}), lineage=index)[cid], (False, (fix.version_id, rep.version_id)))


class SR1_MappingTests(unittest.TestCase):
    def test_SR1_10_exact_method_lookup_no_fallback(self):
        sig = inspect.signature(MappingRegistry.lookup).parameters["presentation"]
        self.assertEqual((sig.kind, sig.default), (inspect.Parameter.KEYWORD_ONLY, None))
        reg = _sr1_mapping("CF_INDIRECT")
        look = lambda **kw: reg.lookup("TT200", "B03", "20", "2025-12-31", **kw)
        self.assertEqual(look().canonical_metric, "SYN.B03.20")                # legacy lookup unchanged
        self.assertEqual(look(presentation=None).canonical_metric, "SYN.B03.20")
        self.assertEqual(look(presentation="CF_INDIRECT").canonical_metric, "SYN.B03.CF_INDIRECT.20")
        self.assertIsNone(look(presentation="CF_DIRECT"))                     # no generic or cross-method fallback

    def test_SR1_11_method_metric_needs_exact_reviewed_fixture_mapping(self):
        good = _sr1_entry()
        x = mk(line=LineItem("B03", "TT200", "20", "CF_INDIRECT"), canonical_metric="SYN.B03.CF_INDIRECT.20")
        cases = {"missing": ((), MAPPING_KNOWN_AT),
                 "other_method_only": ((_sr1_entry("CF_DIRECT"),), MAPPING_KNOWN_AT),
                 "legacy_only": ((replace(good, presentation=None),), MAPPING_KNOWN_AT),
                 "unreviewed": ((_sr1_entry(reviewed_by=None),), MAPPING_KNOWN_AT),
                 "official_unreviewed": ((_sr1_entry(status="OFFICIAL_UNREVIEWED"),), MAPPING_KNOWN_AT),
                 "official_not_fixture": ((_sr1_entry(status="OFFICIAL_REVIEWED"),), MAPPING_KNOWN_AT),
                 "dimension_undeclared": ((_sr1_entry(dim=None),), MAPPING_KNOWN_AT),
                 "wrong_dimension": ((_sr1_entry(dim="shares"),), MAPPING_KNOWN_AT),
                 "ambiguous": ((good, good), MAPPING_KNOWN_AT),
                 "other_canonical": ((_sr1_entry(canonical="SYN.B03.CF_INDIRECT.20_OTHER"),), MAPPING_KNOWN_AT),
                 "not_effective": ((_sr1_entry(window=("2026-01-01", None)),), MAPPING_KNOWN_AT)}
        for name, (entries, known_at) in cases.items():
            with self.subTest(case=name):
                reg = MappingRegistry()
                for e in entries:
                    reg.add(e, known_at=known_at)
                s = FactStore("SYNTHETIC", mapping=reg)
                before = _sr1_state(s)
                with self.assertRaises(ValueError):
                    s.append(x)
                self.assertEqual(_sr1_state(s), before)
                s.append(replace(x, canonical_metric=None))                   # unmapped diagnostic only
                self.assertEqual(s.versions[s.heads[replace(x, canonical_metric=None).lineage]].metric_id, "UNMAPPED:TT200:B03:20")
        reg = MappingRegistry()
        reg.add(good, known_at=MAPPING_KNOWN_AT)
        s = FactStore("SYNTHETIC", mapping=reg)
        self.assertEqual(s.versions[s.append(x)].metric_id, "SYN.B03.CF_INDIRECT.20")

    def test_SR1_12_row20_distinct_identities_equal_totals_shared_alias_refused(self):
        reg = _sr1_mapping(*SR1_METHODS)
        s = FactStore("SYNTHETIC", mapping=reg)
        a = mk(line=LineItem("B03", "TT200", "20", "CF_INDIRECT"), canonical_metric="SYN.B03.CF_INDIRECT.20")
        b = mk(line=LineItem("B03", "TT200", "20", "CF_DIRECT"), canonical_metric="SYN.B03.CF_DIRECT.20",
               doc="SYNTHETIC_D2", docbytes="b", t=T2)
        s.append(a)
        s.append(b)
        self.assertEqual(a.quantity, b.quantity)                              # equal totals: test-side witness only
        self.assertNotEqual(a.metric_id, b.metric_id)
        self.assertNotEqual(a.key, b.key)
        texts = {reg.lookup("TT200", "B03", "20", "2025-12-31", presentation=p).source_text_sha256 for p in SR1_METHODS}
        self.assertEqual(len(texts), 2)
        for p in SR1_METHODS:                          # a new coordinate may not reuse either reviewed row-20 identity
            for target in SR1_METHODS:
                with self.subTest(p=p, alias_of=target):
                    before = (list(reg.entries), reg.snapshot(None), _sr1_state(s))
                    with self.assertRaisesRegex(ValueError, "^B03_CANONICAL_IDENTITY_COLLISION"):
                        reg.add(_sr1_entry(p, "02", canonical=f"SYN.B03.{target}.20"), known_at=T3)
                    self.assertEqual((list(reg.entries), reg.snapshot(None), _sr1_state(s)), before)

    def test_SR1_13_canonical_identity_collision_every_axis_window_and_order(self):
        base = dict(p="CF_INDIRECT", row="20", regime="TT200", dim="money", text=_sr1_text("CF_INDIRECT", "20"))
        axes = {"regime": dict(regime="TT99"), "row_code": dict(row="02"), "presentation": dict(p="CF_DIRECT"),
                "dimension": dict(dim="shares"), "dimension_undeclared": dict(dim=None),
                "source_text": dict(text=_sr1_text("CF_INDIRECT", "02")),
                "every_axis": dict(regime="TT99", row="02", p="CF_DIRECT", dim=None, text=_sr1_text("CF_DIRECT", "02"))}
        windows = {"overlapping": (("2015-01-01", None), ("2015-01-01", None)),
                   "disjoint": (("2015-01-01", "2019-12-31"), ("2020-01-01", None))}

        def entry(kw, window):
            kw = dict(kw)
            return _sr1_entry(kw.pop("p"), kw.pop("row"), canonical="SYN.B03.SR1.SHARED", window=window, **kw)
        for axis, change in axes.items():
            for wname, (w0, w1) in windows.items():
                for order in ("existing_first", "variant_first"):
                    with self.subTest(axis=axis, window=wname, order=order):
                        first, second = entry(base, w0), entry({**base, **change}, w1)
                        if order == "variant_first":
                            first, second = second, first
                        reg = MappingRegistry()
                        s = FactStore("SYNTHETIC", mapping=reg)
                        reg.add(first, known_at=MAPPING_KNOWN_AT)
                        before = (list(reg.entries), reg.snapshot(None), copy.deepcopy(s.log), s.chain_head(),
                                  s.registry_snapshot(DECISION_AT))
                        with self.assertRaisesRegex(ValueError, "^B03_CANONICAL_IDENTITY_COLLISION"):
                            reg.add(second, known_at=MAPPING_KNOWN_AT)
                        self.assertEqual((list(reg.entries), reg.snapshot(None), copy.deepcopy(s.log), s.chain_head(),
                                          s.registry_snapshot(DECISION_AT)), before)

    def test_SR1_14_identical_binding_versions_legacy_rules_unchanged(self):
        reg = MappingRegistry()
        reg.add(_sr1_entry(window=("2015-01-01", "2019-12-31")), known_at=MAPPING_KNOWN_AT)
        reg.add(_sr1_entry(window=("2020-01-01", None)), known_at=MAPPING_KNOWN_AT)    # identical binding, versioned
        on = lambda d: reg.lookup("TT200", "B03", "20", d, presentation="CF_INDIRECT").effective_from
        self.assertEqual((on("2018-12-31"), on("2025-12-31")), ("2015-01-01", "2020-01-01"))
        with self.assertRaisesRegex(ValueError, "^conflicting mapping"):          # native same-coordinate rule kept
            reg.add(_sr1_entry(canonical="SYN.B03.CF_INDIRECT.20_B", window=("2019-01-01", None)), known_at=MAPPING_KNOWN_AT)
        legacy = MappingEntry("TT200", "B03", "20", "SYN.B03.CF_INDIRECT.20", "2015-01-01", None, FIXTURE_TEXT_SHA,
                              "SYNTHETIC_FIXTURE", dim="money")
        reg.add(legacy, known_at=MAPPING_KNOWN_AT)                             # legacy entries are never compared
        reg.add(replace(legacy, row_code="30"), known_at=MAPPING_KNOWN_AT)    # legacy-to-legacy aliasing as before
        self.assertEqual(len(reg.entries), 4)


class SR1_EvidenceAndConstraintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store, cls.versions, cls.meta = _sr1_store("CF_INDIRECT")
        cls.frame, cls.index = _sr1_frame(cls.store), LineageIndex(cls.store, DECISION_AT)
        cls.fid = {n: v.version_id for n, v in cls.versions.items()}
        v = cls.versions["B03_FY25_20"]
        cls.group = (cls.meta["entity"], "TT200", v.locator.doc_sha256, "B03", "2025-01-01", "2025-12-31", "FY",
                     "CONSOLIDATED", "VND", "money", "CF_INDIRECT")

    def b03(self, rows=("20", "30", "40", "50", "60", "70")):
        return {self.fid[f"B03_FY25_{r}"]: self.frame[self.fid[f"B03_FY25_{r}"]] for r in rows}

    def test_SR1_15_line_item_pass_not_counted_fail_and_conflict_kept(self):
        store, versions, _ = _sr1_store("CF_DIRECT")
        v20, v30, v40 = (versions[n] for n in ("B03_FY25_20", "B03_FY25_30", "B03_FY25_40"))
        _sr1_event(store, v20, "PASS")
        _sr1_event(store, v30, "FAIL")
        _sr1_event(store, v40, "PASS")
        _sr1_event(store, v40, "FAIL")
        self.assertEqual(store.status(v20.version_id)["LINE_ITEM"], "UNCHECKED")
        self.assertEqual(store.claims_not_counted(v20.version_id)["LINE_ITEM"],
                         "CLAIM_NOT_COUNTED:METHOD_PRESENTATION_REVIEW_NOT_ADOPTED")
        self.assertEqual(store.status(v30.version_id)["LINE_ITEM"], "CONTRADICTED")
        self.assertEqual(store.status(v40.version_id)["LINE_ITEM"], "CONFLICTED")
        verify(store, versions, ["B03_FY25_50"], dims=("PERIOD",))
        self.assertEqual(store.status(versions["B03_FY25_50"].version_id)["PERIOD"], "VERIFIED:INDEPENDENT_REEXTRACT")
        legacy, lversions, _ = fresh_store()
        verify(legacy, lversions, ["B03_FY25_20"])
        lid = lversions["B03_FY25_20"].version_id
        self.assertEqual(legacy.status(lid)["LINE_ITEM"], "VERIFIED:INDEPENDENT_REEXTRACT")
        self.assertNotIn("LINE_ITEM", legacy.claims_not_counted(lid))

    def test_SR1_16_full_method_frame_matches_legacy_apart_from_declared_method(self):
        fid, g = self.fid, self.group
        roster = (f"B03_50@{g}", f"B03_70@{g}", f"CASH_LINK@{fid['B03_FY25_70']}|{fid['B01_25_110']}")
        out = evaluate(self.frame, FULL, lineage=self.index, required_constraints=roster)
        self.assertEqual(out[roster[0]], (True, (fid["B03_FY25_50"], fid["B03_FY25_20"], fid["B03_FY25_30"], fid["B03_FY25_40"])))
        self.assertEqual(out[roster[1]], (True, (fid["B03_FY25_70"], fid["B03_FY25_50"], fid["B03_FY25_60"])))
        self.assertEqual(out[roster[2]], (True, (fid["B03_FY25_70"], fid["B01_25_110"])))
        self.assertIsNone(self.frame[fid["B01_25_110"]].presentation)        # same document B01.110: no method
        self.assertEqual(out, evaluate(self.frame, FULL, lineage=self.index))  # present ids keep their native value
        self.assertEqual([c for c, (ok, _) in out.items() if ok is False], [])
        lstore, lversions, _ = fresh_store()
        lframe = {v.version_id: interp_from(v.version_id, v) for v in lstore.known_observations(DECISION_AT)}
        lout = evaluate(lframe, FULL, lineage=LineageIndex(lstore, DECISION_AT))
        self.assertEqual(_sr1_named(out, {v: n for n, v in fid.items()}, "CF_INDIRECT"),
                         _sr1_named(lout, {v.version_id: n for n, v in lversions.items()}))

    def test_SR1_17_period_agg_legs_never_cross_methods_required_is_unknown(self):
        fy = self.frame[self.fid["B03_FY25_20"]]
        ytd_v = (fy.value_written * Decimal("0.7")).quantize(Decimal(1))

        def frame(p):
            return {fy.fid: fy,
                    "SR1_YTD": replace(fy, fid="SR1_YTD", p_end="2025-09-30", basis="YTD", value_written=ytd_v, presentation=p),
                    "SR1_Q4": replace(fy, fid="SR1_Q4", p_start="2025-10-01", basis="Q", value_written=fy.value_written - ytd_v,
                                      presentation=p)}
        cid, en = f"PERIOD_AGG@{fy.fid}", frozenset({"PERIOD_AGG"})
        self.assertEqual(evaluate(frame("CF_INDIRECT"), en), {cid: (True, (fy.fid, "SR1_YTD", "SR1_Q4"))})
        cross = frame("CF_DIRECT")
        self.assertEqual(evaluate(cross, en), {})                             # sparse diagnostic: nothing asserted
        self.assertEqual(evaluate(cross, en, required_constraints=(cid,)), {cid: (None, ())})
        a = analyze(cross, en, required_constraints=(cid,))
        self.assertEqual((a["unknown_constraints"], a["contradicted"]), ([cid], {}))
        legacy = {k: replace(i, presentation=None) for k, i in cross.items()}
        self.assertEqual(evaluate(legacy, en), {cid: (True, (fy.fid, "SR1_YTD", "SR1_Q4"))})

    def test_SR1_18_identity_legs_never_cross_methods_duplicates_stay_false(self):
        g, g_direct = self.group, self.group[:-1] + ("CF_DIRECT",)
        rows, en = self.b03(("20", "30", "40", "50")), frozenset({"IDENTITY"})
        f50 = self.fid["B03_FY25_50"]
        self.assertEqual(evaluate(rows, en), {f"B03_50@{g}": (True, (f50, self.fid["B03_FY25_20"], self.fid["B03_FY25_30"],
                                                                      self.fid["B03_FY25_40"]))})
        mixed = {**rows, f50: replace(rows[f50], presentation="CF_DIRECT")}
        roster = (f"B03_50@{g}", f"B03_50@{g_direct}")
        self.assertEqual(evaluate(mixed, en), {})
        self.assertEqual(evaluate(mixed, en, required_constraints=roster), {c: (None, ()) for c in roster})
        dup = {**rows, "SR1_DUP": replace(rows[self.fid["B03_FY25_20"]], fid="SR1_DUP")}
        ok, ids = evaluate(dup, en)[f"B03_50@{g}"]
        self.assertEqual((ok, ids), (False, tuple(sorted(set(rows) | {"SR1_DUP"}))))

    def test_SR1_19_cross_report_cash_link_without_b01_method(self):
        f70 = self.fid["B03_FY25_70"]
        other = replace(self.frame[self.fid["B01_25_110"]], fid="SR1_B01_OTHER", doc="e" * 64)
        fr, en = {f70: self.frame[f70], other.fid: other}, frozenset({"CROSS_STATEMENT"})
        cid = f"CASH_LINK_XREPORT@{f70}|{other.fid}"
        self.assertEqual(evaluate(fr, en, links=[(f70, other.fid)], required_constraints=(cid,)), {cid: (True, (f70, other.fid))})
        stale = replace(other, p_start="2024-12-31", p_end="2024-12-31")
        self.assertEqual(evaluate({**fr, other.fid: stale}, en, links=[(f70, other.fid)]), {cid: (None, (f70, other.fid))})
        self.assertEqual(evaluate(fr, en, required_constraints=(cid,)), {cid: (None, ())})   # no evidence link: UNKNOWN

    def test_SR1_20_analyze_forwards_the_roster_and_confusers_stay_in_method(self):
        fr = {**self.b03(), self.fid["B01_25_110"]: self.frame[self.fid["B01_25_110"]]}
        f20, g = self.fid["B03_FY25_20"], self.group
        roster = (f"B03_50@{g}", f"B03_70@{g}", f"CASH_LINK@{self.fid['B03_FY25_70']}|{self.fid['B01_25_110']}", f"PERIOD_AGG@{f20}")
        with unittest.mock.patch.object(sr1_constraints, "evaluate", wraps=sr1_constraints.evaluate) as spy:
            a = analyze(fr, frozenset({"IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG"}), required_constraints=roster)
        self.assertGreater(spy.call_count, 1)
        self.assertEqual({c.kwargs.get("required_constraints") for c in spy.call_args_list}, {roster})
        self.assertEqual((a["unknown_constraints"], a["contradicted"]), ([f"PERIOD_AGG@{f20}"], {}))
        two = {**self.b03(), **{f"SR1_D{r}": replace(i, fid=f"SR1_D{r}", presentation="CF_DIRECT")
                                for r, i in zip("234567", self.b03().values())}}
        lib = confusers(two)
        swaps = [c for c in lib if c[0].startswith("SWAP")]
        self.assertTrue(swaps)
        self.assertEqual([c[0] for c in swaps if two[c[2][0]].presentation != two[c[2][1]].presentation], [])
        flat = {k: replace(i, presentation=None) for k, i in two.items()}
        self.assertTrue([c for c in confusers(flat) if c[0].startswith("SWAP") and two[c[2][0]].presentation != two[c[2][1]].presentation])
        self.assertEqual(set(next(c for c in lib if c[0] == "SCALE_GLOBAL:+3")[2]), set(two))   # global: whole frame

    def test_SR1_21_malformed_roster_refused_before_evaluation(self):
        fr, en = self.b03(("20",)), frozenset({"IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE"})
        cases = {TypeError: ["PERIOD_AGG@x", ["PERIOD_AGG@x"], (1,), (None,), (b"PERIOD_AGG@x",)],
                 ValueError: [("",), ("PERIOD_AGG",), ("PERIOD_AGG@",), ("@x",), ("FOO@x",), ("ROW_CODE@x",),
                              ("CASH_LINK@x",), ("CASH_LINK@x|",), ("CASH_LINK@|y",), ("COMPARATIVE@a|b|c",),
                              ("CASH_LINK_XREPORT@ab",), ("PERIOD_AGG@x", "PERIOD_AGG@x")]}
        for exc, rosters in cases.items():
            for roster in rosters:
                with self.subTest(roster=roster):
                    with self.assertRaises(exc):
                        evaluate(fr, en, required_constraints=roster)
                    with self.assertRaises(exc):
                        analyze(fr, en, required_constraints=roster)
        with self.assertRaisesRegex(ValueError, "^REQUIRED_CONSTRAINT_DUPLICATE"):
            evaluate(fr, en, required_constraints=("PERIOD_AGG@x", "PERIOD_AGG@x"))
        ok = ("PERIOD_AGG@x", "CASH_LINK@a|b", "COMPARATIVE@a|b", f"B03_50@{self.group}")
        self.assertEqual(evaluate(fr, en, required_constraints=ok), {c: (None, ()) for c in ok})
        for name in ("evaluate", "analyze"):
            prm = inspect.signature(getattr(sr1_constraints, name)).parameters["required_constraints"]
            self.assertEqual((prm.kind, prm.default), (inspect.Parameter.KEYWORD_ONLY, ()))

    def test_SR1_22_no_product_reader_opts_in_single_interp_constructor(self):
        opt_in, ctors = [], []
        for path in sorted((ROOT / "decision_support").rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and any(k.arg == "presentation_aware" for k in node.keywords):
                    opt_in.append(path.name)
                if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", None)) == "Interp":
                    ctors.append(path.name)
        self.assertEqual((opt_in, ctors), ([], ["constraints.py"]))


class SR1_ReaderGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legacy = World(publish=False)                                     # one legacy decision record
        cls.method = {p: _sr1_store(p) for p in SR1_METHODS}

    def desk(self, store):
        return PaperDesk(evaluate_case, POLICY, TEMPLATE, store, FULL, policy_pin=POLICY_PIN, code_pins=CODE_PINS,
                         record_log=DecisionLog())

    def test_SR1_23_interp_from_default_refuses_exact_bool_opt_in(self):
        prm = inspect.signature(interp_from).parameters["presentation_aware"]
        self.assertEqual((prm.kind, prm.default), (inspect.Parameter.KEYWORD_ONLY, False))
        self.assertEqual(ReaderNotAdopted.__bases__, (RuntimeError,))
        legacy = self.legacy.versions["B03_FY25_20"]
        self.assertEqual(interp_from("f", legacy, presentation_aware=False), interp_from("f", legacy))
        self.assertEqual(interp_from("f", legacy, presentation_aware=True), interp_from("f", legacy))
        for p, (_, versions, _) in self.method.items():
            v = versions["B03_FY25_20"]
            with self.subTest(p=p):
                for kw in ({}, {"presentation_aware": False}):
                    with unittest.mock.patch.object(sr1_constraints, "Interp", wraps=Interp) as ctor:
                        with self.assertRaises(ReaderNotAdopted) as cm:
                            interp_from("f", v, **kw)
                    ctor.assert_not_called()                                  # refused before any Interp is built
                    self.assertTrue(str(cm.exception).startswith(SR1_PREFIX + "interp_from"))
                i = interp_from("f", v, presentation_aware=True)
                self.assertEqual((i.presentation, i.econ_key()[-1]), (p, p))
                self.assertEqual(i.econ_key()[:-1], replace(i, presentation=None).econ_key())
                for flag in (1, 0, None, "True", "", Decimal(1)):
                    with self.assertRaises(TypeError):
                        interp_from("f", v, presentation_aware=flag)
                    with self.assertRaises(TypeError):
                        interp_from("f", legacy, presentation_aware=flag)

    def test_SR1_24_decide_q08_and_ablation_refuse_before_any_output(self):
        for p, (store, versions, meta) in self.method.items():
            with self.subTest(p=p):
                desk, head = self.desk(store), store.chain_head()
                with self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX):
                    desk.decide(entity=meta["entity"], market=market(1000.0), decision_at=DECISION_AT, valid_until=VALID_UNTIL,
                                fy=FY, scope="CONSOLIDATED", hypothesis=hypothesis(meta, versions), code_identity="proto-q0607-v3")
                self.assertEqual((desk.record_log.entries, store.chain_head()), ([], head))
                with self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX):
                    sr1_ablation.frame_of(versions)
                vv, dm, known = sr1_q8.steel_fixture()
                steel = sr1_q8.build_store({n: _sr1_method(v, p, mapped=False) if v.line.statement == "B03" else v
                                            for n, v in vv.items()}, dm, known)
                with self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX):
                    sr1_q8.read_q06(steel, sr1_q8.DEMO_CUTOFF)

    def test_SR1_25_resolve_key_guard_frame_and_store_arms(self):
        lstore, _, lmeta = fresh_store()
        ent = lmeta["entity"]
        call = lambda frame, store, at=DECISION_AT, key=("B02", "20", "FY"), period=FY: resolve_key(
            frame, key, period, at, store, ent, "CONSOLIDATED", "VND", dim="money")
        lframe = {v.version_id: interp_from(v.version_id, v) for v in lstore.known_observations(DECISION_AT)}
        self.assertEqual(call(lframe, lstore)["status"], "RESOLVED")                       # legacy control
        cfo = next(i for i in lframe.values() if (i.statement, i.row_code) == ("B03", "20"))
        for name, frame in {"mixed_frame": {**lframe, cfo.fid: replace(cfo, presentation="CF_DIRECT")},
                            "frame_only": {cfo.fid: replace(cfo, presentation="CF_INDIRECT")}}.items():
            with self.subTest(arm="frame", case=name):
                with unittest.mock.patch.object(paper_module, "resolve_observations") as kernel:
                    with self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX + "resolve_key"):
                        call(frame, lstore)
                kernel.assert_not_called()
        for p, (store, versions, meta) in self.method.items():
            filtered = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(DECISION_AT)
                        if v.line.statement != "B03"}
            arms = {"full_opt_in": (_sr1_frame(store), []),                  # frame arm refuses first
                    "filtered": (filtered, [unittest.mock.call(DECISION_AT)]),  # store arm: complete as-of view, once
                    "empty": ({}, [unittest.mock.call(DECISION_AT)])}
            for name, (frame, calls) in arms.items():
                with self.subTest(arm="store", p=p, case=name):
                    with unittest.mock.patch.object(store, "known_observations", wraps=store.known_observations) as spy, \
                            unittest.mock.patch.object(paper_module, "resolve_observations") as kernel, \
                            unittest.mock.patch.object(paper_module, "lineage_index") as index:
                        with self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX + "resolve_key"):
                            call(frame, store)
                    self.assertEqual(spy.call_args_list, calls)
                    kernel.assert_not_called()
                    index.assert_not_called()
            with self.subTest(p=p, case="derive_inputs"), self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX):
                derive_inputs(filtered, store, DECISION_AT, FY, meta["entity"], "CONSOLIDATED")
            early = "2025-06-01T00:00:00+00:00"                                # B03 filing not yet recorded
            past = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(early)}
            with self.subTest(p=p, case="past_cutoff"):
                r = call(past, store, at=early, period=("2024-01-01", "2024-12-31"))
                ref = call({v.version_id: interp_from(v.version_id, v) for v in lstore.known_observations(early)}, lstore,
                           at=early, period=("2024-01-01", "2024-12-31"))
                self.assertEqual((r["status"], r["head"].base()), ("RESOLVED", ref["head"].base()))

    def test_SR1_26_replay_keeps_native_refusal_order(self):
        w = self.legacy
        norm = copy.deepcopy(w.record)
        for k in ("lock_sha256", "running_code_pins", "code_pins"):
            norm.pop(k, None)
        self.assertEqual(_sr1_h(norm), SR1_LEGACY["q07_record_norm_sha256"])
        self.assertEqual(w.desk.replay_from_record(w.record, w.h), ("VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"))
        old = copy.deepcopy(w.record)
        old["running_code_pins"] = {**old["running_code_pins"], **SR1_HISTORICAL_PINS}
        self.assertEqual(w.desk.replay_from_record(old, w.h), ("INCONCLUSIVE", "RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS"))
        for p, (store, _, _) in self.method.items():
            with self.subTest(p=p):
                desk = self.desk(store)
                self.assertEqual(desk.replay_from_record(old, w.h), ("INCONCLUSIVE", "RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS"))
                status, detail = desk.replay_from_record(w.record, w.h)        # same pins: reaches the guard
                self.assertEqual(status, "ERROR")
                self.assertTrue(detail.startswith("ReaderNotAdopted:" + SR1_PREFIX), detail)
                self.assertEqual(desk.record_log.entries, [])

    def test_SR1_27_q08_card_legacy_and_replay_order(self):
        kw = dict(assumptions=sr1_q8.demo_assumptions(), price=sr1_q8.demo_price(), ledger=sr1_q8.load_ledger())
        card = sr1_q8.analyze(sr1_q8.demo_store(), cutoff=sr1_q8.DEMO_CUTOFF, **kw)
        norm = copy.deepcopy(card)
        norm.pop("card_sha256")
        norm["trace"]["code_pins"].pop("q0607")
        self.assertEqual(_sr1_h(norm), SR1_LEGACY["q08_card_norm_sha256"])
        old = copy.deepcopy(card)
        old["trace"]["code_pins"]["q0607"].update(SR1_HISTORICAL_PINS)
        old["card_sha256"] = sr1_q8.jsha({k: v for k, v in old.items() if k != "card_sha256"})
        vv, dm, known = sr1_q8.steel_fixture()
        steel = sr1_q8.build_store({n: _sr1_method(v, "CF_DIRECT", mapped=False) if v.line.statement == "B03" else v
                                    for n, v in vv.items()}, dm, known)
        self.assertEqual(sr1_q8.replay(old, steel, **kw)["status"], "RUNNING_CODE_DIFFERS")
        self.assertEqual(sr1_q8.replay(card, steel, **kw)["status"], "INPUT_PIN_MISMATCH")
        with self.assertRaisesRegex(ReaderNotAdopted, "^" + SR1_PREFIX):
            sr1_q8.analyze(steel, cutoff=sr1_q8.DEMO_CUTOFF, **kw)

    def test_SR1_28_hypothesis_ten_element_key_is_malformed(self):
        store, versions, meta = self.method["CF_INDIRECT"]
        h = hypothesis(meta, versions)
        bad = replace(h, falsifiers=(replace(h.falsifiers[0], key=versions["B03_FY25_20"].key),) + h.falsifiers[1:])
        issues = validate_for_decision(bad, store, DECISION_AT, meta["entity"])
        self.assertTrue(any(i.startswith("FALSIFIER_KEY_MALFORMED") for i in issues), issues)
