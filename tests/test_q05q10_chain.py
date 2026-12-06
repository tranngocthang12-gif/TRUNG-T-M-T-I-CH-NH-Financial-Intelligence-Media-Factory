"""Chuỗi Q05–Q10 trên CÙNG một issuer SYNTH_STEEL: K5 → Q06 → Q08 → Q09 → Q07 giấy, Q10 tư vấn (SYNTHETIC ONLY).

Viết TRƯỚC khi có delta (RED trên main 1d60695), chạy lại sau delta (GREEN). Không ép BUY, không ép qualified: kỳ vọng
của ca ảnh chụp là điều cổng V3 nói, kể cả khi cổng chặn. Số liệu là fixture synthetic công khai của q08q10_slice;
giá 12800 lấy từ fixture điều phối (không hiệu chỉnh). Ca 'hoàn thiện khai báo' dùng store riêng trong bộ nhớ.
"""
import copy
import dataclasses
import hashlib
import json
import pathlib
import sys
import unittest
from decimal import Decimal
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
MAIN = str(HERE.parent)
sys.path[:0] = [str(HERE), MAIN]

from decision_support import q05q07_slice as S5                                     # noqa: E402
from decision_support import q08q10_slice as A                                      # noqa: E402
from decision_support.decision import evaluate_case                                 # noqa: E402
from decision_support.policy import load_policy                                     # noqa: E402
from decision_support.q0607.constraints import apply, confusers                     # noqa: E402
from decision_support.q0607.facts_v2 import FactStore, FactVersion, LineItem, Locator, Period, Times   # noqa: E402
from decision_support.q0607.hypothesis import Falsifier, HypothesisVersion          # noqa: E402
from decision_support.q0607.paper import Market, build_case, derive_inputs, evaluator_pin, running_code_pins  # noqa: E402
from decision_support.q0607.synth import populate                                   # noqa: E402
from decision_support.q0607.units import Quantity, Rounding, Unit                   # noqa: E402
import _q05q07_fixtures as F                                                        # noqa: E402

try:
    from decision_support import q05q10_chain as C                                  # noqa: E402
    C_ERR = None
except ImportError as exc:                       # RED: mỗi ca báo riêng, không gộp thành lỗi thu thập
    C, C_ERR = None, exc

POLICY = load_policy(pathlib.Path(MAIN))
B1_EXPECTED = json.loads((HERE / "_q05q10_b1_expected.json").read_text(encoding="utf-8"))
WITNESS_PRICE = B1_EXPECTED["witness"]["price"]


def witness_assumptions():
    """B1: bộ giả định witness khai riêng (miền đảo và luật quyết định giữ nguyên); xem _q05q10_b1_expected.json."""
    a = A.demo_assumptions()
    for k, v in B1_EXPECTED["witness"]["overrides"].items():
        a[k] = dict(a[k], value=v)
    return a
