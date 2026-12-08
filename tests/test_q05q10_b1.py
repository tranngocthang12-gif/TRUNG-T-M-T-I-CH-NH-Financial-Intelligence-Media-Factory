"""B1 (ADR-0032) — chuỗi Q05–Q10 tích hợp synthetic trên SYNTH_STEEL: B-01 phủ quyết kinh tế, B-02 wire + pin policy
hiệu lực, B-03 khóa tiền tố, phân loại trạng thái, giảm rủi ro, entry point thật (K5 → Q06 → Q08 → Q09 → Q07 → Q10).

Viết và KHÓA TRƯỚC khi sửa (RED trên ứng viên 4af4fee), chạy lại sau sửa (GREEN). Kỳ vọng công khai nằm ở
`tests/_q05q10_b1_expected.json` (khóa cùng lượt). Không ép BUY: với giả định demo, cửa sổ BUY rỗng dưới miền đảo
khai báo — xung đột kinh tế/miền được báo cáo, không nới miền. Đường dương dùng bộ giả định witness khai riêng
(ROIC_NEW 0,25; 10 năm), miền và luật quyết định giữ nguyên. Synthetic only; không REAL, không lệnh, không Ledger.
"""
import copy
import dataclasses
import json
import math
import pathlib
import re
import sys
import tempfile
import unittest
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import test_q05q10_chain as T                                                      # noqa: E402
from decision_support import decision as D                                         # noqa: E402
from decision_support import q05q07_slice as S5                                     # noqa: E402
from decision_support import q08q10_slice as A                                      # noqa: E402
from decision_support.decision import evaluate_case                                 # noqa: E402
from decision_support.policy import Policy                                          # noqa: E402
from decision_support.q0607.facts_v2 import FactStore, VerificationEvent, sha       # noqa: E402
from decision_support.q0607.paper import Market, RobustnessSpec                     # noqa: E402
from decision_support.q0607.registry import ArtifactBinding                         # noqa: E402
from decision_support.q0607.synth import populate                                   # noqa: E402
from decision_support.q0607.units import Quantity, Unit                             # noqa: E402

C = T.need_chain()
from decision_support import q07_wire as W                                          # noqa: E402

EXP = json.loads((HERE / "_q05q10_b1_expected.json").read_text(encoding="utf-8"))
CASES = EXP["cases"]
F = T.F
CUT, ENTITY, FY, SCOPE = T.CUT, T.ENTITY, T.FY, T.SCOPE
HEX64 = re.compile(r"[0-9a-f]{64}")
COMPLETE = dict(complete=True, trusted=True)
T2 = CASES["P03_second_period"]["t2"]


def witness_assumptions():
    a = A.demo_assumptions()
    for k, v in EXP["witness"]["overrides"].items():
        a[k] = dict(a[k], value=v)
    return a


def run(price=T.SNAP_PRICE, *, store_kw=COMPLETE, cache=True, **kw):
    """Một lần chạy đủ qua ChainSlice (K5 thật → cổng thị trường → bàn Q07 → Q10)."""
    def make():
        return T.Run(*T.steel(**store_kw), price=price, **kw)
    if not cache:
        return make()
    key = ("b1", price, json.dumps(store_kw, sort_keys=True), json.dumps(kw, sort_keys=True, default=str))
    return T.cached(key, make)


def witness(price=EXP["witness"]["price"], **kw):
    return run(price, assumptions=witness_assumptions(), **kw)


def b1(r):
    return r.chain["b1"]


def econ(r):
    return r.v3["card"]["valuation"]["economic_basis"]


def forward_buy_conditions(test, r):
    """Cơ hội forward có thật trong card: giá <= trần vào, khoảng cách sau phí >= ngưỡng mua (gap dương)."""
    v = r.v3["card"]["valuation"]
    test.assertLessEqual(r.v3["decision_context"]["market"]["price"], v["entry_ceiling"])
    test.assertGreaterEqual(v["valuation_gap_after_cost"], T.TEMPLATE["rules"]["min_valuation_gap"])


def reseal(rec):
    rec["lock_sha256"] = sha({k: v for k, v in rec.items() if k != "lock_sha256"})
    return rec


def wire_copy(rec):
    return json.loads(W.to_wire_bytes(rec).decode("utf-8"))


def safe_replay(test, desk, rec, h):
    try:
        return desk.replay_from_record(rec, h)
    except Exception as exc:                          # noqa: BLE001 - an untyped exception is itself the defect
        test.fail(f"UNTYPED_EXCEPTION_IN_REPLAY:{type(exc).__name__}:{exc}")


def tmpdir():
    return pathlib.Path(tempfile.mkdtemp(prefix="q05q10_b1_"))


