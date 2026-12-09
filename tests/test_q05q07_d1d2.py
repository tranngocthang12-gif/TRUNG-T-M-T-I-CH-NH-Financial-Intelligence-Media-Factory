"""Q05 -> Q07 tích hợp: ca D1 (mốc thời gian tách riêng), D2 (hữu hạn/miền/biểu diễn) và tamper/replay (SYNTHETIC ONLY).

Khóa TRƯỚC khi viết adapter v2 (docs/Q05Q07_INTEGRATION.md §2). Mọi ca chặn: không gọi evaluator, không ghi V3,
không khóa giả thuyết, vẫn có trace. Không phải holdout; không cộng với bộ khác thành mẫu số chung.
"""
import copy
import json
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import _q05q07_fixtures as F                                            # noqa: E402
from decision_support import q05q07_slice as S                          # noqa: E402
from decision_support.facts import instant                              # noqa: E402
from test_q05q07_slice import TEMPLATE, World                           # noqa: E402

LAST = F.ENTRY_SESSIONS[-1]
LATER = dict(decision_at="2026-04-18T03:00:00+00:00", valid_until="2026-04-20T03:00:00+00:00")
iso = F._iso


def blocked(tc, w, *codes, absent=()):
    """Chặn đúng mã, không có quyết định/khóa/hành động, trace canon được."""
    reasons = set(w.rec["market_gate"]["reasons"]) | set(w.rec["status_reasons"])
    tc.assertEqual(w.rec["status"], "NOT_QUALIFIED")
    for c in codes:
        tc.assertIn(c, reasons)
    for c in absent:
        tc.assertNotIn(c, reasons)
    tc.assertIsNone(w.v3rec)
    tc.assertEqual(len(w.slice.v3_log.entries), w.v3_before)
    tc.assertNotIn(w.h.id, w.slice.ledger.locked)
    tc.assertIsNone(w.rec["v3"])
    json.dumps(w.rec, allow_nan=False)
    tc.assertIs(w.rec["limits"]["real_case_authorized"], False)


def decide_manual(w, **over):
    kw = dict(k5_bundle=w.bundle, declaration=w.decl, mapping=w.mapping, hypothesis=w.h, **w.args)
    kw.update(over)
    return w.slice.decide(**kw)


