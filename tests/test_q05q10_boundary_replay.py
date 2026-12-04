"""Q05–Q10 lượt hoàn tất (SYNTHETIC ONLY): (1) ranh giới định giá của evaluate_case schema 3, (2) hợp đồng wire của
bản ghi Q07 để replay sau serialize/deserialize JSON và từ tệp trên đĩa.

Viết TRƯỚC khi sửa và chạy trên delta Q05–Q10 nguyên bản (RED), chạy lại sau sửa (GREEN). Không ép BUY/qualified:
ca dương kỳ vọng đúng điều cổng V3 nói (WAIT ở 12800, BUY ở giá hiệu chỉnh theo luật V3, REDUCE khi vượt trần vị thế).
Tái lập lỗi điều phối: gọi thẳng evaluate_case schema 3 với định giá tự dựng, cân cầu vốn chủ, provenance tự khai.
"""
import copy
import dataclasses
import json
import pathlib
import sys
import tempfile
import unittest
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import test_q05q10_chain as T                                                      # noqa: E402
from decision_support import q08q10_slice as A                                      # noqa: E402
from decision_support.decision import evaluate_case                                 # noqa: E402
from decision_support.q0607.facts_v2 import sha                                    # noqa: E402

try:
    from decision_support import q07_wire as W                                      # noqa: E402
    W_ERR = None
except ImportError as exc:                       # RED: báo riêng từng ca
    W, W_ERR = None, exc

C = T.need_chain()
COMPLETE = dict(complete=True, trusted=True)


def need_wire():
    if W is None:
        raise AssertionError(f"Q07_WIRE_CONTRACT_NOT_IMPLEMENTED: {W_ERR}")
    return W


def genuine():
    """Store hoàn thiện + xác minh tổng hợp; case v3 và card cách đọc gốc do ChainDesk dựng (giá 12800 ⇒ WAIT)."""
    store, versions = T.steel(**COMPLETE)
    desk, card, case, _ = T.desk_case(store)
    return store, versions, desk, card, case


def forge(case, mult=2):
    """Định giá tự dựng: nhân giá trị/cp, EV dựng lại để CÂN cầu vốn chủ; provenance/digest giữ nguyên nhãn."""
    c = copy.deepcopy(case)
    f = {x["fact_id"]: Fraction(x["value"]) for x in c["facts"]}
    shares = f["basic_shares"] + f["dilutive_shares"]
    for s in c["valuation_input"]["scenarios"]:
        v = Fraction(s["value_per_share"]) * mult
        s["value_per_share"] = A.exact_str(v)
        s["enterprise_value"] = A.exact_str(v * shares + f["gross_debt"] - f["cash"])
    return c


def zero_authority(card):
    return (card["action"], card["risk_gate"], card["proposed_quantity"], card["simulated_daily_eligible_quantity"],
            card["daily_executable_quantity"], card["live_order_authorized"])


FAIL_CLOSED = ("NEEDS_REVIEW", "BLOCKED", 0, 0, 0, False)


def reseal(rec):
    rec["lock_sha256"] = sha({k: v for k, v in rec.items() if k != "lock_sha256"})
    return rec


