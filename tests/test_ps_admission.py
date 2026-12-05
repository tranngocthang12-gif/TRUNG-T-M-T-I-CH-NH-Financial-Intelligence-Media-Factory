"""ADR-0035 — đề công khai cho cổng P/S (docs/PUBLIC_PS_CONTRACT.md §11). KHÓA TRƯỚC CODE.

SYNTHETIC ONLY. Thế giới test là ca unit tối thiểu dựng từ fixture native (`synth.issuer(3)`, `q08q10_slice.steel_fixture`,
`_q05q07_fixtures`), không phải fixture prospective B1. Evidence trong test là artifact/event/trust native được khai
báo với thời gian kịch bản test (không phải ngày công bố thật), không tự cấp SOURCE_AUTHENTIC/AVAILABILITY/NL09.

Lớp `NativeBaseline` (N1–N5) chỉ dùng primitive gốc: đạt cả trước lẫn sau seam, mô tả khoảng trống native, KHÔNG là
bằng chứng sửa. Mọi ca khác import `decision_support.ps_admission` khi chạy (RED trên baseline = lỗi thiếu module).
Không đổi expected sau khi thấy actual.
"""
import copy
import functools
import hashlib
import importlib
import json
import pathlib
import sys
import unittest
from dataclasses import asdict, replace
from decimal import Decimal
from fractions import Fraction
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
MAIN = str(HERE.parent)
sys.path[:0] = [str(HERE), MAIN]

from decision_support import q05q07_slice as S                                           # noqa: E402
from decision_support import q08q10_slice as Q                                           # noqa: E402
from decision_support.q0607 import paper as P                                            # noqa: E402
from decision_support.q0607.constraints import analyze, apply, evaluate, interp_from     # noqa: E402
from decision_support.q0607.facts_v2 import FactStore, LineItem, Times, VerificationEvent, canonical, sha  # noqa: E402
from decision_support.q0607.registry import ArtifactBinding, DocMeta, TrustRegistry, TrustedVerifier       # noqa: E402
from decision_support.q0607.synth import MONEY_M, issuer, populate                       # noqa: E402
from decision_support.q0607.units import Quantity, Unit                                   # noqa: E402
import _q05q07_fixtures as F                                                              # noqa: E402

