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