# ================================================================== B: ranh giới định giá
class B_Boundary(unittest.TestCase):
    def test_B01_dinh_gia_tu_dung_goi_thang_khong_co_khung_thi_fail_closed(self):
        store, _, desk, card0, case = genuine()
        self.assertEqual((card0["action"], card0["risk_gate"]), ("WAIT", "PASS"))
        card = evaluate_case(forge(case), T.POLICY, evaluated_at=T.CUT)     # đường gọi lỗi điều phối tái lập
        self.assertEqual(zero_authority(card), FAIL_CLOSED, card["reasons"])
        self.assertIn("VALUATION_UNVERIFIED", card["reasons"][0])
        honest = evaluate_case(copy.deepcopy(case), T.POLICY, evaluated_at=T.CUT)
        self.assertEqual(zero_authority(honest), FAIL_CLOSED, honest["reasons"])   # không khung ⇒ không thẩm quyền

    def test_B02_dinh_gia_tu_dung_voi_khung_that_bi_tinh_lai_va_tu_choi(self):
        store, _, desk, _, case = genuine()
        card = evaluate_case(forge(case), T.POLICY, evaluated_at=T.CUT, q06_store=store, q06_frame=desk.frame(T.CUT))
        self.assertEqual(zero_authority(card), FAIL_CLOSED, card["reasons"])
        self.assertIn("VALUATION_INPUT_NOT_REPRODUCED_FROM_Q06_FRAME", card["reasons"][0])

    def test_B03_goi_thang_dung_khung_that_tai_lap_dung_card_cua_ban(self):
        store, _, desk, card0, case = genuine()
        card = evaluate_case(copy.deepcopy(case), T.POLICY, evaluated_at=T.CUT, q06_store=store,
                             q06_frame=desk.frame(T.CUT))
        self.assertEqual(card, card0)
        ver = card["valuation"]["verification"]
        self.assertEqual((ver["status"], ver["reading"]), ("RECOMPUTED_FROM_Q06_FRAME", "BASE"))
        self.assertEqual(ver["store_chain_head_at_decision"], store.head_at(T.CUT))

    def test_B04_khung_bi_sua_khong_suy_ra_duoc_tu_store_bi_tu_choi(self):
        store, versions, desk, _, case = genuine()
        frame = desk.frame(T.CUT)
        fid = versions["other_cash_opex"].version_id                    # chi phí tiền mặt khác sửa tay 15000 → 12000
        bad = dict(frame)
        bad[fid] = dataclasses.replace(frame[fid], value_written=frame[fid].value_written * 4 / 5)
        val = C.valuate(bad, store, A.demo_assumptions(), entity=T.ENTITY, market=T.SNAP_MARKET, decision_at=T.CUT,
                        fy=T.FY, scope=T.SCOPE)
        self.assertNotEqual(val["valuation_input"], case["valuation_input"])   # dữ kiện sửa ⇒ định giá khác
        c = C.build_case_v3(T.TEMPLATE, T.ENTITY, val, T.SNAP_MARKET, T.CUT, T.F.VALID_UNTIL, T.FY, T.SCOPE)
        card = evaluate_case(c, T.POLICY, evaluated_at=T.CUT, q06_store=store, q06_frame=bad)
        self.assertEqual(zero_authority(card), FAIL_CLOSED, card["reasons"])
        self.assertIn("Q06_FRAME_NOT_DERIVED_FROM_STORE", card["reasons"][0])

    def test_B05_nhan_hash_token_do_ben_goi_khai_khong_duoc_tin(self):
        store, _, desk, _, case = genuine()
        frame = desk.frame(T.CUT)
        c = forge(case, mult=Fraction(11, 10))
        c["valuation_input"]["verification"] = {"status": "RECOMPUTED_FROM_Q06_FRAME", "reading": "BASE"}
        card = evaluate_case(c, T.POLICY, evaluated_at=T.CUT, q06_store=store, q06_frame=frame)
        self.assertEqual(zero_authority(card), FAIL_CLOSED, card["reasons"])
        c = copy.deepcopy(case)                     # giả định đổi trong cơ sở định giá, định giá không đổi theo
        c["valuation_basis"]["assumptions"]["A_WACC"] = dict(c["valuation_basis"]["assumptions"]["A_WACC"], value="0.09")
        card = evaluate_case(c, T.POLICY, evaluated_at=T.CUT, q06_store=store, q06_frame=frame)
        self.assertEqual(zero_authority(card), FAIL_CLOSED, card["reasons"])
        self.assertIn("NOT_REPRODUCED", card["reasons"][0])
        for key, value in (("entity", "SYNTH_OTHER"), ("fy", ["2024-01-01", "2024-12-31"])):
            c = copy.deepcopy(case)
            c["valuation_basis"][key] = value
            card = evaluate_case(c, T.POLICY, evaluated_at=T.CUT, q06_store=store, q06_frame=frame)
            self.assertEqual(zero_authority(card), FAIL_CLOSED, (key, card["reasons"]))

    def test_B06_moi_cach_doc_thay_the_duoc_xac_minh_la_bien_doi_thu_vien_va_tinh_lai(self):
        r = T.cached("alts", lambda: T.Run(*T.steel(complete=True)))
        self.assertEqual(r.v3["q06_gate"]["status"], "BLOCKED")           # cùng kết luận V3 như trước sửa
        self.assertEqual(r.v3["q06_gate"]["alternatives_considered"], 65)
        ok = [t for t in r.chain["valuation_trace"] if t["status"] == "OK"]
        self.assertEqual(ok[0]["verification_reading"], "BASE")
        alts = [t for t in ok if t["reading"] == "ALTERNATIVE"]
        self.assertEqual(len(alts), 41)
        self.assertTrue(all(t["verification_reading"] not in (None, "BASE") for t in alts))

    def test_B07_store_REAL_fail_closed(self):
        store, _, desk, _, case = genuine()
        real = copy.copy(store)
        real.namespace = "REAL"
        card = evaluate_case(copy.deepcopy(case), T.POLICY, evaluated_at=T.CUT, q06_store=real,
                             q06_frame=desk.frame(T.CUT))
        self.assertEqual(zero_authority(card), FAIL_CLOSED, card["reasons"])
        self.assertIn("REAL_CASE_PIT_ADAPTER_NOT_READY", card["reasons"][0])

    def test_B08_ban_van_toi_duoc_WAIT_BUY_REDUCE_voi_dinh_gia_da_xac_minh(self):
        wait = T.completed_run()
        buy = T.completed_run(price=T.WITNESS_PRICE, assumptions=T.witness_assumptions())     # B1/B-01: witness
        red = T.completed_run(price=8000, decl_kw={"portfolio_kw": {"quantity": 200000, "sector_value": "1600000000"}})
        got = [(x.v3["intent"], x.v3["eligible_quantity"] > 0, x.v3["card"]["valuation"]["verification"]["reading"])
               for x in (wait, buy, red)]
        self.assertEqual(got, [("WAIT", False, "BASE"), ("BUY", True, "BASE"), ("REDUCE", True, "BASE")])