class D1_MocThoiGian(unittest.TestCase):
    def test_D1_01_snapshot_hop_le_khoa_moc_rieng_va_chieu_trung_thuc(self):
        w = World()
        g = w.rec["market_gate"]
        self.assertEqual(g["status"], S.GATE_OK, g["reasons"])
        rev = w.k5meta["latest_known"][LAST]
        p = g["provenance"]["price"]
        for k in ("session_end_at", "source_available_at", "received_at", "recorded_at"):
            self.assertEqual(p[k], iso(rev[k]))
        self.assertEqual(p["period"], LAST)
        self.assertEqual(p["known_at"], iso(w.decl["price"]["known_at"]))
        self.assertEqual(p["known_floor"], iso(rev["recorded_at"]))
        self.assertEqual(p["receipt_id"], "r1")
        self.assertEqual(p["receipt_time_evidence"], "DECLARED_UNVERIFIED")
        self.assertEqual(p["checkpoint_time_evidence"], "UNKNOWN")
        self.assertIsInstance(p["checkpoint_id"], str)
        self.assertEqual(p["k5_as_of"], iso(F.ENTRY_CUTOFF))
        self.assertEqual(p["decision_at"], iso(F.DECISION_AT))
        a = g["provenance"]["adv"]
        self.assertEqual((a["window_start"], a["window_end"]), ("2026-03-16", LAST))
        self.assertEqual(a["available_at"], iso(LAST + "T10:00:00Z"))
        self.assertTrue(a["provenance"])
        pf = g["provenance"]["portfolio"]
        self.assertEqual((pf["period"], pf["available_at"]), (LAST, iso(LAST + "T12:00:00Z")))
        self.assertEqual(g["provenance"]["freshness_rules"], {"max_quote_age_hours": 72, "max_market_age_days": 4})
        snap = iso(LAST + "T12:00:00Z")
        self.assertEqual(g["market_projection"], {"rule": "SNAPSHOT_COMPLETE_AT_MAX_COMPONENT_TIME_V1", "period": LAST,
                                                  "available_at": snap})
        self.assertEqual(w.v3rec["decision_context"]["market"]["available_at"], snap)
        self.assertEqual(w.v3rec["outcome_spec"]["entry_price_known_at"], snap)
        self.assertGreaterEqual(instant(snap), instant(rev["recorded_at"]))
        self.assertEqual(w.rec["status"], S.QUALIFIED)
        self.assertIn(w.h.id, w.slice.ledger.locked)

    def test_D1_02_correction_ghi_muon_khong_duoc_mang_gio_nguon(self):
        base = World(decide=False)                       # correction close = giá + 7 (khác thật)
        w = World(entry_kw={"corrections": [{"session": LAST, "close": base.price + 7, "recorded_at": LAST + "T10:00:00Z",
                                             "volume": 999}]}, decl_kw={"known_at": LAST + "T08:30:00Z"})
        blocked(self, w, "MARKET_GATE_BLOCKED", "PRICE_KNOWN_BEFORE_REVISION_RECORDED")
        self.assertEqual(w.rec["market_gate"]["provenance"]["price"]["recorded_at"], iso(LAST + "T10:00:00Z"))
        self.assertIsNone(w.rec["market_gate"]["market_projection"])

    def test_D1_03_correction_ghi_muon_khai_dung_moc_thi_chieu_khong_som_hon(self):
        base = World(decide=False)
        at10 = LAST + "T10:00:00Z"
        w = World(entry_kw={"corrections": [{"session": LAST, "close": base.price + 7, "recorded_at": at10, "volume": 999}]},
                  decl_kw={"adv_kw": {"available_at": at10}, "portfolio_kw": {"available_at": at10}})
        self.assertEqual(w.rec["market_gate"]["status"], S.GATE_OK, w.rec["market_gate"]["reasons"])
        self.assertEqual(w.v3rec["decision_context"]["market"]["available_at"], iso(at10))
        self.assertNotEqual(w.v3rec["decision_context"]["market"]["available_at"], iso(LAST + "T08:30:00Z"))
        self.assertEqual(w.v3rec["decision_context"]["market"]["price"], float(base.price + 7))

    def test_D1_04_correction_sau_cutoff_khong_duoc_chon(self):
        corr = [{"session": LAST, "close": 1, "recorded_at": LAST + "T13:00:00Z", "volume": 7}]
        base = World()
        late = World(entry_kw={"corrections": corr})
        self.assertEqual(late.rec["market_gate"], base.rec["market_gate"])
        self.assertEqual(late.v3rec["lock_sha256"], base.v3rec["lock_sha256"])
        after = [r for r in late.k5meta["revisions"] if r["recorded_at"] == LAST + "T13:00:00Z"][0]
        w = World(entry_kw={"corrections": corr}, decl_kw={"revision_id": after["revision_id"], "price": 1,
                                                           "known_at": LAST + "T13:00:00Z"})
        blocked(self, w, "PRICE_REVISION_NOT_SELECTED")

    def test_D1_05_gia_biet_sau_quyet_dinh(self):
        w = World(decl_kw={"known_at": "2026-04-15T03:30:00Z"})
        blocked(self, w, "PRICE_KNOWN_AFTER_DECISION")

    def test_D1_06_receipt_checkpoint_sau_quyet_dinh(self):
        w = World(entry_kw={"cutoff": "2026-04-15T04:00:00Z"})
        blocked(self, w, "K5_REPORT_AFTER_DECISION", "RECEIPT_AFTER_DECISION")

    def test_D1_07_xung_dot_received_trong_byte_fail_closed(self):
        w = World(decide=False)
        lines = w.bundle["raw"].split(b"\n")[:-1]
        row = json.loads(lines[-1])
        row["received_at"] = LAST + "T08:10:00Z"          # trước source_available_at 08:30
        lines[-1] = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        bad = dict(w.bundle, raw=b"".join(x + b"\n" for x in lines))
        w.rec, w.v3rec = decide_manual(w, k5_bundle=bad)
        blocked(self, w, "K5_REPLAY_ERROR")

    def test_D1_08_ADV_cua_so_moc_va_do_tuoi(self):
        cases = {"window_end_khac_ky": ({"window_end": "2026-04-13"}, "ADV_WINDOW_INVALID"),
                 "window_start_sau_end": ({"window_start": "2026-04-20"}, "ADV_WINDOW_INVALID"),
                 "truoc_khi_phien_cuoi_dong": ({"available_at": LAST + "T07:00:00Z"}, "ADV_AVAILABLE_BEFORE_WINDOW_END"),
                 "sau_quyet_dinh": ({"available_at": "2026-04-15T03:30:00Z"}, "ADV_AVAILABLE_AFTER_DECISION"),
                 "thieu_nguon_goc": ({"provenance": ""}, "ADV_PROVENANCE_MISSING")}
        for name, (kw, code) in cases.items():
            with self.subTest(case=name):
                blocked(self, World(decl_kw={"adv_kw": kw}), code)
        with self.subTest(case="thieu_ADV"):
            blocked(self, World(decl_kw={"adv": None}), "ADV_MONEY_NOT_DECLARED")
        with self.subTest(case="thieu_available_at"):
            w = World(decide=False)
            d = copy.deepcopy(w.decl)
            del d["adv_value"]["available_at"]
            w.rec, w.v3rec = decide_manual(w, declaration=d)
            blocked(self, w, "DECLARATION_SCHEMA_INVALID")
        with self.subTest(case="ADV_cu"):
            w = World(decl_kw={"known_at": "2026-04-17T10:00:00Z", "portfolio_kw": {"available_at": "2026-04-17T12:00:00Z"}},
                      **LATER)
            blocked(self, w, "ADV_STALE", absent=("PRICE_STALE", "PORTFOLIO_STALE", "MARKET_PERIOD_STALE"))

    def test_D1_09_danh_muc_ky_moc_va_do_tuoi(self):
        cases = {"khac_ky": ({"period": "2026-04-13"}, "PORTFOLIO_PERIOD_NOT_MARKET_PERIOD"),
                 "tuong_lai": ({"available_at": "2026-04-15T03:30:00Z"}, "PORTFOLIO_AVAILABLE_AFTER_DECISION"),
                 "truoc_khi_ky_dong": ({"available_at": LAST + "T07:00:00Z"}, "PORTFOLIO_AVAILABLE_BEFORE_PERIOD_END"),
                 "thieu_nguon_goc": ({"provenance": ""}, "PORTFOLIO_PROVENANCE_MISSING")}
        for name, (kw, code) in cases.items():
            with self.subTest(case=name):
                blocked(self, World(decl_kw={"portfolio_kw": kw}), code)
        with self.subTest(case="danh_muc_cu"):
            w = World(decl_kw={"known_at": "2026-04-17T10:00:00Z", "adv_kw": {"available_at": "2026-04-17T10:00:00Z"}},
                      **LATER)
            blocked(self, w, "PORTFOLIO_STALE", absent=("PRICE_STALE", "ADV_STALE", "MARKET_PERIOD_STALE"))

    def test_D1_10_gia_cu_va_ky_thi_truong_cu(self):
        w = World(decl_kw={"adv_kw": {"available_at": "2026-04-17T10:00:00Z"},
                           "portfolio_kw": {"available_at": "2026-04-17T12:00:00Z"}}, **LATER)
        blocked(self, w, "PRICE_STALE", absent=("ADV_STALE", "PORTFOLIO_STALE", "MARKET_PERIOD_STALE"))
        w = World(decl_kw={"known_at": "2026-04-19T10:00:00Z", "adv_kw": {"available_at": "2026-04-19T10:00:00Z"},
                           "portfolio_kw": {"available_at": "2026-04-19T12:00:00Z"}},
                  decision_at="2026-04-20T03:00:00+00:00", valid_until="2026-04-22T03:00:00+00:00")
        blocked(self, w, "MARKET_PERIOD_STALE", absent=("PRICE_STALE", "ADV_STALE", "PORTFOLIO_STALE"))

    def test_D1_11_gia_thoat_va_replay(self):
        w = World()
        pm = w.pm()
        self.assertEqual(pm["exit_gate"]["status"], S.GATE_OK, pm["exit_gate"]["reasons"])
        xp = pm["exit_gate"]["provenance"]["price"]
        self.assertGreaterEqual(instant(xp["known_at"]), instant(xp["recorded_at"]))
        self.assertEqual(pm["slice_authenticity"]["market_gate_replay"], "VERIFIED")
        self.assertTrue(pm["grading_eligible"])
        pm2 = w.pm(publish=False, exit_kw={"known_at": "2027-04-15T08:30:00Z"})
        self.assertEqual(pm2["exit_gate"]["status"], "BLOCKED")
        self.assertIn("PRICE_KNOWN_BEFORE_REVISION_RECORDED", pm2["exit_gate"]["reasons"])
        self.assertIn("EXIT_PRICE_NOT_BOUND", pm2["labels"])
        self.assertFalse(pm2["consistent_with_predictions"])

    def test_D1_12_tu_khai_VERIFIED_REAL_bi_tu_choi(self):
        cases = {"gia": ({"evidence": "VERIFIED"}, "SELF_ATTESTATION_REFUSED:price"),
                 "danh_muc": ({"portfolio_evidence": "REAL"}, "SELF_ATTESTATION_REFUSED:portfolio"),
                 "adv": ({"adv_kw": {"evidence": "VERIFIED"}}, "SELF_ATTESTATION_REFUSED:adv_value"),
                 "truong_la_gia": ({"price_extra": {"temporal_evidence": "VERIFIED"}}, "DECLARATION_SCHEMA_INVALID"),
                 "truong_la_danh_muc": ({"portfolio_kw": {"verified": True}}, "DECLARATION_SCHEMA_INVALID")}
        for name, (kw, code) in cases.items():
            with self.subTest(case=name):
                blocked(self, World(decl_kw=kw), code)

    def test_D1_13_khai_bao_v1_cu_bi_chan_theo_hop_dong_moi(self):
        w = World(decide=False)
        rev = w.k5meta["latest_known"][LAST]
        w.rec, w.v3rec = decide_manual(w, declaration=F.declaration_v1(rev))
        blocked(self, w, "DECLARATION_SCHEMA_INVALID")

    def test_D1_14_ban_ghi_adapter_cu_khong_tu_repin(self):
        w = World()
        old = copy.deepcopy(w.rec)
        old.update(adapter_version="q05q07-slice-1", adapter_sha256="0" * 64)
        old["lock_sha256"] = S.jsha({k: v for k, v in old.items() if k != "lock_sha256"})
        pm = w.pm(slice_record=old, use_slice_log=False)
        self.assertEqual(pm["slice_authenticity"]["adapter_code"], "RUNNING_CODE_DIFFERS")
        self.assertEqual(pm["slice_authenticity"]["effects"]["adapter_code"], "NOT_ELIGIBLE")
        self.assertFalse(pm["grading_eligible"])


