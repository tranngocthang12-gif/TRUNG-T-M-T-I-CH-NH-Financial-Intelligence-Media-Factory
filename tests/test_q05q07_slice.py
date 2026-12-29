"""Lát cắt Q05 -> Q06 -> Q07: ca dương, phản ví dụ và phép thử điểm nghẽn (SYNTHETIC ONLY).

INTEGRATION (MIGRATED to declaration v2 / adapter q05q07-slice-2): 25 ca giữ nguyên tên và ý nghĩa; chỉ đổi:
World nhận decision_at; N07 dùng known_at và mã lý do v2 (PRICE_KNOWN_AFTER_DECISION,
PRICE_KNOWN_BEFORE_REVISION_RECORDED); N10/N12 truyền rules của template vào market_gate. Bản gốc nguyên byte chạy
hồi quy ngoài kho trên lát cắt v1 (xem docs/Q05Q07_INTEGRATION.md). Không cộng hai bộ thành mẫu số chung.

Khóa trước khi viết q05q07_slice.py (xem khoa/). Chạy:
  python -I -B test_slice.py <v3 proto dir> <main dir> [<archive main dir>]
Không sửa V3, không sửa main; mọi giá/ADV/NAV là số khai báo của fixture.
"""
import copy
import hashlib
import json
import pathlib
import sys
import unittest
from dataclasses import asdict, fields

HERE = pathlib.Path(__file__).resolve().parent
MAIN = str(HERE.parent)                # INTEGRATION: repo root; frozen V3 at decision_support/q0607
ARCHIVE = None                         # archive pin comparison is done in the integration evidence, not in CI
sys.path[:0] = [str(HERE), MAIN]

from decision_support.decision import evaluate_case            # noqa: E402  evaluator hiện hành, không sửa
from decision_support.market_evidence import blocked_uses       # noqa: E402
from decision_support.policy import load_policy                 # noqa: E402
from decision_support.q0607.paper import Market, PaperDesk, DecisionLog, evaluator_pin   # noqa: E402

import _q05q07_fixtures as F                                            # noqa: E402
from decision_support import q05q07_slice as S                                        # noqa: E402