# ================================================================== E: B-01 truyền dẫn kinh tế và phủ quyết
class E_Economics(unittest.TestCase):
    def test_E01_demo_12800_WAIT_hop_le_la_NO_ACTION_co_dao_nguoc_va_doi_soat(self):
        exp = CASES["E01_demo_12800_valid_wait"]
        r = run()
        self.assertEqual(r.v3["intent"], "WAIT")
        self.assertTrue(r.v3["qualified"])
        e = econ(r)
        self.assertEqual(e["status"], exp["economic_basis"])
        self.assertEqual({k: s["implied_growth_status"] for k, s in e["scenarios"].items()}, exp["implied_growth_status"])
        self.assertTrue(all(s["reconciliation_status"] == "OK" for s in e["scenarios"].values()))
        self.assertTrue(all(s["forward_reverse"] == "CONSISTENT" for s in e["scenarios"].values()))
        x = b1(r)
        self.assertEqual((x["status"], x["intent"], x["simulated_daily_eligible_quantity"], x["actual_executable_quantity"]),
                         (exp["b1_status"], exp["intent"], exp["simulated_daily_eligible_quantity"],
                          exp["actual_executable_quantity"]))

    def test_E02_gap_forward_duong_nhung_dao_nguoc_ngoai_mien_thi_khong_BUY(self):
        exp = CASES["E02_demo_9000_reverse_ineligible_positive_gap"]
        r = run(9000)
        forward_buy_conditions(self, r)                       # gap forward dương thật, không phải ca rỗng
        card = r.v3["card"]
        self.assertNotEqual(card["action"], "BUY", card["reasons"])
        self.assertEqual(r.v3["eligible_quantity"], 0)
        self.assertFalse(r.v3["qualified"])
        self.assertEqual(card["action"], exp["card_action"])
        self.assertEqual(card["reasons"][0], exp["first_reason"])
        self.assertEqual(sorted(card["reasons"][1:]), sorted(exp["veto_reasons"]))
        self.assertEqual(econ(r)["status"], exp["economic_basis"])
        self.assertEqual((b1(r)["status"], b1(r)["simulated_daily_eligible_quantity"]),
                         (exp["b1_status"], exp["simulated_daily_eligible_quantity"]))

    def test_E02b_gia_hieu_chinh_cu_cung_bi_phu_quyet(self):
        r = run(T.calibrated_price())
        forward_buy_conditions(self, r)
        self.assertNotEqual(r.v3["card"]["action"], "BUY", r.v3["card"]["reasons"])
        self.assertEqual(r.v3["eligible_quantity"], 0)

    def test_E03a_duong_duong_that_qua_K5_Q06_Q09_risk_den_BUY(self):
        exp = CASES["E03_witness_10000_positive_path"]
        r = witness()
        self.assertEqual(r.rec["market_gate"]["status"], exp["market_gate"])
        self.assertEqual(r.rec["market_gate"]["binding"]["close"], str(EXP["witness"]["price"]))
        self.assertEqual(r.v3["q06_gate"]["status"], exp["q06_gate"])
        self.assertEqual((r.v3["card"]["action"], r.v3["card"]["risk_gate"]), ("BUY", exp["risk_gate"]))
        self.assertTrue(r.v3["qualified"])
        self.assertEqual(r.v3["eligible_quantity"], exp["simulated_daily_eligible_quantity"])
        self.assertEqual(r.rec["status"], S5.QUALIFIED)
        self.assertEqual(r.v3["card"]["daily_executable_quantity"], 0)
        self.assertFalse(r.v3["card"]["execution_available"])

    def test_E03b_duong_duong_co_can_cu_kinh_te_va_trang_thai_B1(self):
        exp = CASES["E03_witness_10000_positive_path"]
        r = witness()
        e = econ(r)
        self.assertEqual((e["status"], e["exposure_increase"]), (exp["economic_basis"], exp["exposure_increase"]))
        x = b1(r)
        self.assertEqual((x["status"], x["intent"], x["simulated_daily_eligible_quantity"], x["actual_executable_quantity"]),
                         (exp["b1_status"], exp["intent"], exp["simulated_daily_eligible_quantity"],
                          exp["actual_executable_quantity"]))
        self.assertEqual(x["fill"], "NOT_SIMULATED_Q13_NOT_OPENED")
        self.assertEqual(r.v3["code_pins"]["q05q10_chain"]["assumptions_sha256"], A.jsha(A.ser(witness_assumptions())))
        self.assertEqual(r.slice.desk.replay_from_record(r.v3, r.h)[0], "VERIFIED")

    def test_E04_doi_soat_lat_quyet_dinh_tang_phoi_nhiem_thi_phu_quyet(self):
        exp = CASES["E04_witness_10500_reconciliation_flip"]
        r = witness(10500)
        forward_buy_conditions(self, r)
        card = r.v3["card"]
        self.assertEqual(card["action"], exp["card_action"], card["reasons"])
        self.assertEqual(card["reasons"][0], exp["first_reason"])
        self.assertEqual(card["reasons"][1:], exp["veto_reasons"])
        e = econ(r)
        self.assertEqual((e["status"], e["exposure_increase"]), (exp["economic_basis"], exp["exposure_increase"]))
        self.assertEqual(b1(r)["status"], exp["b1_status"])

    def test_E05_nhan_kinh_te_tu_khai_khong_duoc_tin(self):
        store, _ = T.steel(**COMPLETE)
        market = dataclasses.replace(T.SNAP_MARKET, price=9000.0)
        desk, card, case, _ = T.desk_case(store, market)
        self.assertNotEqual(card["action"], "BUY", card["reasons"])     # tính lại trên khung: ngoài miền ⇒ không BUY
        c = copy.deepcopy(case)
        for chk in c["valuation_input"].get("economic_checks") or [{"name": "BASELINE"}]:
            chk["implied_growth"] = {"status": "UNIQUE_ROOT", "eligibility": "ALL_ROOTS_STABLE", "eligibility_reasons": [],
                                     "domain": ["-1/20", "3/20"], "intervals": [["0", "1/100"]], "value_slope_signs": [1],
                                     "target_enterprise_value": "1"}
            chk["forward_reverse"] = "CONSISTENT"
        c["valuation_input"].setdefault("economic_checks", [])
        forged = evaluate_case(c, T.POLICY, evaluated_at=CUT, q06_store=store, q06_frame=desk.frame(CUT))
        self.assertEqual((forged["action"], forged["simulated_daily_eligible_quantity"]), ("NEEDS_REVIEW", 0))
        self.assertIn("NOT_REPRODUCED", forged["reasons"][0])
        self.assertEqual(evaluate_case(c, T.POLICY, evaluated_at=CUT)["action"], "NEEDS_REVIEW")   # không khung

    def _checks(self, **over):
        """Một khối economic_checks đúng dạng hợp đồng cho kiểm đơn vị của quy tắc (không qua evaluator)."""
        base = {"name": "BASELINE", "price": "12800", "forward_growth": "1/20",
                "implied_growth": {"status": "UNIQUE_ROOT", "eligibility": "ALL_ROOTS_STABLE", "eligibility_reasons": [],
                                   "domain": ["-1/20", "3/20"], "intervals": [["33/500", "67/1000"]],
                                   "value_slope_signs": [1], "target_enterprise_value": "98720000000000"},
                "forward_reverse": "CONSISTENT",
                "reconciliation": {"status": "OK", "role": "RECONCILIATION_ONLY_NOT_ADDED",
                                   "enterprise_value": "1", "difference": "0", "value_per_share": "12461"}}
        for k, v in over.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                base[k] = dict(base[k], **v)
            else:
                base[k] = v
        return base

    def test_E06_quy_tac_can_cu_kinh_te_kiem_tu_so_khong_tu_nhan(self):
        f = D.economic_basis
        rules = T.TEMPLATE["rules"]
        vals = [{"name": "BASELINE", "value_per_share_exact": "12461"}]
        ok = f([self._checks()], vals, base_scenario="BASELINE", price=12800.0, rules=rules)
        self.assertEqual(ok["status"], "ELIGIBLE")
        multi = self._checks(implied_growth={"status": "MULTIPLE_ROOTS", "intervals": [["0", "1/100"], ["1/50", "3/100"]],
                                             "value_slope_signs": [1, -1]}, forward_reverse="NOT_APPLICABLE")
        self.assertIn("IMPLIED_GROWTH_MULTIPLE_ROOTS:BASELINE",
                      f([multi], vals, base_scenario="BASELINE", price=12800.0, rules=rules)["reasons"])
        bad = {
            "nhan_on_dinh_khong_co_khoang": self._checks(implied_growth={"intervals": [], "value_slope_signs": []}),
            "xuoi_nguoc_mau_thuan_nhung_nhan_nhat_quan": self._checks(implied_growth={"intervals": [["1/100", "1/50"]]}),
            "gia_khac_gia_cua_case": self._checks(price="12000"),
            "khong_ten_kich_ban": self._checks(name="OTHER"),
            "thieu_doi_soat": self._checks(reconciliation="OK"),
        }
        for name, chk in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                f([chk], vals, base_scenario="BASELINE", price=12800.0, rules=rules)