TEMPLATE = json.loads((pathlib.Path(MAIN) / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
CUT = F.DECISION_AT                              # 2026-04-15T03:00:00+00:00, mốc của ảnh chụp điều phối
ENTITY, TICKER, SCOPE = A.ENTITY, "SYNTHSTEEL", A.SCOPE
FY = (A.BASE_START, A.BASE_END)
SNAP_PRICE = 12800
EXPIRY = "2027-04-30T00:00:00+00:00"
VERIFY_DIMS = ("LINE_ITEM", "SCALE_UNIT", "SIGN")
SNAP_MARKET = Market("2026-04-14", "2026-04-14T12:00:00+00:00", 12800.0, 5e10, 1e10, 5e9, 0, 0.0, 1)
Q0607_PINS = {
    "__init__.py": "d1a344b6ab6a9c1499323c7a2063872f559987983b4d3bf67537fd550e23a4a6",
    "ablation.py": "1a3709ab0c30e9ab5d534873c86e2df9f991a3d256a167bfd0c78616b308a229",
    "constraints.py": "63b78940c1b3b7fdc81936359997288ed03baa693e59c8e014ceea4ef3e4ebeb",
    "facts_v2.py": "b232f084ba24b6c745c444b339efab224e2b32bc5d952da66c125d12206febfb",
    "hypothesis.py": "8c45e0dd8b23185fd5267d58b2e7fc7cf456267232c152b257da382470613165",
    "kernel.py": "759bfeaeefc75f9f522e3daa1f91af673ddd1bd675bf39415e98421df2a7bde2",
    "paper.py": "e78d3c290c6fa194307fd70343dbc07f3aaa481bb3a498b9435cd013937c7690",
    "postmortem.py": "54053bbd799e46ff5966ab300488e8d098f8c3bb81d38b9f39877e4f51f4bd62",
    "registry.py": "d949b0a5b741f092b89db76084c189a1d22493650a540254b8503e5feece1601",
    "synth.py": "93ac37e5745f4662b7dc91beb7b1cf0e98584b529f931aa9e05d25557de9fb37",
    "units.py": "10563978677fe0e98dedbef8478c766e65aa329618959a26c65f721c37b702f5",
    "view.py": "ff49b21e54d5ca65242780c6399d4c7db2263ec6efd4101b82909acb4f09ad01",
}


def need_chain():
    if C is None:
        raise AssertionError(f"Q05Q10_CHAIN_NOT_IMPLEMENTED: {C_ERR}")
    return C


# ------------------------------------------------------------------ store SYNTH_STEEL và biến thể khai báo
def add_fact(versions, name, st, row, basis, unit, value, *, times=None):
    ref = versions["revenue"]
    dim, ccy, scale = A.UNIT_DEFS[unit]
    start = A.BASE_START if basis == "FY" else A.BASE_END
    versions[name] = FactVersion(
        A.NAMESPACE, ENTITY, LineItem(st, "TT200", row), Period(start, A.BASE_END, basis), SCOPE,
        Quantity(Decimal(value), Unit(dim, ccy, scale)),
        Locator(ref.locator.doc_sha256, 1, st, f"row {row}", row, "FY2025", f"{start}..{A.BASE_END}|{basis}", SCOPE),
        times or ref.times, "SYNTHETIC_STEEL_FY2025", "deterministic_tool", relation="ORIGINAL", authority="ISSUER",
        rounding=Rounding("EXACT", 0))


def correction(old, *, value=None, recorded="2026-04-10T10:05:00+07:00", unit=None, reason="synthetic re-extraction"):
    q = old.quantity if value is None else Quantity(Decimal(value), unit or old.quantity.unit)
    t = Times("2026-04-10T09:00:00+07:00", "2026-04-10T09:30:00+07:00", "2026-04-10T10:00:00+07:00", recorded) \
        if recorded < "2026-04-16" else Times("2026-04-16T09:00:00+07:00", "2026-04-16T09:30:00+07:00",
                                               "2026-04-16T10:00:00+07:00", recorded)
    return dataclasses.replace(old, quantity=q, times=t, supersedes=old.version_id, revision_reason=reason)


def steel(*, complete=False, trusted=False, drop=(), extra=None, corrections=()):
    versions, meta, known = A.steel_fixture()
    if complete:     # khai báo hoàn thiện fixture: bảng B02 hợp nhất có dòng 60/61/62 (chữ ký phạm vi của V3)
        add_fact(versions, "np", "B02", "60", "FY", "VND_BN", "6600")
        add_fact(versions, "np_parent", "B02", "61", "FY", "VND_BN", "6600")
        add_fact(versions, "np_nci", "B02", "62", "FY", "VND_BN", "0")
    for name in drop:
        versions.pop(name)
    for name, spec in (extra or {}).items():
        add_fact(versions, name, *spec)
    store = populate(FactStore("SYNTHETIC", trust=F.trust()) if trusted else FactStore("SYNTHETIC"), versions, meta, known)
    if trusted:
        F.verify(store, versions, names=tuple(versions), dims=VERIFY_DIMS)
    for name, kw in corrections:
        new = correction(versions[name], **kw)
        store.append(new)
        versions[name + "__corrected"] = new
    return store, versions


def hypothesis(versions, *, created=CUT, expires=EXPIRY, entity=ENTITY, extra_falsifiers=(), support=("revenue",)):
    rv = versions["revenue"]
    fk = list(rv.key)
    fk[3:6] = ["2026-01-01", "2026-12-31", "FY"]
    deadline = min(EXPIRY, expires) if expires > CUT else expires
    return HypothesisVersion(
        "SYNTHETIC", entity, "Synthetic: revenue retention under FX scenarios", ("revenue FY2026 >= FY2025",),
        tuple(versions[s].version_id for s in support), (), "Not asserted; valuation is conditional",
        ("revenue contraction",),
        (Falsifier("F_STEEL_REV", "MECHANISM", tuple(fk), ">=", rv.quantity.base(), deadline, "synthetic revenue test",
                   Unit("money", "VND", 0)),) + tuple(extra_falsifiers),
        ("B02.10 FY2026",), created, expires)


class Run:
    """Một lần chạy đầy đủ qua ChainSlice (K5 + cổng thị trường + bàn Q07 + Q10 tư vấn)."""

    def __init__(self, store, versions, *, price=SNAP_PRICE, decl_kw=None, map_entity=ENTITY, hyp=None, entity=ENTITY,
                 assumptions=None, ledger="LOAD", decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY):
        Ch = need_chain()
        self.store, self.versions = store, versions
        self.bundle, km = F.entry_window(int(price), ticker=TICKER)
        rev = km["latest_known"][F.ENTRY_SESSIONS[-1]]
        self.decl = F.declaration(rev, entity=ENTITY, k5_ticker=TICKER, **(decl_kw or {}))
        self.mapping = F.mapping(entries=((F.VENUE, TICKER, map_entity),))
        self.h = hyp or hypothesis(versions)
        self.assumptions = assumptions or A.demo_assumptions()
        self.ledger = A.load_ledger() if ledger == "LOAD" else ledger
        self.slice = Ch.ChainSlice(store=store, template=TEMPLATE, policy=POLICY, evaluate_case=evaluate_case,
                                   enabled=F.FULL, assumptions=self.assumptions, ledger=self.ledger)
        self.slice.register_hypothesis(self.h)
        self.chain, self.rec, self.v3 = self.slice.decide_chain(
            k5_bundle=self.bundle, declaration=self.decl, mapping=self.mapping, hypothesis=self.h, entity=entity,
            decision_at=decision_at, valid_until=valid_until, fy=fy, scope=SCOPE)

    @property
    def reasons(self):
        return self.v3["q06_gate"]["reasons"] if self.v3 else []

    @property
    def base_val(self):
        t = self.chain["valuation_trace"]
        return t[0] if t and t[0]["reading"] == "BASE" else None


def desk_case(store, market=SNAP_MARKET):
    """Case v3 và card cách đọc gốc, dựng bởi ChainDesk (không gọi lát cắt)."""
    Ch = need_chain()
    desk = Ch.ChainDesk(evaluate_case, POLICY, TEMPLATE, store, F.FULL, assumptions=A.demo_assumptions())
    card, case, derived = desk._card(desk.frame(CUT), ENTITY, market, CUT, F.VALID_UNTIL, FY, SCOPE)
    return desk, card, case, derived


def vps(case, sid):
    return Fraction(next(s for s in case["valuation_input"]["scenarios"] if s["name"] == sid)["value_per_share"])


_CACHE = {}


def cached(key, fn):
    if key not in _CACHE:
        _CACHE[key] = fn()
    return _CACHE[key]


def snapshot_run():
    return cached("snap", lambda: Run(*steel()))


def completed_run(price=SNAP_PRICE, **kw):
    key = ("done", price, json.dumps(kw, sort_keys=True, default=str))
    return cached(key, lambda: Run(*steel(complete=True, trusted=True), price=price, **kw))


def calibrated_price():
    """Cùng quy tắc công khai của V3 (`calibrated_price` trong test_q05q07_slice): 0,55 × cận dưới khoảng giá trị."""
    r = completed_run()
    return int(round(r.v3["card"]["valuation"]["value_range"][0] * 0.55, 0))


# ================================================================== P: đối chứng dương cùng issuer
class P_Positive(unittest.TestCase):
    def test_P01_snapshot_chain_noi_thong_nhung_cong_Q06_chan_du_lieu(self):
        r = snapshot_run()
        self.assertEqual(r.rec["market_gate"]["status"], S5.GATE_OK)
        self.assertEqual(r.rec["market_gate"]["binding"]["close"], str(SNAP_PRICE))
        self.assertEqual(r.base_val["status"], "OK")                         # định giá dựng được từ khung Q06
        self.assertEqual(r.v3["card"]["action"], "WAIT")                     # evaluator chạy, không ép BUY
        self.assertEqual(r.v3["card"]["reasons"], ["WAIT_FOR_PRICE_OR_VALUATION_GAP"])
        self.assertEqual(r.rec["status"], S5.NOT_QUALIFIED)                  # không ép qualified
        self.assertEqual(r.v3["intent"], "NEEDS_REVIEW")
        self.assertTrue(any(x.startswith("DATA_CONTRADICTED:SCOPE_SIGNATURE@") for x in r.reasons), r.reasons)
        self.assertIn("HYPOTHESIS_INPUT_NOT_IDENTIFIED", r.reasons)
        self.assertNotIn(r.h.id, r.slice.ledger.locked)
        self.assertEqual(r.v3["eligible_quantity"], 0)

    def test_P02_dinh_gia_chuoi_bang_dung_Q09_cua_the_chan_doan_tren_cung_snapshot(self):
        r = snapshot_run()
        card = A.analyze(r.store, cutoff=CUT, assumptions=A.demo_assumptions(), price=A.demo_price(), ledger=A.load_ledger())
        self.assertEqual(card["status"], "DIAGNOSTIC_ONLY")
        for sid in A.SCENARIO_IDS:
            fwd, mine = card["q09"]["scenarios"][sid]["forward"], r.base_val["scenarios"][sid]
            self.assertEqual(mine["value_per_share"], fwd["value_per_share"], sid)
            self.assertEqual(mine["enterprise_value_vnd_bn"], fwd["enterprise_value"], sid)
            self.assertEqual(mine["net_debt_vnd_bn"], fwd["net_debt"], sid)
            self.assertEqual(mine["diluted_shares_mn"], fwd["diluted_shares"], sid)
        self.assertEqual(r.base_val["scenarios"]["BASELINE"]["value_per_share"], "6120213125/491139")

    def test_P03_hoan_thien_khai_bao_va_xac_minh_tin_cay_thi_qualified_WAIT(self):
        r = completed_run()
        self.assertEqual(r.rec["status"], S5.QUALIFIED)
        self.assertEqual(r.v3["intent"], "WAIT")
        self.assertEqual(r.v3["card"]["reasons"], ["WAIT_FOR_PRICE_OR_VALUATION_GAP"])
        self.assertEqual(r.v3["q06_gate"]["status"], "PASS")
        self.assertEqual(r.v3["eligible_quantity"], 0)
        self.assertIn(r.h.id, r.slice.ledger.locked)
        self.assertEqual(r.slice.desk.replay_from_record(r.v3, r.h), ("VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"))
        self.assertEqual(Run(*steel(complete=True, trusted=True)).chain["lock_sha256"], r.chain["lock_sha256"])

    def test_P04_quy_tac_quyet_dinh_van_toi_duoc_BUY_khi_gia_duoi_tran(self):
        # B1/B-01: giá hiệu chỉnh 0,55 x cận dưới với giả định demo nằm ngoài miền đảo (NO_ROOT_PROVEN) nên không còn
        # là đường dương; đường dương dùng bộ witness khai riêng, giá 10000 (kỳ vọng khóa trước sửa).
        p = WITNESS_PRICE
        r = completed_run(price=p, assumptions=witness_assumptions())
        self.assertEqual(r.v3["intent"], "BUY")
        self.assertTrue(r.v3["qualified"])
        self.assertGreater(r.v3["eligible_quantity"], 0)
        self.assertEqual(r.v3["outcome_spec"]["entry_price"], str(float(p)))     # giá thị trường, không phải giá trị


# ================================================================== N: thực thể, đơn vị, thời điểm
class N_EntityUnitTime(unittest.TestCase):
    def test_N01_sai_thuc_the_bi_chan_o_ca_cong_thi_truong_va_ban_Q07(self):
        store, versions = steel()
        r = Run(store, versions, map_entity="SYNTH_OTHER")
        self.assertEqual(r.rec["status_reasons"], ["MARKET_GATE_BLOCKED"])
        self.assertIsNone(r.v3)
        Ch = need_chain()
        desk = Ch.ChainDesk(evaluate_case, POLICY, TEMPLATE, store, F.FULL, assumptions=A.demo_assumptions())
        rec = desk.decide(entity="SYNTH_OTHER", market=SNAP_MARKET, decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY,
                          scope=SCOPE, hypothesis=hypothesis(versions), code_identity="t", log=False)
        self.assertIn("HYPOTHESIS_DEPENDENCY:ENTITY_MISMATCH", rec["q06_gate"]["reasons"])
        self.assertIn("Q08_MECHANISM_NOT_DECLARED_FOR:SYNTH_OTHER:CONSOLIDATED", rec["q06_gate"]["reasons"])
        self.assertIsNone(rec["card"])
        self.assertFalse(rec["qualified"])

    def test_N02_sai_don_vi_tien_te_va_chieu_bi_tu_choi(self):
        store, versions = steel(drop=("debt_floating",), extra={"debt_floating": ("NOTE_DEBT", "FLOATING_PRINCIPAL",
                                                                                 "INSTANT", "USD_MN", "400")})
        r = Run(store, versions)
        self.assertTrue(any(x.startswith("Q06_FACT:debt_floating:DIMENSION_OR_CURRENCY_MISMATCH") for x in r.reasons),
                        r.reasons)
        self.assertIsNone(r.v3["card"])
        self.assertEqual(r.rec["status"], S5.NOT_QUALIFIED)

    def test_N03_du_kien_biet_sau_moc_quyet_dinh_va_ky_goc_khac_bi_tu_choi(self):
        late = Times("2026-04-16T09:00:00+07:00", "2026-04-16T09:30:00+07:00", "2026-04-16T10:00:00+07:00",
                     "2026-04-16T10:05:00+07:00")
        versions, meta, known = A.steel_fixture()
        versions["dilutive_shares"] = dataclasses.replace(versions["dilutive_shares"], times=late)
        store = populate(FactStore("SYNTHETIC"), versions, meta, known)
        r = Run(store, versions)
        self.assertTrue(any(x.startswith("Q06_FACT:dilutive_shares:NOT_AVAILABLE_AT_DECISION") for x in r.reasons),
                        r.reasons)
        Ch = need_chain()
        with self.assertRaises(Ch.ValuationRefused) as cm:
            Ch.valuate(Ch.ChainDesk(evaluate_case, POLICY, TEMPLATE, store, F.FULL, assumptions=A.demo_assumptions())
                       .frame(CUT), store, A.demo_assumptions(), entity=ENTITY, market=SNAP_MARKET, decision_at=CUT,
                       fy=("2024-01-01", "2024-12-31"), scope=SCOPE)
        self.assertIn("Q08_BASE_PERIOD_UNSUPPORTED", str(cm.exception))

    def test_N04_evaluator_tu_choi_don_vi_va_thuc_the_cua_dau_vao_dinh_gia(self):
        _, _, case, _ = desk_case(steel()[0])
        for path, value, why in ((("units", "value_per_share"), "VND_BN", "units unsupported"),
                                 (("entity",), "SYNTH_OTHER", "entity or currency"),
                                 (("valuation_date",), "2026-04-13", "periods differ"),
                                 (("base_period_end",), "2024-12-31", "periods differ")):
            c = copy.deepcopy(case)
            obj = c["valuation_input"]
            for k in path[:-1]:
                obj = obj[k]
            obj[path[-1]] = value
            card = evaluate_case(c, POLICY, evaluated_at=CUT)
            self.assertEqual(card["action"], "NEEDS_REVIEW", path)
            self.assertIn(why, card["reasons"][0], path)


# ================================================================== N: nợ vay, pha loãng
class N_DebtDilution(unittest.TestCase):
    def test_N05_bo_no_vay_trong_dinh_gia_bi_bat_boi_cau_von_chu(self):
        _, card0, case, _ = desk_case(steel()[0])
        self.assertEqual(card0["action"], "WAIT")
        f = {x["fact_id"]: Fraction(x["value"]) for x in case["facts"]}
        c = copy.deepcopy(case)
        for s in c["valuation_input"]["scenarios"]:
            ev = Fraction(s["enterprise_value"])
            s["value_per_share"] = A.exact_str((ev + f["cash"]) / (f["basic_shares"] + f["dilutive_shares"]))
        card = evaluate_case(c, POLICY, evaluated_at=CUT)
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertIn("EQUITY_BRIDGE_MISMATCH", card["reasons"][0])

    def test_N06_bo_pha_loang_bi_bat_va_thieu_khoan_pha_loang_bi_tu_choi(self):
        _, _, case, _ = desk_case(steel()[0])
        f = {x["fact_id"]: Fraction(x["value"]) for x in case["facts"]}
        c = copy.deepcopy(case)
        for s in c["valuation_input"]["scenarios"]:
            ev = Fraction(s["enterprise_value"])
            s["value_per_share"] = A.exact_str((ev - f["gross_debt"] + f["cash"]) / f["basic_shares"])
        self.assertIn("EQUITY_BRIDGE_MISMATCH", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        c = copy.deepcopy(case)
        del c["fact_bindings"]["dilutive_shares"]
        card = evaluate_case(c, POLICY, evaluated_at=CUT)
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertIn("dilutive_shares", card["reasons"][0])
        c = copy.deepcopy(case)                         # số dư trong case khác số dư mà định giá đã dùng
        next(x for x in c["facts"] if x["fact_id"] == "gross_debt")["value"] = 20_000_000_000_000
        self.assertIn("EQUITY_BRIDGE_MISMATCH", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])

    def test_N07_thieu_no_hoac_pha_loang_trong_Q06_thi_khong_dinh_gia(self):
        for name in ("debt_floating", "dilutive_shares"):
            store, versions = steel(drop=(name,))
            r = Run(store, versions)
            self.assertTrue(any(x.startswith(f"Q06_FACT:{name}:NOT_AVAILABLE_AT_DECISION") for x in r.reasons), r.reasons)
            self.assertIsNone(r.v3["card"])
            self.assertEqual(r.v3["intent"], "NEEDS_REVIEW")

    def test_N08_tang_pha_loang_giam_gia_tri_moi_co_phieu_dung_ty_le(self):
        _, _, case0, _ = desk_case(steel()[0])
        store, _ = steel(corrections=(("dilutive_shares", {"value": "300"}),))
        _, _, case1, _ = desk_case(store)
        for sid in A.SCENARIO_IDS:
            self.assertEqual(vps(case1, sid) * 6300, vps(case0, sid) * 6150, sid)


# ================================================================== N: thiếu dữ kiện, sai provenance, CFO+CFI
class N_MissingProvenance(unittest.TestCase):
    def test_N10_thieu_du_kien_van_hanh_thi_ly_do_cu_the(self):
        store, versions = steel(drop=("revenue_export_usd",))
        r = Run(store, versions)
        self.assertTrue(any(x.startswith("Q06_FACT:revenue_export_usd:NOT_AVAILABLE_AT_DECISION") for x in r.reasons),
                        r.reasons)
        self.assertEqual(r.chain["valuation_trace"][0]["status"], "REFUSED")

    def test_N11_the_chan_doan_doi_schema_khong_thanh_dau_vao_tin_cay(self):
        store = steel()[0]
        _, _, case, _ = desk_case(store)
        card = A.analyze(store, cutoff=CUT, assumptions=A.demo_assumptions(), price=A.demo_price(), ledger=A.load_ledger())
        c = copy.deepcopy(case)
        c["valuation_input"] = card
        self.assertIn("schema unsupported", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        c = copy.deepcopy(case)                       # đổi nhãn schema nhưng mang trường thẻ chẩn đoán
        for s in c["valuation_input"]["scenarios"]:
            s.update(card["q09"]["scenarios"][s["name"]]["forward"])
        self.assertIn("diagnostic-card", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        c = copy.deepcopy(case)
        c["valuation_input"]["provenance"]["kind"] = "Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2"
        self.assertIn("provenance", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        c = copy.deepcopy(case)
        c["valuation_input"]["provenance"]["computed_at"] = "2026-04-15T02:00:00+00:00"   # mốc cutoff demo của thẻ
        self.assertIn("decision instant", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        Ch = need_chain()
        src = pathlib.Path(Ch.__file__).read_text(encoding="utf-8")
        self.assertNotIn("analyze(", src)                                   # chuỗi không đọc thẻ
        self.assertNotIn("card_sha256", src)
        with self.assertRaises(TypeError):
            Ch.ChainDesk(evaluate_case, POLICY, TEMPLATE, store, F.FULL, assumptions=A.demo_assumptions()).decide(
                entity=ENTITY, market=SNAP_MARKET, decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY, scope=SCOPE,
                hypothesis=hypothesis(steel()[1]), code_identity="t", valuation_input={})

    def test_N12_CFO_CFI_khong_duoc_dung_lam_FCFF_chuan_hoa(self):
        _, _, case0, _ = desk_case(steel()[0])
        store, versions = steel(extra={"cfo": ("B03", "20", "FY", "VND_BN", "10000"),
                                       "cfi": ("B03", "30", "FY", "VND_BN", "-9000")})
        desk, card, case, derived = desk_case(store)
        self.assertEqual(case["valuation_input"]["scenarios"], case0["valuation_input"]["scenarios"])   # không đổi
        ids = {f for d in derived.values() for f in d["inputs"]}
        self.assertFalse({versions["cfo"].version_id, versions["cfi"].version_id} & ids)
        self.assertFalse(any(f["metric"] == "normalized_fcff" for f in case["facts"]))
        proxy = derive_inputs(desk.frame(CUT), store, CUT, FY, ENTITY, SCOPE)["fcff_proxy"]["value"]
        self.assertEqual(Fraction(proxy) / 10 ** 9, 1000)                      # proxy V3 = 1000 ≠ FCFF Q08 2500
        c = copy.deepcopy(case)
        c["fact_bindings"]["base_fcff"] = "gross_debt"
        self.assertIn("internal DCF", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        c = copy.deepcopy(case)
        c["facts"].append(dict(c["facts"][0], fact_id="fcff", metric="normalized_fcff", period_start=FY[0],
                               period_basis="ANNUAL_NORMALIZED", value=float(proxy)))
        self.assertIn("internal DCF", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])

    def test_N09_Q09_chi_dat_muc_chan_doan_thi_khong_vao_quyet_dinh(self):
        a = A.demo_assumptions()
        a["A_GT"] = dict(a["A_GT"], value="0.095")       # chênh WACC - g_T = 0,005 < sàn 0,01: Q09 NEEDS_REVIEW
        r = Run(*steel(), assumptions=a)
        self.assertTrue(any(x.startswith("Q09_NOT_DECISION_GRADE:BASELINE:NEEDS_REVIEW") for x in r.reasons), r.reasons)
        self.assertIsNone(r.v3["card"])


# ================================================================== N: thay đổi dữ kiện → định giá tính lại
class N_FactChange(unittest.TestCase):
    def test_N13_dinh_chinh_truoc_moc_doi_dinh_gia_dung_bang_Q09_tren_du_kien_moi(self):
        base = steel()[0]
        store, _ = steel(corrections=(("import_cost_usd", {"value": "1100"}), ("import_cost", {"value": "27500"})))
        _, _, c0, _ = desk_case(base)
        _, _, c1, _ = desk_case(store)
        self.assertNotEqual(vps(c1, "BASELINE"), vps(c0, "BASELINE"))
        card = A.analyze(store, cutoff=CUT, assumptions=A.demo_assumptions(), price=A.demo_price(), ledger=A.load_ledger())
        for sid in A.SCENARIO_IDS:
            self.assertEqual(A.exact_str(vps(c1, sid)), card["q09"]["scenarios"][sid]["forward"]["value_per_share"], sid)
        late, _ = steel(corrections=(("import_cost_usd", {"value": "1100", "recorded": "2026-04-16T10:05:00+07:00"}),
                                     ("import_cost", {"value": "27500", "recorded": "2026-04-16T10:06:00+07:00"})))
        _, _, c2, _ = desk_case(late)
        self.assertEqual(c2["valuation_input"]["scenarios"], c0["valuation_input"]["scenarios"])   # PIT: sau mốc thì không

    def test_N14_cach_doc_thay_the_duoc_dinh_gia_lai_tren_chinh_du_kien_dang_kiem(self):
        r = cached("split_untrusted", lambda: Run(*steel(complete=True)))
        alts = [t for t in r.chain["valuation_trace"] if t["reading"] == "ALTERNATIVE"]
        self.assertEqual(len(alts), r.v3["q06_gate"]["alternatives_considered"])
        self.assertGreater(len(alts), 0)
        base = r.base_val["scenarios"]["BASELINE"]["value_per_share"]
        changed = [t for t in alts if t["status"] == "OK" and t["facts_changed_vs_base"]]
        self.assertTrue(changed)
        self.assertTrue(all(t["fact_values_sha256"] != r.base_val["fact_values_sha256"] for t in changed))
        self.assertTrue(any(t["scenarios"]["BASELINE"]["value_per_share"] != base for t in changed))
        self.assertTrue(any(x.startswith("SEMANTIC_AMBIGUITY_DECISION_RELEVANT:") for x in r.reasons), r.reasons)
        self.assertEqual(r.rec["status"], S5.NOT_QUALIFIED)
        Ch = need_chain()                         # đối chiếu độc lập: thang đơn vị -3 ⇒ giá trị/cp × 10^-3 chính xác
        desk = Ch.ChainDesk(evaluate_case, POLICY, TEMPLATE, r.store, F.FULL, assumptions=A.demo_assumptions())
        frame = desk.frame(CUT)
        lib = {c[0]: c[3] for c in confusers(frame)}
        v0 = Ch.valuate(frame, r.store, A.demo_assumptions(), entity=ENTITY, market=SNAP_MARKET, decision_at=CUT, fy=FY,
                        scope=SCOPE)
        v1 = Ch.valuate(apply(frame, lib["SCALE_GLOBAL:-3"]), r.store, A.demo_assumptions(), entity=ENTITY,
                        market=SNAP_MARKET, decision_at=CUT, fy=FY, scope=SCOPE)
        for sid in A.SCENARIO_IDS:
            self.assertEqual(Fraction(v1["scenarios"][sid]["value_per_share"]) * 1000,
                             Fraction(v0["scenarios"][sid]["value_per_share"]), sid)
        self.assertIn(v1["scenarios"]["BASELINE"]["value_per_share"],
                      [t["scenarios"]["BASELINE"]["value_per_share"] for t in changed])


# ================================================================== N: phủ quyết rủi ro thắng cơ hội định giá
class N_RiskVeto(unittest.TestCase):
    def _opportunity(self, r):
        """Cơ hội định giá có thật trong card: giá <= trần vào và khoảng cách sau phí >= ngưỡng mua."""
        v = r.v3["card"]["valuation"]
        self.assertLessEqual(r.v3["decision_context"]["market"]["price"], v["entry_ceiling"])
        self.assertGreaterEqual(v["valuation_gap_after_cost"], TEMPLATE["rules"]["min_valuation_gap"])

    def test_N15_thi_truong_khong_giao_dich_duoc_thang_co_hoi(self):
        r = completed_run(price=calibrated_price(), decl_kw={"portfolio_kw": {"tradable": 0}})
        self._opportunity(r)
        self.assertEqual(r.v3["card"]["action"], "WAIT")
        self.assertEqual(r.v3["card"]["reasons"], ["MARKET_NOT_TRADABLE"])
        self.assertFalse(r.v3["qualified"])
        self.assertEqual(r.v3["eligible_quantity"], 0)

    def test_N16_tran_nganh_thang_co_hoi(self):
        r = completed_run(price=calibrated_price(), decl_kw={"portfolio_kw": {"sector_value": "3000000000"}})
        self._opportunity(r)
        self.assertEqual(r.v3["card"]["reasons"], ["RISK_OR_LOT_CAPACITY_ZERO"])
        self.assertFalse(r.v3["qualified"])

    def test_N17_vuot_tran_vi_the_thi_REDUCE_du_dinh_gia_bao_mua(self):
        r = completed_run(price=calibrated_price(), decl_kw={"portfolio_kw": {"quantity": 200000,
                                                                               "sector_value": "1500000000"}})
        self._opportunity(r)
        self.assertEqual(r.v3["intent"], "REDUCE")
        self.assertEqual(r.v3["card"]["reasons"][0], "PORTFOLIO_LIMIT_EXCEEDED")

    def test_N18_phu_quyet_du_lieu_thang_co_hoi(self):
        r = cached("snap_buy", lambda: Run(*steel(), price=WITNESS_PRICE, assumptions=witness_assumptions()))
        self.assertEqual(r.v3["card"]["action"], "BUY")                    # evaluator thấy cơ hội
        self.assertEqual(r.v3["intent"], "NEEDS_REVIEW")                   # cổng Q06 phủ quyết
        self.assertFalse(r.v3["qualified"])
        self.assertEqual(r.v3["eligible_quantity"], 0)
        self.assertIn("DATA_QUALITY", r.v3["vetoes"])


# ================================================================== N: hết hiệu lực, giả thuyết không còn hợp lệ
class N_ExpiryHypothesis(unittest.TestCase):
    def test_N19_gia_thuyet_het_han(self):
        store, versions = steel(complete=True, trusted=True)
        h = hypothesis(versions, created="2026-03-31T00:00:00+00:00", expires="2026-04-14T00:00:00+00:00")
        r = Run(store, versions, hyp=h)
        self.assertIn("HYPOTHESIS_DEPENDENCY:HYPOTHESIS_EXPIRED_AT_DECISION", r.reasons)
        self.assertFalse(r.v3["qualified"])

    def test_N20_dieu_kien_hieu_luc_da_bi_bac_bo(self):
        store, versions = steel(complete=True, trusted=True)
        rv = versions["revenue"]
        validity = Falsifier("F_VALID_REV", "VALIDITY", tuple(rv.key), "<=", Decimal(1), EXPIRY, "revenue tiny", Unit("money", "VND", 0))
        # tạo trước khi FY2025 được công bố (điều kiện chưa biết lúc tạo, sổ nhận); đến mốc quyết định đã bị bác bỏ
        r = Run(store, versions, hyp=hypothesis(versions, created="2026-03-01T00:00:00+00:00", extra_falsifiers=(validity,)))
        self.assertTrue(any(x.startswith("HYPOTHESIS_DEPENDENCY:VALIDITY_ALREADY_REFUTED:F_VALID_REV") for x in r.reasons),
                        r.reasons)
        self.assertFalse(r.v3["qualified"])

    def test_N21_du_kien_ho_tro_khong_con_la_ban_hien_hanh(self):
        store, versions = steel(complete=True, trusted=True, corrections=(("revenue", {}),))   # cùng số, bản trích mới
        r = Run(store, versions, hyp=hypothesis(versions))
        self.assertTrue(any(x.startswith("HYPOTHESIS_DEPENDENCY:SUPPORTING_FACT_NOT_CURRENT_AT_DECISION") for x in r.reasons),
                        r.reasons)
        self.assertFalse(r.v3["qualified"])

    def test_N22_cua_so_quyet_dinh_het_han_va_gia_thuyet_tao_sau(self):
        store, versions = steel(complete=True, trusted=True)
        r = Run(store, versions, valid_until="2026-04-15T02:00:00+00:00")
        self.assertEqual(r.v3["card"]["action"], "NEEDS_REVIEW")
        self.assertIn("future-dated or expired", r.v3["card"]["reasons"][0])
        self.assertFalse(r.v3["qualified"])
        r = Run(store, versions, hyp=hypothesis(versions, created="2026-04-15T04:00:00+00:00"))
        self.assertIn("HYPOTHESIS_DEPENDENCY:HYPOTHESIS_CREATED_AFTER_DECISION", r.reasons)


# ================================================================== Q10: kinh nghiệm đúng cấp nguồn, không tác động
class Q_Q10(unittest.TestCase):
    def test_Q01_Q10_co_dieu_kien_phan_vi_du_dung_cap_NHO(self):
        q = completed_run().chain["q10"]
        self.assertEqual(q["status"], "ADVISORY_ONLY")
        self.assertEqual(q["decision_effect"], "NONE")
        self.assertEqual(sorted(q["lessons"]), list(A.LESSONS))
        for lid, e in q["lessons"].items():
            self.assertEqual(e["source_tier"], "NHỚ", lid)
            self.assertTrue(e["counterexample"].strip(), lid)
            self.assertTrue(e["conditions"], lid)
            self.assertEqual((e["decision_effect"], e["probability_adjustment"]), ("NONE", "NONE"), lid)
            self.assertFalse(e["execution_authorized"], lid)

    def test_Q02_Q10_khong_doi_ban_ghi_quyet_dinh(self):
        r = completed_run()
        bad = copy.deepcopy(r.ledger)
        bad["rows"]["BH-21"]["tier"] = "ĐỌC"
        none = Run(*steel(complete=True, trusted=True), ledger=None)
        tampered = Run(*steel(complete=True, trusted=True), ledger=bad)
        self.assertEqual(tampered.chain["q10"]["status"], "SOURCE_TIER_OR_ROWS_INVALID")
        self.assertEqual(none.chain["q10"]["status"], "NOT_PROVIDED")
        self.assertEqual({r.v3["lock_sha256"], none.v3["lock_sha256"], tampered.v3["lock_sha256"]}, {r.v3["lock_sha256"]})


# ================================================================== R: tách chức năng, V3 nguyên bản, không đường giá
class R_Separation(unittest.TestCase):
    def test_R01_V3_q0607_nguyen_byte_evaluator_pin_ghi_trong_ban_ghi(self):
        self.assertEqual(running_code_pins(), Q0607_PINS)
        r = completed_run()
        self.assertEqual(r.v3["running_code_pins"], Q0607_PINS)
        self.assertEqual(r.v3["evaluator_pin"], evaluator_pin(evaluate_case))
        self.assertEqual(r.v3["schema"], "Q07_PAPER_DECISION_v3")

    def test_R02_replay_tu_ban_ghi_va_doi_gia_dinh_thi_khong_ket_luan(self):
        r = completed_run()
        Ch = need_chain()
        a = A.demo_assumptions()
        a["A_WACC"] = dict(a["A_WACC"], value="0.11")
        other = Ch.ChainDesk(evaluate_case, POLICY, TEMPLATE, r.store, F.FULL, assumptions=a)
        self.assertEqual(other.replay_from_record(r.v3, r.h), ("INCONCLUSIVE", "CHAIN_CODE_OR_ASSUMPTIONS_DIFFER_FROM_LOCKED_PINS"))

    def test_R03_gia_tri_khong_phai_duong_gia_tuong_lai(self):
        r = completed_run()
        _, _, case, _ = desk_case(r.store)
        self.assertIs(case["valuation_input"]["value_is_price_forecast"], False)
        c = copy.deepcopy(case)
        c["valuation_input"]["value_is_price_forecast"] = True
        self.assertIn("not a future market price path", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        c = copy.deepcopy(case)
        c["valuation_input"]["price_path"] = [{"date": "2027-04-15", "price": "12461"}]
        self.assertIn("price-path", evaluate_case(c, POLICY, evaluated_at=CUT)["reasons"][0])
        self.assertEqual(r.v3["outcome_spec"]["entry_price"], "12800.0")            # hậu kiểm dùng giá thị trường
        self.assertFalse(r.v3["card"]["valuation"]["gap_is_return_forecast"])
        self.assertEqual(r.v3["card"]["implied_expectations"], [])
        self.assertTrue(r.v3["card"]["valuation"]["implied_expectations"].startswith("NOT_COMPUTED"))

    def test_R04_du_kien_thi_truong_danh_muc_trung_tung_truong_voi_build_case_V3(self):
        _, _, case, _ = desk_case(steel()[0])
        derived = {"fcff_proxy": {"value": 1}, "net_debt": {"value": 1}, "shares": {"value": 1}}
        v2 = build_case(TEMPLATE, ENTITY, derived, SNAP_MARKET, CUT, F.VALID_UNTIL, FY, SCOPE, "0" * 64, CUT)
        mk = ("price", "adv", "nav", "available_cash", "current_quantity", "sector_exposure_value", "market_tradable")
        strip = lambda f: {k: v for k, v in f.items() if k not in ("source_sha256",)}   # noqa: E731
        self.assertEqual([strip(f) for f in case["facts"] if f["fact_id"] in mk],
                         [strip(f) for f in v2["facts"] if f["fact_id"] in mk])

    def test_R05_co_khoa_an_toan_va_tach_chuc_nang_trong_ban_ghi_chuoi(self):
        r = completed_run()
        lim = r.chain["limits"]
        self.assertEqual((lim["economic_edge"], lim["decision_authorized"], lim["real_case_authorized"],
                          lim["execution_available"], lim["causal_attribution"]),
                         ("NOT_VALIDATED", False, False, False, "NOT_IDENTIFIED"))
        self.assertFalse(r.v3["authority"]["live_order_authorized"])
        self.assertFalse(r.v3["card"]["execution_available"])
        self.assertEqual(r.chain["separation"]["q10"], "advisory after lock; decision_effect NONE")

    def test_R06_evaluator_schema_2_van_chay_nhu_cu(self):
        case = copy.deepcopy(TEMPLATE)
        card = evaluate_case(case, POLICY, evaluated_at="2026-11-30T10:00:00Z")
        self.assertEqual(card["schema_version"], 2)
        self.assertNotEqual(card["action"], "NEEDS_REVIEW", card["reasons"])
        self.assertIsInstance(card["implied_expectations"], list)
        self.assertTrue(card["implied_expectations"])
        self.assertNotIn("source", card["valuation"])
        self.assertNotIn("valuation_input", case)
        c = copy.deepcopy(TEMPLATE)
        c["schema_version"] = 4
        self.assertEqual(evaluate_case(c, POLICY, evaluated_at="2026-11-30T10:00:00Z")["reasons"],
                         ["INPUT_REVIEW_REQUIRED: Unsupported case schema"])


if __name__ == "__main__":
    unittest.main()