class D2_HuuHan(unittest.TestCase):
    def pf(self, **kw):
        return World(decl_kw={"portfolio_kw": kw})

    def test_D2_01_1e400_nav_cash_fail_closed(self):
        blocked(self, self.pf(nav="1e400"), "NUMBER_INVALID:portfolio.nav", "PORTFOLIO_FIELDS_INVALID")
        blocked(self, self.pf(cash="1e400"), "NUMBER_INVALID:portfolio.cash")

    def test_D2_02_1e_tru_400_va_so_khong_bieu_dien(self):
        blocked(self, self.pf(cash="1e-400"), "NUMBER_INVALID:portfolio.cash")
        blocked(self, self.pf(cash="0." + "0" * 399 + "1"), "NUMBER_NOT_REPRESENTABLE:portfolio.cash")

    def test_D2_03_so_nguyen_qua_lon(self):
        blocked(self, self.pf(nav="1" + "0" * 400), "NUMBER_OUT_OF_DOMAIN:portfolio.nav")
        blocked(self, self.pf(quantity=10 ** 20), "QUANTITY_OUT_OF_DOMAIN")
        blocked(self, self.pf(quantity=2 ** 53 + 1), "QUANTITY_OUT_OF_DOMAIN")

    def test_D2_04_NaN_Inf(self):
        for s in ("NaN", "nan", "Infinity", "-Infinity", "inf", "sNaN"):
            with self.subTest(value=s):
                blocked(self, self.pf(nav=s), "NUMBER_INVALID:portfolio.nav")
        blocked(self, World(decl_kw={"price": "NaN"}), "PRICE_INVALID", "NUMBER_INVALID:price")

    def test_D2_05_sai_kieu_bool_float(self):
        blocked(self, self.pf(tradable=True), "TRADABLE_INVALID")
        blocked(self, self.pf(quantity=True), "QUANTITY_INVALID")
        blocked(self, self.pf(quantity=1.0), "QUANTITY_INVALID")
        blocked(self, self.pf(nav=True), "NUMBER_INVALID:portfolio.nav")
        blocked(self, self.pf(nav=1e10), "NUMBER_INVALID:portfolio.nav")
        blocked(self, World(decl_kw={"adv": (5e10, "VND_PER_DAY")}), "ADV_INVALID", "NUMBER_INVALID:adv_value")

    def test_D2_06_chuoi_so_dac_biet(self):
        for s in (" 100", "1_000", "+5", "0x10", "١٠٠", "-0", "1e3", "01", ""):
            with self.subTest(value=s):
                blocked(self, self.pf(nav=s), "NUMBER_INVALID:portfolio.nav")

    def test_D2_07_bien_hop_le(self):
        w = self.pf(cash="4000000000", sector_value="6000000000")        # cash + sector == nav
        self.assertEqual(w.rec["market_gate"]["status"], S.GATE_OK, w.rec["market_gate"]["reasons"])
        self.assertIsNotNone(w.v3rec)
        w = World(decide=False)
        rep = S.run_k5(w.bundle)[0]
        for kw in ({"nav": "1000000000000000000", "cash": "0", "sector_value": "0", "quantity": 10 ** 12, "tradable": 0},
                   {"nav": "1", "cash": "1", "sector_value": "0", "quantity": 0, "tradable": 1}):
            with self.subTest(kw=kw):
                d = copy.deepcopy(w.decl)
                d["portfolio"].update(kw)
                gate, market = S.market_gate(rep, w.bundle, d, w.mapping, entity=F.ENTITY, at=F.DECISION_AT,
                                             purpose="ENTRY", rules=TEMPLATE["rules"])
                self.assertEqual(gate["status"], S.GATE_OK, gate["reasons"])
                self.assertIsNotNone(market)

    def test_D2_08_rang_buoc_danh_muc(self):
        blocked(self, self.pf(cash="6000000000", sector_value="5000000000"), "PORTFOLIO_CONSTRAINT_VIOLATED")
        blocked(self, self.pf(cash="20000000000"), "PORTFOLIO_CONSTRAINT_VIOLATED")

    def test_D2_09_dau_vao_khong_canon_tra_chan_an_toan(self):
        for name in ("mapping", "declaration"):
            with self.subTest(input=name):
                w = World(decide=False)
                logs = (len(w.slice.slice_log.entries), len(w.slice.v3_log.entries))
                if name == "mapping":
                    m = copy.deepcopy(w.mapping)
                    m["entries"][0]["note"] = float("inf")
                    diag, v3 = decide_manual(w, mapping=m)
                else:
                    d = copy.deepcopy(w.decl)
                    d["price"]["value"] = float("nan")
                    diag, v3 = decide_manual(w, declaration=d)
                self.assertEqual(diag["schema"], "Q05Q07_SLICE_DIAGNOSTIC_v1")
                self.assertEqual(diag["status"], "INPUT_NOT_CANONICAL")
                self.assertIsNone(v3)
                self.assertEqual((len(w.slice.slice_log.entries), len(w.slice.v3_log.entries)), logs)
                self.assertNotIn(w.h.id, w.slice.ledger.locked)
                json.dumps(diag, allow_nan=False)

    def test_D2_10_gia_khong_bieu_dien_duoc(self):
        w = World(decide=False)
        d = copy.deepcopy(w.decl)
        d["price"]["value"] = d["price"]["value"] + ".00000000000000000001"
        gate, market = S.market_gate(S.run_k5(w.bundle)[0], w.bundle, d, w.mapping, entity=F.ENTITY, at=F.DECISION_AT,
                                     purpose="ENTRY", rules=TEMPLATE["rules"])
        self.assertIn("PRICE_NOT_REPRESENTABLE", gate["reasons"])
        self.assertIsNone(market)