TEMPLATE = json.loads((pathlib.Path(MAIN) / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
RULES = TEMPLATE["rules"]
SEVEN = ("ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN")
ALL7 = "+".join(SEVEN)
VERIFIED_AT = "2026-04-01T00:00:00+00:00"      # thời gian kịch bản test khai báo
AFTER_CUTOFF = "2026-04-20T00:00:00+00:00"
ANTHROPIC = "SYNTH_VERIFIER_ANTHROPIC"
FY = ("2025-01-01", "2025-12-31")
W1_V3 = {"fy": F.FY, "entity": F.ENTITY, "scope": "CONSOLIDATED"}
STEEL_V3 = {"fy": FY, "entity": "SYNTH_STEEL", "scope": "CONSOLIDATED"}
STEEL_DOC = hashlib.sha256(b"SYNTHETIC_STEEL_FY2025_ANNUAL_REPORT").hexdigest()
SCOPE_SIG = "SCOPE_SIGNATURE@" + str(("SYNTH_STEEL", STEEL_DOC, "B02", "2025-01-01", "2025-12-31", "FY"))
C_K5_ERROR = "ValueError:Non-synthetic provenance in target window"
ORIG_DERIVE = P.derive_inputs
ORIG_READ = Q.read_q06
ORIG_QDERIVE = Q._derive

LOCKED_LIMITS = {
    "economic_edge": "NOT_VALIDATED", "real_case_authorized": False, "decision_authorized": False,
    "execution_available": False, "actual_executable_quantity": 0, "causal_attribution": "NOT_IDENTIFIED",
    "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY", "namespace": "SYNTHETIC_ONLY", "admission_is_not_authority": True,
    "p_admission_implies_s": False, "source_authentic": "NOT_CERTIFIED", "availability": "NOT_CERTIFIED",
    "nl09_acceptance": "NOT_CERTIFIED", "u_integration": "NOT_IMPLEMENTED", "u_reads": "NOT_OBSERVED_SCHEMA_ONLY",
    "v3_net_debt": "CASH_ONLY_NO_DEBT_READ", "b1": "NOT_OPENED", "money_or_api": "CLOSED",
}
Q08_DERIVED = {   # cấu trúc `_derive` tại pin (hợp đồng đăng ký)
    "ebit": ("revenue", "import_cost", "other_cash_opex", "da"), "capex": ("capex_cash",),
    "delta_nwc": ("chg_receivables", "chg_inventory", "chg_payables"), "gross_debt": ("debt_fixed", "debt_floating"),
    "net_debt": ("gross_debt", "cash"), "diluted_shares": ("shares_out", "dilutive_shares"),
    "nwc_ratio": ("receivables", "inventory", "payables", "revenue"), "domestic_allocation": ("revenue_domestic", "revenue"),
}
Q08_SIGN = {"cash": "NONNEG", "shares_out": "NONNEG", "dilutive_shares": "NONNEG", "capex_cash": "NONPOS"}
U_LITERAL = {   # name -> (statement, row_code, dim, currency)
    "debt_like": ("NOTE_RISK", "DEBT_LIKE", "money", "VND"), "other_claims": ("NOTE_RISK", "OTHER_CLAIMS", "money", "VND"),
    "debt_fixed": ("NOTE_DEBT", "FIXED_PRINCIPAL", "money", "VND"),
    "debt_floating": ("NOTE_DEBT", "FLOATING_PRINCIPAL", "money", "VND"),
    "dilutive_potential": ("NOTE_SHARES", "DILUTIVE_POTENTIAL", "shares", "NONE"), "cash": ("B01", "110", "money", "VND"),
}
FORBIDDEN_FILES = {"decision.py", "valuation.py", "valuation_constrained.py", "macro_bridge.py", "scenarios.py", "experience.py"}
FORBIDDEN_FUNCS = ({("paper.py", n) for n in ("decide", "_card", "build_case", "signature", "qualifies", "robust",
                                               "_outcome_terms", "replay_from_record", "verify_lock")}
                   | {("q08q10_slice.py", n) for n in ("analyze", "_q10", "_baseline_main", "replay", "_finish",
                                                       "_assumptions", "input_pins")}
                   | {("q05q07_slice.py", n) for n in ("decide", "postmortem")})


def ps():
    return importlib.import_module("decision_support.ps_admission")


# ------------------------------------------------------------------ dựng thế giới (native only)
def trust(*extra):
    t = TrustRegistry()
    t.add(TrustedVerifier(F.VERIFIER, "openai", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC", "synthetic-credential"),
          known_at=F.TRUST_KNOWN_AT)
    if "anthropic" in extra:
        t.add(TrustedVerifier(ANTHROPIC, "anthropic", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC", "synthetic-credential"),
              known_at=F.TRUST_KNOWN_AT)
    return t


def verify(store, fids, *, at=VERIFIED_AT, dims=SEVEN, verifier=F.VERIFIER, provider="openai", result="PASS", bind_to=None):
    """Bằng chứng synthetic khai báo: artifact (byte + binding locator) + VerificationEvent native."""
    for fid in fids:
        target = bind_to or fid
        data = ("ADR-0035 public test synthetic re-extraction|" + "|".join((fid, target, at, "+".join(dims), result, verifier))).encode()
        art = store.add_artifact(data, recorded_at=at, binding=ArtifactBinding(
            target, sha(asdict(store.versions[target].locator)), "INDEPENDENT_REEXTRACT", tuple(dims), result, verifier))
        store.add_event(VerificationEvent(fid, tuple(dims), "INDEPENDENT_REEXTRACT", provider, art, result, at, verifier_id=verifier))


def frame_ids(store, cut):
    return [v.version_id for v in store.known_observations(cut)]


def native_frame(store, cut):
    return {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(cut)}


def w1(*, verified=True, skip=(), mutate=None):
    versions, meta = issuer(F.SEED)
    if mutate:
        versions = {**versions, **mutate(versions)}
    store = FactStore("SYNTHETIC", mapping=meta["mapping"], trust=trust())
    populate(store, versions, meta["docmeta"], meta["docmeta_known_at"])
    if verified:
        skipped = {versions[n].version_id for n in skip}
        verify(store, [f for f in frame_ids(store, F.DECISION_AT) if f not in skipped])
    return store, versions, meta


def w2(*, extra_rows=True, drop=(), override=None, extractor=None, verified=True, skip=(), verifiers=()):
    versions, docmeta, known = Q.steel_fixture()
    add = [("cfo", "B03", "20", "12000", "da"), ("cfi", "B03", "30", "-8000", "da")]
    if extra_rows:
        add += [("np_parent", "B02", "61", "3800", "revenue"), ("np_minority", "B02", "62", "200", "revenue")]
    add += [("debt_like", "NOTE_RISK", "DEBT_LIKE", "0", "debt_fixed"), ("other_claims", "NOTE_RISK", "OTHER_CLAIMS", "0", "debt_fixed")]
    for name, st, row, val, tmpl in add:
        t = versions[tmpl]
        versions[name] = replace(t, line=LineItem(st, "TT200", row), quantity=Quantity(Decimal(val), Unit("money", "VND", 9)),
                                 locator=replace(t.locator, table_id=st, row_label=f"row {row}", row_code_on_page=row))
    for name, ch in (override or {}).items():
        q = versions[name].quantity
        versions[name] = replace(versions[name], quantity=Quantity(
            Decimal(ch.get("value", q.value)), Unit(q.unit.dim, ch.get("currency", q.unit.currency), ch.get("scale", q.unit.scale_exp))))
    for name, prov in (extractor or {}).items():
        versions[name] = replace(versions[name], extractor_provider=prov)
    for name in drop:
        versions.pop(name)
    store = populate(FactStore("SYNTHETIC", trust=trust(*verifiers)), versions, docmeta, known)
    if verified:
        skipped = {versions[n].version_id for n in skip}
        verify(store, [f for f in frame_ids(store, Q.DEMO_CUTOFF) if f not in skipped])
    return store, versions


def w3(*, amends=True):
    store, versions, meta = F.v3_store()
    doc = hashlib.sha256(b"SYNTHETIC_PS_AMENDMENT").hexdigest()
    rt = "2026-04-10T09:00:00+07:00"
    store.docmeta.add(DocMeta(doc, "2025-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX", True, "ISSUER",
                              amends=meta["docs"]["FY2025"] if amends else None), known_at=rt)
    new = {}
    for code in ("20", "30", "40", "50", "60", "70"):
        o = versions[f"B03_FY25_{code}"]
        delta = {"20": 1000, "40": -1000}.get(code, 0)
        rv = replace(o, quantity=Quantity(o.quantity.value + delta, MONEY_M), locator=replace(o.locator, doc_sha256=doc),
                     times=Times(rt, rt, rt, rt), source_doc_id="SYNTHETIC_PS_AMENDMENT", relation="RESTATEMENT",
                     relates_to=o.version_id, authority="ISSUER")
        store.append(rv)
        new[code] = rv.version_id
    verify(store, frame_ids(store, F.DECISION_AT), at="2026-04-12T00:00:00+00:00")
    return store, versions, meta, doc, new


def market(price=20000, *, entity=F.ENTITY, decl_kw=None, bundle=None, info=None, mapping=None, rules=None):
    if bundle is None:
        bundle, info = F.entry_window(price)
    last = info["latest_known"][F.ENTRY_SESSIONS[-1]]
    return {"bundle": bundle, "declaration": F.declaration(last, **(decl_kw or {})), "mapping": mapping or F.mapping(),
            "entity": entity, "rules": RULES if rules is None else rules}, info


def c_locator_market():
    """Phản ví dụ công khai C-02: 5 locator synthetic sai hợp đồng K5 (`market/price_source.json#observations/N`)."""
    orig, counter = F.seal_revision, iter(range(100))

    def bad(row):
        row = dict(row)
        row["source_locator"] = f"market/price_source.json#observations/{next(counter)}"
        return orig(row)
    with mock.patch.object(F, "seal_revision", bad):
        bundle, info = F.entry_window(20000)
    return market(bundle=bundle, info=info)[0]


def flip(bs, i):
    x = bytearray(bs)
    x[i] ^= 1
    return bytes(x)


def native_gate(mk, *, at=F.DECISION_AT, purpose="ENTRY"):
    rep, err = S.run_k5(mk["bundle"])
    gate, _ = S.market_gate(rep, mk["bundle"], mk["declaration"], mk["mapping"], entity=mk["entity"], at=at,
                            purpose=purpose, rules=mk["rules"], k5_error=err)
    return gate["status"], gate["reasons"], err


def u_steel():
    return ps().u_risk_roster(entity="SYNTH_STEEL", scope="CONSOLIDATED", balance_date="2025-12-31")


def u_w1():
    return ps().u_risk_roster(entity=F.ENTITY, scope="CONSOLIDATED", balance_date="2025-12-31")


@functools.lru_cache(maxsize=None)
def w1_verified():
    """Chỉ đọc: W1 verified + bản ghi S. Test không được ghi vào store này."""
    store, versions, meta = w1()
    h = F.hypothesis(meta, versions)
    rec = ps().admit_semantics(store, cutoff=F.DECISION_AT, v3=W1_V3, hypothesis=h)
    return store, versions, meta, h, rec


@functools.lru_cache(maxsize=None)
def w2_verified():
    store, versions = w2()
    rec = ps().admit_semantics(store, cutoff=Q.DEMO_CUTOFF, v3=STEEL_V3, q08=True, required_extra=u_steel())
    return store, versions, rec


def s_w2(store, **kw):
    kw.setdefault("v3", STEEL_V3)
    kw.setdefault("q08", True)
    return ps().admit_semantics(store, cutoff=Q.DEMO_CUTOFF, **kw)


def s_w1(store, **kw):
    kw.setdefault("v3", W1_V3)
    return ps().admit_semantics(store, cutoff=F.DECISION_AT, **kw)


def native_v3_inputs(store, cut, v3):
    d = ORIG_DERIVE(native_frame(store, cut), store, cut, v3["fy"], v3["entity"], v3["scope"])
    (cfo, cfi), (cash,), (shares,) = d["fcff_proxy"]["inputs"], d["net_debt"]["inputs"], d["shares"]["inputs"]
    return {"cfo": cfo, "cfi": cfi, "cash": cash, "shares": shares}


def ev_reason(fid, dims=ALL7, kind="NOT_VERIFIED"):
    return f"S_EVIDENCE_{kind}:{fid[:12]}:{dims}"


class Spy:
    """Profiler đứng trước seam: ghi (tệp, hàm) của mọi lời gọi Python."""

    def __enter__(self):
        self.seen, self.prev = set(), sys.getprofile()

        def hook(frame, event, arg):
            if event == "call":
                self.seen.add((pathlib.Path(frame.f_code.co_filename).name, frame.f_code.co_name))
        self.hook = hook
        sys.setprofile(hook)
        return self

    def __exit__(self, *exc):
        self.after = sys.getprofile()
        sys.setprofile(self.prev)
        return False

    def forbidden(self):
        return {x for x in self.seen if x[0] in FORBIDDEN_FILES or x in FORBIDDEN_FUNCS}


def store_state(store):
    return (copy.deepcopy(store.log), store.chain_head(), tuple(store.versions), tuple(store.heads.items()),
            tuple(store.events), tuple(store.nl09), store.registry_snapshot("2100-01-01T00:00:00+00:00"))


def all_keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from all_keys(v)
    elif isinstance(o, list):
        for v in o:
            yield from all_keys(v)


def all_strings(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from all_strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from all_strings(v)
    elif isinstance(o, str):
        yield o


class Base(unittest.TestCase):
    maxDiff = None

    def assertReasons(self, rec, expected, status=None):
        self.assertEqual(rec["reasons"], sorted(set(expected)))
        if status is not None:
            self.assertEqual(rec["status"], status)

    def assertConcernsOnly(self, rec, fids):
        """Mọi lý do là evidence/confuser và chỉ nói về `fids` (lý do đúng, không nhờ lỗi khác)."""
        short = {f[:12] for f in fids}
        self.assertTrue(rec["reasons"])
        for r in rec["reasons"]:
            if r.startswith(("S_EVIDENCE_NOT_VERIFIED:", "S_EVIDENCE_CONTRADICTED:")):
                self.assertIn(r.split(":")[1], short, r)
            else:
                self.assertTrue(r.startswith("S_CONFUSER_UNREFUTED:"), r)
        for u in rec["confusers"]["unrefuted"]:
            self.assertTrue(u["unverified"], u)
            self.assertLessEqual({f for f, _ in u["unverified"]}, set(fids), u)


# ================================================================== N — đặc tả native (không phải bằng chứng sửa)
class NativeBaseline(Base):
    def test_N1_read_q06_admits_unverified_sign_mutation(self):
        store, _ = w2(override={"chg_receivables": {"value": "1000"}}, verified=False)
        facts, blocked = Q.read_q06(store, Q.DEMO_CUTOFF)
        self.assertEqual(blocked, [])
        self.assertEqual(facts["chg_receivables"]["value"], Fraction(1000))
        self.assertEqual(facts["chg_receivables"]["evidence_label"], "SYNTHETIC_UNVERIFIED")

    def test_N2_read_q06_admits_wrong_scale_b0321(self):
        store, _ = w2(override={"capex_cash": {"value": "-9000", "scale": 6}}, verified=False)
        facts, blocked = Q.read_q06(store, Q.DEMO_CUTOFF)
        self.assertEqual(blocked, [])
        self.assertEqual(facts["capex_cash"]["value"], Fraction(-9))

    def test_N3_k5_refuses_c_locator(self):
        status, reasons, err = native_gate(c_locator_market())
        self.assertEqual((status, reasons, err), ("BLOCKED", ["K5_REPLAY_ERROR"], C_K5_ERROR))

    def test_N4_v3_net_debt_reads_cash_only(self):
        store, versions, _ = w1(verified=False)
        cut = F.DECISION_AT
        d = ORIG_DERIVE(native_frame(store, cut), store, cut, F.FY, F.ENTITY, "CONSOLIDATED")
        self.assertEqual(d["net_debt"]["inputs"], [versions["B01_25_110"].version_id])
        self.assertEqual(d["net_debt"]["value"], -versions["B01_25_110"].quantity.base())

    def test_N5_native_steel_contradicts_scope_signature(self):
        store = Q.demo_store()
        cut = Q.DEMO_CUTOFF
        fr = native_frame(store, cut)
        ev = evaluate(fr, F.FULL, store.docmeta.as_of(cut), lineage=P.lineage_index(store, cut), links=[])
        self.assertIs(ev[SCOPE_SIG][0], False)


# ================================================================== roster
class RosterTests(Base):
    def test_roster_v3_literal(self):
        rows = {r["name"]: r for r in ps().registered_roster(v3=W1_V3)}
        self.assertEqual(set(rows), {"cfo", "cfi", "cash", "shares"})
        want = {"cfo": ("B03", "20", "FY", "2025-01-01", "money", "VND", "ANY"),
                "cfi": ("B03", "30", "FY", "2025-01-01", "money", "VND", "ANY"),
                "cash": ("B01", "110", "INSTANT", "2025-12-31", "money", "VND", "NONNEG"),
                "shares": ("NOTE_SHARES", "SHARES_OUT", "INSTANT", "2025-12-31", "shares", "NONE", "NONNEG")}
        for n, (st, row, basis, start, dim, ccy, sign) in want.items():
            r = rows[n]
            self.assertEqual((r["consumer"], r["statement"], r["row_code"], r["basis"], r["period_start"], r["period_end"],
                              r["entity"], r["scope"], r["dim"], r["currency"], r["scale_exp"], r["sign_domain"],
                              r["role"], r["observation"]),
                             ("V3_DERIVE_INPUTS", st, row, basis, start, "2025-12-31", F.ENTITY, "CONSOLIDATED", dim, ccy,
                              None, sign, "CONSUMER_READ", "OBSERVED_NATIVE_READ"))

    def test_roster_q08_matches_native_fact_specs(self):
        rows = {r["name"]: r for r in ps().registered_roster(q08=True)}
        self.assertEqual(set(rows), set(Q.FACT_SPECS))
        for n, (st, row, basis, unit, _) in Q.FACT_SPECS.items():
            dim, ccy, scale = Q.UNIT_DEFS[unit]
            r = rows[n]
            self.assertEqual((r["consumer"], r["statement"], r["row_code"], r["basis"], r["entity"], r["scope"], r["dim"],
                              r["currency"], r["scale_exp"], r["sign_domain"], r["period_end"],
                              r["period_start"]),
                             ("Q08_READ_Q06", st, row, basis, "SYNTH_STEEL", "CONSOLIDATED", dim, ccy or "NONE", scale,
                              Q08_SIGN.get(n, "ANY"), "2025-12-31", "2025-01-01" if basis == "FY" else "2025-12-31"))

    def test_roster_u_declared_schema_only(self):
        rows = {r.name: asdict(r) for r in u_w1()}
        self.assertEqual(set(rows), set(U_LITERAL))
        for n, (st, row, dim, ccy) in U_LITERAL.items():
            r = rows[n]
            self.assertEqual((r["consumer"], r["statement"], r["row_code"], r["basis"], r["period_start"], r["period_end"],
                              r["dim"], r["currency"], r["sign_domain"], r["role"], r["observation"]),
                             ("U_DECLARED", st, row, "INSTANT", "2025-12-31", "2025-12-31", dim, ccy, "NONNEG",
                              "U_RISK_REQUIRED", "SCHEMA_ONLY_NOT_OBSERVED"))


# ================================================================== P1 — fixture native + locator C
class P1Tests(Base):
    def test_P1a_native_fixture_admitted(self):
        store, _, _ = w1()
        mk, _ = market()
        raw = mk["bundle"]["raw"]
        cut = F.DECISION_AT
        rec = ps().admit_structure(cutoff=cut, market=mk, store=store, v3=W1_V3)
        self.assertEqual(rec["schema"], "ADR0035_P_STRUCTURAL_ADMISSION_v1")
        self.assertReasons(rec, [], "P_ADMITTED")
        m = rec["market"]
        self.assertEqual((m["gate_status"], m["k5_error"], m["binding"]["close"], m["declared_price"]),
                         (S.GATE_OK, None, "20000", "20000"))
        self.assertEqual(m["bundle_digest"], json.loads(json.dumps(S.bundle_digest(mk["bundle"]))))
        facts = {f["name"]: f for f in rec["facts"]}
        self.assertEqual({n: f["version_id"] for n, f in facts.items()}, native_v3_inputs(store, cut, W1_V3))
        self.assertTrue(all(f["resolution"] == "RESOLVED" for f in facts.values()))
        self.assertIs(mk["bundle"]["raw"], raw)

    def test_P1b_c_locator_refused_by_k5(self):
        mk = c_locator_market()
        before = copy.deepcopy(mk)
        digest = S.bundle_digest(mk["bundle"])
        rec = ps().admit_structure(cutoff=F.DECISION_AT, market=mk)
        self.assertReasons(rec, ["P_MARKET_GATE_BLOCKED:K5_REPLAY_ERROR"], "P_REFUSED")
        self.assertEqual(rec["market"]["k5_error"], C_K5_ERROR)
        self.assertEqual(rec["market"]["bundle_digest"], json.loads(json.dumps(digest)))
        self.assertEqual(mk, before)                        # không sửa byte, không reseal
        self.assertIn(b"market/price_source.json#observations/", mk["bundle"]["raw"])
        self.assertIsNone(rec["market"]["market_projection"])

    def test_P1c_reasons_equal_native_market_gate(self):
        mk, info = market()
        cases = [mk, c_locator_market(), market(decl_kw={"unit": "VND"})[0],
                 market(decl_kw={"revision_id": info["revisions"][-2]["revision_id"]})[0]]
        for m in cases:
            status, reasons, _ = native_gate(m)
            rec = ps().admit_structure(cutoff=F.DECISION_AT, market=m)
            self.assertEqual(rec["reasons"], sorted("P_MARKET_GATE_BLOCKED:" + c for c in reasons))
            self.assertEqual(rec["market"]["gate_status"], status)


# ================================================================== P2 — schema/provenance/time
class P2Tests(Base):
    def p(self, mk, **kw):
        kw.setdefault("cutoff", F.DECISION_AT)
        return ps().admit_structure(market=mk, **kw)

    def test_P2a_price_not_string(self):
        mk, _ = market()
        mk["declaration"]["price"]["value"] = 20000
        rec = self.p(mk)
        self.assertEqual(rec["status"], "P_REFUSED")
        self.assertLessEqual({"P_MARKET_GATE_BLOCKED:NUMBER_INVALID:price", "P_MARKET_GATE_BLOCKED:PRICE_INVALID"},
                             set(rec["reasons"]))

    def test_P2b_entity(self):
        mk, _ = market(entity="SYNTH_OTHER")
        self.assertReasons(self.p(mk), ["P_MARKET_GATE_BLOCKED:DECLARATION_ENTITY_MISMATCH",
                                        "P_MARKET_GATE_BLOCKED:MAPPING_ENTITY_MISMATCH"], "P_REFUSED")

    def test_P2c_period(self):
        rec = self.p(market(decl_kw={"period": "2026-04-13"})[0])
        self.assertIn("P_MARKET_GATE_BLOCKED:WINDOW_END_NOT_MARKET_PERIOD", rec["reasons"])
        self.assertEqual(rec["status"], "P_REFUSED")

    def test_P2d_units(self):
        self.assertReasons(self.p(market(decl_kw={"unit": "VND"})[0]), ["P_MARKET_GATE_BLOCKED:PRICE_UNIT_INVALID"], "P_REFUSED")
        self.assertReasons(self.p(market(decl_kw={"adv": ("50000000000", "SHARES_PER_DAY")})[0]),
                           ["P_MARKET_GATE_BLOCKED:ADV_UNIT_NOT_MONEY"], "P_REFUSED")

    def test_P2e_price_scale(self):
        self.assertReasons(self.p(market(decl_kw={"price": "20000000"})[0]),
                           ["P_MARKET_GATE_BLOCKED:PRICE_NOT_EQUAL_REVISION_CLOSE"], "P_REFUSED")

    def test_P2f_namespace(self):
        rec = self.p(market(mapping=F.mapping(entries=((F.VENUE, F.K5_TICKER, "REAL_ISS3"),)))[0])
        self.assertIn("P_MARKET_GATE_BLOCKED:MAPPING_ENTITY_NOT_SYNTHETIC", rec["reasons"])
        rec = ps().admit_structure(cutoff=F.DECISION_AT, store=FactStore("REAL"), v3=W1_V3)
        self.assertReasons(rec, ["P_REAL_NAMESPACE_NOT_SUPPORTED"], "P_REFUSED")

    def test_P2g_purpose(self):
        mk, _ = market()
        self.assertReasons(self.p(mk, purpose="EXIT"), ["P_PURPOSE_NOT_SUPPORTED"], "P_REFUSED")
        self.assertReasons(self.p(market(decl_kw={"purpose": "EXIT"})[0]),
                           ["P_MARKET_GATE_BLOCKED:DECLARATION_SCHEMA_INVALID"], "P_REFUSED")

    def test_P2h_cutoff(self):
        mk, _ = market()
        rec = self.p(mk, cutoff="2026-04-14T11:00:00+00:00")
        self.assertLessEqual({"P_MARKET_GATE_BLOCKED:K5_REPORT_AFTER_DECISION", "P_MARKET_GATE_BLOCKED:RECEIPT_AFTER_DECISION"},
                             set(rec["reasons"]))
        self.assertReasons(self.p(mk, cutoff="2026-04-15T03:00:00"), ["P_CUTOFF_INVALID"], "P_REFUSED")

    def test_P2i_revision(self):
        mk, info = market()
        rec = self.p(market(decl_kw={"revision_id": info["revisions"][-2]["revision_id"]})[0])
        self.assertReasons(rec, ["P_MARKET_GATE_BLOCKED:PRICE_REVISION_NOT_SELECTED"], "P_REFUSED")

    def test_P2j_k5_tamper_and_digest(self):
        base, _ = market()
        b = base["bundle"]
        k0 = sorted(b["catalog_versions"])[0]
        cases = {
            "raw": ({"raw": flip(b["raw"], len(b["raw"]) // 2)}, "ValueError:Eligible receipt prefix hash mismatch"),
            "checkpoint": ({"checkpoint_journal_bytes": flip(b["checkpoint_journal_bytes"], len(b["checkpoint_journal_bytes"]) // 2)},
                           "ValueError:Exact checkpoint fields required"),
            "calendar": ({"calendar_bytes": flip(b["calendar_bytes"], len(b["calendar_bytes"]) // 2)},
                         "ValueError:Snapshot byte/hash mismatch"),
            "context": ({"context_bytes": flip(b["context_bytes"], len(b["context_bytes"]) // 2)},
                        "ValueError:Missing, oversized or mismatched window context"),
            "context_pin": ({"expected_context_sha256": "0" * 64}, "ValueError:Missing, oversized or mismatched window context"),
            "catalog": ({"catalog_versions": {**b["catalog_versions"], k0: flip(b["catalog_versions"][k0], 5)}},
                        "ValueError:Receipt catalog pin mismatch"),
        }
        for name, (patch, err) in cases.items():
            mk = dict(base, bundle={**b, **patch})
            rec = self.p(mk)
            self.assertReasons(rec, ["P_MARKET_GATE_BLOCKED:K5_REPLAY_ERROR"], "P_REFUSED")
            self.assertEqual(rec["market"]["k5_error"], err, name)
        mk = dict(base, bundle={k: v for k, v in b.items() if k != "calendar_bytes"})
        rec = self.p(mk)
        self.assertReasons(rec, ["P_MARKET_GATE_BLOCKED:K5_REPLAY_ERROR"], "P_REFUSED")
        self.assertEqual(rec["market"]["k5_error"], "KeyError:'calendar_bytes'")

    def test_P2k_market_input_shape(self):
        mk, _ = market()
        del mk["rules"]
        self.assertReasons(self.p(mk), ["P_MARKET_INPUT_INVALID:keys"], "P_REFUSED")

    def test_P2l_fact_structure(self):
        def p(store):
            return ps().admit_structure(cutoff=Q.DEMO_CUTOFF, store=store, v3=STEEL_V3, q08=True)
        self.assertReasons(p(w2(verified=False)[0]), [], "P_ADMITTED")
        self.assertReasons(p(w2(override={"capex_cash": {"value": "-9000", "scale": 6}}, verified=False)[0]),
                           ["P_FACT_SCALE_NOT_CONTRACT:Q08_READ_Q06.capex_cash"], "P_REFUSED")
        self.assertReasons(p(w2(override={"capex_cash": {"value": "9000"}}, verified=False)[0]),
                           ["P_FACT_SIGN_DOMAIN:Q08_READ_Q06.capex_cash"], "P_REFUSED")
        self.assertReasons(p(w2(drop=("cfo",), verified=False)[0]), ["P_FACT_NOT_AVAILABLE:V3_DERIVE_INPUTS.cfo"], "P_REFUSED")
        self.assertReasons(p(w2(override={"cash": {"currency": "USD"}}, verified=False)[0]),
                           ["P_FACT_UNIT_MISMATCH:V3_DERIVE_INPUTS.cash", "P_FACT_UNIT_MISMATCH:Q08_READ_Q06.cash"], "P_REFUSED")

    def test_P2m_store_tamper(self):
        store, _ = w2(verified=False)
        store.log[3]["id"] = "f" * 64
        rec = ps().admit_structure(cutoff=Q.DEMO_CUTOFF, store=store, v3=STEEL_V3, q08=True)
        self.assertReasons(rec, ["P_STORE_INTEGRITY:CHAIN_BROKEN:3"], "P_REFUSED")

    def test_P2n_structure_ok_but_no_evidence_is_not_s_pass(self):
        store, versions, meta = w1(verified=False)
        mk, _ = market()
        prec = ps().admit_structure(cutoff=F.DECISION_AT, market=mk, store=store, v3=W1_V3)
        srec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertEqual(prec["status"], "P_ADMITTED")
        self.assertEqual(srec["status"], "S_BLOCKED")

    def test_P2o_market_entity_vs_roster(self):
        mk, _ = market()
        rec = ps().admit_structure(cutoff=F.DECISION_AT, market=mk, store=w2(verified=False)[0], v3=STEEL_V3)
        self.assertReasons(rec, ["P_ENTITY_INCONSISTENT"], "P_REFUSED")

    def test_P0_config(self):
        cut = F.DECISION_AT
        mod, store = ps(), w1(verified=False)[0]
        with Spy() as spy:
            self.assertReasons(mod.admit_structure(cutoff=cut), ["P_NO_COMPONENT"], "P_REFUSED")
            self.assertReasons(mod.admit_structure(cutoff=cut, store=store), ["P_ROSTER_INVALID:EMPTY"], "P_REFUSED")
            self.assertReasons(mod.admit_structure(cutoff=cut, store=store,
                                                   v3={"fy": ("2025-01-01",), "entity": F.ENTITY, "scope": "CONSOLIDATED"}),
                               ["P_ROSTER_INVALID:V3_CONFIG"], "P_REFUSED")
        self.assertNotIn(("paper.py", "resolve_key"), spy.seen)
        self.assertNotIn(("q05q07_slice.py", "run_k5"), spy.seen)


# ================================================================== S0 — cấu hình (fail closed, không đọc)
class S0Tests(Base):
    def test_S0_config_refusals(self):
        store, _ = w2(verified=False)
        cut = Q.DEMO_CUTOFF
        cases = [
            (dict(cutoff=cut, purpose="EXIT", v3=STEEL_V3), ["S_PURPOSE_NOT_SUPPORTED"]),
            (dict(cutoff="2026-04-15T09:00:00", v3=STEEL_V3), ["S_CUTOFF_INVALID"]),
            (dict(cutoff=cut), ["S_NO_CONSUMER"]),
            (dict(cutoff=cut, v3={"fy": ("2025-01-01",), "entity": "SYNTH_STEEL", "scope": "CONSOLIDATED"}),
             ["S_ROSTER_INVALID:V3_CONFIG"]),
            (dict(cutoff=cut, v3=W1_V3, q08=True), ["S_ROSTER_INVALID:ENTITY_INCONSISTENT"]),
            (dict(cutoff=cut, v3=STEEL_V3, required_extra=("not a roster entry",)), ["S_ROSTER_INVALID:REQUIRED_EXTRA"]),
        ]
        mod, real = ps(), FactStore("REAL")
        with Spy() as spy:
            for kw, want in cases:
                self.assertReasons(mod.admit_semantics(store, **kw), want, "S_BLOCKED")
            self.assertReasons(mod.admit_semantics(real, cutoff=cut, v3=STEEL_V3), ["S_REAL_NAMESPACE_NOT_SUPPORTED"], "S_BLOCKED")
        self.assertNotIn(("paper.py", "resolve_key"), spy.seen)


# ================================================================== S1 — coverage consumer
class S1Tests(Base):
    def test_S1a_w2_actual_reads_match_roster(self):
        store, versions, rec = w2_verified()
        cut = Q.DEMO_CUTOFF
        self.assertEqual(rec["schema"], "ADR0035_S_SEMANTIC_ADMISSION_v1")
        self.assertReasons(rec, [], "S_ADMITTED")
        reads = {(r["consumer"], r["name"]): r for r in rec["reads"]}
        self.assertNotIn(None, {n for _, n in reads})
        facts, blocked = ORIG_READ(store, cut)
        self.assertEqual(blocked, [])
        self.assertEqual({n: r["version_id"] for (c, n), r in reads.items() if c == "Q08_READ_Q06"},
                         {n: f["version_id"] for n, f in facts.items()})
        self.assertEqual({n: r["version_id"] for (c, n), r in reads.items() if c == "V3_DERIVE_INPUTS"},
                         native_v3_inputs(store, cut, STEEL_V3))
        self.assertTrue(all(r["decision_at"] == cut and r["frame"] == "CANONICAL" and r["resolution"] == "RESOLVED"
                            for r in rec["reads"]))
        q = rec["consumer_outputs"]["Q08_READ_Q06"]
        self.assertEqual({n: sorted(d["inputs"]) for n, d in q["derived"].items()},
                         {n: sorted(v) for n, v in Q08_DERIVED.items()})
        self.assertEqual(sorted(q["derived"]["net_debt"]["leaves"]), ["cash", "debt_fixed", "debt_floating"])
        self.assertEqual({n: o["value"] for n, o in q["outputs"].items()}, {n: str(f["value"]) for n, f in facts.items()})
        v = rec["consumer_outputs"]["V3_DERIVE_INPUTS"]["derived"]
        self.assertEqual({n: sorted(d["leaves"]) for n, d in v.items()},
                         {"fcff_proxy": ["cfi", "cfo"], "net_debt": ["cash"], "shares": ["shares"]})
        extra = {r["name"]: r for r in rec["required_extra"]}
        self.assertEqual(set(extra), set(U_LITERAL))
        self.assertTrue(all(r["observation"] == "DIRECT_RESOLVE_NOT_CONSUMER_READ" and r["resolution"] == "RESOLVED"
                            for r in extra.values()))
        self.assertEqual(rec["closure"]["fact_ids"], sorted(frame_ids(store, cut)))
        self.assertEqual(rec["limits"], LOCKED_LIMITS)

    def test_S1b_w1_admitted_with_native_adjudication(self):
        store, versions, meta, h, rec = w1_verified()
        cut = F.DECISION_AT
        self.assertReasons(rec, [], "S_ADMITTED")
        self.assertLessEqual(set(h.supporting_fact_ids), set(rec["closure"]["fact_ids"]))
        fr = native_frame(store, cut)
        ids = sorted(set(native_v3_inputs(store, cut, W1_V3).values()) | set(h.supporting_fact_ids))
        cl = P.PaperDesk._closure(None, fr, ids)
        self.assertEqual(rec["closure"]["fact_ids"], cl)
        links, _ = P.cross_report_links(fr, store, cut)
        rep = analyze(fr, F.FULL, focus=cl, docmeta=store.docmeta.as_of(cut), lineage=P.lineage_index(store, cut), links=links)
        tainted = [c for c, _, i in rep["tainted_survivors"] if set(i) & set(cl)]
        relevant = [c for c, _, i in rep["survivors"] if set(i) & set(cl)] + tainted
        self.assertEqual(sorted(x["cid"] for x in rec["confusers"]["refuted"]), sorted(relevant))
        self.assertEqual(rec["confusers"]["unrefuted"], [])
        self.assertTrue(tainted)
        self.assertEqual(sorted(x["cid"] for x in rec["confusers"]["refuted"] if x["tainted"]), sorted(tainted))

    def test_S1c_omission(self):
        store, _, _ = w2_verified()
        with mock.patch.dict(Q.FACT_SPECS):
            del Q.FACT_SPECS["revenue_export_usd"]
            rec = s_w2(store)
        self.assertReasons(rec, ["S_ROSTER_ENTRY_NOT_READ:Q08_READ_Q06.revenue_export_usd"], "S_BLOCKED")

    def test_S1d_extra_q08_read(self):
        store, _, _ = w2_verified()
        with mock.patch.dict(Q.FACT_SPECS, {"np_parent": ("B02", "61", "FY", "VND_BN", "3800")}):
            rec = s_w2(store)
        self.assertReasons(rec, ["S_READ_NOT_REGISTERED:Q08_READ_Q06:B02.61.FY"], "S_BLOCKED")

    def test_S1e_extra_v3_read(self):
        store, _, _ = w2_verified()

        def drift(frame, store, decision_at, fy, entity, scope):
            P._lookup(frame, ("B03", "02", "FY"), fy, decision_at, store, entity, scope, "VND", dim="money")
            return ORIG_DERIVE(frame, store, decision_at, fy, entity, scope)
        with mock.patch.object(P, "derive_inputs", drift):
            rec = s_w2(store, q08=False)
        self.assertReasons(rec, ["S_READ_NOT_REGISTERED:V3_DERIVE_INPUTS:B03.02.FY"], "S_BLOCKED")

    def test_S1f_v3_outputs_not_from_reads(self):
        store, _, _ = w2_verified()

        def fake(frame, store, decision_at, fy, entity, scope):
            def pick(st, row):
                return next(f for f, i in frame.items() if (i.statement, i.row_code, i.p_end, i.entity) == (st, row, fy[1], entity))
            return {"fcff_proxy": {"formula": "fake", "inputs": [pick("B03", "20"), pick("B03", "30")], "value": Decimal(0)},
                    "net_debt": {"formula": "fake", "inputs": [pick("B01", "110")], "value": Decimal(0)},
                    "shares": {"formula": "fake", "inputs": [pick("NOTE_SHARES", "SHARES_OUT")], "value": Decimal(0)}}
        with mock.patch.object(P, "derive_inputs", fake):
            rec = s_w2(store, q08=False)
        self.assertReasons(rec, [f"S_ROSTER_ENTRY_NOT_READ:V3_DERIVE_INPUTS.{n}" for n in ("cfo", "cfi", "cash", "shares")]
                           + [f"S_OUTPUT_NOT_FROM_READ:V3_DERIVE_INPUTS.{n}" for n in ("fcff_proxy", "net_debt", "shares")],
                           "S_BLOCKED")

    def test_S1g_swallowed_refusal(self):
        store, _ = w2(drop=("revenue_export_usd",))
        with mock.patch.object(Q, "read_q06", lambda store, cutoff: (ORIG_READ(store, cutoff)[0], [])):
            rec = s_w2(store, v3=None)
        self.assertReasons(rec, ["S_READ_NOT_RESOLVED:Q08_READ_Q06.revenue_export_usd"], "S_BLOCKED")

    def test_S1h_forged_q08_output(self):
        store, _, _ = w2_verified()

        def forged(store, cutoff):
            facts, blocked = ORIG_READ(store, cutoff)
            facts = dict(facts)
            facts["revenue"] = {**facts["revenue"], "version_id": facts["da"]["version_id"]}
            return facts, blocked
        with mock.patch.object(Q, "read_q06", forged):
            rec = s_w2(store, v3=None)
        self.assertReasons(rec, ["S_OUTPUT_NOT_FROM_READ:Q08_READ_Q06.revenue"], "S_BLOCKED")

    def test_S1i_derived_structure_drift(self):
        store, _, _ = w2_verified()

        def drift(f):
            out = ORIG_QDERIVE(f)
            out["equity_bridge"] = {"value": 0, "unit": "VND_BN", "formula": "drift", "inputs": ["debt_like"]}
            return out
        with mock.patch.object(Q, "_derive", drift):
            rec = s_w2(store, v3=None)
        self.assertReasons(rec, ["S_DERIVED_STRUCTURE_DRIFT:Q08_READ_Q06.equity_bridge"], "S_BLOCKED")

    def test_S1j_declared_stale_version(self):
        store, versions = w2()
        cur = store.versions[versions["cash"].version_id]
        rev = replace(cur, locator=replace(cur.locator, row_label="row 110 (label corrected)"),
                      times=replace(cur.times, recorded_at="2026-04-05T00:00:00+00:00"), supersedes=cur.version_id,
                      revision_reason="synthetic label correction (ADR-0035 public test)")
        store.append(rev)
        verify(store, [rev.version_id], at="2026-04-06T00:00:00+00:00")
        rec = s_w2(store, declared_reads={"V3_DERIVE_INPUTS.cash": cur.version_id, "Q08_READ_Q06.cash": rev.version_id})
        self.assertReasons(rec, ["S_DECLARED_VERSION_MISMATCH:V3_DERIVE_INPUTS.cash"], "S_BLOCKED")
        rec = s_w2(store, declared_reads={"V3_DERIVE_INPUTS.debt": rev.version_id})
        self.assertReasons(rec, ["S_DECLARED_READ_UNKNOWN:V3_DERIVE_INPUTS.debt"], "S_BLOCKED")

    def test_S1k_stale_cutoff_read(self):
        store, _, _ = w2_verified()
        with mock.patch.object(Q, "read_q06", lambda store, cutoff: ORIG_READ(store, "2026-04-10T00:00:00+07:00")):
            rec = s_w2(store, v3=None)
        self.assertReasons(rec, ["S_READ_OUTSIDE_FRAME:Q08_READ_Q06:CUTOFF"], "S_BLOCKED")

    def test_S1l_swapped_frame(self):
        store, _, _ = w2_verified()

        def swapped(frame, store, decision_at, fy, entity, scope):
            cash = next(f for f, i in frame.items() if (i.statement, i.row_code) == ("B01", "110"))
            return ORIG_DERIVE(apply(frame, {cash: {"scale_exp": frame[cash].scale_exp - 3}}), store, decision_at, fy, entity, scope)
        with mock.patch.object(P, "derive_inputs", swapped):
            rec = s_w2(store, q08=False)
        self.assertReasons(rec, ["S_READ_OUTSIDE_FRAME:V3_DERIVE_INPUTS:FRAME"], "S_BLOCKED")

    def test_S1m_cross_report_link(self):
        store, _, _, doc, new = w3()
        rec = s_w1(store)
        self.assertReasons(rec, [], "S_ADMITTED")
        links = [tuple(x) for x in rec["closure"]["cross_report"]["links"]]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0][0], new["70"])
        self.assertLessEqual(set(links[0]), set(rec["closure"]["fact_ids"]))
        store, _, _, doc, _ = w3(amends=False)
        self.assertReasons(s_w1(store), [f"S_CROSS_REPORT_LINK_MISSING:{doc[:12]}:NO_B01_110_IN_COHORT"], "S_UNKNOWN")

    def test_S1n_confuser_skip(self):
        store, _, _ = w2_verified()
        rec = s_w2(store, max_confusers=1)
        self.assertEqual(rec["status"], "S_UNKNOWN")
        self.assertEqual(len(rec["reasons"]), 1)
        self.assertTrue(rec["reasons"][0].startswith("S_CONFUSER_COVERAGE_INCOMPLETE:skipped="))

    def test_S1o_debt_like_required_missing(self):
        store, _ = w2(drop=("debt_like",))
        self.assertReasons(s_w2(store, required_extra=u_steel()), ["S_REQUIRED_FACT_MISSING:U_DECLARED.debt_like"], "S_BLOCKED")
        prec = ps().admit_structure(cutoff=Q.DEMO_CUTOFF, store=store, v3=STEEL_V3, q08=True, required_extra=u_steel())
        self.assertReasons(prec, ["P_FACT_NOT_AVAILABLE:U_DECLARED.debt_like"], "P_REFUSED")

    def test_S1p_u_roster_on_w1(self):
        store, versions, meta, h, _ = w1_verified()
        missing = ("debt_like", "other_claims", "debt_fixed", "debt_floating", "dilutive_potential")
        self.assertReasons(s_w1(store, hypothesis=h, required_extra=u_w1()),
                           [f"S_REQUIRED_FACT_MISSING:U_DECLARED.{n}" for n in missing], "S_BLOCKED")
        prec = ps().admit_structure(cutoff=F.DECISION_AT, store=store, v3=W1_V3, required_extra=u_w1())
        self.assertReasons(prec, [f"P_FACT_NOT_AVAILABLE:U_DECLARED.{n}" for n in missing], "P_REFUSED")

    def test_S1q_no_u_claim(self):
        _, _, rec = w2_verified()
        self.assertEqual(rec["limits"]["u_integration"], "NOT_IMPLEMENTED")
        v3_statements = {r["key"]["statement"] for r in rec["reads"] if r["consumer"] == "V3_DERIVE_INPUTS"}
        self.assertEqual(v3_statements, {"B03", "B01", "NOTE_SHARES"})
        self.assertFalse(any(r["consumer"] == "U_DECLARED" for r in rec["reads"]))


# ================================================================== S2 — ngữ nghĩa
class S2Tests(Base):
    def test_S2a_unverified_vs_verified(self):
        store, versions, meta = w1(verified=False)
        rec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertTrue(all(r.startswith(("S_EVIDENCE_", "S_CONFUSER_UNREFUTED:")) for r in rec["reasons"]))
        for fid in native_v3_inputs(store, F.DECISION_AT, W1_V3).values():
            self.assertIn(ev_reason(fid), rec["reasons"])
        self.assertEqual(w1_verified()[4]["status"], "S_ADMITTED")

    def test_S2b_sign_b0309(self):
        store, versions = w2(override={"chg_receivables": {"value": "1000"}}, skip=("chg_receivables",))
        x = versions["chg_receivables"].version_id
        prec = ps().admit_structure(cutoff=Q.DEMO_CUTOFF, store=store, v3=STEEL_V3, q08=True)
        self.assertEqual(prec["status"], "P_ADMITTED")
        rec = s_w2(store)
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertConcernsOnly(rec, [x])
        self.assertLessEqual({ev_reason(x), "S_CONFUSER_UNREFUTED:SIGN:SIGN"}, set(rec["reasons"]))
        self.assertEqual(rec["consumer_outputs"]["Q08_READ_Q06"]["outputs"]["chg_receivables"]["value"], "1000")

    def test_S2c_scale_b0321_unit(self):
        store, _ = w2(override={"capex_cash": {"value": "-9000", "scale": 6}})
        self.assertReasons(s_w2(store), ["S_READ_TYPE_NOT_CONTRACT:Q08_READ_Q06.capex_cash:scale_exp"], "S_BLOCKED")

    def test_S2d_scale_b0321_value(self):
        store, versions = w2(override={"capex_cash": {"value": "-9000000"}}, skip=("capex_cash",))
        x = versions["capex_cash"].version_id
        self.assertEqual(ps().admit_structure(cutoff=Q.DEMO_CUTOFF, store=store, v3=STEEL_V3, q08=True)["status"], "P_ADMITTED")
        rec = s_w2(store)
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertConcernsOnly(rec, [x])
        self.assertIn(ev_reason(x), rec["reasons"])

    def test_S2e_partial_line_item_tainted_confuser(self):
        store, versions, meta = w1(verified=False)
        cut = F.DECISION_AT
        h = F.hypothesis(meta, versions)
        fr = native_frame(store, cut)
        cl = P.PaperDesk._closure(None, fr, sorted(set(native_v3_inputs(store, cut, W1_V3).values()) | set(h.supporting_fact_ids)))
        rep = analyze(fr, F.FULL, focus=cl, docmeta=store.docmeta.as_of(cut), lineage=P.lineage_index(store, cut), links=[])
        tainted = sorted((c, i) for c, _, i in rep["tainted_survivors"] if c.startswith("SWAP_TAINTED:") and set(i) & set(cl))
        x = sorted(set(tainted[0][1]) & set(cl))[0]
        verify(store, [f for f in frame_ids(store, cut) if f != x])
        verify(store, [x], dims=tuple(d for d in SEVEN if d != "LINE_ITEM"))
        rec = s_w1(store, hypothesis=h)
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertConcernsOnly(rec, [x])
        self.assertLessEqual({ev_reason(x, "LINE_ITEM"), "S_CONFUSER_UNREFUTED:SWAP_TAINTED:LINE_ITEM"}, set(rec["reasons"]))

    def test_S2f_conflicted_evidence(self):
        store, versions, meta = w1()
        cash = versions["B01_25_110"].version_id
        verify(store, [cash], at="2026-04-02T00:00:00+00:00", dims=("SIGN",), result="FAIL")
        rec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertConcernsOnly(rec, [cash])
        self.assertIn(ev_reason(cash, "SIGN", "CONTRADICTED"), rec["reasons"])

    def test_S2g_native_steel_contradiction(self):
        rec = ps().admit_semantics(Q.demo_store(), cutoff=Q.DEMO_CUTOFF, q08=True)
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertIn("S_CONSTRAINT_CONTRADICTED:" + SCOPE_SIG, rec["reasons"])
        rec = ps().admit_semantics(Q.demo_store(), cutoff=Q.DEMO_CUTOFF, q08=True, v3=STEEL_V3)
        self.assertLessEqual({"S_CONSTRAINT_CONTRADICTED:" + SCOPE_SIG,
                              "S_READ_REFUSED:V3_DERIVE_INPUTS:NOT_AVAILABLE_AT_DECISION:B03:20:2025-12-31:money"},
                             set(rec["reasons"]))
        store, _ = w2(extra_rows=False)
        self.assertReasons(s_w2(store, v3=None), ["S_CONSTRAINT_CONTRADICTED:" + SCOPE_SIG], "S_BLOCKED")

    def _w1_mutated(self, mutate):
        store, versions, meta = w1(mutate=mutate)
        cut = F.DECISION_AT
        fr = native_frame(store, cut)
        links, _ = P.cross_report_links(fr, store, cut)
        ev = evaluate(fr, F.FULL, store.docmeta.as_of(cut), lineage=P.lineage_index(store, cut), links=links)
        return store, versions, meta, ev

    def test_S2h_b0340_contradiction(self):
        store, versions, meta, ev = self._w1_mutated(lambda v: {"B03_FY25_40": replace(
            v["B03_FY25_40"], quantity=Quantity(v["B03_FY25_40"].quantity.value + 5, MONEY_M))})
        bad = sorted(c for c, (ok, _) in ev.items() if ok is False)
        self.assertEqual(len(bad), 1)
        self.assertTrue(bad[0].startswith("B03_50@"))
        self.assertReasons(s_w1(store, hypothesis=F.hypothesis(meta, versions)), ["S_CONSTRAINT_CONTRADICTED:" + bad[0]], "S_BLOCKED")

    def test_S2i_rounding_unknown(self):
        store, versions, meta, ev = self._w1_mutated(lambda v: {"B03_FY25_40": replace(v["B03_FY25_40"], rounding=None)})
        unk = sorted(c for c, (ok, _) in ev.items() if ok is None)
        self.assertEqual(len(unk), 1)
        self.assertTrue(unk[0].startswith("B03_50@"))
        self.assertReasons(s_w1(store, hypothesis=F.hypothesis(meta, versions)), ["S_CONSTRAINT_UNKNOWN:" + unk[0]], "S_UNKNOWN")


# ================================================================== S3 — authority as-of
class S3Tests(Base):
    def test_S3a_positive_evidence_recorded_not_upgraded(self):
        _, _, _, _, rec = w1_verified()
        self.assertEqual(rec["status"], "S_ADMITTED")
        for fid in rec["closure"]["fact_ids"]:
            st = rec["evidence"][fid]
            self.assertTrue(all(st[d] == "VERIFIED:INDEPENDENT_REEXTRACT" for d in SEVEN), st)
            self.assertEqual((st["AVAILABILITY"], st["SOURCE_AUTHENTIC"]), ("TIMESTAMPED_UNANCHORED", "UNCHECKED"))

    def _w1_cash(self):
        store, versions, meta = w1(skip=("B01_25_110",))
        return store, versions, meta, versions["B01_25_110"].version_id

    def test_S3b_unbound_artifact(self):
        store, versions, meta, cash = self._w1_cash()
        verify(store, [cash], bind_to=versions["B03_FY25_20"].version_id)
        rec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertConcernsOnly(rec, [cash])
        self.assertIn(ev_reason(cash), rec["reasons"])

    def test_S3c_self_verification_and_control(self):
        store, versions = w2(extractor={"chg_receivables": "openai"})
        x = versions["chg_receivables"].version_id
        rec = s_w2(store)
        self.assertConcernsOnly(rec, [x])
        self.assertIn(ev_reason(x), rec["reasons"])
        store, versions = w2(extractor={"chg_receivables": "openai"}, verifiers=("anthropic",), skip=("chg_receivables",))
        verify(store, [versions["chg_receivables"].version_id], verifier=ANTHROPIC, provider="anthropic")
        self.assertReasons(s_w2(store), [], "S_ADMITTED")

    def test_S3d_late_evidence(self):
        store, versions, meta, cash = self._w1_cash()
        verify(store, [cash], at=AFTER_CUTOFF)
        rec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertConcernsOnly(rec, [cash])
        self.assertIn(ev_reason(cash), rec["reasons"])

    def test_S3e_revoked_and_control(self):
        store, versions, meta = w1()
        store.trust.revoke(F.VERIFIER, "ADR-0035 public test revocation", known_at="2026-04-10T00:00:00+00:00")
        rec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertEqual(rec["status"], "S_BLOCKED")
        self.assertTrue(all(r.startswith(("S_EVIDENCE_", "S_CONFUSER_UNREFUTED:")) for r in rec["reasons"]))
        for fid in native_v3_inputs(store, F.DECISION_AT, W1_V3).values():
            self.assertIn(ev_reason(fid), rec["reasons"])
        store, versions, meta = w1()
        store.trust.revoke(F.VERIFIER, "ADR-0035 public test revocation", known_at=AFTER_CUTOFF)
        self.assertReasons(s_w1(store, hypothesis=F.hypothesis(meta, versions)), [], "S_ADMITTED")

    def test_S3f_new_version_does_not_borrow_pass(self):
        store, versions, meta = w1()
        cur = store.versions[versions["B01_25_110"].version_id]
        rev = replace(cur, locator=replace(cur.locator, row_label=cur.locator.row_label + " (label corrected)"),
                      times=replace(cur.times, recorded_at="2026-04-05T00:00:00+00:00"), supersedes=cur.version_id,
                      revision_reason="synthetic locator label correction (ADR-0035 public test)")
        store.append(rev)
        rec = s_w1(store, hypothesis=F.hypothesis(meta, versions))
        self.assertConcernsOnly(rec, [rev.version_id])
        self.assertIn(ev_reason(rev.version_id), rec["reasons"])
        cash_read = [r for r in rec["reads"] if (r["consumer"], r["name"]) == ("V3_DERIVE_INPUTS", "cash")]
        self.assertEqual([r["version_id"] for r in cash_read], [rev.version_id])
        self.assertNotIn(cur.version_id, rec["closure"]["fact_ids"])

    def test_S3g_store_tamper(self):
        store, versions = w2()
        store.events[0] = replace(store.events[0], dimensions=SEVEN + ("SOURCE_AUTHENTIC",))
        self.assertReasons(s_w2(store), ["S_STORE_INTEGRITY:EVENT_NOT_LOGGED:0"], "S_BLOCKED")
        store, versions = w2()
        fid = versions["da"].version_id
        store.versions[fid] = replace(store.versions[fid], quantity=Quantity(Decimal("5001"), Unit("money", "VND", 9)))
        self.assertReasons(s_w2(store), [f"S_STORE_INTEGRITY:VERSION_ID_MISMATCH:{fid[:12]}"], "S_BLOCKED")


# ================================================================== R — replay/refusal/wire
class RTests(Base):
    KW = dict(cutoff=Q.DEMO_CUTOFF, v3=STEEL_V3, q08=True)

    def fresh(self):
        store, versions = w2()
        return store, versions, ps().admit_semantics(store, required_extra=u_steel(), **self.KW)

    def recheck(self, rec, store, **kw):
        args = dict(self.KW, required_extra=u_steel())
        args.update(kw)
        return ps().recheck_semantics(rec, store, **args)

    def test_R1_determinism(self):
        store, _, rec = self.fresh()
        again = ps().admit_semantics(store, required_extra=u_steel(), **self.KW)
        self.assertEqual(rec, again)
        self.assertEqual(ps().to_wire(rec), ps().to_wire(again))
        w1s = w1()[0]
        mk, _ = market()
        a = ps().admit_structure(cutoff=F.DECISION_AT, market=mk, store=w1s, v3=W1_V3)
        b = ps().admit_structure(cutoff=F.DECISION_AT, market=mk, store=w1s, v3=W1_V3)
        self.assertEqual((a["admission_sha256"], ps().to_wire(a)), (b["admission_sha256"], ps().to_wire(b)))

    def test_R2_recheck_same_snapshot(self):
        store, _, rec = self.fresh()
        self.assertEqual(self.recheck(rec, store), {"status": "REPLAY_MATCH", "fields": []})
        mk = c_locator_market()
        prec = ps().admit_structure(cutoff=F.DECISION_AT, market=mk)
        self.assertEqual(prec["status"], "P_REFUSED")
        self.assertEqual(ps().recheck_structure(prec, cutoff=F.DECISION_AT, market=mk), {"status": "REPLAY_MATCH", "fields": []})

    def test_R3_append_after_cutoff_keeps_record(self):
        store, versions, rec = self.fresh()
        kept = copy.deepcopy(rec)
        da = versions["da"].version_id
        verify(store, [da], at=AFTER_CUTOFF)
        cur = store.versions[da]
        store.append(replace(cur, locator=replace(cur.locator, row_label="row 02 (late correction)"),
                             times=replace(cur.times, recorded_at="2026-04-21T00:00:00+00:00"), supersedes=da,
                             revision_reason="synthetic late correction (ADR-0035 public test)"))
        self.assertEqual(self.recheck(rec, store), {"status": "REPLAY_MATCH", "fields": []})
        self.assertEqual(rec, kept)

    def test_R4_backdate_refused_by_store(self):
        store, versions, rec = self.fresh()
        cur = store.versions[versions["da"].version_id]
        with self.assertRaises(ValueError):
            store.append(replace(cur, locator=replace(cur.locator, row_label="row 02 (backdated)"),
                                 times=replace(cur.times, recorded_at="2026-03-31T00:00:00+00:00"), supersedes=cur.version_id,
                                 revision_reason="synthetic backdate attempt (ADR-0035 public test)"))
        self.assertEqual(self.recheck(rec, store), {"status": "REPLAY_MATCH", "fields": []})

    def test_R5_valid_append_before_cutoff_changes_pins(self):
        store, versions, rec = self.fresh()
        verify(store, [versions["da"].version_id], at="2026-04-10T00:00:00+00:00")
        out = self.recheck(rec, store)
        self.assertEqual(out["status"], "INPUT_PIN_MISMATCH")
        self.assertIn("snapshot.store_head_at_cutoff", out["fields"])

    def test_R6_no_reuse_for_other_context(self):
        store, versions, rec = self.fresh()
        for kw, field in ((dict(cutoff="2026-04-16T09:00:00+07:00"), "context.cutoff"), (dict(purpose="EXIT"), "context.purpose"),
                          (dict(q08=False), "inputs.roster_sha256"),
                          (dict(declared_reads={"V3_DERIVE_INPUTS.cash": versions["cash"].version_id}), "inputs.declared_reads_sha256")):
            out = self.recheck(rec, store, **kw)
            self.assertEqual(out["status"], "INPUT_PIN_MISMATCH", kw)
            self.assertIn(field, out["fields"], kw)
        mk, _ = market()
        prec = ps().admit_structure(cutoff=F.DECISION_AT, market=mk)
        other, _ = market(20010)
        out = ps().recheck_structure(prec, cutoff=F.DECISION_AT, market=other)
        self.assertEqual(out["status"], "INPUT_PIN_MISMATCH")
        self.assertIn("inputs.bundle_digest", out["fields"])

    def test_R7_tamper_forge_code_not_a_record(self):
        store, _, rec = self.fresh()
        kept = copy.deepcopy(rec)
        t = copy.deepcopy(rec)
        t["status"] = "S_BLOCKED"
        self.assertEqual(self.recheck(t, store)["status"], "RECORD_DIGEST_MISMATCH")
        f = copy.deepcopy(rec)
        f["status"], f["reasons"] = "S_BLOCKED", ["S_FORGED"]
        f["admission_sha256"] = sha({k: v for k, v in f.items() if k != "admission_sha256"})
        self.assertEqual(self.recheck(f, store)["status"], "RECOMPUTATION_DIFFERS")
        with mock.patch.object(ps(), "code_pins", lambda: {"seam": "0" * 64}):
            self.assertEqual(self.recheck(rec, store)["status"], "RUNNING_CODE_DIFFERS")
        mk, _ = market()
        prec = ps().admit_structure(cutoff=F.DECISION_AT, market=mk)
        for bad in ("x", {}, prec):
            self.assertEqual(self.recheck(bad, store)["status"], "NOT_A_RECORD")
        self.assertEqual(rec, kept)

    def test_R8_wire(self):
        _, _, rec = self.fresh()
        data = ps().to_wire(rec)
        self.assertIsInstance(data, bytes)
        self.assertEqual(data, canonical(rec))
        self.assertEqual(ps().from_wire(data), (rec, None))
        prec = ps().admit_structure(cutoff=F.DECISION_AT, market=c_locator_market())
        back, err = ps().from_wire(ps().to_wire(prec))
        self.assertIsNone(err)
        self.assertEqual(back, prec)
        self.assertEqual((back["reasons"], back["market"]["k5_error"]), (["P_MARKET_GATE_BLOCKED:K5_REPLAY_ERROR"], C_K5_ERROR))
        cases = [
            ("text", "WIRE_NOT_BYTES"),
            (b" " * (8 * 1024 * 1024 + 1), "WIRE_TOO_LARGE"),
            (b"\xff\xfe", "WIRE_NOT_UTF8"),
            (b"{", "WIRE_JSON_INVALID"),
            (b'{"a":1,"a":2}', "WIRE_DUPLICATE_KEY"),
            (b'{"a":1.5}', "WIRE_NUMBER_NOT_INTEGER"),
            (b'{"a":NaN}', "WIRE_NUMBER_NOT_INTEGER"),
            (json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=False).encode(), "WIRE_NOT_CANONICAL"),
            (canonical({**rec, "schema": "X"}), "WIRE_SCHEMA_UNKNOWN"),
            (canonical({**rec, "status": "S_BLOCKED"}), "WIRE_DIGEST_MISMATCH"),
        ]
        for data, code in cases:
            self.assertEqual(ps().from_wire(data), (None, code), code)


# ================================================================== G — bảo toàn
class GTests(Base):
    def test_G1_no_evaluator_valuation_or_decision(self):
        mod = ps()
        store, versions, meta = w1()
        h = F.hypothesis(meta, versions)
        store2, _ = w2()
        mk, _ = market()
        u = u_steel()
        with Spy() as spy:
            mod.admit_structure(cutoff=F.DECISION_AT, market=mk, store=store, v3=W1_V3)
            mod.admit_semantics(store, cutoff=F.DECISION_AT, v3=W1_V3, hypothesis=h)
            mod.admit_semantics(store2, cutoff=Q.DEMO_CUTOFF, v3=STEEL_V3, q08=True, required_extra=u)
        self.assertEqual(spy.forbidden(), set())
        required = {("paper.py", "resolve_key"), ("paper.py", "derive_inputs"), ("paper.py", "cross_report_links"),
                    ("paper.py", "_closure"), ("q08q10_slice.py", "read_q06"), ("q08q10_slice.py", "_derive"),
                    ("q05q07_slice.py", "run_k5"), ("q05q07_slice.py", "market_gate"),
                    ("market_window.py", "audit_checkpointed_window"), ("constraints.py", "analyze"),
                    ("constraints.py", "evaluate"), ("hypothesis.py", "validate_for_decision"), ("facts_v2.py", "status")}
        self.assertLessEqual(required, spy.seen)
        self.assertIs(spy.after, spy.hook)

    def test_G2_no_writes_and_restored(self):
        mod = ps()
        store, versions, meta = w1()
        h = F.hypothesis(meta, versions)
        mk, _ = market()
        before_store, before_mk = store_state(store), copy.deepcopy(mk)
        prof = sys.getprofile()
        mod.admit_structure(cutoff=F.DECISION_AT, market=mk, store=store, v3=W1_V3)
        rec = mod.admit_semantics(store, cutoff=F.DECISION_AT, v3=W1_V3, hypothesis=h)
        mod.recheck_semantics(rec, store, cutoff=F.DECISION_AT, v3=W1_V3, hypothesis=h)
        self.assertEqual(store_state(store), before_store)
        self.assertEqual(mk, before_mk)
        self.assertIs(sys.getprofile(), prof)
        self.assertIs(P.derive_inputs, ORIG_DERIVE)
        self.assertIs(Q.read_q06, ORIG_READ)
        self.assertIs(Q._derive, ORIG_QDERIVE)

    def test_G3_limits_and_no_action_keys(self):
        mod = ps()
        _, _, rec_w2 = w2_verified()
        mk, _ = market()
        recs = [rec_w2, w1_verified()[4],
                mod.admit_structure(cutoff=F.DECISION_AT, market=mk),
                mod.admit_structure(cutoff=F.DECISION_AT, market=c_locator_market()),
                mod.admit_structure(cutoff=F.DECISION_AT),
                mod.admit_semantics(FactStore("REAL"), cutoff=F.DECISION_AT, v3=W1_V3),
                s_w2(w2_verified()[0], max_confusers=1)]
        self.assertEqual({r["status"] for r in recs}, {"S_ADMITTED", "P_ADMITTED", "P_REFUSED", "S_BLOCKED", "S_UNKNOWN"})
        for r in recs:
            self.assertEqual(r["limits"], LOCKED_LIMITS)
            bad = sorted({k for k in all_keys(r) if k != "actual_executable_quantity"
                          and Q.FORBIDDEN_KEY_TOKENS & set(k.lower().split("_"))})
            self.assertEqual(bad, [], r["schema"])
            self.assertFalse({"BUY", "SELL"} & set(all_strings(r)))


if __name__ == "__main__":
    unittest.main()