# ================================================================== S: phân loại trạng thái, giảm rủi ro
class S_Status(unittest.TestCase):
    def custom(self, *, bundle_fn=None, decl_fn=None, store_kw=COMPLETE, price=T.SNAP_PRICE):
        store, versions = T.steel(**store_kw)
        r = T.Run.__new__(T.Run)
        bundle, km = F.entry_window(int(price), ticker=T.TICKER)
        rev = km["latest_known"][F.ENTRY_SESSIONS[-1]]
        decl = F.declaration(rev, entity=ENTITY, k5_ticker=T.TICKER)
        h = T.hypothesis(versions)
        sl = C.ChainSlice(store=store, template=T.TEMPLATE, policy=T.POLICY, evaluate_case=evaluate_case, enabled=F.FULL,
                          assumptions=A.demo_assumptions(), ledger=A.load_ledger())
        sl.register_hypothesis(h)
        chain, rec, v3 = sl.decide_chain(k5_bundle=(bundle_fn or (lambda b: b))(bundle),
                                         declaration=(decl_fn or (lambda d: d))(decl),
                                         mapping=F.mapping(entries=((F.VENUE, T.TICKER, ENTITY),)), hypothesis=h,
                                         entity=ENTITY, decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY, scope=SCOPE)
        r.slice, r.chain, r.rec, r.v3 = sl, chain, rec, v3
        return r

    def test_S01_cong_thi_truong_chan_la_REFUSED(self):
        r = run(store_kw={}, map_entity="SYNTH_OTHER")
        self.assertIsNone(r.v3)
        x = b1(r)
        self.assertEqual(x["status"], CASES["S01_market_gate_wrong_entity"]["b1_status"])
        self.assertIn(CASES["S01_market_gate_wrong_entity"]["reason"], x["reasons"])
        self.assertEqual((x["simulated_daily_eligible_quantity"], x["actual_executable_quantity"]), (0, 0))

    def test_S02_loi_dau_vao_K5_la_ERROR(self):
        r = self.custom(bundle_fn=lambda b: dict(b, raw=b"not a k5 window"))
        self.assertIsNotNone(r.rec["market_gate"]["k5_error"])
        self.assertEqual(b1(r)["status"], CASES["S02_k5_input_error"]["b1_status"])
        self.assertIsNone(r.v3)

    def test_S03_dau_vao_khong_canonical_la_ERROR_va_khong_khoa_V3(self):
        def nan_decl(d):
            d = copy.deepcopy(d)
            d["portfolio"]["nav"] = float("nan")
            return d
        r = self.custom(decl_fn=nan_decl)
        self.assertEqual(r.rec["status"], "INPUT_NOT_CANONICAL")
        self.assertEqual(b1(r)["status"], CASES["S03_input_not_canonical"]["b1_status"])
        self.assertEqual(r.slice.v3_log.entries, [])
        self.assertEqual(r.slice.slice_log.entries, [])

    def test_S04_cong_ngu_nghia_Q06_chan_la_REFUSED(self):
        r = run(store_kw=dict(complete=True))
        self.assertEqual(r.v3["q06_gate"]["status"], "BLOCKED")
        self.assertTrue(any(x.startswith("SEMANTIC_AMBIGUITY_DECISION_RELEVANT:") for x in r.reasons), r.reasons)
        self.assertEqual((b1(r)["status"], b1(r)["intent"]),
                         (CASES["S04_semantic_gate"]["b1_status"], CASES["S04_semantic_gate"]["intent"]))

    def test_S05_thieu_du_kien_la_UNKNOWN_khong_dien_0(self):
        r = run(store_kw=dict(complete=True, trusted=True, drop=("debt_floating",)))
        self.assertIsNone(r.v3["card"])
        self.assertTrue(any(x.startswith(CASES["S05_missing_fact"]["reason_prefix"]) for x in r.reasons), r.reasons)
        self.assertEqual(b1(r)["status"], CASES["S05_missing_fact"]["b1_status"])
        self.assertEqual(b1(r)["simulated_daily_eligible_quantity"], 0)

    def _over_limit(self, **pf):
        kw = {"quantity": CASES["S06_risk_only_reduce_semantic_blocked"]["quantity"],
              "sector_value": CASES["S06_risk_only_reduce_semantic_blocked"]["sector_value"]}
        kw.update(pf)
        return run(store_kw=dict(complete=True), decl_kw={"portfolio_kw": kw})

    def test_S06_vuot_tran_khi_cong_Q06_chan_van_giu_y_dinh_giam_rui_ro(self):
        exp = CASES["S06_risk_only_reduce_semantic_blocked"]
        r = self._over_limit()
        self.assertEqual(r.v3["q06_gate"]["status"], "BLOCKED")
        self.assertEqual(r.v3["intent"], "NEEDS_REVIEW")                       # V3 giữ nguyên
        x = b1(r)
        self.assertEqual((x["status"], x["intent"], x["basis"]), (exp["b1_status"], exp["intent"], exp["basis"]))
        self.assertEqual((x["proposed_quantity"], x["simulated_daily_eligible_quantity"], x["actual_executable_quantity"]),
                         (exp["proposed_quantity"], exp["simulated_daily_eligible_quantity"],
                          exp["actual_executable_quantity"]))
        plan = D.risk_reduction_plan(r.v3["decision_context"]["market"], T.TEMPLATE["rules"])
        self.assertEqual((plan["proposed_quantity"], plan["simulated_daily_eligible_quantity"]),
                         (r.v3["card"]["proposed_quantity"], r.v3["card"]["simulated_daily_eligible_quantity"]))

    def test_S07_giam_rui_ro_khong_kha_thi_thi_REFUSED_giu_y_dinh(self):
        exp = CASES["S07_risk_only_reduce_not_tradable"]
        r = self._over_limit(tradable=0)
        x = b1(r)
        self.assertEqual((x["status"], x["intent"], x["simulated_daily_eligible_quantity"]),
                         (exp["b1_status"], exp["intent"], exp["simulated_daily_eligible_quantity"]))
        self.assertNotEqual(x["intent"], "HOLD")
        self.assertIsNotNone(x["residual_risk"])

    def test_S08_giam_rui_ro_qua_cong_day_du_la_ACTION(self):
        r = run(T.calibrated_price(), decl_kw={"portfolio_kw": {"quantity": 200000, "sector_value": "1500000000"}})
        self.assertEqual((r.v3["intent"], r.v3["qualified"]), ("REDUCE", True))
        self.assertEqual((b1(r)["status"], b1(r)["intent"]), ("ACTION", "REDUCE"))
        self.assertEqual(b1(r)["simulated_daily_eligible_quantity"], r.v3["eligible_quantity"])

    def test_S09_WAIT_vi_khong_giao_dich_duoc_van_la_NO_ACTION_khong_qualified(self):
        exp = CASES["S09_wait_not_tradable"]
        r = run(decl_kw={"portfolio_kw": {"tradable": 0}})
        self.assertEqual((b1(r)["status"], b1(r)["intent"]), (exp["b1_status"], exp["intent"]))
        self.assertEqual(r.v3["qualified"], exp["qualified"])

    def test_S10_khoa_an_toan_va_thuc_thi_bang_0_moi_ban_ghi_B1(self):
        for r in (run(), run(9000), witness(), run(store_kw=dict(complete=True))):
            x = b1(r)
            self.assertEqual(x["actual_executable_quantity"], 0)
            lim = r.chain["limits"]
            self.assertEqual((lim["economic_edge"], lim["real_case_authorized"], lim["decision_authorized"],
                              lim["execution_available"], lim["causal_attribution"]),
                             ("NOT_VALIDATED", False, False, False, "NOT_IDENTIFIED"))
            self.assertIn(x["status"], ("ERROR", "REFUSED", "UNKNOWN", "NO_ACTION", "ACTION"))