class T_TamperReplay(unittest.TestCase):
    def test_T1_sua_gate_trong_ban_ghi(self):
        w = World()
        t = copy.deepcopy(w.rec)
        t["market_gate"]["provenance"]["price"]["known_at"] = iso(LAST + "T08:30:00Z")
        pm = w.pm(slice_record=t)
        self.assertEqual(pm["slice_authenticity"]["effects"]["content_hash"], "VETO")
        self.assertFalse(pm["grading_eligible"])

    def test_T2_sua_metadata_va_tinh_lai_hash(self):
        w = World()
        t = copy.deepcopy(w.rec)
        t["market_gate"]["market_projection"]["available_at"] = iso(LAST + "T08:30:00Z")
        t["lock_sha256"] = S.jsha({k: v for k, v in t.items() if k != "lock_sha256"})
        pm = w.pm(slice_record=t)
        self.assertEqual(pm["slice_authenticity"]["effects"]["retained_lock"], "VETO")
        self.assertFalse(pm["grading_eligible"])

    def test_T3_khai_bao_luu_giu_bi_doi(self):
        w = World()
        d = copy.deepcopy(w.decl)
        d["adv_value"]["available_at"] = LAST + "T11:00:00Z"
        pm = w.pm(declaration=d)
        self.assertEqual(pm["slice_authenticity"]["retained_inputs"], "MISMATCH")
        self.assertFalse(pm["grading_eligible"])

    def test_T4_replay_cong_khop_tung_truong(self):
        w = World()
        gate, _ = S.market_gate(S.run_k5(w.bundle)[0], w.bundle, w.decl, w.mapping, entity=F.ENTITY, at=F.DECISION_AT,
                                purpose="ENTRY", rules=TEMPLATE["rules"])
        self.assertEqual(gate, w.rec["market_gate"])
        self.assertEqual(w.pm()["slice_authenticity"]["market_gate_replay"], "VERIFIED")

    def test_T5_noi_suffix_tuong_lai_hop_le_bat_bien(self):
        base = World()
        late = World(entry_kw={"corrections": [{"session": LAST, "close": 1, "recorded_at": LAST + "T13:00:00Z",
                                                "volume": 7}]})
        self.assertEqual(late.rec["market_gate"]["provenance"], base.rec["market_gate"]["provenance"])
        self.assertEqual(late.rec["market_gate"]["market_projection"], base.rec["market_gate"]["market_projection"])
        self.assertEqual(late.v3rec["lock_sha256"], base.v3rec["lock_sha256"])