# ================================================================== W: hợp đồng wire và replay
class W_Wire(unittest.TestCase):
    def test_W01_replay_sau_JSON_roundtrip_cua_ban_chuoi(self):
        r = T.completed_run()
        self.assertEqual(r.slice.desk.replay_from_record(r.v3, r.h), ("VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"))
        wire = json.loads(json.dumps(r.v3))
        self.assertEqual(r.slice.desk.replay_from_record(wire, r.h)[0], "VERIFIED")

    def loaded(self):
        Wr = need_wire()
        r = T.completed_run()
        d = tempfile.mkdtemp(prefix="q07wire_")
        path = pathlib.Path(d) / "v3_record.json"
        Wr.dump_record(path, r.v3)
        self.assertEqual(path.read_bytes(), Wr.to_wire_bytes(r.v3))
        return Wr, r, path

    def test_W02_replay_tu_tep_tren_dia(self):
        Wr, r, path = self.loaded()
        rec = Wr.load_record(path)
        self.assertEqual(rec["lock_sha256"], sha({k: v for k, v in rec.items() if k != "lock_sha256"}))
        self.assertEqual(r.slice.desk.replay_from_record(rec, r.h)[0], "VERIFIED")
        self.assertEqual(Wr.replay_wire(r.slice.desk, rec, r.h)[0], "VERIFIED")

    def test_W03_doi_chung_am_tren_tep(self):
        Wr, r, path = self.loaded()
        desk, h = r.slice.desk, r.h

        def rec():
            return Wr.load_record(path)

        def edit(fn):
            x = rec()
            fn(x)
            return reseal(x)
        # B1/B-03: một store chỉ THÊM mục sau khóa (kể cả khai ≤ cutoff) không còn đổi hồi tố quyết định đã khóa
        # (xem test_q05q10_b1.P_Prefix). Đối chứng âm ở đây là store có LỊCH SỬ khác trước đầu chuỗi đã khóa.
        other_store, _ = T.steel(**COMPLETE, drop=("import_cost",),
                                 extra={"import_cost": A.FACT_SPECS["import_cost"][:4] + ("27500",)})
        other_desk = C.ChainDesk(evaluate_case, T.POLICY, T.TEMPLATE, other_store, T.F.FULL,
                                 assumptions=A.demo_assumptions())
        a = A.demo_assumptions()
        a["A_WACC"] = dict(a["A_WACC"], value="0.125")
        cases = {
            "sua_du_kien_trong_ban_ghi": (desk, edit(lambda x: x["card"]["valuation"]["value_range"].__setitem__(
                0, x["card"]["valuation"]["value_range"][0] * 1.01)), h, "MISMATCH"),
            "sua_du_kien_trong_store": (other_desk, rec(), h, "MISMATCH"),
            "thieu_truong": (desk, {k: v for k, v in rec().items() if k != "q06_gate"}, h, "ERROR"),
            "sai_issuer": (desk, edit(lambda x: x["decision_context"].__setitem__("entity", "SYNTH_OTHER")), h, "MISMATCH"),
            "sai_hash": (desk, dict(rec(), lock_sha256="0" * 64), h, "MISMATCH"),
            "sai_gia_dinh": (C.ChainDesk(evaluate_case, T.POLICY, T.TEMPLATE, r.store, T.F.FULL, assumptions=a), rec(), h,
                             "INCONCLUSIVE"),
            "sai_thoi_diem": (desk, edit(lambda x: x["decision_context"].__setitem__("decision_at",
                                                                                     "2026-04-15T04:00:00+00:00")), h, "MISMATCH"),
            "sai_gia_thuyet": (desk, rec(), T.hypothesis(r.versions, created="2026-04-01T00:00:00+00:00"), "MISMATCH"),
            "khac_ma_V3": (desk, edit(lambda x: x["running_code_pins"].__setitem__("paper.py", "0" * 64)), h, "INCONCLUSIVE"),
            "khac_evaluator": (desk, edit(lambda x: x.__setitem__("evaluator_pin", "0" * 64)), h, "INCONCLUSIVE"),
            "khac_ma_chuoi": (desk, edit(lambda x: x["code_pins"]["q05q10_chain"]["modules"].__setitem__(
                "decision.py", "0" * 64)), h, "INCONCLUSIVE"),
        }
        for name, (d, x, hyp, want) in cases.items():
            with self.subTest(name):
                got = d.replay_from_record(x, hyp)
                self.assertEqual(got[0], want, got)
                self.assertEqual(Wr.replay_wire(d, x, hyp)[0], want)
        self.assertEqual(desk.replay_from_record(dict(rec(), lock_sha256="0" * 64), h), ("MISMATCH", ["lock_sha256"]))
        self.assertTrue(desk.replay_from_record({k: v for k, v in rec().items() if k != "q06_gate"}, h)[1].startswith(
            "WIRE_CONTRACT_MISSING_FIELDS"))

    def test_W04_tep_khong_dung_dang_canonical_bi_tu_choi(self):
        Wr, r, path = self.loaded()
        pretty = path.with_name("pretty.json")
        pretty.write_text(json.dumps(r.v3, indent=1), encoding="utf-8")
        with self.assertRaises(ValueError) as e:
            Wr.load_record(pretty)
        self.assertIn("WIRE_NOT_CANONICAL", str(e.exception))

    def test_W05_ban_V3_PaperDesk_khong_doi_va_co_duong_replay_wire(self):
        Wr = need_wire()
        import test_q05q07_slice as TS
        w = TS.World()
        wire = json.loads(json.dumps(w.v3rec))
        self.assertEqual(w.slice.desk.replay_from_record(w.v3rec, w.h)[0], "VERIFIED")
        self.assertEqual(w.slice.desk.replay_from_record(wire, w.h), ("MISMATCH", ["q06_gate"]))   # V3 nguyên byte
        self.assertEqual(Wr.replay_wire(w.slice.desk, wire, w.h)[0], "VERIFIED")
        rec = reseal(dict(wire, evaluator_pin="0" * 64))
        self.assertEqual(Wr.replay_wire(w.slice.desk, rec, w.h), ("INCONCLUSIVE", "EVALUATOR_DIFFERS_FROM_LOCKED_PIN"))


if __name__ == "__main__":
    unittest.main()