# ================================================================== W: B-02 wire và pin policy hiệu lực
class W_Wire(unittest.TestCase):
    def test_W01_ghi_tu_choi_NaN_Inf_va_khong_tao_tep(self):
        r = run()
        for name, val in (("nan", float("nan")), ("inf", float("inf")), ("-inf", float("-inf"))):
            with self.subTest(name):
                rec = copy.deepcopy(r.v3)
                rec["card"]["valuation"]["entry_ceiling"] = val
                reseal(rec)
                path = tmpdir() / "rec.json"
                with self.assertRaises(ValueError) as cm:
                    W.dump_record(path, rec)
                self.assertIn("WIRE_NONFINITE", str(cm.exception))
                self.assertFalse(path.exists())

    def test_W02_khoa_trung_bi_tu_choi_co_ma(self):
        r = run()
        raw = W.to_wire_bytes(r.v3)
        dup = raw.replace(b'"authority":{"execution_available":false',
                          b'"authority":{"execution_available":true,"execution_available":false', 1)
        self.assertNotEqual(dup, raw)
        path = tmpdir() / "dup.json"
        path.write_bytes(dup)
        with self.assertRaises(ValueError) as cm:
            W.load_record(path)
        self.assertIn("WIRE_DUPLICATE_KEY", str(cm.exception))

    def test_W03_hinh_dang_long_sai_la_ERROR_co_ma_khong_AttributeError(self):
        r = run()
        desk, h = r.slice.desk, r.h
        muts = {
            "code_pins_la_list": lambda x: x.__setitem__("code_pins", [["q05q10_chain", {}]]),
            "decision_context_la_list": lambda x: x.__setitem__("decision_context", []),
            "market_thieu_price": lambda x: x["decision_context"]["market"].pop("price"),
            "market_price_la_chuoi": lambda x: x["decision_context"]["market"].__setitem__("price", "12800"),
            "card_la_list": lambda x: x.__setitem__("card", []),
            "running_code_pins_la_list": lambda x: x.__setitem__("running_code_pins", []),
            "eligible_quantity_la_bool": lambda x: x.__setitem__("eligible_quantity", True),
            "eligible_quantity_am": lambda x: x.__setitem__("eligible_quantity", -1),
            "q06_gate_la_list": lambda x: x.__setitem__("q06_gate", []),
            "fact_version_ids_la_dict": lambda x: x.__setitem__("fact_version_ids", {}),
            "registry_snapshot_thieu_khoa": lambda x: x["registry_snapshot_at_lock"].pop("trust"),
            "policy_pin_la_so": lambda x: x.__setitem__("policy_pin", 5),
            "authority_mo_quyen": lambda x: x["authority"].__setitem__("execution_available", True),
        }
        for name, fn in muts.items():
            with self.subTest(name):
                x = wire_copy(r.v3)
                fn(x)
                reseal(x)
                got = safe_replay(self, desk, x, h)
                self.assertEqual(got[0], "ERROR", got)
                self.assertTrue(str(got[1]).startswith("WIRE_CONTRACT"), got)
                path = tmpdir() / "x.json"
                path.write_bytes(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
                with self.assertRaises(ValueError) as cm:
                    W.load_record(path)
                self.assertIn("WIRE_CONTRACT", str(cm.exception))

    def test_W04_so_khong_huu_han_sau_parse_bi_tu_choi(self):
        r = run()
        raw = W.to_wire_bytes(r.v3)
        m = re.search(rb'"entry_ceiling":([0-9.]+)', raw)
        bad = raw[:m.start(1)] + b"1e400" + raw[m.end(1):]
        path = tmpdir() / "big.json"
        path.write_bytes(bad)
        with self.assertRaises(ValueError) as cm:
            W.load_record(path)
        self.assertIn("WIRE_NONFINITE", str(cm.exception))

    def test_W05_tuple_list_chuan_hoa_va_vong_ghi_doc_y_byte(self):
        r = run()
        self.assertIsInstance(r.v3["q06_gate"]["robustness_spec"]["fields"], tuple)
        path = tmpdir() / "rec.json"
        W.dump_record(path, r.v3)
        rec = W.load_record(path)
        self.assertIsInstance(rec["q06_gate"]["robustness_spec"]["fields"], list)
        self.assertEqual(W.to_wire_bytes(rec), path.read_bytes())
        self.assertEqual(r.slice.desk.replay_from_record(rec, r.h)[0], "VERIFIED")

    def test_W06_pin_policy_khac_null_tinh_tu_policy_hieu_luc(self):
        r = run()
        pin = r.v3["policy_pin"]
        self.assertIsNotNone(pin)
        self.assertTrue(HEX64.fullmatch(pin), pin)
        self.assertEqual(pin, C.effective_policy_pin(T.POLICY, T.TEMPLATE, F.FULL, RobustnessSpec(), A.demo_assumptions()))
        self.assertEqual(r.chain["policy_pin"], pin)

    def test_W07_pin_do_ben_goi_khai_khong_duoc_tin(self):
        store, _ = T.steel(**COMPLETE)
        with self.assertRaises(C.PolicyPinError):
            C.ChainSlice(store=store, template=T.TEMPLATE, policy=T.POLICY, evaluate_case=evaluate_case, enabled=F.FULL,
                         assumptions=A.demo_assumptions(), policy_pin="0" * 64)

    def test_W08_replay_duoi_policy_khac_thi_khong_ket_luan_du_output_trung(self):
        r = run()
        caps = dict(T.POLICY.capabilities)
        caps["book_application"] = not caps["book_application"]
        other_policy = Policy(1, "paper", caps)
        other = C.ChainDesk(evaluate_case, other_policy, T.TEMPLATE, r.store, F.FULL, assumptions=A.demo_assumptions())
        self.assertEqual(other.replay_from_record(r.v3, r.h), ("INCONCLUSIVE", "POLICY_DIFFERS_FROM_LOCKED_PIN"))
        tpl = copy.deepcopy(T.TEMPLATE)
        tpl["rules"]["max_sector_weight"] = 0.29
        other = C.ChainDesk(evaluate_case, T.POLICY, tpl, r.store, F.FULL, assumptions=A.demo_assumptions())
        self.assertEqual(other.replay_from_record(r.v3, r.h), ("INCONCLUSIVE", "POLICY_DIFFERS_FROM_LOCKED_PIN"))

    def test_W09_policy_hieu_luc_cu_sau_khi_doi_cau_hinh_la_ERROR(self):
        store, versions = T.steel(**COMPLETE)
        h = T.hypothesis(versions)
        bundle, km = F.entry_window(T.SNAP_PRICE, ticker=T.TICKER)
        decl = F.declaration(km["latest_known"][F.ENTRY_SESSIONS[-1]], entity=ENTITY, k5_ticker=T.TICKER)
        tpl = copy.deepcopy(T.TEMPLATE)
        sl = C.ChainSlice(store=store, template=tpl, policy=T.POLICY, evaluate_case=evaluate_case, enabled=F.FULL,
                          assumptions=A.demo_assumptions())
        sl.register_hypothesis(h)
        tpl["rules"]["margin_of_safety"] = 0.05                       # cấu hình đổi sau khi pin
        chain, rec, v3 = sl.decide_chain(k5_bundle=bundle, declaration=decl,
                                         mapping=F.mapping(entries=((F.VENUE, T.TICKER, ENTITY),)), hypothesis=h,
                                         entity=ENTITY, decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY, scope=SCOPE)
        self.assertEqual(chain["b1"]["status"], "ERROR")
        self.assertIn("EFFECTIVE_POLICY_PIN_STALE", chain["b1"]["reasons"])
        self.assertIsNone(v3)
        self.assertEqual(sl.v3_log.entries, [])

    def test_W10_pin_null_hoac_sai_dang_trong_ban_ghi(self):
        r = run()
        x = reseal(dict(wire_copy(r.v3), policy_pin=None))
        self.assertEqual(safe_replay(self, r.slice.desk, x, r.h), ("INCONCLUSIVE", "POLICY_PIN_MISSING"))
        x = reseal(dict(wire_copy(r.v3), policy_pin="abc"))
        got = safe_replay(self, r.slice.desk, x, r.h)
        self.assertEqual(got[0], "ERROR", got)

    def test_W11_mau_wire_vang_va_dot_bien_toi_thieu(self):
        for r in (run(), witness()):
            raw = W.to_wire_bytes(r.v3)
            d = tmpdir()
            (d / "ok.json").write_bytes(raw)
            self.assertEqual(W.to_wire_bytes(W.load_record(d / "ok.json")), raw)          # nhân chứng dương
            muts = {
                "doi_mot_gia_tri": (raw.replace(b'"intent":"' + r.v3["intent"].encode() + b'"', b'"intent":"HOLD"', 1),
                                    "WIRE_CONTRACT"),
                "chen_khoang_trang": (raw.replace(b'{"authority"', b'{ "authority"', 1), "WIRE_NOT_CANONICAL"),
                "khoa_trung": (raw.replace(b'"authority":{"execution_available":false',
                                           b'"authority":{"execution_available":false,"execution_available":false', 1),
                               "WIRE_DUPLICATE_KEY"),
                "hang_NaN": (re.sub(rb'"entry_ceiling":[0-9.]+', b'"entry_ceiling":NaN', raw, count=1), "WIRE_"),
            }
            for name, (bad, code) in muts.items():
                with self.subTest(r.v3["intent"] + ":" + name):
                    self.assertNotEqual(bad, raw)
                    (d / "bad.json").write_bytes(bad)
                    with self.assertRaises(ValueError) as cm:
                        W.load_record(d / "bad.json")
                    self.assertIn(code, str(cm.exception))

    def test_W12_ban_ghi_chuoi_B1_dung_mien_JSON_va_khoa(self):
        r = witness()
        W.validate_json_domain(r.chain)
        self.assertEqual(r.chain["lock_sha256"], S5.jsha({k: v for k, v in r.chain.items() if k != "lock_sha256"}))
        self.assertEqual(r.chain["schema"], "Q05Q10_CHAIN_RECORD_v2")
        bad = copy.deepcopy(r.chain)
        bad["b1"]["simulated_daily_eligible_quantity"] = float("inf")
        with self.assertRaises(ValueError) as cm:
            W.validate_json_domain(bad)
        self.assertIn("WIRE_NONFINITE", str(cm.exception))


# ================================================================== P: B-03 khóa tiền tố
def fresh_qualified():
    store, versions = T.steel(**COMPLETE)
    r = T.Run(store, versions)
    assert r.v3["qualified"], r.v3["q06_gate"]["reasons"]
    return r


def backfill_fail_event(r, at="2026-04-15T02:00:00+00:00"):
    v = r.versions["revenue"]
    art = r.store.add_artifact(b"synthetic backfilled re-extraction " + v.version_id.encode(), recorded_at=at,
                               binding=ArtifactBinding(v.version_id, sha(dataclasses.asdict(v.locator)),
                                                       "INDEPENDENT_REEXTRACT", ("LINE_ITEM",), "FAIL", F.VERIFIER))
    r.store.add_event(VerificationEvent(v.version_id, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai", art, "FAIL", at,
                                        verifier_id=F.VERIFIER))


class P_Prefix(unittest.TestCase):
    def test_P01_backfill_sau_khoa_khong_doi_hoi_to_quyet_dinh_cu(self):
        r = fresh_qualified()
        head = r.v3["store_chain_head_at_lock"]
        backfill_fail_event(r)
        self.assertNotEqual(r.store.head_at(CUT), head)               # backfill có thật, khai ≤ cutoff
        self.assertEqual(r.slice.desk.replay_from_record(r.v3, r.h)[0], CASES["P01_backfill_after_lock"]["replay"])
        out = r.slice.replay_b1(r.chain, r.v3, r.h)
        self.assertEqual(out["status"], "VERIFIED")
        self.assertTrue(out["b1_reproduced"])
        self.assertEqual(len(out["backfill_after_lock"]), CASES["P01_backfill_after_lock"]["backfill_entries"])

    def test_P02_muc_khong_ngay_duoc_neo_sau_khoa_khong_hoi_to(self):
        r = fresh_qualified()
        r.store.trust.revoke(F.VERIFIER, "synthetic revocation logged undated after the lock")
        r.store.add_artifact(b"synthetic anchor", recorded_at="2026-04-15T02:30:00+00:00")
        self.assertEqual(r.slice.desk.replay_from_record(r.v3, r.h)[0],
                         CASES["P02_undated_entry_anchored_after_lock"]["replay"])
        out = r.slice.replay_b1(r.chain, r.v3, r.h)
        self.assertEqual((out["status"], len(out["backfill_after_lock"])),
                         ("VERIFIED", CASES["P02_undated_entry_anchored_after_lock"]["backfill_entries"]))

    def test_P03_ky_thu_hai_co_thong_tin_moi_va_ky_dau_khong_doi(self):
        exp = CASES["P03_second_period"]
        r = fresh_qualified()
        new1 = T.correction(r.versions["import_cost_usd"], value="1100", recorded="2026-04-16T10:05:00+07:00")
        new2 = T.correction(r.versions["import_cost"], value="27500", recorded="2026-04-16T10:06:00+07:00")
        r.store.append(new1)
        r.store.append(new2)
        F.verify(r.store, {"a": new1, "b": new2}, names=("a", "b"), at="2026-04-16T03:30:00+00:00", dims=T.VERIFY_DIMS)
        chain2, rec2, v32 = r.slice.decide_chain(k5_bundle=r.bundle, declaration=r.decl, mapping=r.mapping, hypothesis=r.h,
                                                 entity=ENTITY, decision_at=T2, valid_until=F.VALID_UNTIL, fy=FY,
                                                 scope=SCOPE)
        self.assertEqual(r.chain["valuation_trace"][0]["scenarios"]["BASELINE"]["value_per_share"],
                         exp["t1_baseline_value_per_share"])
        self.assertEqual(chain2["valuation_trace"][0]["scenarios"]["BASELINE"]["value_per_share"],
                         exp["t2_baseline_value_per_share"])
        self.assertEqual((r.chain["b1"]["status"], chain2["b1"]["status"]), (exp["b1_status_t1"], exp["b1_status_t2"]))
        self.assertEqual(r.slice.replay_b1(r.chain, r.v3, r.h)["status"], exp["replay_t1"])
        self.assertEqual(r.slice.replay_b1(chain2, v32, r.h)["status"], exp["replay_t2"])
        self.assertEqual(r.slice.replay_b1(r.chain, r.v3, r.h)["backfill_after_lock"], [])

    def test_P04_tien_to_tuong_duong_trang_thai_luc_khoa(self):
        """Biến đổi giữ nghĩa: quyết định trên tiền tố khóa == quyết định V3 trên toàn store tại cùng mốc."""
        store, versions = T.steel(**COMPLETE, corrections=(("import_cost", {"value": "27500",
                                                                            "recorded": "2026-04-16T10:06:00+07:00"}),))
        desk = C.ChainDesk(evaluate_case, T.POLICY, T.TEMPLATE, store, F.FULL, assumptions=A.demo_assumptions())
        kw = dict(entity=ENTITY, market=T.SNAP_MARKET, decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY, scope=SCOPE,
                  hypothesis=T.hypothesis(versions), code_identity="t", log=False)
        self.assertEqual(W.to_wire_bytes(desk.decide(**kw)), W.to_wire_bytes(super(C.ChainDesk, desk).decide(**kw)))

    def test_P05_tien_to_bat_bien_qua_chuoi_append(self):
        r = fresh_qualified()
        head = r.v3["store_chain_head_at_lock"]
        n = next(i for i, e in enumerate(r.store.log) if e["chain"] == head) + 1
        prefix = [dict(e) for e in r.store.log[:n]]
        steps = (
            lambda: r.store.trust.revoke(F.VERIFIER, "synthetic undated revocation after the lock"),
            lambda: backfill_fail_event(r, at="2026-04-15T02:40:00+00:00"),
            lambda: r.store.append(T.correction(r.versions["da"], value="5100", recorded="2026-04-16T10:05:00+07:00")),
        )
        for i, step in enumerate(steps):
            with self.subTest(i):
                step()
                self.assertEqual(C.locked_prefix(r.store, head).log, prefix)
                self.assertEqual(r.slice.desk.replay_from_record(r.v3, r.h)[0], "VERIFIED")


# ================================================================== M: biến đổi giữ nghĩa
def econ_content(val):
    vi = val["valuation_input"]
    keep = ("name", "status", "enterprise_value", "value_per_share", "discount_rate", "terminal_growth",
            "pv_terminal_fraction")
    return ([{k: s[k] for k in keep} for s in vi["scenarios"]], vi.get("economic_checks"), val["balance"])


class M_Metamorphic(unittest.TestCase):
    def _valuate(self, store, assumptions=None):
        desk = C.ChainDesk(evaluate_case, T.POLICY, T.TEMPLATE, store, F.FULL, assumptions=A.demo_assumptions())
        return C.valuate(desk.frame(CUT), store, assumptions or A.demo_assumptions(), entity=ENTITY,
                         market=T.SNAP_MARKET, decision_at=CUT, fy=FY, scope=SCOPE)

    @staticmethod
    def _rescaled(*, only=None, factor=1000):
        versions, meta, known = A.steel_fixture()
        out = {}
        for k, v in versions.items():
            u = v.quantity.unit
            if u.scale_exp == 9 and (only is None or k in only):
                v = dataclasses.replace(v, quantity=Quantity(v.quantity.value * factor, Unit(u.dim, u.currency, 6)))
            out[k] = v
        return populate(FactStore("SYNTHETIC"), out, meta, known)

    def test_M01_doi_thang_don_vi_khong_doi_dinh_gia_va_doi_chung_am(self):
        base = self._valuate(T.steel()[0])
        self.assertIsNotNone(base["valuation_input"].get("economic_checks"))
        self.assertEqual(econ_content(self._valuate(self._rescaled())), econ_content(base))
        with self.assertRaises(C.ValuationRefused) as cm:                 # ghi sai thang (không nhân 1000)
            self._valuate(self._rescaled(factor=1))
        self.assertIn("EXPOSURE_INCONSISTENT", str(cm.exception))
        wrong = self._valuate(self._rescaled(only=("cash",), factor=1))   # tiền mặt sai thang: định giá phải khác
        self.assertNotEqual(econ_content(wrong), econ_content(base))

    def test_M02_du_kien_thuc_the_khac_khong_lam_doi_SYNTH_STEEL(self):
        versions, meta, known = A.steel_fixture()
        other = {}
        for n in ("revenue", "cash", "debt_fixed", "shares_out"):
            v = versions[n]
            other["OTHER_" + n] = dataclasses.replace(
                v, entity="SYNTH_OTHER", quantity=dataclasses.replace(v.quantity, value=v.quantity.value * 3),
                locator=dataclasses.replace(v.locator, doc_sha256="f" * 64), source_doc_id="SYNTHETIC_OTHER_FY2025")
        s0 = populate(FactStore("SYNTHETIC"), versions, meta, known)
        s1 = populate(FactStore("SYNTHETIC"), {**versions, **other}, meta, known)
        a, b = self._valuate(s0), self._valuate(s1)
        self.assertEqual(a["valuation_input"], b["valuation_input"])
        self.assertIsNotNone(a["valuation_input"].get("economic_checks"))

    def test_M03_that_rang_buoc_kha_thi_khong_tang_khoi_luong_khong_tao_BUY(self):
        exp = CASES["M03_feasibility_inclusion"]
        base = witness()
        self.assertEqual(b1(base)["simulated_daily_eligible_quantity"], exp["base"])
        for key, value in (("max_adv_participation", 0.005), ("target_weight", 0.03), ("margin_of_safety", 0.5)):
            with self.subTest(key):
                tpl = copy.deepcopy(T.TEMPLATE)
                tpl["rules"][key] = value
                store, versions = T.steel(**COMPLETE)
                h = T.hypothesis(versions)
                bundle, km = F.entry_window(EXP["witness"]["price"], ticker=T.TICKER)
                decl = F.declaration(km["latest_known"][F.ENTRY_SESSIONS[-1]], entity=ENTITY, k5_ticker=T.TICKER)
                sl = C.ChainSlice(store=store, template=tpl, policy=T.POLICY, evaluate_case=evaluate_case,
                                  enabled=F.FULL, assumptions=witness_assumptions())
                sl.register_hypothesis(h)
                chain, _, v3 = sl.decide_chain(k5_bundle=bundle, declaration=decl,
                                               mapping=F.mapping(entries=((F.VENUE, T.TICKER, ENTITY),)), hypothesis=h,
                                               entity=ENTITY, decision_at=CUT, valid_until=F.VALID_UNTIL, fy=FY,
                                               scope=SCOPE)
                q = chain["b1"]["simulated_daily_eligible_quantity"]
                self.assertLessEqual(q, exp["base"])
                self.assertIn(v3["card"]["action"], ("BUY", "WAIT"))
                want = exp.get(f"{key}={value}")
                if want is not None:
                    self.assertEqual(q, want)
                if key == "margin_of_safety":
                    self.assertEqual((v3["card"]["action"], q), ("WAIT", 0))


# ================================================================== R: hồi quy, oracle công khai, khóa
class R_Regression(unittest.TestCase):
    def test_R01_oracle_cong_khai_o_12800(self):
        r = run()
        base = r.chain["valuation_trace"][0]
        self.assertEqual(base["reading"], "BASE")
        rows = {x["id"]: Fraction(x["value"]) if "/" in x["value"] or x["value"].lstrip("-").isdigit() else x["value"]
                for x in EXP["oracle_rows_12800"]["rows"]}
        got = {}
        for sid in A.SCENARIO_IDS:
            s = base["scenarios"][sid]
            got.update({f"STEEL.{sid}.nopat_1": s["nopat_next_vnd_bn"],
                        f"STEEL.{sid}.enterprise_value": s["enterprise_value_vnd_bn"],
                        f"STEEL.{sid}.equity_value": s["equity_value_vnd_bn"],
                        f"STEEL.{sid}.value_per_share": s["value_per_share"],
                        f"STEEL.{sid}.net_debt": s["net_debt_vnd_bn"],
                        f"STEEL.{sid}.diluted_shares": s["diluted_shares_mn"],
                        f"STEEL.{sid}.reconciliation_ev": s["reconciliation_enterprise_value_vnd_bn"],
                        f"STEEL.{sid}.reconciliation_difference": s["reconciliation_difference_vnd_bn"],
                        f"STEEL.{sid}.reverse_target_ev": s["implied_growth_target_enterprise_value_vnd_bn"]})
            got[f"STEEL.{sid}.reverse_interval"] = "SIGN_CHANGE" if s["implied_growth_status"] == "UNIQUE_ROOT" else "NONE"
        for k in ("ebit", "nopat", "fcff", "net_reinvestment"):
            got[f"STEEL.BRIDGE.{k}"] = base["base_bridge"][k]
        fv = base["fact_values"]
        got["STEEL.BRIDGE.interest_excluded"] = fv["interest_expense"][1]
        got["STEEL.EQUITY.gross_debt"] = str(Fraction(fv["debt_fixed"][1]) + Fraction(fv["debt_floating"][1]))
        got["STEEL.EQUITY.cash"] = fv["cash"][1]
        got["STEEL.EQUITY.net_debt"] = str(Fraction(got["STEEL.EQUITY.gross_debt"]) - Fraction(fv["cash"][1]))
        got["STEEL.EQUITY.basic_shares"] = fv["shares_out"][1]
        got["STEEL.EQUITY.dilutive_shares"] = fv["dilutive_shares"][1]
        got["STEEL.EQUITY.diluted_shares"] = str(Fraction(fv["shares_out"][1]) + Fraction(fv["dilutive_shares"][1]))
        for k, want in rows.items():
            with self.subTest(k):
                g = got[k]
                self.assertEqual(Fraction(g) if isinstance(want, Fraction) else g, want)

    def test_R02_V3_q0607_nguyen_byte_va_schema_2_khong_doi(self):
        self.assertEqual(T.running_code_pins(), T.Q0607_PINS)
        card = evaluate_case(copy.deepcopy(T.TEMPLATE), T.POLICY, evaluated_at="2026-11-30T10:00:00Z")
        got = sha(json.loads(json.dumps(card, sort_keys=True, allow_nan=False)))
        import hashlib
        canon = json.dumps(card, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        self.assertEqual(hashlib.sha256(canon).hexdigest(), CASES["R04_schema2_card_sha256_on_main_fdf2a06"], got)

    def test_R03_REAL_van_dong(self):
        store, versions = T.steel(**COMPLETE)
        desk, card, case, _ = T.desk_case(store)
        real = copy.copy(store)
        real.namespace = "REAL"
        c = evaluate_case(copy.deepcopy(case), T.POLICY, evaluated_at=CUT, q06_store=real, q06_frame=desk.frame(CUT))
        self.assertIn("REAL_CASE_PIT_ADAPTER_NOT_READY", c["reasons"][0])
        self.assertEqual(c["simulated_daily_eligible_quantity"], 0)


# ================================================================== X: entry point thật, hai kỳ, Q10, lineage
class X_EntryPoint(unittest.TestCase):
    def test_X01_lineage_mot_trang_thai_du_kien_tu_K5_den_Q10(self):
        r = witness()
        ch, v3 = r.chain, r.v3
        self.assertEqual(ch["chain_version"], "q05q10-chain-3")
        self.assertEqual(ch["v3_lock_sha256"], v3["lock_sha256"])
        self.assertEqual(ch["slice_lock_sha256"], r.rec["lock_sha256"])
        self.assertEqual(ch["prefix"]["head"], v3["store_chain_head_at_lock"])
        self.assertEqual(ch["policy_pin"], v3["policy_pin"])
        self.assertEqual(ch["q10"]["decision_effect"], "NONE")
        self.assertEqual(ch["q10"]["status"], "ADVISORY_ONLY")
        self.assertEqual(v3["decision_context"]["market"], dataclasses.asdict(Market(**v3["decision_context"]["market"])))
        self.assertEqual(r.rec["v3"]["market_locked"], v3["decision_context"]["market"])
        adv = r.rec["market_gate"]["adv_money"]
        self.assertEqual(Fraction(str(v3["decision_context"]["market"]["adv"])), Fraction(adv["value"]))
        self.assertEqual(r.slice.replay_b1(ch, v3, r.h)["status"], "VERIFIED")
        self.assertEqual(ch["solvency_signal"]["status"], "UNKNOWN")
        self.assertFalse(ch["solvency_signal"]["gating"])


if __name__ == "__main__":
    unittest.main()