if __name__ == "__main__":
    unittest.main(verbosity=2)


# ======================================================================================================================
# DATE-Q05 (adapter q05q07-slice-3): ngày lịch chính tắc YYYY-MM-DD tại tầng khai báo. CHỈ NỐI THÊM; 30 phương thức /
# 29 test lịch sử ở trên giữ nguyên byte. Chạy bằng pytest như CI (chế độ script dừng ở unittest.main() lịch sử phía trên).
# Hợp đồng: docs/Q05Q07_INTEGRATION.md §5. SYNTHETIC ONLY; không phải holdout; không cộng với bộ khác thành mẫu số chung.
# ======================================================================================================================
from decision_support.decision import evaluate_case                     # noqa: E402
from test_q05q07_slice import POLICY, POLICY_PIN                        # noqa: E402

DQ05_BAD_STRINGS = (
    "20260414", "2026-W16-2", "2026W162", "2026-02-29", "1900-02-29", "2026-04-31", "2026-13-01", "2026-00-10",
    "2026-4-14", "2026-04-14\n", " 2026-04-14", "2026-04-14 ", "2026-04-14T00:00:00Z", "2026/04/14", "",
    "２０２６-04-14", "٢٠٢٦-٠٤-١٤",
)
DQ05_BAD_TYPES = (None, 20260414, True, False, ["2026-04-14"], {"d": "2026-04-14"}, 2026.0414)
DQ05_ENTRY_FIELDS = {
    "declaration.period": lambda d, v: d.update(period=v),
    "portfolio.period": lambda d, v: d["portfolio"].update(period=v),
    "adv_value.window_start": lambda d, v: d["adv_value"].update(window_start=v),
    "adv_value.window_end": lambda d, v: d["adv_value"].update(window_end=v),
}