POLICY = load_policy(pathlib.Path(MAIN))
TEMPLATE = json.loads((pathlib.Path(MAIN) / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
POLICY_PIN = hashlib.sha256((pathlib.Path(MAIN) / "governance/DECISION_POLICY.yaml").read_bytes()).hexdigest()
OK = S.GATE_OK


def calibrated_price(store, meta):
    """Hiệu chỉnh công khai như World của V3: giá = 0,55 x cận dưới khoảng giá trị (để có ca BUY)."""
    desk = PaperDesk(evaluate_case, POLICY, TEMPLATE, store, F.FULL)
    m = Market("2026-04-14", "2026-04-14T08:30:00+00:00", 1000.0, 5e10, 1e10, 5e9, 0, 0.0, 1)
    card = desk._card(desk.frame(F.DECISION_AT), meta["entity"], m, F.DECISION_AT, F.VALID_UNTIL, F.FY, "CONSOLIDATED")[0]
    return int(round(card["valuation"]["value_range"][0] * 0.55, 0)), card["valuation"]["value_range"]


class World:
    """Một lần dựng đầy đủ: store V3 + xác minh tổng hợp + giả thuyết + lát cắt."""

    def __init__(self, *, price_mult=None, entry_kw=None, decl_kw=None, map_kw=None, hyp_entity=None, fy=F.FY,
                 scope="CONSOLIDATED", entity=F.ENTITY, decide=True, decision_at=F.DECISION_AT,
                 valid_until=F.VALID_UNTIL):
        self.store, self.versions, self.meta = F.v3_store()
        F.verify(self.store, self.versions)
        self.price, self.value_range = calibrated_price(self.store, self.meta)
        if price_mult is not None:
            self.price = int(round(self.value_range[1] * price_mult, 0))
        self.bundle, self.k5meta = F.entry_window(self.price, **(entry_kw or {}))
        rev = self.k5meta["latest_known"].get(F.ENTRY_SESSIONS[-1]) or self.k5meta["revisions"][-1]
        self.decl = F.declaration(rev, **(decl_kw or {}))
        self.mapping = F.mapping(**(map_kw or {}))
        self.h = F.hypothesis(self.meta, self.versions, entity=hyp_entity)
        self.slice = S.Slice(store=self.store, template=TEMPLATE, policy=POLICY, evaluate_case=evaluate_case,
                             enabled=F.FULL, policy_pin=POLICY_PIN)
        self.slice.register_hypothesis(self.h)
        self.args = dict(entity=entity, decision_at=decision_at, valid_until=valid_until, fy=fy, scope=scope)
        self.v3_before = len(self.slice.v3_log.entries)
        if decide:
            self.rec, self.v3rec = self.slice.decide(k5_bundle=self.bundle, declaration=self.decl, mapping=self.mapping,
                                                     hypothesis=self.h, **self.args)

    def exit(self, mult=1.20, **kw):
        bundle, meta = F.exit_window(int(round(self.price * mult, 0)), **kw.pop("window_kw", {}))
        rev = meta["latest_known"][F.EXIT_SESSIONS[-1]]
        return bundle, F.declaration(rev, purpose="EXIT", **kw)

    def pm(self, *, exit_mult=1.20, exit_kw=None, publish=True, **kw):
        if publish:
            F.publish_fy2026(self.store, self.meta, self.versions)
        xb, xd = self.exit(exit_mult, **(exit_kw or {}))
        base = dict(slice_record=self.rec, v3_record=self.v3rec, hypothesis=self.h, review_at=F.REVIEW_AT,
                    retained_k5_bundle=self.bundle, declaration=self.decl, mapping=self.mapping,
                    exit_bundle=xb, exit_declaration=xd)
        base.update(kw)
        return self.slice.postmortem(**base)


def assert_not_qualified(tc, w, *reasons):
    tc.assertEqual(w.rec["status"], "NOT_QUALIFIED")
    for r in reasons:
        tc.assertIn(r, w.rec["status_reasons"] + w.rec["market_gate"]["reasons"])
    tc.assertNotIn(w.h.id, w.slice.ledger.locked)
    tc.assertTrue(w.rec["limits"]["real_case_authorized"] is False)


class P_Duong(unittest.TestCase):
    def test_P1_xuyen_suot_mua_giay_co_dieu_kien_va_hau_kiem_cham_duoc(self):
        w = World()
        g = w.rec["market_gate"]
        self.assertEqual(g["status"], OK, g["reasons"])
        self.assertEqual(g["binding"]["revision_id"], w.decl["price"]["revision_id"])
        self.assertEqual(w.rec["status"], "PAPER_QUALIFIED_SYNTHETIC_ONLY")
        self.assertTrue(w.v3rec["qualified"])
        self.assertEqual(w.v3rec["intent"], "BUY")
        self.assertEqual(w.v3rec["decision_context"]["market"]["price"], float(w.price))
        self.assertEqual(w.v3rec["decision_context"]["market"]["adv"], 5e10)         # ADV tiền từ khai báo fixture
        self.assertEqual(w.v3rec["outcome_spec"]["entry_price_evidence"], "SYNTHETIC_FIXTURE")
        self.assertEqual(w.rec["v3"]["lock_sha256"], w.v3rec["lock_sha256"])
        self.assertIn(w.h.id, w.slice.ledger.locked)
        self.assertEqual(len(w.slice.v3_log.entries), w.v3_before + 1)
        self.assertEqual(w.v3rec["card"]["mode"], "paper")
        self.assertFalse(w.v3rec["card"]["live_order_authorized"])
        pm = w.pm()
        self.assertTrue(all(v == "OK" for v in pm["slice_authenticity"]["effects"].values()), pm["slice_authenticity"])
        self.assertEqual(pm["exit_gate"]["status"], OK)
        self.assertTrue(pm["v3_postmortem"]["grading_eligible"])
        self.assertTrue(pm["grading_eligible"])
        self.assertTrue(pm["consistent_with_predictions"])
        self.assertIn("CONSISTENT_WITH_PREDECLARED_PREDICTIONS", pm["v3_postmortem"]["labels"])
        self.assertEqual(pm["v3_postmortem"]["causal_attribution"], "NOT_IDENTIFIED")

    def test_P2_gia_cao_cho_WAIT_van_khoa_duoc_khong_vi_the(self):
        w = World(price_mult=1.5)
        self.assertEqual(w.rec["market_gate"]["status"], OK)
        self.assertEqual(w.v3rec["intent"], "WAIT")
        pm = w.pm()
        self.assertEqual(pm["v3_postmortem"]["evidence"]["OUTCOME_STATUS"], "NOT_APPLICABLE_NO_POSITION")
        self.assertFalse(pm["consistent_with_predictions"])

    def test_P3_correction_sau_moc_cat_khong_doi_quyet_dinh(self):
        base = World()
        late = World(entry_kw={"corrections": [{"session": F.ENTRY_SESSIONS[-1], "close": 1,
                                                "recorded_at": "2026-04-14T13:00:00Z", "volume": 7}]})
        self.assertEqual(late.rec["market_gate"], base.rec["market_gate"])
        self.assertEqual(late.v3rec["lock_sha256"], base.v3rec["lock_sha256"])
        self.assertNotEqual(late.rec["inputs"]["k5_bundle"]["raw"], base.rec["inputs"]["k5_bundle"]["raw"])

    def test_P4_evaluator_pin_archive_bang_main_replay_khong_repin(self):
        w = World()
        pin = evaluator_pin(evaluate_case)
        self.assertEqual(pin, w.v3rec["evaluator_pin"])
        if ARCHIVE:
            self.assertEqual(pin, hashlib.sha256((pathlib.Path(ARCHIVE) / "decision_support/decision.py").read_bytes()).hexdigest())
        self.assertEqual(w.slice.desk.replay_from_record(w.v3rec, w.h)[0], "VERIFIED")

    def test_P5_tat_dinh_va_khong_sua_dau_vao(self):
        a, b = World(), World()
        snapshot = copy.deepcopy((a.bundle, a.decl, a.mapping))
        self.assertEqual(a.rec, b.rec)
        self.assertEqual((a.bundle, a.decl, a.mapping), snapshot)
        json.dumps(a.rec, allow_nan=False)


class N_PhanViDu(unittest.TestCase):
    def test_N01_cua_so_K5_thieu_phien_noi_bo(self):
        w = World(entry_kw={"drop": [F.ENTRY_SESSIONS[2]]})
        assert_not_qualified(self, w, "MARKET_GATE_BLOCKED", "WINDOW_INCOMPLETE", "WINDOW_BLOCKING_DATES")
        self.assertIsNone(w.v3rec)
        self.assertEqual(len(w.slice.v3_log.entries), w.v3_before)

    def test_N02_receipt_late_claim(self):
        w = World(entry_kw={"late_claim": True})
        assert_not_qualified(self, w, "LATE_CLAIM_RECEIPT_SELECTED")

    def test_N03_action_coverage_khong_phai_NONE(self):
        for action in ("UNKNOWN", "EVENT_DECLARED"):
            with self.subTest(action=action):
                w = World(entry_kw={"action": action})
                assert_not_qualified(self, w, "ACTION_COVERAGE_NOT_NONE")

    def test_N04_mapping_thieu_mo_ho_tu_khai(self):
        w = World(map_kw={"entries": ((F.VENUE, "SYNTHISS4", "SYNTH_ISS4"),)})
        assert_not_qualified(self, w, "MAPPING_MISSING")          # không suy SYNTHISS3 ~ SYNTH_ISS3
        w = World(map_kw={"entries": ((F.VENUE, F.K5_TICKER, F.ENTITY), (F.VENUE, F.K5_TICKER, "SYNTH_ISS4"))})
        assert_not_qualified(self, w, "MAPPING_AMBIGUOUS")
        w = World(map_kw={"status": "VERIFIED"})
        assert_not_qualified(self, w, "MAPPING_STATUS_INVALID")
        w = World(map_kw={"entries": ((F.VENUE, F.K5_TICKER, "ISS3"),)}, decl_kw={"entity": "ISS3"}, entity="ISS3")
        assert_not_qualified(self, w, "MAPPING_ENTITY_NOT_SYNTHETIC")

    def test_N05_ADV_co_phieu_khong_thanh_ADV_tien(self):
        w = World(decl_kw={"adv": None})
        assert_not_qualified(self, w, "ADV_MONEY_NOT_DECLARED")
        g = w.rec["market_gate"]
        self.assertIsNone(g["adv_money"])
        self.assertEqual(g["adv_shares_k5"]["use"], "DIAGNOSTIC_ONLY_NOT_MONEY")
        self.assertIsNotNone(g["adv_shares_k5"]["value"])
        w = World(decl_kw={"adv": ("320000", "SHARES_PER_DAY")})
        assert_not_qualified(self, w, "ADV_UNIT_NOT_MONEY")

    def test_N06_revision_chinh_xac(self):
        corr = [{"session": F.ENTRY_SESSIONS[-1], "close": None, "recorded_at": "2026-04-14T10:00:00Z", "volume": 999}]
        base = World(decide=False)
        corr[0]["close"] = base.price + 7
        old = base.k5meta["latest_known"][F.ENTRY_SESSIONS[-1]]
        w = World(entry_kw={"corrections": corr}, decl_kw={"revision_id": old["revision_id"], "price": old["ohlcv"]["close"]})
        assert_not_qualified(self, w, "PRICE_REVISION_NOT_SELECTED", "PRICE_NOT_EQUAL_REVISION_CLOSE")
        w = World(decl_kw={"price": base.price + 1})
        assert_not_qualified(self, w, "PRICE_NOT_EQUAL_REVISION_CLOSE")

    def test_N07_thoi_diem(self):
        w = World(entry_kw={"cutoff": "2026-04-15T04:00:00Z"})
        assert_not_qualified(self, w, "K5_REPORT_AFTER_DECISION")
        w = World(decl_kw={"known_at": "2026-04-15T03:30:00+00:00"})
        assert_not_qualified(self, w, "PRICE_KNOWN_AFTER_DECISION")
        w = World(decl_kw={"known_at": "2026-04-14T08:00:00+00:00"})
        assert_not_qualified(self, w, "PRICE_KNOWN_BEFORE_REVISION_RECORDED")

    def test_N08_sai_thuc_the_ky_pham_vi_qua_V3(self):
        w = World(hyp_entity="SYNTH_ISS4")
        assert_not_qualified(self, w, "V3_NOT_QUALIFIED")
        self.assertIn("HYPOTHESIS_DEPENDENCY:ENTITY_MISMATCH", w.v3rec["q06_gate"]["reasons"])
        w = World(fy=("2024-01-01", "2024-12-31"))
        assert_not_qualified(self, w, "V3_NOT_QUALIFIED")
        w = World(scope="SEPARATE")
        assert_not_qualified(self, w, "V3_NOT_QUALIFIED")
        w = World(decl_kw={"entity": "SYNTH_ISS4"})
        assert_not_qualified(self, w, "DECLARATION_ENTITY_MISMATCH")

    def test_N09_ky_va_khoa_cua_so(self):
        w = World(decl_kw={"period": F.ENTRY_SESSIONS[-2]})
        assert_not_qualified(self, w, "WINDOW_END_NOT_MARKET_PERIOD")
        w = World(decl_kw={"k5_ticker": "SYNTHX"}, map_kw={"entries": ((F.VENUE, "SYNTHX", F.ENTITY),)})
        assert_not_qualified(self, w, "WINDOW_KEY_MISMATCH")

    def test_N10_bao_cao_K5_bi_sua_hop_dong(self):
        w = World(decide=False)
        report, err = S.run_k5(w.bundle)
        self.assertIsNone(err)
        for field, value in (("uses", dict(blocked_uses(), trade_price="ALLOWED")), ("real_case_authorized", True),
                             ("schema_version", 2), ("source_verification", "VERIFIED"), ("total_return", {"numerator": 1, "denominator": 10})):
            with self.subTest(field=field):
                bad = dict(report, **{field: value})
                gate, market = S.market_gate(bad, w.bundle, w.decl, w.mapping, entity=F.ENTITY, at=F.DECISION_AT, purpose="ENTRY",
                                             rules=TEMPLATE["rules"])
                self.assertEqual(gate["status"], "BLOCKED")
                self.assertIn("K5_CONTRACT_VIOLATION:" + field, gate["reasons"])
                self.assertIsNone(market)

    def test_N11_tu_chung_thuc_bi_tu_choi(self):
        w = World(decl_kw={"evidence": "VERIFIED"})
        assert_not_qualified(self, w, "SELF_ATTESTATION_REFUSED:price")
        w = World(decl_kw={"portfolio_evidence": "REAL"})
        assert_not_qualified(self, w, "SELF_ATTESTATION_REFUSED:portfolio")

    def test_N12_don_vi_va_bieu_dien_gia(self):
        w = World(decl_kw={"unit": "THOUSAND_VND_PER_SHARE"})
        assert_not_qualified(self, w, "PRICE_UNIT_INVALID")
        w = World(decide=False)
        d = copy.deepcopy(w.decl)
        d["price"]["value"] = "12345678901234567.8"
        gate, market = S.market_gate(S.run_k5(w.bundle)[0], w.bundle, d, w.mapping, entity=F.ENTITY, at=F.DECISION_AT,
                                     purpose="ENTRY", rules=TEMPLATE["rules"])
        self.assertIn("PRICE_NOT_REPRESENTABLE", gate["reasons"])
        self.assertIsNone(market)

    def test_N13_xung_dot_timestamp_K5_fail_closed(self):
        d = F.ENTRY_SESSIONS[2]
        w = World(entry_kw={"claim_overrides": {d: {"payload_as_of": d + "T20:00:00Z"}}})
        self.assertEqual(w.rec["status"], "NOT_QUALIFIED")
        self.assertTrue({"K5_REPLAY_ERROR", "WINDOW_BLOCKING_DATES"} & set(w.rec["market_gate"]["reasons"]),
                        w.rec["market_gate"]["reasons"])

    def test_N14_hau_kiem_khong_cham_duoc_khi_thieu_toan_ven(self):
        w = World()
        F.publish_fy2026(w.store, w.meta, w.versions)
        tampered = dict(w.rec, status="PAPER_QUALIFIED_SYNTHETIC_ONLY", entity="SYNTH_ISS9")
        cases = {
            "slice_noi_dung_bi_sua": dict(slice_record=tampered),
            "thieu_log_lat_cat": dict(use_slice_log=False),
            "thieu_log_V3": dict(use_v3_log=False),
            "bundle_K5_luu_giu_bi_doi": dict(retained_k5_bundle=dict(w.bundle, raw=w.bundle["raw"] + b"x")),
            "khai_bao_bi_doi": dict(declaration=dict(w.decl, period="2026-04-13")),
        }
        for name, kw in cases.items():
            with self.subTest(case=name):
                pm = w.pm(publish=False, **kw)
                self.assertFalse(pm["grading_eligible"])
                self.assertFalse(pm["consistent_with_predictions"])
        pm = w.pm(publish=False, exit_kw={"window_kw": {"late_claim": True}})
        self.assertEqual(pm["exit_gate"]["status"], "BLOCKED")
        self.assertIn("EXIT_PRICE_NOT_BOUND", pm["labels"])
        self.assertFalse(pm["consistent_with_predictions"])

    def test_N15_hau_kiem_ban_ghi_khong_du_chuan(self):
        w = World(entry_kw={"late_claim": True})
        pm = w.pm()
        self.assertIn("NOT_GRADABLE_NO_QUALIFIED_DECISION", pm["labels"])
        self.assertFalse(pm["grading_eligible"])
        self.assertIsNone(pm["v3_postmortem"])


class B_DiemNghen(unittest.TestCase):
    """Điểm nghẽn tích hợp thật, chứng minh bằng mã (không vượt bằng cơ chế tự chứng thực)."""

    def test_B1_REAL_bi_chan_o_evaluator(self):
        case = copy.deepcopy(TEMPLATE)
        case.update(ticker="FPT", case_id="CASE_1", synthetic=False)
        card = evaluate_case(case, POLICY, evaluated_at=case["as_of"])
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertIn("REAL_CASE_PIT_ADAPTER_NOT_READY", card["reasons"][0])

    def test_B2_K5_khong_co_ADV_tien_va_uses_BLOCKED(self):
        w = World(decide=False)
        report, _ = S.run_k5(w.bundle)
        self.assertEqual(report["uses"], blocked_uses())
        self.assertNotIn("adv_traded_value", report)
        self.assertIsNone(report["actual_turnover"])
        self.assertIsNotNone(report["conditional_adv_shares"])

    def test_B3_Market_V3_khong_mang_nguon_goc_gia(self):
        names = {f.name for f in fields(Market)}
        self.assertEqual(names, {"period", "available_at", "price", "adv", "nav", "cash", "quantity", "sector_value", "tradable"})
        self.assertFalse(names & {"revision_id", "price_unit", "adv_unit", "source"})

    def test_B4_khong_co_registry_mapping_ma_chung_khoan(self):
        import decision_support.q0607.registry as reg
        self.assertFalse(any("symbol" in n.lower() or "ticker" in n.lower() for n in dir(reg)))
        self.assertIsNone(__import__("re").fullmatch(r"SYNTH[A-Z0-9]{1,11}", F.ENTITY))

    def test_B5_case_V3_lam_mat_cua_so_ADV(self):
        from decision_support.q0607.paper import build_case
        m = Market("2026-04-14", "2026-04-14T08:30:00+00:00", 1000.0, 5e10, 1e10, 5e9, 0, 0.0, 1)
        derived = {k: {"value": 1, "inputs": []} for k in ("fcff_proxy", "net_debt", "shares")}
        case = build_case(TEMPLATE, F.ENTITY, derived, m, F.DECISION_AT, F.VALID_UNTIL, F.FY, "CONSOLIDATED", "0" * 64,
                          F.DECISION_AT)
        adv = [f for f in case["facts"] if f["fact_id"] == "adv"][0]
        self.assertEqual(adv["period_start"], adv["period_end"])     # cửa sổ ADV khai báo không đi vào case
        self.assertEqual((adv["unit"], adv["metric"]), ("currency", "average_daily_traded_value"))


class ReviewRightsSliceTests(unittest.TestCase):
    def test_outer_warning_preserves_unaffected_prediction(self):
        from decision_support.q0607.facts_v2 import Nl09Evidence
        from decision_support.q0607.registry import AcceptedChecker
        w = World()
        F.publish_fy2026(w.store, w.meta, w.versions)
        v = w.store.as_known_at(w.h.falsifiers[0].key, F.REVIEW_AT)
        checker = "a" * 64
        w.store.acceptance.add(AcceptedChecker(checker, "SYNTHETIC_TEST", F.REVIEW_AT, "SYNTHETIC"),
                               known_at=F.REVIEW_AT)
        w.store.add_nl09(Nl09Evidence(v.version_id, checker, False, None, "FAIL", F.REVIEW_AT))
        pm = w.pm(publish=False)
        inner = pm["v3_postmortem"]
        self.assertTrue(any("F_MECH_GP" in x and "CONTRADICTED" in x for x in pm["labels"]))
        self.assertIn("UNDETERMINED", pm["labels"])
        self.assertFalse(pm["grading_eligible"] or pm["consistent_with_predictions"])
        self.assertEqual(inner["evidence"]["PREDICTIONS"]["F_OUT_NP"][1], "SUPPORTED")
        self.assertEqual(inner["causal_attribution"], "NOT_IDENTIFIED")


class L0_KiemTraTruocKhiGhi(unittest.TestCase):
    """ADR-0062 §§2–3, gói L0 của ADR-0064: lượt bị từ chối bằng ngoại lệ không để lại dấu ở sổ nào.

    Mức tăng luôn viết theo thứ tự V3 / Slice / khóa. Ca công khai, không phải đề kín."""

    TANG = {"P1": (1, 1, 1), "N08": (1, 1, 0), "N01": (0, 1, 0)}      # khi không có bit lỗi nào

    @classmethod
    def setUpClass(cls):
        cls.w = World(decide=False)
        cls.n01 = World(decide=False, entry_kw={"drop": [F.ENTRY_SESSIONS[2]]})

    def lat_cat(self, *, dang_ky=True, dem=None, w=None):
        w = w or self.w

        def ev(*a, **k):
            dem.append("evaluator")
            return evaluate_case(*a, **k)

        sl = S.Slice(store=w.store, template=TEMPLATE, policy=POLICY, evaluate_case=evaluate_case if dem is None else ev,
                     enabled=F.FULL, policy_pin=POLICY_PIN)
        if dang_ky:
            sl.register_hypothesis(w.h)
        return sl

    def goi(self, sl, duong="P1", *, d=False, khoa_la=None, h=None):
        nguon = self.n01 if duong == "N01" else self.w
        bundle, decl = dict(nguon.bundle), copy.deepcopy(nguon.decl)
        if khoa_la is not None:
            bundle["catalog_versions"] = {**bundle["catalog_versions"], khoa_la: b""}
        if d:
            decl["price"]["value"] = float("nan")
        args = dict(self.w.args, fy=("2024-01-01", "2024-12-31") if duong == "N08" else F.FY)
        return sl.decide(k5_bundle=bundle, declaration=decl, mapping=nguon.mapping, hypothesis=h or self.w.h, **args)

    @staticmethod
    def so(sl):
        """Nguyên trạng ba sổ: danh sách, đầu chuỗi, sổ đăng ký và bản đồ khóa, kể cả thứ tự."""
        lg = sl.ledger
        return {"v3": list(sl.v3_log.entries), "v3_chain": sl.v3_log.chain,
                "slice": list(sl.slice_log.entries), "slice_chain": sl.slice_log.chain,
                "dang_ky": list(lg.versions.items()), "khoa": [(k, list(v)) for k, v in lg.locked.items()],
                "con": [(k, list(v)) for k, v in lg.children.items()]}

    def nem_va_giu_so(self, sl, loai, thong_bao, *a, **k):
        truoc = self.so(sl)
        with self.assertRaisesRegex(loai, thong_bao) as cm:
            self.goi(sl, *a, **k)
        self.assertIs(type(cm.exception), loai)
        self.assertEqual(self.so(sl), truoc)

    def test_L0_01_A_thieu_dang_ky_khong_ghi_va_khong_muon_dau_cua_luot_khac(self):
        w = World()
        w.slice = self.lat_cat(dang_ky=False, w=w)
        self.nem_va_giu_so(w.slice, ValueError, "^unknown hypothesis$")
        # Cặp do Slice trước đó, có đăng ký, trả về không được chấm nhờ dấu của lượt đã ném lỗi ở Slice này.
        pm = w.pm()
        self.assertEqual(pm["slice_authenticity"]["retained_lock"], "LOCK_NOT_IN_RETAINED_LOG")
        self.assertFalse(pm["grading_eligible"])

    def test_L0_02_A_roi_dang_ky_chay_lai_chi_co_mot_dau(self):
        sl = self.lat_cat(dang_ky=False)
        self.nem_va_giu_so(sl, ValueError, "^unknown hypothesis$")
        sl.register_hypothesis(self.w.h)
        rec, v3rec = self.goi(sl)
        sau = self.so(sl)
        self.assertEqual((sau["v3"], sau["slice"]), ([v3rec["lock_sha256"]], [rec["lock_sha256"]]))
        self.assertEqual(sau["khoa"], [(self.w.h.id, [v3rec["lock_sha256"]])])

    def test_L0_03_B_khoa_danh_muc_lan_kieu_khong_ghi(self):
        for duong in ("P1", "N08", "N01"):
            with self.subTest(duong=duong):
                self.nem_va_giu_so(self.lat_cat(), TypeError, "not supported between", duong, khoa_la=1)

    def test_L0_04_khoa_surrogate_hong_luc_ma_hoa_toan_ban_khong_ghi(self):
        self.nem_va_giu_so(self.lat_cat(), UnicodeEncodeError, "surrogates not allowed", khoa_la="\ud800")

    def mot_hang(self, sl, dem, duong, d, b, h):
        """Chạy một trong 24 tổ hợp trên `sl`, so cách kết thúc, đường đi và cả ba sổ. Trả 'TRA' hoặc 'NEM'."""
        from unittest import mock
        from decision_support.q0607.paper import chain_of
        truoc, loi, tra = self.so(sl), None, None
        dem.clear()
        with mock.patch.object(S, "run_k5", wraps=S.run_k5) as k5, \
                mock.patch.object(sl.desk, "decide", wraps=sl.desk.decide) as ban:
            try:
                tra = self.goi(sl, duong, d=d, khoa_la=1 if b else None)
            except Exception as exc:              # noqa: BLE001 - loại lỗi được so ngay dưới
                loi = exc
        sau, vao_v3 = self.so(sl), not d and duong != "N01"
        self.assertEqual((k5.call_count, ban.call_count), (int(not d), int(vao_v3)))
        self.assertEqual(bool(dem), vao_v3 and duong == "P1")
        nem = None if d else TypeError if b else ValueError if h and duong == "P1" else None
        self.assertIs(type(loi), type(None) if nem is None else nem)
        if nem is not None or d:
            self.assertEqual(sau, truoc)
            if d:
                self.assertEqual((tra[0]["status"], tra[0]["appended"], tra[1]), ("INPUT_NOT_CANONICAL", False, None))
            return "TRA" if d else "NEM"
        rec, v3rec = tra
        v3, lat, khoa = self.TANG[duong]
        self.assertEqual(v3rec is not None, bool(v3))
        self.assertEqual(sau["v3"], truoc["v3"] + ([v3rec["lock_sha256"]] if v3 else []))
        self.assertEqual(sau["slice"], truoc["slice"] + [rec["lock_sha256"]] * lat)
        self.assertEqual((sau["v3_chain"], sau["slice_chain"]), (chain_of(sau["v3"]), chain_of(sau["slice"])))
        self.assertEqual((sau["dang_ky"], sau["con"]), (truoc["dang_ky"], truoc["con"]))
        cu = dict(truoc["khoa"])
        if khoa:
            cu[self.w.h.id] = cu.get(self.w.h.id, []) + [v3rec["lock_sha256"]]
        self.assertEqual(sau["khoa"], list(cu.items()))
        self.assertEqual(rec["status"], "PAPER_QUALIFIED_SYNTHETIC_ONLY" if khoa else "NOT_QUALIFIED")
        return "TRA"

    def test_L0_05_du_24_to_hop_tren_so_trong_va_so_co_tien_to(self):
        from dataclasses import replace
        khac = replace(self.w.h, mechanism="Giả thuyết khác, chỉ để tạo tiền tố (synthetic)")
        for tien_to in (False, True):
            ket = []
            for h in (False, True):
                dem = []
                chung = self.lat_cat(dang_ky=not h, dem=dem)
                if tien_to:                       # tiền tố do lượt gọi công khai tạo, gồm dấu trùng với hàng sẽ chạy
                    chung.register_hypothesis(khac)
                    self.goi(chung, h=khac)
                    for duong in ("N08", "N01") if h else ("P1", "N08", "N01"):
                        self.goi(chung, duong)
                for duong, d, b in ((x, d, b) for x in ("P1", "N08", "N01") for d in (False, True) for b in (False, True)):
                    with self.subTest(tien_to=tien_to, duong=duong, D=d, B=b, H=h):
                        ket.append("LECH")
                        sl = chung if tien_to else self.lat_cat(dang_ky=not h, dem=dem)
                        ket[-1] = self.mot_hang(sl, dem, duong, d, b, h)
            with self.subTest(tien_to=tien_to, tong=True):
                self.assertEqual((ket.count("TRA"), ket.count("NEM")), (17, 7))

    def test_L0_06_gia_thuyet_thieu_don_vi_van_do_V3_tu_choi(self):
        from dataclasses import replace
        f0, *con_lai = self.w.h.falsifiers
        h = replace(self.w.h, falsifiers=(replace(f0, unit=None), *con_lai))
        sl = self.lat_cat(dang_ky=False)
        sl.register_hypothesis(h)
        rec, v3rec = self.goi(sl, h=h)
        self.assertEqual(rec["status_reasons"], ["V3_NOT_QUALIFIED"])
        self.assertIn("HYPOTHESIS_DEPENDENCY:FALSIFIER_UNTYPED:" + f0.id, v3rec["q06_gate"]["reasons"])
        self.assertEqual((len(sl.v3_log.entries), len(sl.slice_log.entries), sl.ledger.locked), (1, 1, {}))

    def test_L0_07_ban_quyet_dinh_giu_co_log_va_phat_lai_hau_kiem_khong_ghi(self):
        w = World()
        ctx = w.v3rec["decision_context"]
        kw = dict(entity=ctx["entity"], market=Market(**ctx["market"]), decision_at=ctx["decision_at"],
                  valid_until=ctx["valid_until"], fy=tuple(ctx["fy"]), scope=ctx["scope"], hypothesis=w.h,
                  code_identity=ctx["code_identity"])
        truoc = self.so(w.slice)
        self.assertEqual(w.slice.desk.decide(**kw, log=False), w.v3rec)
        self.assertEqual(w.slice.desk.replay_from_record(w.v3rec, w.h)[0], "VERIFIED")
        self.assertTrue(w.pm()["grading_eligible"])
        self.assertEqual(self.so(w.slice), truoc)
        ban = self.lat_cat().desk
        self.assertEqual(ban.decide(**kw), w.v3rec)                    # gọi thẳng, mặc định vẫn ghi đúng một dấu
        self.assertEqual(ban.record_log.entries, [w.v3rec["lock_sha256"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