def dq05_spy_decide(w, decl, *, decision_at=None, mapping=None):
    """Quyết định trên một Slice mới có evaluator đếm số lần gọi; trả (rec, v3rec, số gọi, slice +, v3 +, đã khóa)."""
    calls = []

    def ev(*a, **k):
        calls.append(1)
        return evaluate_case(*a, **k)

    sl = S.Slice(store=w.store, template=TEMPLATE, policy=POLICY, evaluate_case=ev, enabled=F.FULL, policy_pin=POLICY_PIN)
    sl.register_hypothesis(w.h)
    s0, v0 = len(sl.slice_log.entries), len(sl.v3_log.entries)
    args = dict(w.args)
    if decision_at is not None:
        args["decision_at"] = decision_at
    rec, v3rec = sl.decide(k5_bundle=w.bundle, declaration=decl, mapping=w.mapping if mapping is None else mapping,
                           hypothesis=w.h, **args)
    return rec, v3rec, len(calls), len(sl.slice_log.entries) - s0, len(sl.v3_log.entries) - v0, w.h.id in sl.ledger.locked


class DATE_Q05_NgayChinhTac(unittest.TestCase):
    def assert_schema_refusal(self, w, decl, **kw):
        raw = copy.deepcopy(decl)
        rec, v3rec, calls, s_add, v_add, locked = dq05_spy_decide(w, decl, **kw)
        g = rec["market_gate"]
        self.assertEqual(decl, raw)                                   # không chuẩn hóa, không sửa dict của caller
        self.assertEqual(rec["schema"], S.SLICE_SCHEMA)
        self.assertEqual(rec["status"], "NOT_QUALIFIED")
        self.assertEqual(rec["status_reasons"], ["MARKET_GATE_BLOCKED"])
        self.assertEqual(g["status"], "BLOCKED")
        self.assertEqual(g["reasons"], ["DECLARATION_SCHEMA_INVALID"])
        for k in ("binding", "adv_money", "market_projection"):
            self.assertIsNone(g[k])
        self.assertIsNone(v3rec)
        self.assertIsNone(rec["v3"])
        self.assertEqual((calls, s_add, v_add, locked), (0, 1, 0, False))   # 1 bản ghi chặn có trace, không hơn
        self.assertEqual(rec["inputs"]["declaration_sha256"], S.jsha(raw))
        json.dumps(rec, allow_nan=False)

    def test_DQ05_01_bon_truong_ENTRY_tu_choi_ngay_khong_chinh_tac(self):
        w = World(decide=False)
        for field, setter in DQ05_ENTRY_FIELDS.items():
            for bad in DQ05_BAD_STRINGS + DQ05_BAD_TYPES:
                with self.subTest(field=field, value=bad):
                    d = copy.deepcopy(w.decl)
                    setter(d, bad)
                    self.assert_schema_refusal(w, d)
                    gate, market = S.market_gate(S.run_k5(w.bundle)[0], w.bundle, d, w.mapping, entity=F.ENTITY,
                                                 at=F.DECISION_AT, purpose="ENTRY", rules=TEMPLATE["rules"])
                    self.assertEqual(gate["reasons"], ["DECLARATION_SCHEMA_INVALID"])
                    self.assertIsNone(market)

    def test_DQ05_02_lo_hong_BUY_window_start_basic_va_week_da_dong(self):
        for bad in ("20260316", "2026-W12-1", "2026W121"):
            with self.subTest(window_start=bad):
                w = World(decide=False, decl_kw={"adv_kw": {"window_start": bad}})
                self.assertEqual(w.decl["adv_value"]["window_start"], bad)
                self.assert_schema_refusal(w, w.decl)

    def test_DQ05_03_thieu_khoa_ngay(self):
        w = World(decide=False)
        for name, mut in (("period", lambda d: d.pop("period")), ("pf", lambda d: d["portfolio"].pop("period")),
                          ("start", lambda d: d["adv_value"].pop("window_start")),
                          ("end", lambda d: d["adv_value"].pop("window_end"))):
            with self.subTest(missing=name):
                d = copy.deepcopy(w.decl)
                mut(d)
                self.assert_schema_refusal(w, d)

    def test_DQ05_04_EXIT_period_tu_choi_va_khong_gan_gia_thoat(self):
        w = World()
        F.publish_fy2026(w.store, w.meta, w.versions)
        xb, xd0 = w.exit(1.20)
        rep, err = S.run_k5(xb)
        for bad in DQ05_BAD_STRINGS + DQ05_BAD_TYPES:
            with self.subTest(value=bad):
                xd = copy.deepcopy(xd0)
                xd["period"] = bad
                raw = copy.deepcopy(xd)
                gx, mx = S.market_gate(rep, xb, xd, w.mapping, entity=F.ENTITY, at=F.REVIEW_AT, purpose="EXIT",
                                       rules=TEMPLATE["rules"], k5_error=err)
                self.assertEqual((gx["status"], gx["reasons"], gx["binding"], mx),
                                 ("BLOCKED", ["DECLARATION_SCHEMA_INVALID"], None, None))
                if bad in DQ05_BAD_STRINGS[:4] + ("",):              # hậu kiểm đầy đủ trên tập đại diện (tốn thời gian)
                    pm = w.slice.postmortem(slice_record=w.rec, v3_record=w.v3rec, hypothesis=w.h, review_at=F.REVIEW_AT,
                                            retained_k5_bundle=w.bundle, declaration=w.decl, mapping=w.mapping,
                                            exit_bundle=xb, exit_declaration=xd)
                    self.assertEqual(pm["exit_gate"], gx)
                    self.assertIn("EXIT_PRICE_NOT_BOUND", pm["labels"])
                    self.assertFalse(pm["grading_eligible"])
                    self.assertFalse(pm["consistent_with_predictions"])
                self.assertEqual(xd, raw)

    def test_DQ05_05_ngay_chinh_tac_bien_van_duong(self):
        for kw in ({"window_start": "2026-04-14"}, {"window_start": "2024-02-29"}, {"window_start": "2000-02-29"}):
            with self.subTest(adv_kw=kw):
                w = World(decl_kw={"adv_kw": kw})
                self.assertEqual(w.rec["status"], S.QUALIFIED, w.rec["market_gate"]["reasons"])
                self.assertEqual(w.v3rec["intent"], "BUY")
        w = World()
        self.assertEqual((w.rec["status"], w.v3rec["intent"], w.v3rec["eligible_quantity"]), (S.QUALIFIED, "BUY", 130600))
        self.assertEqual(len(w.v3rec["fact_version_ids"]), 32)

    def test_DQ05_06_giu_ma_ngu_nghia_va_D2_tren_ngay_chinh_tac(self):
        w = World(decide=False)
        cases = (
            (lambda d: d["adv_value"].update(window_end="2026-04-13"), ["ADV_WINDOW_INVALID"]),
            (lambda d: d["adv_value"].update(window_start="2026-04-20"), ["ADV_WINDOW_INVALID"]),
            (lambda d: d["adv_value"].update(basis="OTHER_BASIS"), ["ADV_WINDOW_INVALID"]),
            (lambda d: d["portfolio"].update(period="2026-04-13"), ["PORTFOLIO_PERIOD_NOT_MARKET_PERIOD"]),
            (lambda d: d.update(adv_value=None), ["ADV_MONEY_NOT_DECLARED"]),
        )
        for i, (mut, want) in enumerate(cases):
            with self.subTest(case=i):
                d = copy.deepcopy(w.decl)
                mut(d)
                rec, v3rec, calls, s_add, v_add, locked = dq05_spy_decide(w, d)
                self.assertEqual(rec["market_gate"]["reasons"], want)
                self.assertEqual((v3rec, calls, v_add, locked), (None, 0, 0, False))
        d = copy.deepcopy(w.decl)
        d["period"] = "2026-04-13"
        d["adv_value"]["window_end"] = "2026-04-13"
        d["portfolio"]["period"] = "2026-04-13"
        rec = dq05_spy_decide(w, d)[0]
        self.assertIn("WINDOW_END_NOT_MARKET_PERIOD", rec["market_gate"]["reasons"])
        self.assertNotIn("DECLARATION_SCHEMA_INVALID", rec["market_gate"]["reasons"])
        for bad in (float("nan"), float("inf")):
            with self.subTest(d2=bad):
                d = copy.deepcopy(w.decl)
                d["adv_value"]["window_start"] = bad
                diag, v3rec, calls, s_add, v_add, locked = dq05_spy_decide(w, d)
                self.assertEqual((diag["schema"], diag["status"]), (S.DIAG_SCHEMA, "INPUT_NOT_CANONICAL"))
                self.assertEqual((v3rec, calls, s_add, v_add, locked), (None, 0, 0, 0, False))
        rec = dq05_spy_decide(w, copy.deepcopy(w.decl), decision_at="not-an-iso-timestamp")[0]
        self.assertEqual(rec["market_gate"]["reasons"], ["DECISION_TIME_INVALID"])

    def test_DQ05_07_ngat_mach_co_chu_dich_khi_loi_ghep(self):
        w = World(decide=False, entry_kw={"late_claim": True}, map_kw={"entries": ()})
        for field, setter in DQ05_ENTRY_FIELDS.items():
            with self.subTest(field=field):
                d = copy.deepcopy(w.decl)
                setter(d, "20260414")
                d["price"]["value"] = "-5"
                d["price"]["unit"] = "BAD_UNIT"
                d["adv_value"]["available_at"] = "2026-04-15T05:00:00Z"
                d["portfolio"]["cash"] = "999999999999999999999"
                self.assert_schema_refusal(w, d, decision_at="invalid-decision-timestamp")

    def test_DQ05_08_kiem_ngay_chinh_tac_truc_tiep(self):
        for v in ("2026-04-14", "2000-02-29", "2024-02-29", "2028-02-29", "0001-01-01", "9999-12-31", "2026-12-31"):
            with self.subTest(ok=v):
                self.assertTrue(S._canonical_date(v))
        for v in DQ05_BAD_STRINGS + DQ05_BAD_TYPES + ("2100-02-29", "2025-02-29", "0000-01-01", "2026-06-31",
                                                        "2026-04-14Z", "+2026-04-14", "2026-04-1٤", b"2026-04-14"):
            with self.subTest(bad=v):
                self.assertFalse(S._canonical_date(v))

    def test_DQ05_09_phien_ban_adapter_v3_va_wire_khong_doi(self):
        self.assertEqual(S.ADAPTER_VERSION, "q05q07-slice-3")
        self.assertEqual(S.Slice.code_identity(), f"q05q07-slice-3:{S.adapter_sha256()[:16]}")
        self.assertEqual((S.SLICE_SCHEMA, S.PM_SCHEMA, S.DECL_SCHEMA, S.DIAG_SCHEMA, S.MAP_SCHEMA, S.PROJECTION_RULE),
                         ("Q05Q07_SLICE_DECISION_v2", "Q05Q07_SLICE_POSTMORTEM_v2", "Q05Q07_MARKET_DECLARATION_v2",
                          "Q05Q07_SLICE_DIAGNOSTIC_v1", "Q05Q07_SYMBOL_MAPPING_v1",
                          "SNAPSHOT_COMPLETE_AT_MAX_COMPONENT_TIME_V1"))
        w = World()
        self.assertEqual((w.rec["adapter_version"], w.rec["adapter_sha256"]), (S.ADAPTER_VERSION, S.adapter_sha256()))
        pm = w.pm(slice_pin=w.slice.slice_log.export_pin(), v3_pin=w.slice.v3_log.export_pin())
        self.assertEqual(pm["slice_authenticity"]["adapter_code"], "MATCH")
        self.assertTrue(pm["grading_eligible"])

    def test_DQ05_10_replay_can_ca_phien_ban_lan_sha(self):
        w = World()
        vp = w.slice.v3_log.export_pin()
        F.publish_fy2026(w.store, w.meta, w.versions)
        for over in ({"adapter_version": "q05q07-slice-2"}, {"adapter_sha256": "f" * 64},
                     {"adapter_version": "q05q07-slice-2", "adapter_sha256": "55e4fbe1d481397771e97cf852d62798bcab554"
                                                                            "0dd0a526463cc6d497656f3c7"}):
            with self.subTest(override=over):
                t = copy.deepcopy(w.rec)
                t.update(over)
                t["lock_sha256"] = S.jsha({k: v for k, v in t.items() if k != "lock_sha256"})
                pm = w.pm(publish=False, slice_record=t, use_slice_log=False, v3_pin=vp)
                self.assertEqual(pm["slice_authenticity"]["adapter_code"], "RUNNING_CODE_DIFFERS")
                self.assertEqual(pm["slice_authenticity"]["effects"]["adapter_code"], "NOT_ELIGIBLE")
                self.assertIn("SLICE_AUTHENTICITY_NOT_ELIGIBLE:adapter_code:RUNNING_CODE_DIFFERS", pm["labels"])
                self.assertFalse(pm["grading_eligible"])

    def test_DQ05_11_NOT_ELIGIBLE_khong_che_VETO(self):
        w = World()
        vp = w.slice.v3_log.export_pin()
        t = copy.deepcopy(w.rec)
        t["adapter_version"] = "q05q07-slice-2"
        t["market_gate"]["reasons"] = ["SYNTHETIC_REPLAY_DIVERGENCE"]
        t["lock_sha256"] = S.jsha({k: v for k, v in t.items() if k != "lock_sha256"})
        pm = w.pm(slice_record=t, use_slice_log=False, v3_pin=vp)
        e = pm["slice_authenticity"]["effects"]
        self.assertEqual((e["content_hash"], e["adapter_code"], e["market_gate_replay"]), ("OK", "NOT_ELIGIBLE", "VETO"))
        self.assertIn("SLICE_AUTHENTICITY_NOT_ELIGIBLE:adapter_code:RUNNING_CODE_DIFFERS", pm["labels"])
        self.assertIn("SLICE_AUTHENTICITY_VETO:market_gate_replay:MISMATCH", pm["labels"])
        self.assertFalse(pm["grading_eligible"])
        d = copy.deepcopy(w.decl)
        d["adv_value"]["window_start"] = "20260316"
        pm2 = w.pm(publish=False, declaration=d, use_slice_log=False, v3_pin=vp)
        self.assertEqual(pm2["slice_authenticity"]["effects"]["retained_inputs"], "VETO")
        self.assertFalse(pm2["grading_eligible"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
