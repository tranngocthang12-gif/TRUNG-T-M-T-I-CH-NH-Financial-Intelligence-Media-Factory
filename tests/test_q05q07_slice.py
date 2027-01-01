"""Lát cắt Q05 -> Q06 -> Q07: ca dương, phản ví dụ và phép thử điểm nghẽn (SYNTHETIC ONLY).

INTEGRATION (MIGRATED to declaration v2 / adapter q05q07-slice-2): 25 ca giữ nguyên tên và ý nghĩa; chỉ đổi:
World nhận decision_at; N07 dùng known_at và mã lý do v2 (PRICE_KNOWN_AFTER_DECISION,
PRICE_KNOWN_BEFORE_REVISION_RECORDED); N10/N12 truyền rules của template vào market_gate. Bản gốc nguyên byte chạy
hồi quy ngoài kho trên lát cắt v1 (xem docs/Q05Q07_INTEGRATION.md). Không cộng hai bộ thành mẫu số chung.

Khóa trước khi viết q05q07_slice.py (xem khoa/). Chạy:
  python -I -B test_slice.py <v3 proto dir> <main dir> [<archive main dir>]
Không sửa V3, không sửa main; mọi giá/ADV/NAV là số khai báo của fixture.
"""
import concurrent.futures
import contextlib
import copy
import copyreg
import functools
import hashlib
import importlib
import io
import json
import lzma
import os
import pathlib
import pickle
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import traceback
import types
import unittest
from dataclasses import asdict, fields, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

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


# ====================================================================== GÓI G2 (ADR-0069, #148/8224462693)
# Bộ ca đã khóa nằm ở docs/hop_dong_gd1/G2/. Mỗi tệp được so SHA-256 của byte gốc với SHA256SUMS trước khi nạp.
# Bộ thử gọi điểm vào thật; vết lời gọi đo bằng sys.monitoring trên đúng đối tượng mã nên dấu mã không đổi.
G2_DIR = pathlib.Path(os.environ.get("G2_CONTRACT_DIR") or pathlib.Path(MAIN) / "docs/hop_dong_gd1/G2")
G2_B0 = "600c19e58d7e8f87d690f54405bbdb4d38abf15f"
G2_TREE_PARTS = ("decision_support", "examples", "governance", "library/kinh_nghiem", "tests", "tools")
G2_SLICE, G2_V3 = "decision_support/q05q07_slice.py", "decision_support/q0607"
_G2_CACHE = {}


def g2_sums():
    rows = (G2_DIR / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    return {name: digest for digest, name in (row.split("  ", 1) for row in rows)}


def g2_bytes(name):
    """Byte gốc của một tệp hợp đồng, đã so dấu; tệp JSON lưu nén .xz."""
    packed = G2_DIR / (name + ".xz")
    data = lzma.decompress(packed.read_bytes()) if packed.exists() else (G2_DIR / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != g2_sums()[name]:
        raise AssertionError(f"G2 contract bytes differ: {name}")
    return data


def g2_data(name):
    if name not in _G2_CACHE:
        _G2_CACHE[name] = json.loads(g2_bytes(name).decode("utf-8"))
    return _G2_CACHE[name]


def g2_inputs():
    if "by_id" not in _G2_CACHE:
        _G2_CACHE["by_id"] = {row["id"]: row for row in g2_data("03_inputs.json")}
    return _G2_CACHE["by_id"]


# ---------------------------------------------------------------------- so từng trường
def g2_leaves(obj, path="$"):
    """Mọi lá theo 03 §6: null, mảng rỗng và object rỗng cũng là lá."""
    if isinstance(obj, dict) and obj:
        for k, v in obj.items():
            yield from g2_leaves(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)) and obj:
        for i, v in enumerate(obj):
            yield from g2_leaves(v, f"{path}[{i}]")
    else:
        yield path, [] if isinstance(obj, tuple) else obj


def g2_same(a, b):
    """So đúng cả kiểu: 1 khác true, 0 khác -0.0, vắng khác null, tuple khác list."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(g2_same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(g2_same(x, y) for x, y in zip(a, b))
    return repr(a) == repr(b) if isinstance(a, float) else a == b


def g2_diff(want, got, path="$", out=None):
    """Danh sách khác biệt đầu tiên của hai cây (để báo lỗi đọc được)."""
    out = [] if out is None else out
    if len(out) >= 8:
        return out
    if isinstance(want, dict) and isinstance(got, dict):
        for k in list(want) + [k for k in got if k not in want]:
            if k not in got or k not in want:
                out.append(f"{path}.{k}: {'thiếu' if k not in got else 'thừa'}")
            else:
                g2_diff(want[k], got[k], f"{path}.{k}", out)
    elif isinstance(want, (list, tuple)) and isinstance(got, (list, tuple)) and type(want) is type(got):
        if len(want) != len(got):
            out.append(f"{path}: độ dài {len(want)} != {len(got)}")
        for i, (a, b) in enumerate(zip(want, got)):
            g2_diff(a, b, f"{path}[{i}]", out)
    elif not g2_same(want, got):
        out.append(f"{path}: {str(want)[:120]!r} != {str(got)[:120]!r}")
    return out


def g2_check(cid, got):
    """Khác biệt giữa bảng đo và đáp số: đúng tập đường dẫn, kiểu, thứ tự và giá trị."""
    want = dict(g2_leaves(g2_data("03_answers.json")[cid]))
    have = dict(g2_leaves(got))
    paths = g2_data("03_required_paths.json")[cid]
    bad = [f"{p}: thiếu" for p in paths if p not in have]
    bad += [f"{p}: thừa" for p in have if p not in want]
    bad += [f"{p}: {str(want[p])[:140]!r} != {str(have[p])[:140]!r}" for p in paths if p in have and not g2_same(want[p], have[p])]
    if set(paths) != set(want):
        bad.append("03_required_paths khác 03_answers")
    return bad


# ---------------------------------------------------------------------- vết lời gọi
class G2Trace:
    """Đếm lần vào thật của từng hàm trên đúng đối tượng mã (sys.monitoring), không thay hàm nào."""
    TOOL = 4

    def __init__(self, sl):
        from decision_support.q0607.hypothesis import HypothesisLedger
        self.sl, self.events, self.cards = sl, [], []
        self.codes = {S.run_k5.__code__: "K5", S.market_gate.__code__: "GATE", PaperDesk.decide.__code__: "DESK",
                      evaluate_case.__code__: "E", S.bundle_digest.__code__: "BUNDLE", S.jsha.__code__: "HASH",
                      HypothesisLedger.lock.__code__: "LOCK", DecisionLog.append.__code__: "LOG"}

    def _start(self, code, _offset):
        label = self.codes.get(code)
        if label is None:
            return
        loc = sys._getframe(1).f_locals
        if label == "DESK":
            label = "DESK_FALSE" if loc["log"] is False else "DESK_TRUE"
        elif label == "HASH":
            obj = loc["obj"]
            if not (isinstance(obj, dict) and str(obj.get("schema", "")).startswith(S.SLICE_SCHEMA)):
                return
        elif label == "LOG":
            label = "V" if loc["self"] is self.sl.v3_log else "S" if loc["self"] is self.sl.slice_log else "LOG?"
        self.events.append(label)

    def __enter__(self):
        mon = sys.monitoring
        mon.use_tool_id(self.TOOL, "g2-trace")
        mon.register_callback(self.TOOL, mon.events.PY_START, self._start)
        mon.register_callback(self.TOOL, mon.events.PY_RETURN, lambda _c, _o, card: self.cards.append(card))
        for code in self.codes:
            mon.set_local_events(self.TOOL, code, mon.events.PY_START)
        mon.set_local_events(self.TOOL, evaluate_case.__code__, mon.events.PY_START | mon.events.PY_RETURN)
        return self

    def __exit__(self, *exc):
        mon = sys.monitoring
        for code in self.codes:
            mon.set_local_events(self.TOOL, code, 0)
        mon.register_callback(self.TOOL, mon.events.PY_START, None)
        mon.register_callback(self.TOOL, mon.events.PY_RETURN, None)
        mon.free_tool_id(self.TOOL)

    def calls(self):
        n = self.events.count
        return [n("K5"), n("GATE"), n("DESK_FALSE") + n("DESK_TRUE"), n("E"), n("LOCK")]


def g2_books(sl):
    """Ảnh ba sổ và mọi thứ quanh chúng: so trước và sau từng lượt."""
    led = sl.ledger
    return {"v3": list(sl.v3_log.entries), "v3_chain": sl.v3_log.chain, "slice": list(sl.slice_log.entries),
            "slice_chain": sl.slice_log.chain, "locked": copy.deepcopy(led.locked), "versions": sorted(led.versions),
            "children": copy.deepcopy(led.children), "q06": copy.deepcopy(sl.store.log)}


def g2_delta(a, b):
    return [len(b["v3"]) - len(a["v3"]), len(b["slice"]) - len(a["slice"]),
            sum(map(len, b["locked"].values())) - sum(map(len, a["locked"].values()))]


def g2_error(exc):
    return {"type": type(exc).__name__, "message": str(exc), "encoding": getattr(exc, "encoding", None)}


# ---------------------------------------------------------------------- họ L: thế giới P1
class G2P1:
    """P1 của 01B: World dựng từng bước, giá cố định, không chạy hiệu chỉnh."""

    def __init__(self, *, reader=None):
        self.store, self.versions, self.meta = F.v3_store()
        F.verify(self.store, self.versions)
        self.h, self.mapping = F.hypothesis(self.meta, self.versions), F.mapping()
        self.args = dict(entity=F.ENTITY, decision_at=F.DECISION_AT, valid_until=F.VALID_UNTIL, fy=F.FY, scope="CONSOLIDATED")
        extra = {} if reader is None else {"state_reader": reader}
        self.slice = S.Slice(store=self.store, template=TEMPLATE, policy=POLICY, evaluate_case=evaluate_case,
                             enabled=F.FULL, policy_pin=POLICY_PIN, **extra)

    def k5(self, price=3827, drop=()):
        bundle, _ = F.entry_window(price, drop=drop)
        full, meta = F.entry_window(price)
        return bundle, F.declaration(meta["latest_known"][F.ENTRY_SESSIONS[-1]])

    def call(self, h, *, price=3827, drop=(), d=0, b=0, u=None, **over):
        bundle, decl = self.k5(price, drop)
        if d:
            decl["price"]["value"] = float("nan")
        if b:
            bundle["catalog_versions"] = {**bundle["catalog_versions"], 1: b""}
        if u:
            bundle["catalog_versions"] = {**bundle["catalog_versions"], chr(int(u[2:], 16)): b""}
        return dict(k5_bundle=bundle, declaration=decl, mapping=self.mapping, hypothesis=h, **{**self.args, **over})


G2_N08 = {"fy": ("2024-01-01", "2024-12-31")}


def g2_decide(sl, kw):
    """Một lượt Slice.decide đo đủ: cặp trả, ngoại lệ, vết, sổ trước và sau, đầu vào không đổi."""
    before, shown = g2_books(sl), copy.deepcopy(kw)
    pair = exc = None
    with G2Trace(sl) as tr:
        try:
            pair = sl.decide(**kw)
        except Exception as e:                   # noqa: BLE001 - ngoại lệ là một kết quả phải đo
            exc = g2_error(e)
    after = g2_books(sl)
    if "nan" not in repr(shown["declaration"]) and repr(shown) != repr(kw):
        raise AssertionError("Slice.decide đã sửa đầu vào")
    return {"pair": pair, "exception": exc, "events": tr.events, "calls": tr.calls(), "before": before, "after": after,
            "first_card": tr.cards[0] if tr.cards else None}


def g2_l_world(registered):
    boom = None
    if registered:
        def boom(*_a):
            raise AssertionError("LEGACY đã gọi nguồn trạng thái")
    w = G2P1(reader=boom)
    if registered:
        got = w.slice.register_profile(G2_LEGACY)
        if got["status"] != "LOCKED":
            raise AssertionError(got)
    return w


def g2_l_path(inp):
    return {"P1": {}, "N08": G2_N08, "N01": {"drop": (F.ENTRY_SESSIONS[2],)}}[inp.get("path", "P1")]


def g2_l_prefix(registered):
    """Tiền tố ba lượt của họ L: hai lượt đủ điều kiện và một lượt N08, trên một giả thuyết khác."""
    w = g2_l_world(registered)
    aside = replace(w.h, mechanism="SYNTH_PREFIX")
    w.slice.register_hypothesis(aside)
    return w, [w.slice.decide(**w.call(aside, **over)) for over in ({}, {}, G2_N08)]


def g2_l_made(registered, prices):
    w = g2_l_world(registered)
    w.slice.register_hypothesis(w.h)
    return w, [(kw, w.slice.decide(**kw)) for kw in (w.call(w.h, price=p) for p in prices)]


_G2_STARTED = {}


def g2_started(key, build):
    """Phần chuẩn bị giống hệt nhau của nhiều ca chỉ dựng một lần mỗi tiến trình; mỗi ca nhận một bản sao sâu riêng."""
    copyreg.pickle(types.MappingProxyType, lambda view: (types.MappingProxyType, (dict(view),)))     # chỉ mục Q06 đã nhớ
    if key not in _G2_STARTED:
        _G2_STARTED[key] = build()
    return copy.deepcopy(_G2_STARTED[key])


def g2_l_raw(cid, inp, *, registered=False):
    """Chạy một ca họ L trên cây mã đang nạp, trả hiện vật thô (dùng chung cho B0 và G)."""
    fam = cid.split(".")[0]
    if fam in ("L", "L74") and inp["prefix"]:
        w, made = g2_started(("prefix", registered), lambda: g2_l_prefix(registered))
        if not inp["H"]:
            w.slice.register_hypothesis(w.h)
        return {**g2_decide(w.slice, w.call(w.h, d=inp["D"], b=inp.get("B", 0), u=inp.get("U"), **g2_l_path(inp))), "prefix": made}
    if fam in ("L79", "L80") or (fam == "L85" and inp["op"] != "append"):
        prices = {"L79": (3827, 3828, 3829), "L80": (3827, 3828)}.get(fam, (3827,))
        w, made = g2_started(("made", registered, prices), lambda: g2_l_made(registered, prices))
        return g2_l_review(w, w.h, fam, inp, made)
    w = g2_l_world(registered)
    h = w.h
    if fam in ("L", "L74"):
        if not inp["H"]:
            w.slice.register_hypothesis(h)
        return {**g2_decide(w.slice, w.call(h, d=inp["D"], b=inp.get("B", 0), u=inp.get("U"), **g2_l_path(inp))), "prefix": []}
    if fam == "L76":
        gp, out = h.falsifiers
        fs = [gp, replace(gp, id="F_MECH_GP2"), out]
        if inp["untyped_at"] is not None:
            fs[inp["untyped_at"] - 1] = replace(fs[inp["untyped_at"] - 1], unit=None)
        h = replace(h, falsifiers=tuple(fs))
    w.slice.register_hypothesis(h)
    if fam == "L70":
        return g2_decide(w.slice, w.call(h, price=inp["price"]))
    if fam == "L72":
        n = inp["omit_session"]
        return g2_decide(w.slice, w.call(h, drop=() if n is None else (F.ENTRY_SESSIONS[n - 1],)))
    if fam == "L76":
        from decision_support.q0607.hypothesis import HypothesisLedger
        raw = g2_decide(w.slice, w.call(h))
        led = HypothesisLedger()
        led.append(h)
        try:
            led.lock(h.id, raw["pair"][1]["lock_sha256"])
            raw["direct_lock"] = {"exception": None}
        except ValueError as e:
            raw["direct_lock"] = {"exception": {k: v for k, v in g2_error(e).items() if k != "encoding"}}
        raw["direct_lock"]["locks_added"] = sum(map(len, led.locked.values()))
        return raw
    if fam == "L78":
        kw = w.call(h)
        rep, err = S.run_k5(kw["k5_bundle"])
        _, market = S.market_gate(rep, kw["k5_bundle"], kw["declaration"], kw["mapping"], entity=F.ENTITY, at=F.DECISION_AT,
                                  purpose="ENTRY", rules=w.slice.rules, k5_error=err)
        before = g2_books(w.slice)
        rec = w.slice.desk.decide(market=market, hypothesis=h, code_identity=w.slice.code_identity(), log=inp["log"], **w.args)
        mid = g2_books(w.slice)
        replay = list(w.slice.desk.replay_from_record(rec, h))
        return {"v3": rec, "before": before, "after": mid, "replay": replay, "replay_delta": g2_delta(mid, g2_books(w.slice))}
    if fam == "L85" and inp["op"] == "append":
        at = (datetime.fromisoformat(F.DECISION_AT) + timedelta(microseconds=inp["offset_us"])).isoformat()
        w.slice.decide(**w.call(h))
        w.store.add_artifact(b"SYNTH_T", recorded_at=F.DECISION_AT)
        before, exc = g2_books(w.slice), None
        arts = len(w.store.artifact_registry._rows)
        try:
            w.store.add_artifact(b"SYNTH_T2", recorded_at=at)
        except ValueError as e:
            exc = {k: v for k, v in g2_error(e).items() if k != "encoding"}
        after = g2_books(w.slice)
        return {"exception": exc, "before": before, "after": after, "rows_added": len(after["q06"]) - len(before["q06"]),
                "registry_added": len(w.store.artifact_registry._rows) - arts}
    raise KeyError(cid)


def g2_flip(digest):
    return ("0" if digest[0] != "0" else "1") + digest[1:]


def g2_l_review(w, h, fam, inp, made, archive=None):
    """L79, L80, L81, L85: hậu kiểm với hai ghim xuất ngay sau khi tạo quyết định."""
    sl, target = w.slice, {"L79": 2}.get(fam, 0)
    kw, (rec, v3) = made[target]
    if fam == "L80":
        v3 = made[inp["v3_index"] - 1][1][1]
    pins = {"slice": sl.slice_log.export_pin(), "v3": sl.v3_log.export_pin()}
    used = sl
    if inp.get("mutation") is not None:
        which, damage, pos = inp["which"], inp["mutation"]["damage"], inp["mutation"]["pos"]
        used = copy.copy(sl)
        name = {"slice": "slice_log", "v3": "v3_log"}[which]
        kept = copy.deepcopy(getattr(sl, name))
        if damage == "entry":
            kept.entries[pos - 1] = g2_flip(kept.entries[pos - 1])
        elif damage == "pin_chain":
            pins[which] = {**pins[which], "chain": g2_flip(pins[which]["chain"])}
        elif damage == "short":
            pins[which] = {**pins[which], "count": 2, "chain": paper_chain(kept.entries[:2])}
        else:
            raise KeyError(damage)
        setattr(used, name, kept)
    args = dict(slice_record=rec, v3_record=v3, hypothesis=h, retained_k5_bundle=kw["k5_bundle"], declaration=kw["declaration"],
                mapping=kw["mapping"], slice_pin=pins["slice"], v3_pin=pins["v3"], review_at=F.REVIEW_AT)
    if fam == "L85":
        args["review_at"] = (datetime.fromisoformat(F.DECISION_AT) + timedelta(microseconds=inp["offset_us"])).isoformat()
    else:
        F.publish_fy2026(w.store, w.meta, w.versions)
        xb, xm = F.exit_window(4592)
        args.update(exit_bundle=xb, exit_declaration=F.declaration(xm["latest_known"][F.EXIT_SESSIONS[-1]], purpose="EXIT"))
    kept = copy.deepcopy((args, g2_books(sl)))
    before = g2_books(sl)
    pm = used.postmortem(**args)
    return {"pm": pm, "before": before, "after": g2_books(sl), "archive_unchanged": g2_same(kept, (args, g2_books(sl))),
            "slice_record": rec, "v3_record": v3}


def paper_chain(entries):
    chain = "0" * 64
    for e in entries:
        chain = hashlib.sha256((chain + e).encode()).hexdigest()
    return chain


# ---------------------------------------------------------------------- cây mã tách biệt: B0, R, A, E và bản đổi một tệp
class G2Trees:
    """Cây sao trong thư mục tạm. B0 lấy bằng `git archive` đúng commit; không sửa kho, không sửa cây đang chạy."""
    _dir, _made, _lock = None, {}, threading.Lock()

    @classmethod
    def root(cls):
        if cls._dir is None:
            cls._dir = tempfile.TemporaryDirectory(prefix="g2_trees_")
        return pathlib.Path(cls._dir.name)

    @classmethod
    def get(cls, kind, alter=None):
        """kind: G, B0, R, A, E. alter: thêm đúng một dòng chú thích vào tệp này của bản sao G."""
        with cls._lock:
            if kind == "G" and alter is None:
                return pathlib.Path(MAIN)
            name = kind if alter is None else "G_" + alter.replace("/", "_")
            if name in cls._made:
                return cls._made[name]
            dst = cls.root() / name
            if kind == "G":
                for part in ("decision_support", "examples", "governance"):
                    shutil.copytree(pathlib.Path(MAIN) / part, dst / part, ignore=shutil.ignore_patterns("__pycache__"))
                (dst / "tests").mkdir()
            else:
                data = subprocess.run(["git", "archive", "--format=tar", G2_B0, *G2_TREE_PARTS], cwd=MAIN, check=True,
                                      capture_output=True).stdout
                with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                    tar.extractall(dst, filter="data")
            for name_ in ("test_q05q07_slice.py", "_q05q07_fixtures.py"):
                shutil.copyfile(HERE / name_, dst / "tests" / name_)
            path = alter or {"A": G2_SLICE, "E": "decision_support/decision.py"}.get(kind)
            if path is not None:
                with open(dst / path, "ab") as fh:
                    fh.write(b"# SYNTH_VARIANT\n")
            cls._made[name] = dst
            return dst


def g2_remote(tree, jobs, *, workers=1):
    """Chạy danh sách việc trong tiến trình Python mới trên cây `tree`; trả kết quả cùng thứ tự."""
    jobs = list(jobs)
    n = max(1, min(workers, len(jobs)))
    chunks = [jobs[i::n] for i in range(n)]

    def one(i):
        with tempfile.TemporaryDirectory(prefix="g2_job_") as tmp:
            src, dst = pathlib.Path(tmp) / "in.pkl", pathlib.Path(tmp) / "out.pkl"
            src.write_bytes(pickle.dumps(chunks[i]))
            env = {**os.environ, "G2_CONTRACT_DIR": str(G2_DIR), "PYTHONDONTWRITEBYTECODE": "1"}
            env.pop("PYTHONPATH", None)
            p = subprocess.run([sys.executable, "-B", str(pathlib.Path(tree) / "tests/test_q05q07_slice.py"), "--g2-worker",
                                str(src), str(dst)], cwd=str(tree), env=env, capture_output=True, text=True)
            if p.returncode:
                raise AssertionError(f"g2 worker {tree}: {p.stderr[-3000:]}")
            return pickle.loads(dst.read_bytes())
    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        parts = list(pool.map(one, range(n)))
    out = [None] * len(jobs)
    for i, part in enumerate(parts):
        out[i::n] = part
    return out


def g2_remember_ids():
    """Chỉ ở tiến trình phụ, cho cả hai cây: dấu của một FactVersion là hàm thuần của một vật bất biến, nên mỗi vật tính một lần.
    Bài chạy ngay trong tiến trình chính vẫn tính lại từ đầu mỗi lần."""
    from decision_support.q0607.facts_v2 import FactVersion
    plain = FactVersion.version_id.fget

    def version_id(self):
        if "g2_id" not in self.__dict__:
            object.__setattr__(self, "g2_id", plain(self))
        return self.__dict__["g2_id"]
    FactVersion.version_id = property(version_id)


def g2_remember_analyze():
    """Cũng chỉ ở tiến trình phụ, cho cả hai cây (constraints.py giống nhau từng byte): `analyze` là hàm thuần. Khóa nhớ là toàn bộ đối số,
    kể cả hai bảng mà chỉ mục dòng đời mang theo; mỗi lần gọi nhận một bản sao riêng."""
    from decision_support.q0607 import constraints, paper
    plain, known = constraints.analyze, {}

    def analyze(frame, enabled, *, focus=None, docmeta=None, lineage=None, links=None, **more):
        key = hashlib.sha256(repr((list(frame.items()), sorted(enabled), None if focus is None else sorted(focus), docmeta, links, sorted(more.items()),
                                   lineage and (list(lineage.lineage.items()), list(lineage.rank.items())))).encode()).digest()
        if key not in known:
            known[key] = pickle.dumps(plain(frame, enabled, focus=focus, docmeta=docmeta, lineage=lineage, links=links, **more))
        return pickle.loads(known[key])
    constraints.analyze = paper.analyze = analyze


def g2_worker(src, dst):
    g2_remember_ids()
    g2_remember_analyze()
    out = []
    for name, args, kw in pickle.loads(pathlib.Path(src).read_bytes()):
        try:
            out.append(globals()[name](*args, **kw))
        except Exception as exc:                 # noqa: BLE001 - trả lỗi về tiến trình gọi, không nuốt
            out.append({"worker_error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()[-2500:]})
    pathlib.Path(dst).write_bytes(pickle.dumps(out))


def g2_workers():
    return max(2, min(8, os.cpu_count() or 2))


# ---------------------------------------------------------------------- B0_ALL: so sâu với nền
def g2_file_sha(tree, path):
    return hashlib.sha256((pathlib.Path(tree) / path).read_bytes()).hexdigest()


def g2_code_leaves(tree):
    """Dấu mã tính từ byte tệp thật của cây, không lấy từ bản ghi."""
    here = pathlib.Path(tree) / G2_V3
    adapter = g2_file_sha(tree, G2_SLICE)
    return {"running_code_pins": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(here.glob("*.py"))},
            "evaluator_pin": g2_file_sha(tree, "decision_support/decision.py"), "adapter_sha256": adapter,
            "code_identity": f"q05q07-slice-3:{adapter[:16]}"}


def g2_rebase(pair, leaves):
    """Kết quả B0 với đúng bốn lá dấu mã thay bằng dấu thật của G, khóa tính lại theo 01B."""
    from decision_support.q0607.facts_v2 import sha as v3sha
    if pair is None:
        return None
    rec, v3 = copy.deepcopy(pair)
    if v3 is not None:
        v3["running_code_pins"], v3["evaluator_pin"] = dict(leaves["running_code_pins"]), leaves["evaluator_pin"]
        v3["code_identity"] = v3["decision_context"]["code_identity"] = leaves["code_identity"]
        v3["lock_sha256"] = v3sha({k: v for k, v in v3.items() if k != "lock_sha256"})
    if "lock_sha256" in rec:
        rec["adapter_sha256"] = leaves["adapter_sha256"]
        if v3 is not None:
            rec["v3"].update(lock_sha256=v3["lock_sha256"], evaluator_pin=leaves["evaluator_pin"],
                             code_identity=leaves["code_identity"])
        rec["lock_sha256"] = S.jsha({k: v for k, v in rec.items() if k != "lock_sha256"})
    return rec, v3


def g2_rebase_pm(pm, rec, v3):
    from decision_support.q0607.facts_v2 import sha as v3sha
    pm = copy.deepcopy(pm)
    pm["slice_lock_sha256"] = rec["lock_sha256"]
    inner = pm["v3_postmortem"]
    if inner is not None:
        inner["decision_lock"] = v3["lock_sha256"]
        inner["postmortem_sha256"] = v3sha({k: v for k, v in inner.items() if k != "postmortem_sha256"})
    pm["postmortem_sha256"] = S.jsha({k: v for k, v in pm.items() if k != "postmortem_sha256"})
    return pm


def g2_grow(before, delta, pair, hid):
    """Trạng thái sổ phải có sau lượt: đúng tiền tố cũ cộng đúng Δ dấu của bản vừa trả."""
    out = copy.deepcopy(before)
    for name, n, lock in (("v3", delta[0], pair and pair[1] and pair[1]["lock_sha256"]),
                          ("slice", delta[1], pair and pair[0].get("lock_sha256"))):
        out[name] += [lock] * n
        out[name + "_chain"] = paper_chain(out[name])
    if delta[2]:
        out["locked"].setdefault(hid, []).append(pair[1]["lock_sha256"])
    return out


def g2_b0_all(cid, inp, raw, base, leaves):
    """Khác biệt của hiện vật G so với B0 (cả hai chiều), trừ dấu mã và quy tắc ghi theo Δ."""
    want, out = g2_data("03_answers.json")[cid], []
    fam = cid.split(".")[0]
    if fam == "L78":
        out += g2_diff(g2_rebase((dict(), base["v3"]), leaves)[1], raw["v3"], "v3")
        out += g2_diff(base["replay"], raw["replay"], "replay")
        return out + g2_diff(g2_grow(raw["before"], want["delta"], ({}, raw["v3"]), None), raw["after"], "books")
    if "pm" in raw:
        rec, v3 = g2_rebase((base["slice_record"], base["v3_record"]), leaves)
        out += g2_diff((rec, v3), (raw["slice_record"], raw["v3_record"]), "pair") if fam != "L80" else []
        pm = g2_rebase_pm(base["pm"], raw["slice_record"], raw["v3_record"])
        return out + g2_diff(pm, raw["pm"], "pm") + g2_diff(raw["before"], raw["after"], "books")
    if fam == "L85":
        return g2_diff({k: base[k] for k in ("exception", "rows_added", "registry_added")},
                       {k: raw[k] for k in ("exception", "rows_added", "registry_added")}, "append")
    for i, (a, b) in enumerate(zip(base.get("prefix") or [], raw.get("prefix") or [], strict=True)):
        out += g2_diff(g2_rebase(a, leaves), b, f"prefix[{i}]")
    out += g2_diff(g2_rebase(base["pair"], leaves), raw["pair"], "pair")
    out += g2_diff(base["exception"], raw["exception"], "exception")
    out += g2_diff(base["calls"][:4], raw["calls"][:4], "calls")
    out += g2_diff(base["first_card"], raw["first_card"], "first_card")
    out += g2_diff(base.get("direct_lock"), raw.get("direct_lock"), "direct_lock")
    hid = raw["pair"][0].get("decision_args", {}).get("hypothesis_id") if raw["pair"] else None
    out += g2_diff(g2_grow(raw["before"], want["delta"], raw["pair"], hid), raw["after"], "books")
    out += g2_diff([len(base["before"][k]) for k in ("v3", "slice", "versions")],
                   [len(raw["before"][k]) for k in ("v3", "slice", "versions")], "before")
    return out + g2_diff(base["before"]["q06"], raw["after"]["q06"], "q06")


def g2_fill(want, have):
    """Điền khuôn trường của đáp số bằng số ĐO; thiếu trường đo thì báo, không suy từ đáp số."""
    if isinstance(want, dict) and isinstance(have, dict):
        return {k: g2_fill(v, have[k]) if k in have else {"missing_measure": k} for k, v in want.items()}
    if isinstance(want, list) and isinstance(have, (list, tuple)):
        return [g2_fill(w, h) for w, h in zip(want, have)] if len(want) == len(have) else list(have)
    return have


def g2_l_measured(cid, raw, base):
    """Bảng đo của một ca họ L; mọi giá trị đọc từ hiện vật."""
    fam = cid.split(".")[0]
    out = {"compare": "B0_ALL", "delta": g2_delta(raw["before"], raw["after"])}
    if base is not None:
        out["baseline_delta"] = g2_delta(base["before"], base["after"])
    if fam == "L78":
        return {**out, **{k: raw["v3"][k] for k in ("qualified", "intent", "eligible_quantity")},
                "replay": raw["replay"], "replay_delta": raw["replay_delta"]}
    if "pm" in raw:
        pm, a = raw["pm"], raw["pm"]["slice_authenticity"]
        inner = pm["v3_postmortem"]
        auth = inner["evidence"]["RECORD_AUTHENTICITY"]
        which = g2_inputs()[cid]["input"].get("which")
        src, eff = {"slice": (a["retained_lock"], a["effects"]["retained_lock"]),
                    "v3": (auth["retained_lock"], auth["effects"]["retained_lock"])}.get(which, (None, a["effects"]["v3_binding"]))
        return {**out, "retained_lock": src, "effect": eff, "v3_binding": a["v3_binding"], "adapter_code": a["adapter_code"],
                "adapter_effect": a["effects"]["adapter_code"], "replay": [auth["replay"], auth["replay_detail"]],
                "replay_effect": auth["effects"]["replay"], "auth": auth["grading_eligible"],
                "review_history": auth["review_history"], "archive_unchanged": raw["archive_unchanged"],
                "v3_grading_eligible": inner["grading_eligible"], "grading_eligible": pm["grading_eligible"],
                "consistent_with_predictions": pm["consistent_with_predictions"]}
    if fam == "L85":
        return {**out, "rows_added": raw["rows_added"], "exception": raw["exception"]}
    pair = raw["pair"]
    out.update(pair=pair is not None, exception=raw["exception"], events=raw["events"], calls=raw["calls"],
               first_card=raw["first_card"], direct_lock=raw.get("direct_lock"))
    if pair is not None:
        rec, v3 = pair
        out.update({k: rec[k] for k in ("status", "status_reasons", "reasons", "appended", "evaluator_called") if k in rec}, v3=v3)
        if rec.get("market_gate"):
            need = (g2_data("03_answers.json")[cid].get("market_gate") or {}).get("reasons_include") or []
            out["market_gate"] = {"status": rec["market_gate"]["status"],
                                  "reasons_include": [r for r in need if r in rec["market_gate"]["reasons"]]}
    return out


# ---------------------------------------------------------------------- L81, L86: bên viết và bên đọc khác cây mã
def g2_l81_write():
    w = G2P1()
    w.slice.register_hypothesis(w.h)
    pair = w.slice.decide(**w.call(w.h))
    return {"pair": pair, "books": g2_books(w.slice)}


def g2_l81_read(archive):
    w = G2P1()
    w.slice.register_hypothesis(w.h)
    kept = copy.deepcopy(archive)
    for name in ("v3", "slice"):
        log = getattr(w.slice, name + "_log")
        log.entries, log.chain = list(archive["books"][name]), archive["books"][name + "_chain"]
    w.slice.ledger.locked = copy.deepcopy(archive["books"]["locked"])
    raw = g2_l_review(w, w.h, "L81", {}, [(w.call(w.h), archive["pair"])])
    raw["archive_unchanged"] = raw["archive_unchanged"] and g2_same(kept, archive)
    return raw


def _g2_steel():
    from decision_support import q08q10_slice as Q
    return Q, Q.demo_store(), dict(assumptions=Q.demo_assumptions(), price=Q.demo_price(), ledger=Q.load_ledger())


def g2_l86_write():
    from decision_support import q10_conditional_report as R
    Q, store, args = _g2_steel()
    return {"card": Q.analyze(store, cutoff=Q.DEMO_CUTOFF, **args), "report": R.build_report(store, cutoff=Q.DEMO_CUTOFF)}


def g2_l86_read(archive):
    from decision_support import q10_conditional_report as R
    Q, store, args = _g2_steel()
    kept = copy.deepcopy(archive)
    card, report = Q.replay(archive["card"], store, **args), R.replay_report(archive["report"], store)
    return {"card": card, "report": report, "archive_unchanged": g2_same(kept, archive),
            "pins": g2_code_leaves(MAIN)["running_code_pins"], "running": {"card": Q.code_pins(), "report": R.code_pins()}}


def g2_made(kind):
    """Bản ghi do cây `kind` viết, [L81, L86]; giữ lại để các bài thử sau dùng chung."""
    if ("made", kind) not in _G2_CACHE:
        _G2_CACHE["made", kind] = g2_remote(G2Trees.get(kind), [("g2_l81_write", (), {}), ("g2_l86_write", (), {})])
    return _G2_CACHE["made", kind]


def g2_across(cids, edits=None):
    """{ca: chỗ lệch} khi bên đọc chạy ở cây khác bên viết. GA là bản này chỉ thêm một dòng chú thích ở tệp adapter."""
    ids = {k: [c for c in cids if c.split(".")[2] == k] for k in sorted({c.split(".")[2] for c in cids})}
    trees = {k: G2Trees.get("G", alter=G2_SLICE) if k == "GA" else G2Trees.get(k) for k in ids}
    kinds = sorted({c.split(".")[1] for c in cids})
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        made = dict(zip(kinds, pool.map(g2_made, kinds)))
        jobs = {k: [(f"g2_{c.split('.')[0].lower()}_read", (made[c.split(".")[1]][c.startswith("L86")],)) for c in ids[k]] for k in ids}
        jobs = {k: [(n, a, {}) if edits is None else ("g2_with_broken", (edits, n, a), {}) for n, a in v] for k, v in jobs.items()}
        read = dict(zip(ids, pool.map(lambda k: g2_remote(trees[k], jobs[k]), ids)))
    return {cid: g2_across_errors(cid, raw, made[cid.split(".")[1]]) for k in ids for cid, raw in zip(ids[k], read[k])}


def g2_across_errors(cid, raw, writer):
    if "worker_error" in raw:
        return [raw["worker_error"], raw["trace"]]
    key = "L81.B0.A" if cid == "L81.G.GA" else cid
    if cid.startswith("L81"):
        return g2_check(key, g2_fill(g2_data("03_answers.json")[key], g2_l_measured(key, raw, None)))
    b0_pins = g2_code_leaves(G2Trees.get("B0"))["running_code_pins"]
    got = {"archive_unchanged": raw["archive_unchanged"], "reader_pin_count": len(raw["pins"]),
           "changed_vs_B0": [n for n in raw["pins"] if raw["pins"][n] != b0_pins[n]],
           "card_status": raw["card"]["status"], "report_status": raw["report"]["status"]}
    pins = {k: writer[1][k]["trace"]["code_pins"] for k in ("card", "report")}
    old, new = (dict(g2_leaves(x, "trace.code_pins")) for x in (pins["report"], raw["running"]["report"]))
    bad = g2_check(cid, g2_fill(g2_data("03_answers.json")[cid], got))
    if sorted(raw["report"]["differences"]) != sorted(p for p in old if old[p] != new[p]):
        bad.append("report.differences không đúng các dấu đã đổi")
    if (raw["card"]["reasons"] == []) is not (pins["card"] == raw["running"]["card"]):
        bad.append("card.reasons")
    return bad


def g2_ids(*fams):
    return [cid for cid in g2_inputs() if cid.split(".")[0] in fams]


G2_UNREGISTERED = ("L.0.P1.000", "L.0.N08.000", "L.0.N01.000", "L.0.P1.100", "L78.1")


class G2_DuongCu(unittest.TestCase):
    """Bước 1 của lệnh: đường LEGACY giữ nguyên từng trường so với B0; chỉ dấu mã và quy tắc ghi R74–R77 đổi."""

    @classmethod
    def setUpClass(cls):
        cls.leaves = g2_code_leaves(MAIN)

    def report(self, bad):
        if bad:
            self.fail(f"{len(bad)} ca lệch\n" + "\n".join(f"{k}: {v[:6]}" for k, v in list(bad.items())[:20]))

    def test_G2_L_moi_ca_duong_cu_bang_B0(self):
        ids = g2_ids("L70", "L", "L72", "L74", "L76", "L78", "L79", "L80", "L85")
        self.assertEqual(len(ids), 90)
        jobs = [("g2_l_raw", (cid, g2_inputs()[cid]["input"]), {}) for cid in ids]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            half = max(1, g2_workers() // 2)
            base = pool.submit(g2_remote, G2Trees.get("B0"), jobs, workers=half)
            plain = [(n, (cid, inp), {}) for n, (cid, inp), _ in jobs if cid in G2_UNREGISTERED]
            mine = pool.submit(g2_remote, MAIN, [(n, a, {"registered": True}) for n, a, _ in jobs] + plain, workers=half)
            base, mine = base.result(), mine.result()
        bad, twice = {}, [cid for cid in ids if cid in G2_UNREGISTERED]      # lời gọi cũ, chưa đăng ký gì, cũng phải y hệt B0
        for cid, b, g in zip(ids + twice, base + [base[ids.index(c)] for c in twice], mine):
            errs = [x["worker_error"] for x in (b, g) if "worker_error" in x]
            if not errs:
                errs = g2_l_errors(cid, g, b, self.leaves)
            if errs:
                bad[cid] = errs
        self.report(bad)

    def test_G2_L81_L86_ben_viet_ben_doc_khac_cay(self):
        """Mười bốn ca khóa, cộng một ca tự thêm: bên viết là bản này, bên đọc chỉ khác đúng tệp adapter."""
        self.report({cid: errs for cid, errs in g2_across(g2_ids("L81", "L86") + ["L81.G.GA"]).items() if errs})

    def test_G2_P1_R01_ho_so_LEGACY_da_khoa_van_bi_xet_truoc_quyet_dinh(self):
        """Hồ sơ LEGACY không ghi giờ quyết định và mã, nên hai điều ấy chỉ xét được lúc quyết định; sai thì dừng, Δ000."""
        for change, ran in (({}, True), ({"locked_at": "2026-04-15T10:00:00+07:00"}, False), ({"locked_at": "2026-04-15T10:00:01+07:00"}, False),
                            ({"entity": "SYNTH_ISS4"}, False)):
            w = G2P1()
            w.slice.register_hypothesis(w.h)
            self.assertEqual(w.slice.register_profile({**G2_LEGACY, **change})["status"], "LOCKED", change)
            before = g2_books(w.slice)
            rec, v3 = w.slice.decide(**w.call(w.h))
            if ran:
                self.assertEqual([v3["intent"], g2_delta(before, g2_books(w.slice))], ["BUY", [1, 1, 1]])
                self.assertEqual(w.slice.register_profile({**G2_LEGACY, **change})["status"], "LOCKED")      # P3: đã khóa thì chỉ so dấu
            else:
                self.assertEqual(g2_refusal(rec, rec["delta"]), {**g2_refused_as("REGISTRATION_INVALID"), "asset_delta": 0,
                                 **{k: 0 if "quantity" in k else False for k in G2_LIMITS}}, change)
                self.assertEqual([v3, g2_books(w.slice) == before], [None, True], change)

    def test_G2_P1_Slice_da_co_quyet_dinh_khong_nhan_dang_ky(self):
        """Đăng ký phải có trước quyết định đầu; sổ nào đã có dòng cũng đủ để từ chối, kể cả khi lượt trước không đủ điều kiện."""
        for path in ({}, G2_N08, {"drop": (F.ENTRY_SESSIONS[2],)}):
            w = G2P1()
            w.slice.register_hypothesis(w.h)
            w.slice.decide(**w.call(w.h, **path))
            before = g2_books(w.slice)
            self.assertNotEqual(before["slice"], [])
            self.assertEqual(w.slice.register_profile(G2_LEGACY), {"status": "REJECTED", "reason": "REGISTRATION_INVALID", "profile_sha256": None})
            self.assertEqual(g2_books(w.slice), before)
        w = G2World(g2_fx("S0"))
        w.slice.decide(**{**w.kw, "context": None})
        self.assertEqual(w.slice.register_profile(w.profile)["reason"], "REGISTRATION_INVALID")
        self.assertEqual(w.slice.decide(**w.kw)[0]["reason"], "REGISTRATION_INVALID")


# ====================================================================== ĐƯỜNG LỊCH: dựng ca theo 03 §1 và đo
G2_DIMS = ("ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN")
G2_GROUPS = ("terms", "opening_ar", "borrowing", "free_cash", "dated_flows")
G2_LIMITS = ("execution_available", "actual_executable_quantity", "real_case_authorized", "live_order_authorized")
G2_MAIN_KEYS = ("status", "delta", "intent", "qualified", "q06_gate", "eligible_quantity", "card", "audit", "q07", "route", "asset_delta")


def g2_fact(d):
    from decision_support.q0607 import facts_v2 as V
    q = d["quantity"]
    return V.FactVersion(**{**d, "line": V.LineItem(**d["line"]), "period": V.Period(**d["period"]),
                            "quantity": V.Quantity(Decimal(q["value"]), V.Unit(**q["unit"])), "locator": V.Locator(**d["locator"]),
                            "times": V.Times(**d["times"]), "rounding": V.Rounding(**d["rounding"])})


def g2_hypothesis(d):
    from decision_support.q0607.facts_v2 import Unit
    from decision_support.q0607.hypothesis import Falsifier, HypothesisVersion
    fals = tuple(Falsifier(**{**f, "key": tuple(f["key"]), "threshold_base": Decimal(f["threshold_base"]),
                              "unit": None if f["unit"] is None else Unit(**f["unit"])}) for f in d["falsifiers"])
    return HypothesisVersion(**{k: tuple(v) if isinstance(v, list) else v for k, v in d.items() if k != "falsifiers"}, falsifiers=fals)


def g2_binding(version, version_id=None):
    from decision_support.q0607.facts_v2 import ArtifactBinding, sha
    return ArtifactBinding(version_id or version.version_id, sha(asdict(version.locator)), "INDEPENDENT_REEXTRACT",
                           ("LINE_ITEM",), "PASS", F.VERIFIER)


class G2Source:
    """Nguồn giữ sổ của bộ thử: trả đúng ảnh đã giữ, ghi lại đủ bảy đối số của mỗi lần đọc."""

    def __init__(self, state, used):
        self.answer, self.calls = {"state": copy.deepcopy(state), "used": used}, []

    def __call__(self, *key):
        self.calls.append(key)
        return copy.deepcopy(self.answer)


def g2_new_store():
    from decision_support.q0607.facts_v2 import FactStore
    from decision_support.q0607.synth import fixture_mapping
    return FactStore("SYNTHETIC", mapping=fixture_mapping(), trust=F.trust())


class G2Journal:
    """Ghi lại từng lệnh nối kho Q06 để bộ thử tự dựng lại một tiền tố, không gọi hàm cắt của mã được kiểm."""

    def __init__(self, store):
        self.store, self.ops = store, []

    @staticmethod
    def run(store, op):
        name, args, kw = op
        return store.docmeta.add(*args, **kw) if name == "docmeta" else getattr(store, name)(*args, **kw)

    def _do(self, name, *args, **kw):
        self.ops.append((name, args, kw))
        return self.run(self.store, self.ops[-1])

    def append(self, v):
        return self._do("append", v)

    def add_artifact(self, data, recorded_at=None, binding=None):
        return self._do("add_artifact", data, recorded_at=recorded_at, binding=binding)

    def add_event(self, e):
        return self._do("add_event", e)

    def docmeta(self, meta, at):
        return self._do("docmeta", meta, known_at=at)

    def rebuilt(self, *, count=None, swap=None):
        """Kho mới từ đầu; `count` dừng ở đúng số dòng nhật ký, `swap` = {vị trí lệnh: lệnh thay}."""
        store = g2_new_store()
        for i, op in enumerate(self.ops):
            if count is not None and len(store.log) >= count:
                break
            self.run(store, (swap or {}).get(i, op))
        if count is not None and len(store.log) != count:
            raise AssertionError("tiền tố không rơi đúng ranh giới lệnh")
        return store


class G2World:
    """Một ca đường lịch dựng từ 03_fixtures: kho Q06, hồ sơ, nguồn trạng thái, K5, khai báo và lời gọi."""

    def __init__(self, fx, *, raw_profile=None):
        self.fx = fx = copy.deepcopy(fx)
        self.ex = fx.get("exercise") or {}
        self.args = {**fx["decide_args"], "fy": tuple(fx["decide_args"]["fy"])}
        self.context = self.args.pop("context")
        self.profile = fx["profile"] if raw_profile is None else raw_profile
        self.store = g2_new_store()
        self.j = G2Journal(self.store)
        self.versions, self.h = {}, g2_hypothesis(fx["hypothesis"])
        for name, d in zip(fx["fact_ids"], fx["facts"]):
            v = g2_fact(d)
            if self.j.append(v) != fx["fact_ids"][name]:
                raise AssertionError(f"fact_ids {name}")
            self.versions[name] = v
        if len(self.versions) != len(fx["facts"]) or self.h.id != fx["profile"]["hypothesis_id"]:
            raise AssertionError("fixture ids")
        doc = hashlib.sha256(S.canon(fx["document"])).hexdigest()
        if {v.locator.doc_sha256 for v in self.versions.values()} != {doc}:
            raise AssertionError("document sha")
        self.add_doc(doc, "2031-01-03T08:15:00+07:00")
        dark = self.ex.get("line_item_unverified", [])
        for name in self.versions:
            F.verify(self.j, self.versions, names=[name], at="2031-01-03T08:16:00+07:00",
                     dims=tuple(d for d in G2_DIMS if d != "LINE_ITEM" or name not in dark))
        self.register_evidence()
        template = json.loads((pathlib.Path(MAIN) / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
        template.update(rules=fx["profile"]["policy"], valuation_scenarios=fx["profile"]["valuation_scenarios"], synthetic=fx["synthetic"])
        template["thesis"]["status"] = fx["thesis"]
        self.source = G2Source(self.context["state"], self.context["used"])
        if "reader_price_ref" in self.ex:
            self.source.answer["state"]["price_ref"] = self.ex["reader_price_ref"]
        manual, link = fx["change_at_boundary"]
        reader = None if link == "SELF" or self.ex.get("reader") == "NONE" else self.source
        self.slice = S.Slice(store=self.store, template=template, policy=POLICY, evaluate_case=evaluate_case, enabled=F.FULL,
                             policy_pin=POLICY_PIN, state_reader=reader)
        self.slice.register_hypothesis(self.h)
        bundle, meta = F.k5_window(**fx["k5_window"])
        decl = {**fx["declaration_args"], "adv": tuple(fx["declaration_args"]["adv"])}
        self.kw = dict(k5_bundle=bundle, declaration=F.declaration(meta["latest_known"][fx["k5_window"]["sessions"][-1]], **decl),
                       mapping=F.mapping(), hypothesis=self.h, **self.args, context=copy.deepcopy(self.context))
        self.boundary(manual, link)
        if "valid_until" in self.ex:
            self.kw["valid_until"] = self.ex["valid_until"]
        if self.ex.get("context_call") == "OMIT":
            del self.kw["context"]
        elif self.ex.get("context_call") == "NULL":
            self.kw["context"] = None

    def add_doc(self, doc, at, amends=None):
        from decision_support.q0607.facts_v2 import DocMeta
        extra = {} if amends is None else {"amends": amends}
        self.j.docmeta(DocMeta(doc, "2030-12-31", "CONSOLIDATED", "SYNTHETIC_FILING_INDEX", **extra), at)

    def register_evidence(self):
        from decision_support.q0607.facts_v2 import VerificationEvent
        ev, rows = self.context["evidence"], []
        group = ev.get("RECEIVABLE_SCHEDULE") or {}
        rows += [group[g] for g in G2_GROUPS if g in group]
        rows += [ev["refutation_fact"]] if ev.get("refutation_fact") else []
        rows += [r["terms"] for r in ev["readings"]]
        terms = group.get("terms")
        if terms and self.context["decision_id"] == "D1" and terms["body"]["payload"]["effective_due"] != terms["body"]["payload"]["old_due"]:
            body = copy.deepcopy(terms["body"])
            body.update(decision_id="D0", known_at="2031-01-07T09:02:00+07:00")
            body["payload"]["effective_due"] = body["payload"]["old_due"]
            rows.append({"body": body})
        rows += [{"body": body} for body in self.ex.get("ledger_rows", [])]        # P10: dòng có trong sổ, bản chuyển có thể không nhắc tới
        by_id = {v.version_id: v for v in self.versions.values()}
        for env in sorted(rows, key=lambda e: datetime.fromisoformat(e["body"]["known_at"])):
            anchor = env["body"]["anchor_id"]
            self.j.add_artifact(S.canon(env["body"]), recorded_at=env["body"]["known_at"],
                                    binding=g2_binding(by_id.get(anchor, self.versions["B03.20"]), anchor))
        for body in self.ex.get("bare_rows", []):                                  # ghi lại đúng byte ấy nhưng không có ràng buộc
            self.j.add_artifact(S.canon(body), recorded_at=self.args["decision_at"])
        for body in self.ex.get("event_on", []):                                   # một EVENT đạt, khớp đủ bốn trường, trỏ vào chính chứng từ
            self.j.add_event(VerificationEvent(body["anchor_id"], ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai",
                                               hashlib.sha256(S.canon(body)).hexdigest(), "PASS", self.args["decision_at"], verifier_id=F.VERIFIER))

    def boundary(self, manual, link):
        """03 §1.6: một thay đổi ở người gọi sau khi đã dựng bản đúng; nguồn không đổi."""
        moved, state = self.kw["context"], self.kw["context"]["state"]
        if manual == "STRIP_NAMESPACE":
            self.kw["entity"] = self.kw["entity"].removeprefix("SYNTH_")
        elif manual == "sector_value+1":
            p = self.kw["declaration"]["portfolio"]
            p["sector_value"] = str(int(p["sector_value"]) + 1)
        elif manual != "NONE":
            key = manual.removesuffix("+1")
            box = state["market"] if key == "mark_price" else state["balances"]
            box[key] = box[key] + 1 if type(box[key]) is int else str(int(box[key]) + 1)
        if link == "HEAD":
            state["state_ref"] = "H_OTHER"
        elif link == "SEQ":
            state["seq"] += 1
        elif link == "AT":
            state["at"] = (datetime.fromisoformat(state["at"]) + timedelta(seconds=1)).isoformat()
        elif link in ("HISTORY", "BRANCH", "DECISION"):
            for box in (moved, state):
                box[link.lower() + "_id"] = "OTHER"

    def register(self):
        """Trả biên nhận của lần đăng ký đang đo; initial_branch khóa trước một bản khác nhánh (§8)."""
        first = None
        if "initial_branch" in self.ex:
            first = {**self.profile, "branch_id": self.ex["initial_branch"]}
            if self.slice.register_profile(first)["status"] != "LOCKED":
                raise AssertionError("initial_branch")
        got = self.slice.register_profile(self.profile)
        if got["profile_sha256"] != (S.jsha(self.profile) if got["status"] == "LOCKED" else None):
            raise AssertionError(["biên nhận không mang đúng dấu hồ sơ đã gửi", got])
        if first is not None:
            if self.slice.register_profile(first)["profile_sha256"] != S.jsha(first):
                raise AssertionError("lần đăng ký sau làm mất bản khóa đầu")
            if got["status"] == "LOCKED" and first != self.profile:
                raise AssertionError("một Slice nhận hai hồ sơ khác nhau")
        return got


def g2_flags(rec):
    box = rec.get("limits", rec)
    return {k: box[k] for k in G2_LIMITS}


def g2_refusal(rec, delta):
    """Phép chiếu chẩn đoán trước bàn, đọc từ vật thật đã trả."""
    reason = rec["reason"] if "reason" in rec else "MARKET_GATE_BLOCKED" if "MARKET_GATE_BLOCKED" in rec["status_reasons"] else None
    return {"status": rec["status"], "reason": reason, "delta": delta, "q07": rec.get("q07"), "card": rec.get("card"), "asset_delta": 0,
            **g2_flags(rec)}


def g2_frame(frame):
    v = frame["valuation"]
    extra = [set(s) - {"original", "forecast_fcff", "pv_flows", "terminal", "pv_terminal", "enterprise_value", "equity_value",
                       "value_per_share", "pv_terminal_fraction", "equity_nonpositive"} for s in v["scenarios"]]
    if any(x != {"name", "assumptions"} for x in extra):
        raise AssertionError(extra)
    return {**frame, "valuation": {**v, "scenarios": [{k: x for k, x in s.items() if k not in ("name", "assumptions")} for s in v["scenarios"]]}}


def g2_project(rec, v3, delta):
    """Phép chiếu 03 §3 của một lượt đã qua bàn. Bản Slice chỉ được dẫn tới đúng bản V3 bằng dấu."""
    if "audit" not in v3:
        raise AssertionError("bản khóa không phải của đường lịch")
    card, audit = v3["card"], v3["audit"]
    if rec["v3"]["lock_sha256"] != v3["lock_sha256"]:
        raise AssertionError("Slice không khóa đúng bản V3")
    if ("V3_NOT_QUALIFIED" in rec["status_reasons"]) is v3["qualified"]:
        raise AssertionError("V3_NOT_QUALIFIED")
    if {**g2_flags(audit), **g2_flags(rec)} != {k: 0 if "quantity" in k else False for k in G2_LIMITS}:
        raise AssertionError("bốn giới hạn")
    return {"status": rec["status"], "delta": delta, "intent": v3["intent"], "qualified": v3["qualified"],
            "q06_gate": v3["q06_gate"]["status"], "eligible_quantity": v3["eligible_quantity"],
            "card": {k: card[k] for k in ("action", "reasons", "risk_gate", "proposed_quantity", "simulated_daily_eligible_quantity",
                                          "daily_executable_quantity", "execution_available")},
            "audit": {**{k: audit[k] for k in ("reason", "decision_id", "balances", "buy_bounds", "daily_cap", "reduction", *G2_LIMITS)},
                      "frames": [g2_frame(f) for f in audit["frames"]]},
            "q07": v3["q07"], "route": v3["route"], "asset_delta": 0}


def g2_q12_probe(q07, balances):
    """R68: phép thử giá trị chờ ở gói nhận khi V thiếu cổ phần bán được. Chỉ là phép chiếu kiểm của bộ thử."""
    info, volume = q07["info"], q07["voluntary_sell_qty"]
    if not volume or volume <= balances["S"]:
        raise AssertionError("q12_probe chỉ dựng cho V thiếu cổ phần")
    outcome = "RESEARCH" if info["allow_research"] and info["budget_points"] >= info["work_points"] + info["delay_points"] else \
        "WAIT" if info["allow_wait"] and info["budget_points"] >= info["delay_points"] else "NO_POLICY"
    return {"outcome": outcome, "action": "NO_ORDER", "qty": 0, "limit_price": None, "reason": "VOLUNTARY_SHARES_SHORT",
            "required_qty": 0, "excess_qty": 0, "min_excess_qty": 0, "reduce_by": None, "warning": None, "used": True,
            "reuse": "DECISION_ALREADY_USED"}


def g2_q14_probe(grounds, probe):
    held, known = probe
    over = [max(0, held - g["cap"]) for g in grounds]
    return [{"cause": g["cause"], "overdue_qty": n if known == "KNOWN" else None,
             "status": "UNKNOWN" if known != "KNOWN" else "OVERDUE" if n else "MET"} for g, n in zip(grounds, over)]


def g2_fx(cid, fx=None):
    return g2_data("03_fixtures.json")[cid] if fx is None else fx


def g2_fx_case(cid, fx=None):
    """Chạy một ca chính tới tận bản ghi đã trả. Trả bảng đo theo 03 §3 cộng các trường §8–§10 khi ca yêu cầu."""
    w = G2World(g2_fx(cid, fx))
    if "op" in w.ex:
        return g2_review_case(cid, w)
    before = g2_books(w.slice)
    got = w.register()
    if got["status"] != "LOCKED":
        early = w.slice.decide(**w.kw)           # ngoài lần đo: hồ sơ bị bác thì cửa quyết định cũng phải đóng
        if g2_books(w.slice) != before or [early[0].get("reason"), early[1]] != ["REGISTRATION_INVALID", None] or w.source.calls:
            raise AssertionError(["đăng ký bị bác vẫn mở đường quyết định", early[0]])
        out = {"status": got["status"], "reason": got["reason"], "delta": [0, 0, 0], "q07": None, "card": None, "asset_delta": 0,
               **{k: 0 if "quantity" in k else False for k in G2_LIMITS}}
        return {**out, **({"reader_calls": len(w.source.calls)} if g2_counts_reader(w.ex) else {})}
    for _ in range(w.ex.get("decide_before", 0)):
        w.slice.decide(**w.kw)
    w.source.calls.clear()
    raw = g2_decide(w.slice, w.kw)
    if raw["exception"]:
        raise AssertionError(raw["exception"])
    rec, v3 = raw["pair"]
    delta = g2_delta(raw["before"], raw["after"])
    if cid in G2_RIENG and v3 is not None and w.slice.desk.replay_from_record(json.loads(S.canon(v3)), w.h)[0] != "VERIFIED":
        raise AssertionError("bản khóa không phát lại được sau khi ghi ra JSON")
    state = w.kw["context"]["state"] if w.kw.get("context") else None
    if any(key != tuple(state[k] for k in ("history_id", "branch_id", "decision_id", "at", "price_ref", "head", "seq")) for key in w.source.calls):
        raise AssertionError(f"khóa đọc nguồn {w.source.calls}")
    out = g2_project(rec, v3, delta) if v3 is not None else g2_refusal(rec, delta)
    if v3 is not None and (raw["calls"][:2] != [1, 1] or raw["calls"][2:] != [1, raw["calls"][3], delta[2]] or raw["calls"][3] < 1):
        raise AssertionError(f"vết lời gọi {raw['calls']}")
    probe = (g2_inputs().get(cid) or {"input": {}})["input"].get("probe")
    if probe is not None:
        out["q14_probe"] = g2_q14_probe(v3["audit"]["reduction"]["grounds"], probe)
    if "R68" in (g2_inputs().get(cid) or {"rules": []})["rules"]:
        out["q12_probe"] = g2_q12_probe(v3["q07"], v3["audit"]["balances"])
    if g2_counts_reader(w.ex):
        out["reader_calls"] = len(w.source.calls)
    if "intent_expires_at" in w.ex:
        at = datetime.fromisoformat(v3["card"]["valid_until"]).astimezone(timezone.utc)
        out["effective_valid_until"] = at.isoformat()
    if w.ex.get("trace") == "opening_ar":
        out["opening_ar_payload_used"] = g2_uses_opening_ar(w, v3)
    if w.ex.get("trace") == "market":
        out["market_reasons"] = list(rec["market_gate"]["reasons"])
    return out


def g2_counts_reader(ex):
    return any(k in ex for k in ("reader", "reader_price_ref", "decide_before", "initial_branch", "context_call"))


def g2_uses_opening_ar(w, v3):
    """Đo từ ngoài: đổi nội dung nghiệp vụ của opening_ar (ký lại dấu, đăng ký lại) thì kết quả có đổi không."""
    for amount in (w.fx["decide_args"]["context"]["evidence"]["RECEIVABLE_SCHEDULE"]["terms"]["body"]["payload"]["amount"], "SYNTH_BAD"):
        fx = copy.deepcopy(w.fx)
        env = fx["decide_args"]["context"]["evidence"]["RECEIVABLE_SCHEDULE"]["opening_ar"]
        env["body"]["payload"]["amount"] = amount
        env["sha256"] = hashlib.sha256(S.canon(env["body"])).hexdigest()
        other = G2World(fx)
        other.register()
        _, again = other.slice.decide(**other.kw)
        if [again["card"]["reasons"], again["audit"]["reason"]] != [v3["card"]["reasons"], v3["audit"]["reason"]]:
            return True
    return False


# ---------------------------------------------------------------------- mốc Q06 tính riêng, hậu kiểm, tiến trình đọc
G2_D7 = ("PUBLIC_BUT_NOT_RECORDED_AT_DECISION", "FACT_ERROR_KNOWABLE_AT_DECISION", "RESTATED_AFTER_DECISION")
G2_MODULES = tuple("decision_support/" + n for n in (
    "__init__.py", "decision.py", "facts.py", "macro_bridge.py", "market_custody.py", "market_evidence.py", "market_snapshot.py",
    "market_temporal.py", "market_window.py", "policy.py", "q05q07_slice.py", "scenarios.py", "valuation.py", "valuation_constrained.py"))


def g2_pins_of(tree):
    """Bảng dấu mô-đun mà bên viết phải ghi: đủ 12 tệp q0607 và mọi tệp đường quyết định nạp, theo byte thật."""
    root = pathlib.Path(tree)
    names = [*G2_MODULES, *(p.relative_to(root).as_posix() for p in (root / G2_V3).glob("*.py"))]
    return {n: g2_file_sha(root, n) for n in names}


def g2_cut(journal, at):
    """Mốc {at, count, chain, view_sha256} theo 01B, tính trên kho bộ thử tự dựng lại từ đầu."""
    from decision_support.q0607.facts_v2 import sha, ts
    log, chain = journal.store.log, "0" * 64
    count = max([i for i, r in enumerate(log, 1) if r["recorded_at"] is not None and ts(r["recorded_at"]) <= ts(at)], default=0)
    for row in log[:count]:
        if row["prev"] != chain:
            raise AssertionError("prev")
        chain = hashlib.sha256((chain + row["kind"] + row["id"]).encode()).hexdigest()
    kept = journal.rebuilt(count=count)
    if kept.log != log[:count] or (count and log[count - 1]["chain"] != chain):
        raise AssertionError("kho dựng lại khác nhật ký")
    arts = [[r["seq"], r["known_at"], r["entry"]["sha256"], r["entry"]["size"],
             None if r["entry"]["binding"] is None else asdict(r["entry"]["binding"])] for r in kept.artifact_registry._known(at)]
    view = [count, sha(kept.log), kept.registry_snapshot(at), sorted(v.version_id for v in kept.known_observations(at)),
            [sha(asdict(e)) for e in (*kept.events, *kept.nl09) if e.recorded_at is not None and ts(e.recorded_at) <= ts(at)], sha(arts)]
    return {"at": at, "count": count, "chain": chain, "view_sha256": sha(view)}


class G2Review:
    """Một quyết định đường lịch đã khóa và mọi thứ bên giữ sổ phải giao lại khi xét: hai sổ, hai ghim, mốc xem lại."""

    def __init__(self, w, review_at):
        self.w, self.review_at = w, review_at
        self.base = {at: g2_cut(w.j, at)["count"] for at in (w.args["decision_at"], review_at)}

    def decide(self):
        w = self.w
        if w.register()["status"] != "LOCKED":
            raise AssertionError("register")
        want = g2_cut(w.j, w.args["decision_at"])
        raw = g2_decide(w.slice, w.kw)
        self.rec, self.v3 = raw["pair"]
        self.delta = g2_delta(raw["before"], raw["after"])
        self.pins = {"slice": w.slice.slice_log.export_pin(), "v3": w.slice.v3_log.export_pin()}
        if self.v3["decision_cut"] != want or self.v3["audit"]["decision_cut"] != want:
            raise AssertionError([self.v3["decision_cut"], want])
        if want["chain"] != self.v3["store_chain_head_at_lock"] or self.v3["audit"]["module_pins"] != self.v3["module_pins"]:
            raise AssertionError("mốc quyết định không trùng dấu khóa")
        self.kept = copy.deepcopy((self.rec, self.v3))
        return self

    def seal(self):
        self.cut = g2_cut(self.w.j, self.review_at)
        return self

    def extras(self):
        return {"decision_extra": self.v3["decision_cut"]["count"] - self.base[self.w.args["decision_at"]],
                "review_extra": self.cut["count"] - self.base[self.review_at]}

    def reader(self, store):
        """Slice của bên đọc: cùng sổ, cùng hồ sơ, chỉ khác bản kho được giao."""
        sl = copy.copy(self.w.slice)
        sl.store, sl.desk = store, copy.copy(sl.desk)
        sl.desk.store = store
        return sl

    def run(self, store=None):
        w = self.w
        sl = w.slice if store is None else self.reader(store)
        before = g2_books(w.slice)
        w.source.calls.clear()
        self.replay = list(sl.desk.replay_from_record(self.v3, w.h))
        self.pm = sl.postmortem(slice_record=self.rec, v3_record=self.v3, hypothesis=w.h, review_at=self.review_at,
                                retained_k5_bundle=w.kw["k5_bundle"], declaration=w.kw["declaration"], mapping=w.kw["mapping"],
                                slice_pin=self.pins["slice"], v3_pin=self.pins["v3"], review_cut=self.cut)
        after = g2_books(w.slice)
        if not g2_same([before["v3_chain"], before["slice_chain"], before["q06"]], [after["v3_chain"], after["slice_chain"], after["q06"]]) \
                or not g2_same(self.kept, (self.rec, self.v3)):
            raise AssertionError("hậu kiểm đã đổi sổ hoặc bản ghi")
        self.replay_delta, self.reads = g2_delta(before, after), len(w.source.calls)
        return self

    def common(self, v3pm=None):
        """Phần đo chung của họ S; một hậu kiểm lệch nhãn giữa hai tầng là sai."""
        pm3 = self.pm["v3_postmortem"] if v3pm is None else v3pm
        if pm3 is None:
            raise AssertionError("thiếu báo cáo hậu kiểm của V3")
        auth = pm3["evidence"]["RECORD_AUTHENTICITY"]
        if [auth["replay"], auth["replay_detail"]] != self.replay or self.reads:
            raise AssertionError("phát lại lệch hoặc gọi nguồn trạng thái")
        out = {"replay_delta": self.replay_delta, "replay": self.replay, "auth": auth["grading_eligible"], "audit": pm3["audit"]}
        if pm3["audit"]["history_status"] != auth["review_history"]:
            raise AssertionError("history_status")
        if not auth["grading_eligible"] and pm3["audit"]["after_lock"] is None:
            out.update({k: pm3["evidence"][k] for k in ("PREDICTIONS", "FALSIFIERS")},
                       labels_include=[x for x in pm3["labels"] if x.startswith("REVIEW_WITHHELD:")])
        if v3pm is None and self.pm["audit"] != pm3["audit"] or pm3["review_cut"] != self.cut:
            raise AssertionError("mốc hoặc audit không được chuyển nguyên lên báo cáo")
        return out


def g2_foreign_binding(w):
    return g2_binding(w.versions["B03.20"])


def g2_swapped(w, position, *, data=None):
    """Kho của bên đọc: dựng lại đủ, chỉ dòng `position` đổi liên kết (hoặc đổi byte khi có `data`)."""
    name, args, kw = w.j.ops[position]
    op = (name, args, {**kw, "binding": g2_foreign_binding(w)}) if data is None else (name, (data,), kw)
    store = w.j.rebuilt(swap={position: op})
    if data is None and [r["chain"] for r in store.log] != [r["chain"] for r in w.store.log]:
        raise AssertionError("chuỗi phải còn nguyên khi chỉ đổi liên kết")
    return store


def g2_review_case(cid, w):
    """§10: D06_P*, D07_P*."""
    r = G2Review(w, w.ex["review_at"])
    at, store = w.args["decision_at"], None
    if w.ex["op"] == "ARTIFACTS":
        w.j.add_artifact(b"SYNTH_PRE", recorded_at=at)
        rows = {"PRE": len(w.j.ops) - 1}
        r.decide()
        w.j.add_artifact(b"SYNTH_POST", recorded_at=r.review_at)
        rows["POST"] = len(w.j.ops) - 1
        r.seal()
        store = None if w.ex["wrong_at"] is None else g2_swapped(w, rows[w.ex["wrong_at"]])
    else:
        r.decide()
        old, when = w.versions["B03.20"], w.ex["recorded_at"]
        doc = hashlib.sha256(S.canon(w.ex["document"])).hexdigest()
        new = replace(old, quantity=replace(old.quantity, value=Decimal(w.ex["document"]["B03"]["20"])),
                      locator=replace(old.locator, doc_sha256=doc), source_doc_id="SYNTHETIC_AMENDMENT_2030", relation="RESTATEMENT",
                      relates_to=old.version_id, times=replace(old.times, published_at=at, available_at=w.ex["available_at"],
                                                               received_at=when, recorded_at=when))
        w.j.append(new)
        w.add_doc(doc, when, amends=old.locator.doc_sha256)
        F.verify(w.j, {"NEW": new}, names=["NEW"], at=when, dims=G2_DIMS)
        r.seal()
    r.run(store)
    got, v3 = r.common(), r.pm["v3_postmortem"]
    fact_labels = [x for x in v3["labels"] if x in G2_D7]
    if set(fact_labels) != set(r.pm["labels"]) & set(G2_D7):
        raise AssertionError("nhãn D7 không được chuyển đủ lên Slice")
    return {"status": r.rec["status"], "decision_delta": r.delta, "v3_binding": r.pm["slice_authenticity"]["v3_binding"],
            "v3_pm_present": v3 is not None, "replay": got["replay"], "auth": got["auth"], "audit": got["audit"],
            "grading_eligible": r.pm["grading_eligible"], "v3_grading_eligible": v3["grading_eligible"],
            "consistent_with_predictions": r.pm["consistent_with_predictions"], **r.extras(), "replay_delta": got["replay_delta"],
            "slice_unqualified_label": "NOT_GRADABLE_NO_QUALIFIED_DECISION" in r.pm["labels"],
            "withheld_labels": [x for x in v3["labels"] if x.startswith("REVIEW_WITHHELD:")], "fact_labels": fact_labels,
            "fact_refs": [[k, *pair] for k in ("FACT_ERROR_KNOWABLE_AT_DECISION", "RESTATED_AFTER_DECISION") for pair in v3["evidence"].get(k, [])],
            "replay_reader_calls": r.reads}


def g2_history_case(cid, inp):
    """S83, S84: các dòng cùng giờ quanh mốc quyết định và mốc xem lại."""
    w = G2World(g2_fx("S0"))
    at = w.args["decision_at"]
    r = G2Review(w, (datetime.fromisoformat(at) + timedelta(days=1)).isoformat())
    op, wrong = inp.get("op", "TAIL"), inp.get("wrong_at")
    three = []

    def put_three(when):
        for name in (b"SYNTH_A1", b"SYNTH_A2", b"SYNTH_A3"):
            w.j.add_artifact(name, recorded_at=when)
            three.append(len(w.j.ops) - 1)
    if op in ("D", "C"):
        put_three(at)
    elif op == "N":
        w.j.add_artifact(b"SYNTH_TAIL")
        if inp["bound_before"]:
            w.j.add_artifact(b"SYNTH_BOUND", recorded_at=at)
    elif inp.get("side") == "BEFORE":
        w.j.add_artifact(b"SYNTH_TAIL", recorded_at=at)
    r.decide()
    if op == "P":
        put_three(at)
    elif op in ("I", "H"):
        put_three(r.review_at)
    elif op == "N" and not inp["bound_before"]:
        w.j.add_artifact(b"SYNTH_BOUND", recorded_at=at)
    elif op == "T":
        w.j.add_artifact(b"SYNTH_TAIL", recorded_at=(datetime.fromisoformat(at) + timedelta(microseconds=inp["offset_us"])).isoformat())
    elif inp.get("side") == "AFTER":
        w.j.add_artifact(b"SYNTH_TAIL", recorded_at=at)
    r.seal()
    if op == "O":
        put_three(r.review_at)
    store = None
    if wrong is not None:
        store = g2_swapped(w, three[wrong - 1], data=f"SYNTH_A{wrong}".encode()[:-1] + b"X" if op == "C" else None)
    if op == "H":
        return {**g2_decided_as(r, "S0"), **g2_changed_history(r, three, inp["switch"]), **r.extras()}
    r.run(store)
    out = {**g2_decided_as(r, "S0"), **r.common(), **r.extras(), "grading_eligible": r.pm["grading_eligible"]}
    if op == "O":
        seen, clean = r.pm, w.j.rebuilt(count=r.cut["count"])
        r.run(clean)
        out["same_as_clean_cut"] = g2_same(seen, r.pm)
    return out


def g2_decided_as(r, cid):
    """compare=S0_DECISION: quyết định vừa khóa phải đúng nguyên đáp số của ca nền, không chỉ đúng trạng thái."""
    bad = g2_check(cid, g2_project(r.rec, r.v3, r.delta))
    if bad:
        raise AssertionError(bad[:6])
    return {"compare": f"{cid}_DECISION"}


def g2_changed_history(r, three, switch):
    """S84.H: hai kho giao riêng; callback đổi đúng kho nguồn sang bản sai liên kết ngay giữa lần đọc."""
    from decision_support.q0607.postmortem import postmortem
    w = r.w
    supplied, bad = w.j.rebuilt(), g2_swapped(w, three[0])

    def hook():
        if switch:
            supplied.__dict__.clear()
            supplied.__dict__.update(bad.__dict__)
        return True
    before = g2_books(w.slice)
    r.replay, r.reads = list(w.slice.desk.replay_from_record(r.v3, w.h)), 0
    pm = postmortem(record=r.v3, hypothesis=w.h, store=supplied, review_at=r.review_at, outcome={}, replay_desk=w.slice.desk,
                    retained_log=w.slice.v3_log, historical_replay=hook, review_cut=r.cut)
    r.replay_delta = g2_delta(before, g2_books(w.slice))
    return {**r.common(pm), "grading_eligible": pm["grading_eligible"]}


def g2_fault_case(cid, inp):
    """S77: lỗi ở đầu vào biên của Slice.decide trên S0; ba sổ và quyền phát hành phải nguyên."""
    w = G2World(g2_fx("S0"))
    fault = inp["fault"]
    if fault == "H":
        w.slice.ledger = type(w.slice.ledger)()
    w.register()
    kw = {**w.kw, "k5_bundle": copy.deepcopy(w.kw["k5_bundle"]), "declaration": copy.deepcopy(w.kw["declaration"])}
    if fault == "D":
        kw["declaration"]["price"]["value"] = float("nan")
    elif fault in ("B", "U"):
        kw["k5_bundle"]["catalog_versions"][1 if fault == "B" else chr(0xD800)] = b""
    held = copy.deepcopy(w.source.answer)
    raw = g2_decide(w.slice, kw)
    if not g2_same(raw["before"], raw["after"]) and (raw["exception"] or fault == "D"):
        raise AssertionError("lỗi nhưng sổ đã đổi")
    out = {"pair": raw["pair"] is not None, "delta": g2_delta(raw["before"], raw["after"]),
           "events_tail": [e for e in raw["events"] if e in ("HASH", "LOCK", "V", "S")], "q13_writes": int(w.source.answer != held)}
    if raw["exception"]:
        out["exception"] = {k: raw["exception"][k] for k in ("type", "message") if k in (g2_data("03_answers.json")[cid].get("exception") or {})}
    elif fault == "D":
        rec, v3 = raw["pair"]
        out.update(status=rec["status"], reasons=rec["reasons"], calls=raw["calls"], v3=v3)
    else:
        bad = g2_check("S0", g2_project(*raw["pair"], out["delta"]))
        if bad:
            raise AssertionError(bad[:6])
        out["compare"] = "S0_DECISION"
    if fault == "H":
        w.slice.register_hypothesis(w.h)
    again, _ = w.slice.decide(**w.kw)            # đo từ ngoài: chỉ quyết định đã cấp mới chặn lượt đúng kế tiếp
    out["issued"] = again.get("reason") == "DECISION_ALREADY_ISSUED"
    return out


def g2_native_case():
    """PR236B4native: phản ví dụ gốc của PR 236 trên thẻ LEGACY, chỉ đổi giá thành 100."""
    case = json.loads((pathlib.Path(MAIN) / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
    for row in case["facts"]:
        if row["fact_id"] == case["fact_bindings"]["price"]:
            row["value"] = 100
    card = evaluate_case(case, POLICY, evaluated_at=case["as_of"])
    return {**{k: card[k] for k in ("action", "proposed_quantity", "simulated_daily_eligible_quantity", "risk_gate", "reasons",
                                    "execution_available", "live_order_authorized")},
            "surface_status": [c["status"] for c in card["implied_expectations"]],
            "actual_executable_quantity": card["daily_executable_quantity"],
            "real_case_authorized": card["market_evidence"]["real_case_authorized"]}


def g2_locked(cid):
    """Bên viết: quyết định đã khóa của một ca, đóng gói đủ để một tiến trình khác đọc lại."""
    w = G2World(g2_fx(cid))
    at = w.args["decision_at"]
    r = G2Review(w, (datetime.fromisoformat(at) + timedelta(days=1)).isoformat()).decide().seal()
    if cid in g2_data("03_answers.json"):
        g2_decided_as(r, cid)
    logs = {n: getattr(w.slice, n) for n in ("v3_log", "slice_log")}
    return {"cid": cid, "rec": r.rec, "v3": r.v3, "delta": r.delta, "pins": r.pins, "cut": r.cut, "review_at": r.review_at, "logs": logs}


def g2_reread(sent, path=None):
    """Bên đọc trong tiến trình và cây mã đang nạp: kho dựng lại từ đầu, chỉ nhận bản ghi, hai sổ, ghim và mốc."""
    w = G2World(g2_fx(sent["cid"]))
    r = G2Review(w, sent["review_at"])
    if w.register()["status"] != "LOCKED":
        raise AssertionError("register")
    for name, log in sent["logs"].items():
        setattr(w.slice, name, log)
    w.slice.desk.record_log = w.slice.v3_log
    r.rec, r.v3, r.delta, r.pins, r.cut = (sent[k] for k in ("rec", "v3", "delta", "pins", "cut"))
    r.kept = copy.deepcopy((r.rec, r.v3))
    r.run()
    auth = r.pm["v3_postmortem"]["evidence"]["RECORD_AUTHENTICITY"]
    got = r.common()
    return {"compare": "S0_DECISION", "replay_delta": got["replay_delta"], "replay": got["replay"], "auth": got["auth"],
            "replay_effect": auth["effects"]["replay"], "grading_eligible": r.pm["grading_eligible"],
            "pm": r.pm, "running": g2_pins_of(MAIN)}


def g2_case(cid):
    """Một điểm vào cho mọi ca đường lịch, dùng cho cả bộ kiểm lẫn việc chạy bản sai."""
    if cid in g2_data("03_fixtures.json"):
        return g2_fx_case(cid)
    if cid == "PR236B4native":
        return g2_native_case()
    inp = g2_inputs()[cid]["input"]
    return g2_fault_case(cid, inp) if cid.startswith("S77.") else g2_history_case(cid, inp)


def g2_case_ids():
    fx = g2_data("03_fixtures.json")
    return [c for c in g2_data("03_answers.json") if c in fx or c.split(".")[0] in ("S77", "S83", "S84", "PR236B4native")]


def g2_changed_module(cids, sent, edits=None):
    """S82: đọc lại S0 trong tiến trình mới; ca `.1` đọc ở cây chỉ thêm một dòng chú thích vào đúng một mô-đun."""
    inputs, want, out = {c: g2_inputs()[c]["input"] for c in cids}, g2_pins_of(MAIN), {}
    job = ("g2_reread", (sent,), {}) if edits is None else ("g2_with_broken", (edits, "g2_reread", (sent,)), {})
    trees, got = {}, {}
    for cid in cids:
        trees.setdefault(G2Trees.get("G", alter=inputs[cid]["path"] if inputs[cid]["alter"] else None), []).append(cid)
    with concurrent.futures.ThreadPoolExecutor(g2_workers()) as pool:
        for ids, rows in zip(trees.values(), pool.map(lambda t: g2_remote(t, [job] * len(trees[t])), trees)):
            got.update(zip(ids, rows))
    for cid in cids:
        g = got[cid]
        if "worker_error" in g:
            out[cid] = [g["worker_error"], g["trace"]]
            continue
        differ = [n for n in want if g["running"][n] != want[n]]
        out[cid] = g2_check(cid, {**{k: v for k, v in g.items() if k not in ("pm", "running")}, "pins_complete": True})
        if differ != ([inputs[cid]["path"]] if inputs[cid]["alter"] else []):
            out[cid].append(f"cây đọc đổi {differ}")
    return out


G2_REPLAYED = {"S0": "BUY", "R33holdb": "HOLD", "R53b": "WAIT", "R51b": "REDUCE", "R61thesisb": "EXIT"}


class G2_DuongLich(unittest.TestCase):
    """Bước 2–6 của lệnh: mọi ca đường lịch qua đúng Slice.register_profile → Slice.decide → Slice.postmortem."""

    def report(self, bad):
        if bad:
            self.fail(f"{len(bad)} ca lệch\n" + "\n".join(f"{k}: {v[:6]}" for k, v in list(bad.items())[:20]))

    def test_G2_moi_ca_da_khoa(self):
        ids = g2_case_ids()
        self.assertEqual(len(ids), 838)
        self.assertEqual(len(ids) + len(g2_ids("S82", "L70", "L", "L72", "L74", "L76", "L78", "L79", "L80", "L81", "L85", "L86")), 966)
        bad = {}
        for cid, got in zip(ids, g2_remote(MAIN, [("g2_case", (c,), {}) for c in ids], workers=g2_workers())):
            errs = [got["worker_error"], got["trace"]] if "worker_error" in got else g2_check(cid, got)
            if errs:
                bad[cid] = errs
        self.report(bad)

    def test_G2_phat_lai_o_tien_trinh_moi_va_S82_doi_tung_mo_dun(self):
        """Năm hành động phát lại đúng nguyên trong tiến trình mới; đổi một dòng chú thích ở mô-đun nào thì mất VERIFIED."""
        jobs = [("g2_locked", (cid,), {}) for cid in G2_REPLAYED]
        sent = dict(zip(G2_REPLAYED, g2_remote(MAIN, jobs, workers=2)))
        for cid, action in G2_REPLAYED.items():
            self.assertEqual(sent[cid].get("worker_error"), None, sent[cid].get("trace"))
            self.assertEqual(sent[cid]["v3"]["card"]["action"], action, cid)
        want = g2_pins_of(MAIN)
        self.assertEqual(len(want), 26)
        for cid, s in sent.items():
            self.assertEqual([s["v3"]["module_pins"], s["v3"]["audit"]["module_pins"]], [want, want], cid)
        kept = {**sent, **{cid + ".json": {**s, **json.loads(S.canon({k: s[k] for k in ("rec", "v3", "pins", "cut")}))} for cid, s in sent.items()}}
        read = dict(zip(kept, g2_remote(MAIN, [("g2_reread", (s,), {}) for s in kept.values()], workers=2)))
        for cid, got in read.items():
            self.assertEqual([got.get("replay"), got.get("auth")], [["VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"], True], (cid, got))
            self.assertEqual(g2_diff(read[cid.removesuffix(".json")]["pm"], got["pm"], cid), [])      # đọc lại từ JSON: báo cáo y hệt
        odd = [{**sent["S0"], "pins": {k: {**p, "count": n} for k, p in sent["S0"]["pins"].items()}} for n in (True, 1.0, -1, "1", None, 2 ** 80)]
        for s, got in zip(odd, g2_remote(MAIN, [("g2_reread", (s,), {}) for s in odd], workers=2)):
            self.assertEqual(got.get("worker_error"), None, got.get("trace"))
            self.assertEqual([got["pm"]["slice_authenticity"]["retained_lock"], got["auth"]], ["RETAINED_PIN_MISMATCH", False], s["pins"])
        self.report({cid: errs for cid, errs in g2_changed_module(g2_ids("S82"), sent["S0"]).items() if errs})

    def test_G2_mo_dun_nap_that_khong_vuot_danh_sach_dau(self):
        """Tiến trình mới chỉ nạp đường quyết định: mọi tệp decision_support đã nạp phải có dấu trong module_pins."""
        code = ("import json, sys; import decision_support.q05q07_slice, decision_support.decision; "
                "print(json.dumps(sorted(m.replace('.', '/') for m in sys.modules if m.split('.')[0] == 'decision_support')))")
        out = subprocess.run([sys.executable, "-B", "-c", code], cwd=MAIN, check=True, capture_output=True, text=True).stdout
        pinned = {n.removesuffix(".py").removesuffix("/__init__") for n in g2_pins_of(MAIN)}
        self.assertEqual(set(json.loads(out)) - pinned, set())

    def test_G2_P1_thu_tu_dang_ky(self):
        """Bốn hồ sơ ngoài bộ ca ở biên nhận khóa P1, và P3: đã khóa thì chỉ so dấu."""
        base = g2_fx("S0")["profile"]
        cases = [({k: v for k, v in base.items() if k != "mode"}, "REGISTRATION_INVALID"), ({**base, "mode": 5}, "MODE_MISMATCH"),
                 ({**base, "mode": None, "locked_at": 5}, "REGISTRATION_INVALID"), ({**base, "mode": None, "decisions": 5}, "MODE_MISMATCH"),
                 ({**base, "policy": {**base["policy"], "lot_size": 10 ** 4300}}, "REGISTRATION_INVALID"),     # không viết được ra JSON
                 ({**base, "history_id": "\ud800"}, "REGISTRATION_INVALID")]
        for profile, reason in cases:
            sl = G2World(g2_fx("S0")).slice
            before = g2_books(sl)
            self.assertEqual(sl.register_profile(profile), {"status": "REJECTED", "reason": reason, "profile_sha256": None})
            self.assertEqual(g2_books(sl), before)
            good = {"status": "LOCKED", "reason": None, "profile_sha256": S.jsha(base)}
            self.assertEqual(sl.register_profile(base), good)            # lần hỏng không chiếm chỗ
            self.assertEqual(sl.register_profile(profile)["reason"], "REGISTRATION_INVALID")
            self.assertEqual(sl.register_profile(base), good)

    def test_G2_nguoi_goi_sua_object_sau_khi_giao_khong_doi_ban_khoa(self):
        w = G2World(g2_fx("S0"))
        profile = copy.deepcopy(w.profile)
        self.assertEqual(w.slice.register_profile(profile)["status"], "LOCKED")
        profile["policy"]["max_position_weight"] = "1"
        rec, v3 = w.slice.decide(**w.kw)
        kept = copy.deepcopy(v3)
        w.kw["context"]["state"]["balances"]["Q"] = 0
        w.source.answer["state"]["balances"]["Q"] = 0
        self.assertEqual(g2_check("S0", g2_project(rec, v3, [1, 1, 1])), [])
        self.assertEqual(v3, kept)
        self.assertEqual(w.slice.desk.replay_from_record(v3, w.h)[0], "VERIFIED")

    def test_G2_dau_vao_la_khong_nem_va_khong_ghi_do(self):
        """Mỗi ô của context nhận giá trị sai kiểu: luôn có mã lý do, không ném, không cấp quyền mua hay bán theo giá."""
        odd = (None, True, 1, 1.0, float("nan"), "", "-0", "1e3", "\ud800", 10 ** 5000, [], {}, [[]], "9999-12-31T23:59:59+07:00")
        spots = [("profile_sha256",), ("requested_mode",), ("decision_id",), ("used",), ("evidence",), ("state",), ("state", "seq"),
                 ("state", "head"), ("state", "fills"), ("state", "fills", 0), ("state", "fills", 0, "qty"), ("state", "balances"),
                 ("state", "balances", "Q"), ("state", "balances", "C"), ("state", "market", "mark_price"),
                 ("state", "market", "cutoff"), ("evidence", "group_ids"), ("evidence", "RECEIVABLE_SCHEDULE"),
                 ("evidence", "RECEIVABLE_SCHEDULE", "terms"), ("evidence", "RECEIVABLE_SCHEDULE", "terms", "body", "payload"),
                 ("evidence", "RECEIVABLE_SCHEDULE", "terms", "sha256"), ("evidence", "readings"), ("evidence", "reading_ids")]
        w = G2World(g2_fx("S0"))
        w.register()
        clean = w.kw["context"]
        for spot in spots:
            for value in odd:
                if spot in (("evidence", "readings"), ("evidence", "reading_ids")) and value == []:
                    continue
                moved = copy.deepcopy(clean)
                box = moved
                for step in spot[:-1]:
                    box = box[step]
                box[spot[-1]] = value
                before = g2_books(w.slice)
                rec, v3 = w.slice.decide(**{**w.kw, "context": moved})
                delta = g2_delta(before, g2_books(w.slice))
                if v3 is None:
                    self.assertEqual([delta, rec["delta"], bool(rec["reason"])], [[0, 0, 0], [0, 0, 0], True], (spot, value))
                else:
                    self.assertEqual([delta, v3["q07"], v3["route"], v3["eligible_quantity"]], [[1, 1, 0], None, "STOP", 0], (spot, value))
        rec, v3 = w.slice.decide(**w.kw)         # sau mọi lần sai, lượt đúng vẫn cho nguyên đáp số khóa
        self.assertEqual(g2_check("S0", g2_project(rec, v3, [1, 1, 1])), [])

    def test_G2_hai_dau_lich_va_so_qua_lon_khong_nem(self):
        """Giờ hợp lệ ở năm 1 và năm 9999 đổi múi giờ là tràn lịch; số tuổi giá quá lớn không đổi ra khoảng thời gian được."""
        for spot in (("state", "at"), ("state", "market", "cutoff"), ("state", "fills", 0, "at"), ("evidence", "RECEIVABLE_SCHEDULE", "terms", "body", "known_at")):
            for value in ("0001-01-01T00:00:00+07:00", "9999-12-31T23:59:59-07:00"):
                w = G2World(g2_fx("S0"))
                w.register()
                for box in (w.kw["context"], w.source.answer) if spot[0] == "state" else (w.kw["context"],):
                    for step in spot[:-1]:
                        box = box[step]
                    box[spot[-1]] = value
                if spot[0] == "evidence":
                    g2_sealed(w.kw["context"]["evidence"]["RECEIVABLE_SCHEDULE"]["terms"])
                before = g2_books(w.slice)
                rec, v3 = w.slice.decide(**w.kw)
                self.assertEqual([(v3 or {}).get("q07"), g2_delta(before, g2_books(w.slice))[2]], [None, 0], (spot, value))
        for hours in (2 ** 2048, 10 ** 12):
            fx = copy.deepcopy(g2_fx("S0"))
            g2_profile(lambda p: p["policy"].update(max_quote_age_hours=hours))(fx)
            got = g2_fx_case("S0", fx)
            self.assertEqual([got["reason"], got["delta"], got["q07"]], ["MARKET_GATE_BLOCKED", [0, 1, 0], None])


# ---------------------------------------------------------------------- ca tự thêm: lớp kiểm mà bộ ca khóa không tách riêng
def g2_debt_repaid(fx):
    """R12: dư đầu kỳ dương, trả hết trước giờ quyết định thì vẫn là DEBT_OPEN."""
    env = fx["decide_args"]["context"]["evidence"]["RECEIVABLE_SCHEDULE"]["borrowing"]
    env["body"]["payload"].update(opening="1000000", events=[{
        "id": "E1", "loan_id": "L1", "at": "2031-01-06T09:00:00+07:00", "drawn": "0", "repaid": "1000000", "balance": "0", "due_at": None}])


def g2_terms_amount(fx):
    """R07: chứng từ nêu khoản A khác khoản đã khóa trong giả thuyết."""
    fx["decide_args"]["context"]["evidence"]["RECEIVABLE_SCHEDULE"]["terms"]["body"]["payload"]["amount"] = "40000000"


def g2_moved_state(balances=None, fill=None, shown=None, more=None):
    """R47–R49: nguồn và người gọi cùng đưa một ảnh sai số. Trùng nhau vẫn phải tính lại, không tin vì trùng."""
    def change(fx):
        state = fx["decide_args"]["context"]["state"]
        state["balances"].update(balances or {})
        state["fills"][0].update(fill or {})
        state["fills"] += [{**state["fills"][0], **row} for row in more or []]
        fx["declaration_args"]["portfolio_kw"].update(shown or {})
    return change


def g2_incomplete(group, loan=False):
    """P9: chứng từ đúng dấu, đúng liên kết nhưng tự ghi là chưa đủ; `loan` thêm một khoản vay phát sinh rồi trả ngay."""
    def change(fx):
        payload = fx["decide_args"]["context"]["evidence"]["RECEIVABLE_SCHEDULE"][group]["body"]["payload"]
        payload["complete"] = False
        if loan:
            payload["events"] = [{"id": f"E{i}", "loan_id": "L1", "at": f"2031-01-06T{9 + i:02d}:00:00+07:00", "drawn": a, "repaid": b,
                                  "balance": c, "due_at": None} for i, (a, b, c) in enumerate((("5", "0", "5"), ("0", "5", "0")))]
    return change


def g2_idle_wait(tradable=1, again=False):
    """P8: vị thế 0, hết phủ quyết, nhưng không giao dịch được hoặc không còn lượng nào để mua."""
    def change(fx):
        fx["declaration_args"]["portfolio_kw"]["tradable"] = tradable
        if tradable:
            fx["profile"]["policy"]["target_weight"] = "0"
            fx["decide_args"]["context"]["profile_sha256"] = S.jsha(fx["profile"])
        if again:
            fx.setdefault("exercise", {})["decide_before"] = 1
    return change


def g2_role(fx):
    return fx["decide_args"]["context"]["evidence"]["RECEIVABLE_SCHEDULE"]


def g2_sealed(env):
    env["sha256"] = hashlib.sha256(S.canon(env["body"])).hexdigest()


def g2_written(*rows, hand=False, drop=(), before=None):
    """P10: ghi thêm vào sổ các bản {tên phong bì nền, đổi gì}. `hand`: đưa thân của chúng qua `other_bodies`. `drop`: những phong bì
    không giao nữa nhưng dòng của chúng vẫn nằm trong sổ."""
    def change(fx):
        ev, ex = fx["decide_args"]["context"]["evidence"], fx.setdefault("exercise", {})
        named = {**g2_role(fx), "G": ev["refutation_fact"], **{r["id"]: r["terms"] for r in ev["readings"]}}
        extra = []
        for name, over in rows:
            body = copy.deepcopy(named[name]["body"])
            body["payload"].update(over.get("payload", {}))
            body.update({k: v for k, v in over.items() if k != "payload"})
            extra.append(body)
        for name in drop:
            extra.insert(0, copy.deepcopy(named[name]["body"]))
            if name == "G":
                ev["refutation_fact"] = None
            elif name in g2_role(fx):
                del g2_role(fx)[name]
            else:
                ev.update(readings=[r for r in ev["readings"] if r["id"] != name], reading_ids=[i for i in ev["reading_ids"] if i != name])
        ex["ledger_rows"] = extra
        if hand:
            ev["other_bodies"] = [{"body": copy.deepcopy(body)} for body in extra]
    return change


def g2_bare(name):
    def change(fx):
        env = fx["decide_args"]["context"]["evidence"]["refutation_fact"] if name == "G" else g2_role(fx)[name]
        fx.setdefault("exercise", {})["bare_rows"] = [copy.deepcopy(env["body"])]
    return change


def g2_newer_unread(fx):
    """Bản G giao là bản mới không đọc được số; bản đạt trước đó nằm ở `other_bodies`."""
    g2_written(("G", {"known_at": "2031-01-08T09:04:00+07:00"}), hand=True)(fx)
    fx["decide_args"]["context"]["evidence"]["refutation_fact"]["body"]["payload"]["value"] = "SYNTH_BAD"


def g2_link_lost(name):
    def change(fx):
        ev = fx["decide_args"]["context"]["evidence"]
        (ev["refutation_fact"] if name == "G" else g2_role(fx)[name])["body"].update(G2_NO_LINK)
    return change


def g2_with_event(change):
    """P10 câu a: thêm một EVENT trỏ vào từng dòng vừa ghi thì dòng ấy vẫn phải có thân."""
    def both(fx):
        change(fx)
        fx["exercise"]["event_on"] = fx["exercise"]["ledger_rows"]
    return both


def g2_others(value):
    return lambda fx: fx["decide_args"]["context"]["evidence"].update(other_bodies=value)


def g2_torn(fx):
    """Phong bì G còn nguyên thân nhưng dấu đã hỏng: không được coi là đã giao thân."""
    return lambda: fx["decide_args"]["context"]["evidence"]["refutation_fact"].update(sha256="0" * 64)


G2_NO_LINK = {"hypothesis_id": "0" * 64}
G2_D0_ROWS = [(name, {"decision_id": "D0", "known_at": "2031-01-07T08:5%d:00+07:00" % i}) for i, name in enumerate(
    ("opening_ar", "borrowing", "free_cash", "dated_flows", "G"))]


def g2_payload(group, at=None, **over):
    def change(fx):
        payload = g2_role(fx)[group]["body"]["payload"]
        (payload if at is None else payload["events"][at]).update(over)
    return change


def g2_market(**over):
    return lambda fx: fx["decide_args"]["context"]["state"]["market"].update(over)


def g2_profile(change):
    def moved(fx):
        change(fx["profile"])
        fx["decide_args"]["context"]["profile_sha256"] = S.jsha(fx["profile"])
    return moved


def g2_one_line_apart(fx):
    """R37.A: ba khung cùng miền vốn chủ 0–0 nhưng giá trị doanh nghiệp khác nhau; chỉ so hai đầu miền thì không thấy lệch."""
    big, ev = "1400000000", fx["decide_args"]["context"]["evidence"]
    fx["hypothesis"].update(mechanism_steps=[f"amount={big}" if s.startswith("amount=") else s for s in fx["hypothesis"]["mechanism_steps"]],
                            supporting_fact_ids=[fx["fact_ids"]["B01.110"]])
    fx["profile"]["hypothesis_id"] = hid = g2_hypothesis(fx["hypothesis"]).id
    fx["profile"]["policy"]["max_position_weight"] = "0.03"
    for name in ("terms", "opening_ar"):
        g2_role(fx)[name]["body"]["payload"]["amount"] = big
    for env in (*g2_role(fx).values(), ev["refutation_fact"]):
        env["body"]["hypothesis_id"] = hid
    fx.setdefault("exercise", {})["line_item_unverified"] = ["B03.30"]
    fx["decide_args"]["context"]["profile_sha256"] = S.jsha(fx["profile"])


G2_LEGACY = {"schema": "G2_PROFILE_1", "history_id": "SYNTH_L", "branch_id": "B", "entity": F.ENTITY, "mode": "LEGACY",
             "locked_at": "2026-04-15T09:59:59+07:00"}


def g2_legacy(first=None, **over):
    """R01 trên đường cũ: đăng ký LEGACY rồi quyết định; `first` là một lượt đã chạy trước khi đăng ký."""
    def run():
        w = G2P1()
        w.slice.register_hypothesis(w.h)
        if first is not None:
            w.slice.decide(**w.call(w.h, **first))
        before = g2_books(w.slice)
        got = w.slice.register_profile({**G2_LEGACY, **over})
        if got["status"] == "LOCKED":
            got, _ = w.slice.decide(**w.call(w.h))
        return {**got, "delta": g2_delta(before, g2_books(w.slice))}
    return run


def g2_as(cid, **over):
    """Cả đáp số khóa của ca `cid`: thay đổi này không được làm đổi gì ngoài những trường nêu ở `over`."""
    locked = g2_data("03_answers.json")[cid]
    return {**{k: locked[k] for k in G2_MAIN_KEYS if k not in over}, **over}


def g2_stopped(reason, gate="PASS"):
    return {"status": "NOT_QUALIFIED", "delta": [1, 1, 0], "eligible_quantity": 0, "route": "STOP", "q07": None, "q06_gate": gate,
            "card.action": "NEEDS_REVIEW", "card.reasons": [reason], "card.risk_gate": "BLOCKED", "audit.reason": reason, "audit.frames": []}


def g2_waiting(reason):
    stopped = {k: v for k, v in g2_stopped(reason).items() if k != "audit.frames"}        # giá trị vẫn tính được, khung vẫn ghi
    return {**stopped, "intent": "WAIT", "qualified": False, "card.action": "WAIT", "card.proposed_quantity": 0,
            "q07": {**{k: g2_data("03_answers.json")["V2CashFlatWaita"]["q07"][k] for k in ("decision_id", "price_ref", "intent_expires_at", "info")},
                    **dict.fromkeys(("buy", "cap", "by", "authorized_reduce_qty", "limit_price", "voluntary_sell_qty"))}}


def g2_refuted_but(reason):
    """Bộ chứng từ bị chặn mà phép bác G vẫn đứng: cùng hình với ca khóa R62thesisb, chỉ khác mã kiểm toán."""
    locked = g2_data("03_answers.json")["R62thesisb"]
    return g2_as("R62thesisb", audit={**locked["audit"], "reason": reason})


def g2_refused_as(reason):
    return {"status": "REJECTED", "reason": reason, "delta": [0, 0, 0], "q07": None, "card": None}


def g2_kept_reduction(reason):
    """Mất cơ sở giá trị nhưng trần độc lập vẫn còn: đúng quyền giảm và thẻ của ca nền, chỉ đổi cổng và mã kiểm toán."""
    want = g2_data("03_answers.json")["R51b"]
    return {"status": "NOT_QUALIFIED", "delta": [1, 1, 0], "eligible_quantity": 0, "route": "Q12", "q06_gate": "BLOCKED", "q07": want["q07"],
            "card.action": "REDUCE", "card.reasons": want["card"]["reasons"], "audit.reason": reason, "audit.frames": [],
            "audit.reduction": want["audit"]["reduction"]}


G2_RIENG = {   # mã: (ca nền, thay đổi, đáp số viết tay từ hợp đồng)
    "RIENG.R07": ("S0", g2_terms_amount, lambda: g2_stopped("A_BASIS_INVALID")),
    "RIENG.R12": ("S0", g2_debt_repaid, lambda: g2_stopped("DEBT_OPEN")),
    "RIENG.P8.trade": ("V2CashFlatWaita", g2_idle_wait(tradable=0), lambda: g2_waiting("MARKET_NOT_TRADABLE")),
    "RIENG.P8.lot": ("V2CashFlatWaita", g2_idle_wait(), lambda: g2_waiting("RISK_OR_LOT_CAPACITY_ZERO")),
    "RIENG.P8.again": ("V2CashFlatWaita", g2_idle_wait(tradable=0, again=True), lambda: g2_refused_as("DECISION_ALREADY_ISSUED")),
    "RIENG.P9.debt": ("S0", g2_incomplete("borrowing"), lambda: g2_stopped("DEBT_MISMATCH", "BLOCKED")),
    "RIENG.P9.loan": ("S0", g2_incomplete("borrowing", loan=True), lambda: g2_stopped("DEBT_MISMATCH", "BLOCKED")),
    "RIENG.P9.cash": ("S0", g2_incomplete("free_cash"), lambda: g2_stopped("CASH_BRIDGE", "BLOCKED")),
    "RIENG.P9.flow": ("S0", g2_incomplete("dated_flows"), lambda: g2_stopped("FLOW_COVERAGE", "BLOCKED")),
    "RIENG.P9.N": ("R51b", g2_incomplete("borrowing"), lambda: g2_kept_reduction("DEBT_MISMATCH")),
    **{"RIENG." + name: ("S0", g2_moved_state(*args, **kw), lambda: g2_refused_as("STATE_MISMATCH")) for name, args, kw in (
        ("Q", ({"Qb": 200}, {"qty": 200}), {}),
        ("S", ({"S": 400},), {}),
        ("Qb", (None, {"qty": 200}), {}),
        ("Qd", ({"Qd": 100, "Q": 300, "S": 200, "NAV": "99000000"}, None, {"quantity": 300, "sector_value": "3000000", "nav": "99000000"}), {}),
        ("P", (None, {"amount": "1000000"}), {}),
        ("R", ({"R": "1000000", "NAV": "101000000"}, None, {"nav": "101000000"}), {}),
        ("cash", ({"J": "1000000"},), {}),
        ("NAV", ({"NAV": "101000000"}, None, {"nav": "101000000"}), {}),
        ("fill", (None, {"status": "SETTLED"}), {}),
        ("id", ({"C": "98002000", "P": "2002000", "Qs": 200, "Qb": 200, "S": 200},), {"more": [{"order_id": "O/P/D-SEED2"}]}))},
    # P10 (#148): sổ có dòng chứng từ mà bản chuyển không nói tới
    **{"RIENG.P10." + name: (base, change, functools.partial(g2_stopped, reason, "BLOCKED")) for name, base, change, reason in (
        ("rut", "S0", g2_written(("terms", {"status": "WITHDRAWN"})), "Q06_BLOCKED"),
        ("rut_than", "S0", g2_written(("terms", {"status": "WITHDRAWN"}), hand=True), "EVIDENCE_INVALID"),
        ("thay_than", "S0", g2_written(("terms", {"payload": {"later_count": 1}}), hand=True), "EVIDENCE_INVALID"),
        ("vai", "S0", g2_written(drop=["opening_ar"], hand=True), "EVIDENCE_INVALID"),
        ("doc_thieu", "R370b", g2_written(drop=["v1"]), "Q06_BLOCKED"),
        ("doc_than", "R370b", g2_written(drop=["v1"], hand=True), "Q06_BLOCKED"),
        ("doc_cu", "R370a", g2_written(("v1", {"payload": {"effective_due": "2033-01-08"}}), hand=True), "Q06_BLOCKED"),
        ("G_giau", "R20b", g2_written(drop=["G"]), "Q06_BLOCKED"),
        ("G_hong", "R20b", g2_torn, "Q06_BLOCKED"),
        ("G_rut", "R20b", g2_written(("G", {"status": "WITHDRAWN"})), "Q06_BLOCKED"),
        ("G_som", "R33b", g2_written(("G", {"known_at": "2031-01-07T09:00:59+07:00", "payload": {"value": "-1"}}), drop=["G"]), "Q06_BLOCKED"),
        ("ky_truoc", "R33b", g2_written(*G2_D0_ROWS), "Q06_BLOCKED"),
        ("mang_null", "S0", g2_others(None), "Q06_BLOCKED"),
        ("mang_kieu", "S0", g2_others({}), "Q06_BLOCKED"),
        ("mang_o", "S0", g2_others([5]), "Q06_BLOCKED"),
        ("hong_la", "S0", g2_written(("terms", {"id": "v9", **G2_NO_LINK}), hand=True), "Q06_BLOCKED"),
        ("hong_sau", "S0", g2_written(("terms", G2_NO_LINK), hand=True), "Q06_BLOCKED"),
        ("rut_co_event", "S0", g2_with_event(g2_written(("terms", {"status": "WITHDRAWN"}))), "Q06_BLOCKED"),
        ("G_co_event", "R20b", g2_with_event(g2_written(drop=["G"])), "Q06_BLOCKED"))},
    **{"RIENG.P10." + name: (base, change, functools.partial(g2_as, same)) for name, base, change, same in (
        ("mang_rong", "S0", g2_others([]), "S0"),
        ("doc_rut", "S0", g2_written(("terms", {"id": "v9"}), ("terms", {"id": "v9", "status": "WITHDRAWN"}), hand=True), "S0"),
        ("G_than", "R20b", g2_written(drop=["G"], hand=True), "R20b"),
        ("G_rut_than", "R20b", g2_written(("G", {"status": "WITHDRAWN"}), hand=True), "R20a"),
        ("G_rut_trong", "R20b", g2_written(("G", {"status": "WITHDRAWN", "payload": {"value": None}}), hand=True), "R20a"),
        ("G_mat_lien_ket", "R20b", g2_link_lost("G"), "R20a"),
        ("G_khong_rang_buoc", "R20b", g2_bare("G"), "R20b"),
        ("terms_khong_rang_buoc", "S0", g2_bare("terms"), "S0"),
        ("nhanh_khac", "S0", g2_written(("terms", {"branch_id": "OTHER"}), hand=True), "S0"),
        ("ky_truoc_than", "R33b", g2_written(*G2_D0_ROWS, hand=True), "R33b"),
        ("than_co_event", "R20b", g2_with_event(g2_written(drop=["G"], hand=True)), "R20b"))},
    **{"RIENG.P10." + name: ("R20b", change, lambda: g2_refuted_but("Q06_BLOCKED")) for name, change in (
        ("G_hong_sau", g2_written(("G", {**G2_NO_LINK, "payload": {"value": "1000000"}}), hand=True)),
        ("G_so_xau", g2_written(("G", {"payload": {"value": "SYNTH_BAD"}}), hand=True)),
        ("G_khoa_xau", g2_written(("G", {"payload": {"key": "X", "value": "1"}}), hand=True)),
        ("G_giao_ban_xau", g2_newer_unread),
        ("G_sau_dong_thieu", g2_written(("terms", {"id": "v9", "known_at": "2031-01-08T09:04:00+07:00"}))))},
    "RIENG.P10.terms_hai_ban": ("S0", lambda fx: (g2_written(("terms", {"known_at": "2031-01-07T09:04:00+07:00"}), hand=True)(fx),
                                                 g2_link_lost("terms")(fx))[1], lambda: g2_stopped("EVIDENCE_INVALID", "BLOCKED")),
    "RIENG.P10.N": ("R51b", g2_written(("terms", {"status": "WITHDRAWN"})), lambda: g2_kept_reduction("Q06_BLOCKED")),
    # vòng chấm 1: từng đầu vào xấu nằm đúng ở mã của nhóm ấy
    **{"RIENG.gia_" + name: ("S0", g2_moved_state(None, fill), lambda: g2_refused_as("STATE_UNAVAILABLE")) for name, fill in (
        ("0", {"price": "0", "amount": "0"}), ("0b", {"price": "0"}), ("qty", {"qty": 0}))},
    **{f"RIENG.han_vay_{i}": ("R130a", g2_payload("borrowing", 0, due_at=due), lambda: g2_stopped("DEBT_MISMATCH", "BLOCKED"))
       for i, due in enumerate(("bad", "2031-02-30T09:00:00+07:00", "2031-02-20", ""))},
    "RIENG.han_vay_dung": ("R130a", g2_payload("borrowing", 0, due_at="2031-02-20T09:00:00+07:00"), lambda: g2_as("R130a")),
    "RIENG.nam_1_han": ("S0", g2_profile(lambda p: p["decisions"][0].update(deadlines=["0001-01-01T00:00:00+07:00"])),
                        lambda: g2_refused_as("DEADLINE_INVALID")),
    "RIENG.nam_1_anh": ("S0", g2_market(cutoff="0001-01-01T00:00:00+07:00"), lambda: g2_refused_as("STATE_UNAVAILABLE")),
    "RIENG.so_lon": ("S0", g2_profile(lambda p: p["decisions"][0]["info"].update(budget_points=2 ** 2048)), lambda: g2_as("S0", q07={
        **g2_data("03_answers.json")["S0"]["q07"], "info": {**g2_data("03_answers.json")["S0"]["q07"]["info"], "budget_points": 2 ** 2048}})),
    **{f"RIENG.so_dai_{n}": ("S0", g2_profile(lambda p, n=n: p["valuation_scenarios"][0].update(growth="0." + "0" * (n - 1) + "1")),
                             lambda: {"delta": [1, 1, 1], "qualified": True, "card.action": "BUY", "card.proposed_quantity": 600})
       for n in (999, 4400)},
    "RIENG.gio_gia": ("S0", g2_profile(lambda p: p["policy"].update(max_quote_age_hours=2 ** 2048)), lambda: {
        **g2_refused_as("MARKET_GATE_BLOCKED"), "status": "NOT_QUALIFIED", "delta": [0, 1, 0]}),
    **{"RIENG.R01." + name: (None, run, lambda: {"status": "REJECTED", "reason": "REGISTRATION_INVALID", "delta": [0, 0, 0]}) for name, run in (
        ("cung_gio", g2_legacy(locked_at="2026-04-15T10:00:00+07:00")), ("sau_gio", g2_legacy(locked_at="2026-04-15T10:00:01+07:00")),
        ("ma_khac", g2_legacy(entity="SYNTH_ISS4")), ("da_quyet", g2_legacy(first={})), ("da_ghi", g2_legacy(first=G2_N08)))},
    "RIENG.R01.dung": (None, g2_legacy(), lambda: {"status": "PAPER_QUALIFIED_SYNTHETIC_ONLY", "delta": [1, 1, 1]}),
    "RIENG.R37.A": ("R33b", g2_one_line_apart, lambda: {
        "status": "NOT_QUALIFIED", "delta": [1, 1, 0], "qualified": False, "q06_gate": "BLOCKED", "eligible_quantity": 0, "route": "Q12",
        "audit.reason": "FRAME_DIVERGENCE", "card.action": "REDUCE", "card.proposed_quantity": 300, "q07.cap": 186,
        "q07.authorized_reduce_qty": 300, "q07.buy": None, "q07.voluntary_sell_qty": None}),
}


def g2_own_errors(cid):
    """Đổi một chỗ trên ca nền, ký lại dấu nội dung để lỗi nằm đúng ở lớp cần đo, rồi so với đáp số viết tay."""
    base, change, want = G2_RIENG[cid]
    if base is None:
        return g2_unlike(want(), change())
    fx = copy.deepcopy(g2_fx(base))
    last, ev = change(fx), fx["decide_args"]["context"]["evidence"]
    for env in (*g2_role(fx).values(), ev["refutation_fact"], *(r["terms"] for r in ev["readings"]), *(ev.get("other_bodies") or ())):
        if isinstance(env, dict) and "body" in env:
            g2_sealed(env)
    if last is not None:
        last()                                   # làm hỏng dấu thì phải làm sau khi ký
    return g2_unlike(want(), g2_fx_case(cid, fx))


def g2_unlike(want, got):
    """Chỗ lệch so với đáp số viết tay; khóa của đáp số là đường dẫn chấm."""
    bad = []
    for path, value in want.items():
        seen = got
        for key in path.split("."):
            seen = seen[key] if isinstance(seen, dict) and key in seen else "VẮNG"
        if not g2_same(value, seen):
            bad.append(f"{path}: {str(value)[:140]!r} != {str(seen)[:140]!r}")
    return bad


class G2_LopRieng(unittest.TestCase):
    """P8, P9, P10 (#148) và những lớp mà ca khóa nào cũng vướng thêm một lỗi khác, nên bỏ đi vẫn không ca nào thấy."""

    def test_G2_P8_P9_P10_va_tung_lop_chan_rieng(self):
        for cid in G2_RIENG:
            with self.subTest(cid):
                self.assertEqual(g2_own_errors(cid), [])


# ---------------------------------------------------------------------- bản sai cố ý (04A, 04B, 04_extra, 04_173)
G2_RELOAD = ("q0607/hypothesis.py", "valuation.py", "decision.py", "q0607/postmortem.py", "q0607/paper.py", "q05q07_slice.py",
             "q08q10_slice.py", "q10_conditional_report.py")
G2_REBOUND = {"evaluate_case": "decision", "PaperDesk": "q0607.paper", "Market": "q0607.paper", "DecisionLog": "q0607.paper",
              "evaluator_pin": "q0607.paper"}


@functools.lru_cache(maxsize=32)
def g2_compiled(source, path):
    return compile(source, path, "exec")


@contextlib.contextmanager
def g2_broken(edits):
    """Nạp lại mã sản phẩm trong tiến trình này với vài đoạn bị thay; tệp trên đĩa và dấu mã giữ nguyên. Mỗi đoạn cũ phải
    xuất hiện đúng một lần: mã đổi mà bản sai không đổi theo thì bộ thử báo ngay, không lặng lẽ thử vào chỗ trống."""
    root, touched = pathlib.Path(MAIN) / "decision_support", {name for name, _, _ in edits}
    names = [n for n in G2_RELOAD if n in touched or not n.startswith(("q08", "q10", "q0607/hyp"))]
    good = {n: (root / n).read_text(encoding="utf-8") for n in names}
    bad = dict(good)
    for name, old, new in edits:
        if bad[name].count(old) != 1 or old == new:
            raise LookupError(f"đoạn mã không còn đúng một chỗ trong {name}: {old[:80]!r}")
        bad[name] = bad[name].replace(old, new)

    def load(sources):
        for name in names:
            module = importlib.import_module("decision_support." + name.removesuffix(".py").replace("/", "."))
            exec(g2_compiled(sources[name], str(root / name)), module.__dict__)
        for name, home in G2_REBOUND.items():
            globals()[name] = getattr(sys.modules["decision_support." + home], name)
        _G2_STARTED.clear()
    try:
        load(bad)
        yield
    finally:
        load(good)


def g2_with_broken(edits, name, args):
    """Chạy một hàm của bộ thử trong tiến trình và cây mã đang nạp khi mã bị làm sai."""
    with g2_broken(edits):
        return globals()[name](*args)


def g2_l_errors(cid, raw, base, leaves):
    got = g2_fill(g2_data("03_answers.json")[cid], g2_l_measured(cid, raw, base))
    return g2_check(cid, got) + g2_b0_all(cid, g2_inputs()[cid]["input"], raw, base, leaves)


def g2_seen(edits, cids, base=None):
    """{ca: chỗ lệch} khi mã đang nạp bị làm sai. Rỗng nghĩa là bản sai lọt qua các ca ấy."""
    out, leaves = {}, g2_code_leaves(MAIN) if base else None
    if any(cid not in G2_RIENG and cid not in g2_data("03_answers.json") for cid in cids):
        raise LookupError(cids)
    with g2_broken(edits):
        for cid in cids:
            try:
                if cid in G2_RIENG:
                    errs = g2_own_errors(cid)
                elif cid.startswith("L"):
                    errs = g2_l_errors(cid, g2_l_raw(cid, g2_inputs()[cid]["input"], registered=True), base[cid], leaves)
                else:
                    errs = g2_check(cid, g2_case(cid))
            except Exception as exc:             # noqa: BLE001 - bản sai làm mã ném cũng là bị bắt
                errs = [f"{type(exc).__name__}: {exc}"]
            if errs:
                out[cid] = [str(e)[:300] for e in errs[:3]]
    return out


# Mỗi dòng: mã trong 04A, 04B, 04_extra (X), 04_173 (D) hoặc lớp kiểm riêng (T) → ca phân biệt và các đoạn mã bị thay.
# A là bỏ quy tắc, một bản cho mỗi nhóm; B là quy tắc còn đúng nhưng nơi gọi làm rơi, giữ đủ. Đổi mã sản phẩm thì sửa đoạn cũ ở đây.
SL, DE, VA, PA, PM, HY, Q8, QX = ("q05q07_slice.py", "decision.py", "valuation.py", "q0607/paper.py", "q0607/postmortem.py",
                                  "q0607/hypothesis.py", "q08q10_slice.py", "q10_conditional_report.py")
G2_BAN_SAI = {
    "R01A": ("R01b", (SL, "< starts[0] or", "<= starts[0] or")),
    "R01B": ("R01b",
        (SL, "_profile_error(profile)\n", "_profile_error(profile)\n            self._offered = profile\n"),
        (SL, "profile = self._profile\n        if profile is None and context is not None:\n"
             '            raise Refusal("REGISTRATION_INVALID")',
         "if self._profile is None and context is not None:\n"
         "            self._profile, self._profile_sha256 = self._offered, jsha(self._offered)\n"
         "        profile = self._profile")),
    "R02B": ("R02b",
        (SL, 'type(context) is not dict or profile["mode"] != SCHEDULE_MODE or context.get("requested_mode") != '
             "SCHEDULE_MODE",
         '"RECEIVABLE_SCHEDULE" not in (context.get("evidence") or {})')),
    "R03B": ("R03two0b", (SL, 'row["deadlines"]]', 'row["deadlines"][:1]]')),
    "R04B": ("R04b",
        (SL, '{"schedule": schedule}',
         '{"schedule": schedule} if (schedule["evidence"] or {}).get("RECEIVABLE_SCHEDULE") else {}')),
    "R05B": ("R05AMISSINGb", (PA, "_envelope(role.get(name), name, coverage)", 'role[name]["body"]["payload"]')),
    "R06B": ("R06timeb",
        (PA, "Coverage(evidence, schedule, store, hypothesis, entity, scope, fy, at",
         'Coverage(evidence, schedule, store, hypothesis, entity, scope, fy, "9999-12-31T00:00:00+07:00"'),
        (PA, 'snapshot, schedule["profile"]', 'self.store, schedule["profile"]')),
    "R07B": ("R07b", (PA, "= _check_terms(terms, hypothesis", '= _amount(terms["amount"]')),
    "R08B": ("R08b", (PA, 'opening_ar["amount"]', 'terms["amount"]')),
    "R09B": ("R09oldb",
        (PA, '_refuse(terms["old_due"] != dues[0] or terms["effective_due"] not in dues, "DUE_INVALID")',
         'terms = {**terms, "old_due": dues[0], "effective_due": dues[terms["old_due"] != terms["effective_due"]]}')),
    "R10B": ("R100_2a",
        (PA, 'profile["valuation_scenarios"])',
         '[{**r, "years": next((b["years"] for b in profile["valuation_scenarios"] if b["name"] == "base"), '
         'None)} for r in profile["valuation_scenarios"]])'),
        (DE, 'if horizons(case["valuation_scenarios"]',
         'case = {**case, "valuation_scenarios": [{**r, "years": next((b["years"] for b in '
         'case["valuation_scenarios"] if b["name"] == "base"), None)} for r in case["valuation_scenarios"]]}\n'
         '    if horizons(case["valuation_scenarios"]')),
    "R11B": ("R110b", (PA, 'evidence.get("group_ids"', 'sorted({*evidence.get("group_ids"), *GROUPS}')),
    "R12B": ("RIENG.R12", (PA, "borrowing, fy[1]", '{**borrowing, "opening": borrowing["closing"]}, fy[1]')),
    "R13B": ("R130b", (PA, "borrowing, fy[1]", '{**borrowing, "events": []}, fy[1]')),
    "R14A": ("R14b",
        (PA, "closing != opening + sum(drawn - repaid for _, drawn, repaid, _ in rows) or closing != 0\n            or",
         "")),
    "R14B": ("R14b", (PA, "borrowing, fy[1]", '{**borrowing, "closing": borrowing["opening"]}, fy[1]')),
    "R15B": ("R15b",
        (PA, "except (LookupError, AmbiguousFact):",
         "    b03 = b01\n    except (LookupError, AmbiguousFact):")),
    "R16B": ("R16b",
        (PA, "_check_cash(free_cash, frame, store, fy, entity, scope, at)\n",
         'free_cash = {**free_cash, "available": format(Decimal(_lookup(frame, ("B01", "110", "INSTANT"), '
         "(fy[1], fy[1]), at, store,\n"
         '                                                                entity, scope, "VND", '
         'dim="money")[0]), "f")}\n'
         "        _check_cash(free_cash, frame, store, fy, entity, scope, at)\n")),
    "R17B": ("R170b",
        (PA, "  _check_cash(free_cash",
         '  _check_cash({**free_cash, "events": [{**e, "at": at} for e in free_cash["events"]]}')),
    "R18B": ("R18b",
        (PA, '_check_flows(flows, {e["id"] for e in free_cash["events"]}, _due_day(origin, max(years), "HORIZON_INVALID"',
         'flows = {**flows, "events": [e for e in flows["events"] if e["due"] and e["due"] <= dues[1]]}\n'
         '        _check_flows(flows, {e["id"] for e in free_cash["events"]}, date.fromisoformat(dues[1]')),
    "R19B": ("R190Ab",
        (PA, '_check_flows(flows, {e["id"]',
         'flows = {**flows, "events": [{**e, "kind": "OPERATING"} for e in flows["events"]]}\n'
         '        _check_flows(flows, {e["id"]')),
    "R20B": ("R20b", (PA, 'self.read["refuted"]', "False")),
    "R21B": ("R21d0a", (DE, "today=today,", 'today=date.fromisoformat(view["origin"]),')),
    "R22B": ("R22a", (DE, 'view["flows"]]', 'view["flows"] if date.fromisoformat(f["due"]) > today]')),
    "R23B": ("R23positivea", (DE, 'original=value["original"]', 'original=value["forecast_fcff"]')),
    "R24B": ("R23Ua",
        (VA, "daily, year_opening, nodes, last = gap / days",
         "paid[end] -= gap\n        daily, year_opening, nodes, last = Fraction(0)")),
    "R25A": ("R2500a", (VA, "daily - paid[day]", "daily - paid[day] + received[day]"), (VA, "before + received[day]", "before")),
    "R25B": ("R2500a",
        (DE, 'flows = [(date.fromisoformat(f["due"]), exact(f["amount"], "flow")) for f in view["flows"]]',
         'given = [(date.fromisoformat(f["due"]), exact(f["amount"], "flow")) for f in view["flows"]]\n'
         "    flows = [(d, sum(x for e, x in given if e == d)) for d in sorted({d for d, _ in given})]")),
    "R26B": ("R262032b", (DE, 'value["shortfall"]:', "False:")),
    "R27B": ("R27b", (DE, "due=due, flows=flows", "due=old_due, flows=flows")),
    "R28B": ("R28carrya",
        (DE, 'cash.append(cash_path_exact(opening=exact(view["free_cash"], "free_cash"), '
             'original=value["original"], amount=amount,\n'
             "                                    due=due, flows=flows, today=today, "
             'origin=date.fromisoformat(view["origin"]))',
         'first = exact(view["free_cash"], "free_cash")\n'
         '        fixed = dict(original=value["original"], amount=amount, due=due, flows=flows, today=today,\n'
         '                     origin=date.fromisoformat(view["origin"]))\n'
         "        whole = cash_path_exact(opening=first, **fixed)\n"
         '        apart = [cash_path_exact(opening=2 * first - y["opening"], **fixed)["years"][i] for i, y in '
         'enumerate(whole["years"])]\n'
         '        cash.append({**whole, "years": apart, "first_negative": today if any(n[3] < 0 for y in '
         'apart for n in y["nodes"]) else None}')),
    "R29B": ("R2912032a", (DE, 'original=value["original"]', 'original=value["original"][:2]')),
    "R30B": ("R30D00a",
        (DE, "cash.append(cash_path_exact(",
         'if s["name"] == "base":\n            cash.append(cash_path_exact(')),
    "R31B": ("R312032a", (DE, "cash.append(cash_path_exact(", "if moved:\n            cash.append(cash_path_exact(")),
    "R32B": ("R32a",
        (PA, '"shares"))})\n',
         '"shares"))})\n        if view["free_cash"] is not None:\n'
         '            texts["debt"] = format(0 - Decimal(view["free_cash"]), "f")\n')),
    "R33A": ("R33b",
        (VA, "[original[0] - moved, original[1] + moved, *original[2:]] if moved else list(original",
         "list(original"),
        (VA, "enumerate(flows, 1))", "enumerate(flows, 1)) + moved * (discount ** 2 - discount)")),
    "R33B": ("R33b", (DE, "shares, moved", "shares")),
    "R34B": ("R34b",
        (DE, "values.append(value",
         'if s["years"] == 2:\n'
         '            more = moved * (1 + s["terminal_growth"]) / (s["discount_rate"] - s["terminal_growth"])\n'
         '            now = more / (1 + s["discount_rate"]) ** 2\n'
         '            ev, eq = value["enterprise_value"] + now, value["equity_value"] + now\n'
         '            value.update(terminal=value["terminal"] + more, pv_terminal=value["pv_terminal"] + now, '
         "enterprise_value=ev, equity_value=eq,\n"
         "                         value_per_share=max(Fraction(0), eq) / shares, "
         'pv_terminal_fraction=(value["pv_terminal"] + now) / ev)\n'
         "        values.append(value")),
    "R35B": ("R35b",
        (DE, 'v["enterprise_value"]', 'v["equity_value"]'),
        (DE, 'v["pv_terminal_fraction"]', '(v["pv_terminal_fraction"] or 0)')),
    "R36B": ("R36b",
        (DE, 'v["pv_terminal_fraction"] > EXACT_MAX_TERMINAL for v in values',
         'dcf_exact(base_fcff, s["growth"], s["years"], s["discount_rate"], s["terminal_growth"], debt,\n'
         '                     shares)["pv_terminal_fraction"] > EXACT_MAX_TERMINAL for s in scenarios')),
    "R37A.act": ("R37cell0b",
        (PA, 'shown, result["reduction"], result["right"], [card[k] for k in (\n'
             '            "action", "reasons", "risk_gate", "valid_until", "proposed_quantity", '
             '"simulated_daily_eligible_quantity")]',
         'card["action"], card["proposed_quantity"]')),
    "R37B": ("R370a", (PA, "self._evaluate(inputs, name, terms, None)", "self.base")),
    "R38B": ("R38u0a",
        (DE, "expectation_surface_exact(price",
         "[c for s in scenarios for c in expectation_surface_exact(price"),
        (DE, 'discount_rates=[s["discount_rate"] for s in scenarios],\n'
             '                                        terminal_growths=[s["terminal_growth"] for s in scenarios])',
         'discount_rates=[s["discount_rate"]], terminal_growths=[s["terminal_growth"]])]')),
    "R39B": ("R39a",
        (VA, "return dcf_exact(base_fcff, growth, years, discount_rate, terminal_growth, net_debt, shares, "
             'moved)["value_per_share"]',
         "out = dcf_exact(base_fcff, growth, years, discount_rate, terminal_growth, net_debt, shares, moved)\n"
         '        if out["enterprise_value"] <= 0:\n            raise ValueError("enterprise value")\n'
         '        return out["value_per_share"]')),
    "R40B": ("R40flipb", (DE, "moved=moved,", "moved=Fraction(0),")),
    "R41B": ("R412032a",
        (PA, '"FRAME_DIVERGENCE"\n',
         '"FRAME_DIVERGENCE"\n'
         '            elif any(c["status"] == "OUTSIDE_SEARCH_RANGE" for c in card.get("implied_expectations") or []):\n'
         '                self.error = "Q06_BLOCKED"\n')),
    "R42B": ("R33b",
        (DE, "per_share) *",
         'dcf_exact(base_fcff, s["growth"], s["years"], s["discount_rate"], s["terminal_growth"], debt, '
         'shares)["value_per_share"] for s in scenarios) *')),
    "R43B": ("R43b", (DE, 'ceiling, "gap": gap', 'ceiling, "gap": gap + cost')),
    "R44A": ("R44wma", (DE, "math.floor(max(Fraction(0", "round(max(Fraction(0")),
    "R44B": ("R44unita", (DE, "bounds)) / (price", "b for i, b in enumerate(bounds) if i != 0)) / (price")),
    "R44B.wm": ("R44wma", (DE, "bounds)) / (price", "b for i, b in enumerate(bounds) if i != 1)) / (price")),
    "R44B.ws": ("R44wsa", (DE, "bounds)) / (price", "b for i, b in enumerate(bounds) if i != 2)) / (price")),
    "R44B.cash": ("R44casha", (DE, "bounds)) / (price", "b for i, b in enumerate(bounds) if i != 3)) / (price")),
    "R44B.adv": ("R44adva", (DE, "bounds)) / (price", "b for i, b in enumerate(bounds) if i != 4)) / (price")),
    "R45B": ("R45b",
        (DE, "first, eligible",
         'if value is not None and price <= value["ceiling"] and value["gap"] >= value["buy_gap"] and '
         "buy_quantity > 0:\n"
         '        action, reasons, right, proposed, risk = "BUY", '
         '["PRICE_THESIS_AND_PORTFOLIO_CONDITIONS_MET"], "BUY", buy_quantity, "PASS"\n'
         "    first, eligible")),
    "R46B": ("R46ATb",
        (SL, '(_state_shape(moved) and all(moved[k] == v for k, v in identity.items()) and decision_at == row["at"]\n'
             '                     and moved["state_ref"] == moved["head"]',
         "_state_shape(moved"),
        (SL, "and all(state[k] == v for k, v in expected.items()) else", "else")),
    "R47B": ("R47b",
        (SL, '"revision_id": gate["binding"]["revision_id"]',
         '"quantity": schedule["state"]["balances"]["S"], "revision_id": gate["binding"]["revision_id"]')),
    "R48A": ("R48Pa", (SL, '- m["P"] + exposure', "+ exposure")),
    "R48B": ("R48NAVb",
        (SL, 'if canon([moved["balances"], moved["fills"]]) != canon([state["balances"], state["fills"]]):\n'
             '            raise Refusal("STATE_MISMATCH")',
         'state = {**state, "balances": moved["balances"], "fills": moved["fills"]}'),
        (SL, 'or m["NAV"] != m["C"] + m["R"] - m["P"] + exposure', ""),
        (SL, '("nav", m["NAV"]), ', "")),
    "R49B": ("R49b",
        (SL, "if problem:\n", 'if problem and problem != "Q07_INPUT_INVALID":\n'),
        (SL, '"revision_id": gate["binding"]["revision_id"]',
         '"quantity": portfolio["quantity"] // 100 * 100, "revision_id": gate["binding"]["revision_id"]')),
    "R50A": ("R50b",
        (SL, '{_money(schedule["state"]["market"]["mark_price"]), '
             '_money(locked["state"]["market"]["mark_price"])} != {Fraction(price)}',
         "False")),
    "R50B": ("R50b",
        (SL, 'declaration["price"]["value"]', 'locked["state"]["market"]["mark_price"]'),
        (SL, '{_money(schedule["state"]["market"]["mark_price"]), '
             '_money(locked["state"]["market"]["mark_price"])} != {Fraction(price)}',
         "False")),
    "R51B": ("R51b", (DE, "quantity > raw", 'quantity > raw and c != "POSITION"')),
    "R52B": ("R52b", (DE, "quantity > raw", 'quantity > raw and c != "SECTOR"')),
    "R53B": ("R53b", (DE, "case[SCHEDULE_KEY]", '{**case[SCHEDULE_KEY], "refuted": False}')),
    "R54B": ("R54a", (PA, 'reduction["grounds"][0]["cap"]', 'reduction["grounds"][0]["raw_cap"]')),
    "R55A": ("R55a", (DE, '(g["cap"], CAUSES.index(g["cause"]))', "0")),
    "R55B": ("R55a", (DE, 'grounds, "N"', 'grounds[:1], "N"')),
    "R56B": ("R56a", (DE, 'grounds, "N"', 'grounds[::-1], "N"')),
    "R57B": ("R57Sa", (PA, 'reduction["N"]', 'min(reduction["N"], state["balances"]["S"])')),
    "R58B": ("R58a",
        (PA, 'reduction, "execution_available"',
         '{**reduction, "grounds": reduction["grounds"][:1]}, "execution_available"')),
    "R59A": ("R59b", (DE, '<= value["hold_gap"]', '< value["hold_gap"]')),
    "R59B": ("R59b", (DE, '<= value["hold_gap"]', '+ cost <= value["hold_gap"]')),
    "R60B": ("R64a", (PA, 'reduction["V"]', 'reduction["V"] and card["simulated_daily_eligible_quantity"]')),
    "R61B": ("R61b", (DE, 'right == "VOLUNTARY"', "quantity and value_exit")),
    "R62B": ("R62AR1b", (DE, "grounds:\n   ", 'grounds and not view["error"]:\n   ')),
    "R63B": ("R312032nb", (DE, "grounds:\n   ", 'grounds and not (value and value["shortfall"]):\n   ')),
    "R64B": ("R64Ma", (PA, "stop is None and q07", "q07")),
    "R65B": ("R65Mb", (DE, "grounds:\n   ", "grounds and not uncertain:\n   ")),
    "R66A": ("R66b",
        (SL, 'self.store.namespace != "SYNTHETIC" or not synthetic_id(entity) or template.get("synthetic") is not True',
         "False")),
    "R66B": ("R66b", (SL, 'status, "reason"', 'QUALIFIED if code == "SYNTHETIC_ONLY" else status, "reason"')),
    "R67B": ("R67b",
        (SL, '        if certified["used"]:\n            raise Refusal("DECISION_ALREADY_ISSUED")\n', ""),
        (PA, '{"decision_id": row["decision_id"]',
         '{"decision_id": row["decision_id"] + ("R" if self.schedule["used"] else "")')),
    "R68B": ("R689a", (PA, 'dict(row["info"])', '{k: type(v)() for k, v in row["info"].items()}')),
    "R69B": ("R69b", (PA, "  card, case, result = self._evaluate(self.inputs, *self.readings[0], self.error)", "  pass")),
    "R70A": ("L70.5567", (DE, "price <= entry_ceiling and valuation_gap", "valuation_gap")),
    "R70B": ("L70.5566",
        (PA, "self.template, entity, derived, market",
         'self.template, entity, derived, Market(**{**asdict(market), "price": market.price - 1})')),
    "R71A": ("S77.D",
        (SL, 'canon({"declaration"', 'json.dumps({"declaration"'),
        (SL, "scope})\n    ", "scope}, default=_default)\n    ")),
    "R71B": ("S77.D", (SL, '{"declaration": declaration, "mapping"', '{"mapping"')),
    "R72A": ("L72.1", (SL, 'report.get("complete_declared_window") is not True', "False")),
    "R72B": ("D11_01b",
        (SL, '"MARKET_GATE_BLOCKED")        # không gọi evaluator, không khóa V3\n        else',
         '"MARKET_GATE_BLOCKED")\n            d, p = declaration, declaration["portfolio"]\n'
         '            market = Market(d["period"], p["available_at"], float(d["price"]["value"]), '
         'float(d["adv_value"]["value"]), float(p["nav"]),\n'
         '                            float(p["cash"]), p["quantity"], float(p["sector_value"]), p["tradable"])\n'
         "        if True")),
    "R73A": ("L.3.P1.000", (SL, 'not v3rec["qualified"]', "False")),
    "R73B": ("S77.OK", (SL, "fy=tuple(fy)", 'fy=("2025-01-01", "2025-12-31")')),
    "R74A": ("S77.B",
        (SL, "log=False, **extra", "log=True, **extra"),
        (SL, "        if v3rec is not None:\n            self.v3_log.append(v3rec)\n", "")),
    "R74B": ("S77.B", (SL, "k5_bundle), ", '{k: v for k, v in k5_bundle.items() if k != "catalog_versions"}), ')),
    "R75A": ("S77.H", (HY, 'None:\n            raise ValueError("unknown hypothesis")\n        if', "not None and")),
    "R75B": ("S77.H", (SL, 'rec["status"] == QUALIFIED', "False")),
    "R76A": ("L76.1", (HY, 'None:\n            issues.append(f"FALSIFIER_UNTYPED:{f.id}")\n        elif', "not None and")),
    "R76B": ("L76.1", (PA, '["HYPOTHESIS_DEPENDENCY:" + i for i in issues]', "[]")),
    "R77A": ("S77.OK",
        (SL, "if v3rec is not None:\n            self.v3_log.append(v3rec)\n        self.slice_log.append(rec",
         "self.slice_log.append(rec)\n        if v3rec is not None:\n            self.v3_log.append(v3rec")),
    "R77B": ("S77.OK", (SL, "        if v3rec is not None:\n            self.v3_log.append(v3rec)\n", "")),
    "R78A": ("L78.0", (PA, "log:\n       ", "True:\n       ")),
    "R78B": ("L78.0", (PA, "log=False, **extra", "**extra")),
    "R79A": ("L79.v3.entry2",
        (PA, '        if chain_of(self.entries) != self.chain:\n            return "RETAINED_LOG_INCONSISTENT"\n',
         "")),
    "R79B": ("L79.v3.short", (SL, '"lock_sha256"), slice_pin', '"lock_sha256")'), (SL, "retained_pin=v3_pin", "retained_pin=None")),
    "R80A": ("L80.2", (SL, 'None or v3_record.get("lock_sha256") != v3s.get("lock_sha256")', "None")),
    "R80B": ("L80.2", (SL, "e in effects.values()", 'k, e in effects.items() if k != "v3_binding"')),
    "R81A": ("L81.G.GA",
        (SL, 'ADAPTER_VERSION\n                             and slice_record.get("adapter_sha256") == adapter_sha256()',
         "ADAPTER_VERSION")),
    "R81B": ("L81.G.GA", (SL, "e in effects.values()", 'k, e in effects.items() if k != "adapter_code"')),
    "R82A": ("S82.facts.1", (PA, 'record.get("module_pins") != module_pins()', "False")),
    "R82B": ("S82.facts.1",
        (PA, 'record.get("module_pins") != module_pins(',
         'any("q0607" in k and v != module_pins()[k] for k, v in record.get("module_pins").items()')),
    "R83A": ("S83.D.1", (PM, '= record.get("decision_cut")', '= cut_at(store, record["decided_at"])[0]')),
    "R83B": ("S83.P.1", (PA, "self.template, snapshot", "self.template, self.store")),
    "R84A": ("S83.P.1",
        (PM, '(snapshot, None) if sha(_cut(snapshot, cut["at"])) == cut["view_sha256"] else (None, "SNAPSHOT")',
         "snapshot, None")),
    "R84B": ("S84.H.1",
        (PM, "history[1] is not None and (read_history()[0] != history[0] if schedule else read_history() != history)",
         "False")),
    "R85A": ("L85.review.-1", (PM, '    if ts(at) < ts(decided):\n        return "REVIEW_BEFORE_DECISION", None\n', "")),
    "R85B": ("L85.review.-1", (PM, "replay_desk, review_at)", "replay_desk, max(review_at, decided, key=ts))")),
    "R86A": ("L86.B0.G",
        (Q8, 'card.get("trace", {}).get("code_pins") != code_pins(',
         'len(card["trace"]["code_pins"]) != len(code_pins()'),
        (QX, 'trace.get("code_pins") != running', 'len(trace["code_pins"]) != len(running)')),
    "R86B": ("L86.B0.G", (Q8, "!= code_pins()", '!= card["trace"]["code_pins"]'), (QX, "code_pins()\n", 'trace.get("code_pins")\n')),
    "X1B": ("V2CashHoldb", (DE, 'value["shortfall"]:', 'value["shortfall"] and quantity and price <= value["ceiling"]:')),
    "X2B": ("V2UncertainHoldb",
        (DE, 'status != "VALID" and not (view["refuted"] and status == "INVALID")',
         'bool(quantity and value and price <= value["ceiling"]) and status != "VALID"'),
        (DE, "3. Chọn đúng một quyền.", "3.")),
    "X3B": ("V2DebtFlatBuyb",
        (PA, "borrowing, fy[1]",
         'borrowing if schedule["state"]["balances"]["Q"] else {**borrowing, "events": []}, fy[1]')),
    "X4B": ("V2ProofFlatBuyb",
        (PA, 'body["status"] != "LIVE" or coverage.replaced(name',
         '(body["status"] != "LIVE" and coverage.held > 0) or coverage.replaced(name'),
        (PA, "self.known =", 'self.held = schedule["state"]["balances"]["Q"]\n        self.known =')),
    "X5B": ("V2Gap15Below", (DE, 'ceiling, "gap": gap', 'ceiling, "gap": Fraction(round(gap * 1000), 1000)')),
    "X6B": ("V2Gap05Above", (DE, 'ceiling, "gap": gap', 'ceiling, "gap": Fraction(round(gap * 1000), 1000)')),
    "X7B": ("R63b",
        (DE, "shortfall\n                                                   else stop or first))",
         "shortfall else stop or first))\n                   if right is None else stop or first")),
    "X8B": ("R53ZeroCash", (PA, 'result.get("reason"', '"THESIS_INVALIDATED" if self.read["refuted"] else result.get("reason"')),
    "X8B.cap0": ("R53b", (DE, "quantity > raw", 'quantity > raw or c == "THESIS_INVALIDATED"')),
    "D01_01B": ("D01_01a",
        (SL, "self._read_state(identity, moved) if queryable and self.state_reader is not None",
         '{"state": moved, "used": context["used"]} if queryable')),
    "D01_02B": ("D01_02a", (SL, "*identity.values(", '*(v for k, v in identity.items() if k != "price_ref"')),
    "D02_01B": ("D02_01b", (SL, 'self._issue_key(row["decision_id"]) in self._issued', "False")),
    "D02_02B": ("D02_02b", (SL, '"q07") is not None', '"q07") is not None and v3rec["qualified"]')),
    "D02_03B": ("D02_03b", (SL, '"q07") is not None', '"q07") is not None and v3rec["card"]["proposed_quantity"] > 0')),
    "D02_04B": ("D02_04b", (SL, 'self._issue_key(row["decision_id"]) in self._issued', "self.slice_log.entries")),
    "D03_01B": ("D03_01b", (SL, 'None if same else "REGISTRATION_INVALID"', "None")),
    "D03_02B": ("D03_02b",
        (SL, "return self._refused(str(refusal",
         'if str(refusal) != "MODE_MISMATCH":\n                    return self._refused(str(refusal')),
    "D03_03B": ("D03_03b",
        (SL, "not None or (self._profile",
         'None and self._profile is not None and self._profile["mode"] == SCHEDULE_MODE:\n'
         '            p, row = self._profile, next(r for r in self._profile["decisions"] if r["at"] == decision_at)\n'
         '            answer = self.state_reader(p["history_id"], p["branch_id"], row["decision_id"], '
         'row["at"], row["price_ref"], None, None)\n'
         '            context = {"profile_sha256": self._profile_sha256, "requested_mode": SCHEDULE_MODE, '
         '"history_id": p["history_id"],\n'
         '                       "branch_id": p["branch_id"], "decision_id": row["decision_id"], "evidence": '
         "{}, **answer}\n"
         "        if context is not None or (self._profile")),
    "D04_01B": ("D04_01b", (PA, 'self.row["intent_expires_at"]', 'self.row["at"]')),
    "D04_02B": ("D04_02b",
        (PA, 'right, stop = result.get("right"),',
         'right = result.get("right")\n        stop = None if right == "VOLUNTARY" else'),
        (PA, "(assessment or", 'None if (assessment or {}).get("right") == "VOLUNTARY" else (assessment or')),
    "D04_03B": ("D04_03b", (DE, 'right in ("BUY", "VOLUNTARY"', 'action in ("BUY", "REDUCE"')),
    "D04_04B": ("D04_04b", (DE, "> valid_until", "> until")),
    "D04_05B": ("D04_05b", (DE, "stop if outlives else error", "error")),
    "D05_01B": ("D05_01b", (DE, '!= "VALID" and not (view["refuted"] and status == "INVALID")', '== "UNCERTAIN"')),
    "D05_02B": ("D05_02b", (DE, "or uncertain", 'or status == "UNCERTAIN"')),
    "D05_03B": ("D05_03b", (DE, "grounds:\n   ", "grounds and not uncertain:\n   ")),
    "D05_04B": ("D05_04b", (PA, 'self.read["refuted"]', "False")),
    "D06_P1B": ("D06_P1b", (SL, '"v3_postmortem": v3pm', '"v3_postmortem": v3pm if qualified else None')),
    "D06_P2B": ("D06_P2b", (PA, "decision_snapshot(record, self.store)", 'cut_at(self.store, record["decided_at"])[1], None')),
    "D06_P3B": ("D06_P3b", (PM, "[read_cut(s, review_cut", "[(s, None")),
    "D07_P1B": ("D07_P1a", (PM, "decision, reviews[0][0]", 'cut_at(store, record["decided_at"])[1], reviews[0][0]')),
    "D07_P2B": ("D07_P2a", (PM, "head.times.available_at", "head.times.recorded_at")),
    "D07_P3B": ("D07_P3b", (SL, 'v3pm["labels"]', '(v3pm["labels"] if qualified else [])')),
    "D09_01B": ("D09_01b",
        (PA, "opened = {name",
         'role = {k: v for k, v in role.items() if ts(v["body"]["known_at"]) <= ts(at)}\n        opened = {name')),
    "D10_01B": ("D10_01b", (SL, "B4_LOT_SHARES)", 'p["policy"]["lot_size"])')),
    "D10_02B": ("D10_02b",
        (SL, "error, locked = _profile_error(profile",
         'lot = profile["policy"]["lot_size"]\n'
         '            error, locked = _profile_error({**profile, "policy": {**profile["policy"], "lot_size": '
         "lot or 100}}")),
    "D10_03B": ("D10_03b",
        (SL, "error, locked = _profile_error(profile",
         'lot = profile["policy"]["lot_size"]\n'
         '            error, locked = _profile_error({**profile, "policy": {**profile["policy"], "lot_size": '
         "100 if lot is True else lot}}")),
    "D10_04B": ("D10_04b",
        (SL, "error, locked = _profile_error(profile",
         'lot = profile["policy"]["lot_size"]\n'
         '            error, locked = _profile_error({**profile, "policy": {**profile["policy"], "lot_size": int(lot)}}')),
    "D11_01B": ("D11_01b",
        (SL, "reasons += codes\n                if", "codes = []\n                if"),
        (SL, "float(adv_v)", 'float(adv["value"])')),
    "D11_02B": ("D11_02a", (DE, "adv * participation]", "Fraction(float(adv) * float(participation))]")),
    "D12_01B": ("D12_01b",
        (DE, "minimum=lo, maximum=hi) for k, (lo",
         "minimum=None if row is rows[0] else lo, maximum=None if row is rows[0] else hi) for k, (lo")),
    "D12_02B": ("D12_02b",
        (DE, "minimum=lo, maximum=hi) for k, (lo",
         "minimum=None if row is rows[1] else lo, maximum=None if row is rows[1] else hi) for k, (lo")),
    "D12_03B": ("D12_03b",
        (DE, "minimum=lo, maximum=hi) for k, (lo",
         "minimum=None if row is rows[-1] else lo, maximum=None if row is rows[-1] else hi) for k, (lo")),
    "D12_04B": ("D12_04b", (DE, "         return", "         if row is rows[0]:\n                continue\n            return")),
    "D12_05B": ("D12_05b",
        (DE, "minimum=lo, maximum=hi) for k, (lo",
         "minimum=None if row is rows[1] else lo, maximum=None if row is rows[1] else hi) for k, (lo")),
    "D12_06B": ("D12_06b",
        (DE, "row[k], k, minimum=lo",
         '"0" if k == "terminal_growth" and row is rows[-1] else row[k], k, minimum=lo')),
    "D12_07B": ("D12_07b",
        (PA, '"shares"))})\n',
         '"shares"))})\n'
         '        texts["shares"] = str(source["quantity"]) if texts["shares"] == "0" else texts["shares"]\n')),
    "D12_08B": ("D12_08b",
        (DE, 'row["years"], **values})\n',
         'row["years"], **values})\n'
         '        if values["discount_rate"] - values["terminal_growth"] < EXACT_MIN_SPREAD:\n            break\n')),
    "T07": ("RIENG.R07", (PA, "or not steps <= set(hypothesis.mechanism_steps)", "")),
    "T47Q": ("RIENG.Q", (SL, 'b["Q"] != b["Qs"] + b["Qb"] - b["Qd"] or b["S"]', 'b["S"]')),
    "T47S": ("RIENG.S", (SL, 'b["Qd"] or b["S"] != b["Qs"] - b["Qd"]', 'b["Qd"]')),
    "T47Qb": ("RIENG.Qb", (SL, '(b["Qb"], b["Qd"]) != (open_qty["BUY"], open_qty["SELL"])', 'b["Qd"] != open_qty["SELL"]')),
    "T47Qd": ("RIENG.Qd", (SL, '(b["Qb"], b["Qd"]) != (open_qty["BUY"], open_qty["SELL"])', 'b["Qb"] != open_qty["BUY"]')),
    "T48P": ("RIENG.P", (SL, '(m["P"], m["R"]) != (open_vnd["BUY"], open_vnd["SELL"])', 'm["R"] != open_vnd["SELL"]')),
    "T48R": ("RIENG.R", (SL, '(m["P"], m["R"]) != (open_vnd["BUY"], open_vnd["SELL"])', 'm["P"] != open_vnd["BUY"]')),
    "T48cash": ("RIENG.cash", (SL, ' or m["cash_available"] != m["C"] - m["P"] - m["J"]', "")),
    "T48NAV": ("RIENG.NAV", (SL, 'or m["NAV"] != m["C"] + m["R"] - m["P"] + exposure', "")),
    "T47st": ("RIENG.fill", (SL, ' or f["status"] != "OPEN"', "")),
    "T47id": ("RIENG.id", (SL, '            or len({f["fill_id"] for f in fills}) != len(fills)\n', "")),
    "T9debt": ("RIENG.P9.debt", (PA, '    _refuse(not borrowing["complete"], "DEBT_MISMATCH")\n', "")),
    "T9order": ("RIENG.P9.loan",
        (PA, '    _refuse(not borrowing["complete"], "DEBT_MISMATCH")\n', ""),
        (PA, "loans = {}\n ", '_refuse(not borrowing["complete"], "DEBT_MISMATCH")\n    loans = {}\n ')),
    "T9cash": ("RIENG.P9.cash", (PA, ' or not free_cash["complete"]', "")),
    "T9flow": ("RIENG.P9.flow", (PA, 'or not flows["complete"] or', "or")),
    "T9role": ("RIENG.P9.N", (PA, 'borrowing["complete"], "DEBT_MISMATCH"', 'borrowing["complete"], "CERTIFICATE_MISSING"')),
    "T8null": ("RIENG.P8.trade", (PA, '"NEEDS_REVIEW":', '"NEEDS_REVIEW" and (right or record["qualified"]):')),
    "T8lot": ("RIENG.P8.lot", (DE, "or not buy_quantity else", "else")),
    "T8again": ("RIENG.P8.again", (SL, 'v3rec.get("q07"', 'rec["status"] == QUALIFIED and v3rec.get("q07"')),
    "T10gap": ("RIENG.P10.N", (PA, "self.gap, self.unknown = True, seq", "pass")),
    "T10pos": ("RIENG.P10.G_rut", (PA, "self.gap, self.unknown = True, seq", "self.gap = True")),
    "T10time": ("RIENG.P10.ky_truoc",
        (PA, "digest == self._earlier(terms, ids[order - 1], known_at, size",
         '_not_after(known_at, self.profile["decisions"][order - 1]["at"]')),
    "T10event": ("RIENG.P10.G_co_event",
        (PA, "not (order and", "digest not in [e.artifact_sha256 for e in store.events] and not (order and")),
    "T10old": ("RIENG.P10.rut_than", (PA, " or coverage.replaced(name, body)", "")),
    "T10oldread": ("RIENG.P10.doc_cu",
        (PA, "coverage.replaced(name, body",
         '(name in ("terms", *GROUPS) and coverage.replaced(name, body)')),
    "T10unread": ("RIENG.P10.doc_than", (PA, " or coverage.unread(wanted)", "")),
    "T10readlive": ("RIENG.P10.doc_rut", (PA, '*wanted} and body["status"] == "LIVE"', "*wanted}")),
    "T10spare": ("RIENG.P10.mang_o", (PA, "any(b is None or sha(b) not in seen for b in spare)", "False")),
    "T10list": ("RIENG.P10.mang_null",
        (PA, "else others if type(others) is list else [None]", "or type(others) is not list else others")),
    "T10where": ("RIENG.P10.G_than", (PA, "coverage.refuted(", 'evidence.get("refutation_fact") is not None and coverage.refuted(')),
    "T10broken": ("RIENG.P10.G_hong_sau",
        (PA, "self.linked(body, name, [bound]) and (name", "(name"),
        (PA, "self._claim(body) < 0",
         'self._claim(body) < 0 and self.linked(body, body["id"], [r["entry"]["binding"] for r in self.known])')),
    "T10skip": ("RIENG.P10.hong_la", (PA, "name in self.current or digest not in handed", "False")),
    "T10skipnew": ("RIENG.P10.G_giao_ban_xau", (PA, "name in self.current or digest", "digest")),
    "T10skipold": ("RIENG.P10.hong_la", (PA, "self.current or digest not in handed", "self.current")),
    "T10stop": ("RIENG.P10.G_mat_lien_ket", (PA, "elif name in self.current or digest not in handed", "elif True")),
    "T10claim": ("RIENG.P10.G_so_xau",
        (PA, '[bound]) and (name != key or body["status"] != "LIVE" or self._claim(body) is not None)',
         "[bound])"),
        (PA, "self._claim(body", "(self._claim(body) or 0")),
    "T10empty": ("RIENG.P10.G_rut_trong", (PA, 'body["status"] != "LIVE" or self._claim(body', "self._claim(body")),
    "T10key": ("RIENG.P10.G_khoa_xau", (PA, ' if claim["key"] == body["id"] else None', "")),
    "T10last": ("RIENG.P10.terms_khong_rang_buoc", (PA, 'envelope["sha256"]]', 'envelope["sha256"]][-1:]')),
    "T10lastG": ("RIENG.P10.G_khong_rang_buoc",
        (PA, "name, [bound]", 'name, [store.artifact_registry.get(digest, as_of=at)["binding"]]')),
    "T10live": ("RIENG.P10.G_rut_than", (PA, 'and body["status"] == "LIVE" and', "and")),
    "T10torn": ("RIENG.P10.G_hong",
        (PA, "given = [_sealed(e",
         'given = [_sealed({**e, "sha256": sha(e["body"])} if type(e) is dict and "body" in e else e')),
    "T10mine": ("RIENG.P10.nhanh_khac", (PA, "elif all(body[k] == v for k, v in mine.items())", "else")),
    "T01late": ("RIENG.R01.da_ghi",
        (SL, "self.v3_log.entries or self.slice_log.entries or any(self.ledger.locked.values())", "False")),
    "T01q": ("RIENG.R01.da_ghi", (SL, "self.v3_log.entries or self.slice_log.entries or any(", "any(")),
    "T01at": ("RIENG.R01.cung_gio", (SL, "moment <= b4_time(", "moment < b4_time(")),
    "T01none": ("RIENG.R01.sau_gio", (SL, ' or (moment is None or moment <= b4_time(self._profile["locked_at"]))', "")),
    "T01ent": ("RIENG.R01.ma_khac", (SL, 'entity != self._profile["entity"] or (moment', "(moment")),
    "T49px": ("RIENG.gia_0", (SL, '(_money(f["price"]) or 0) > 0', '_money(f["price"]) is not None')),
    "T49qty": ("RIENG.gia_qty", (SL, ' and f["qty"] > 0', "")),
    "T13due": ("RIENG.han_vay_0", (PA, ' or (e["due_at"] is not None and not _instant_ok(e["due_at"]))', "")),
    "T13any": ("RIENG.han_vay_dung", (PA, '(e["due_at"] is not None and not _instant_ok(e["due_at"]))', 'e["due_at"] is not None')),
    "T03year": ("RIENG.nam_1_han", (SL, "_moment(value)\n", "_instant(value)\n")),
    "T71bits": ("RIENG.so_lon", (SL, "kind is int or", "(kind is int and value.bit_length() <= 2048) or")),
    "T71chars": ("RIENG.so_dai_999", (VA, "not EXACT_DECIMAL", "len(value) > 1000 or not EXACT_DECIMAL")),
    "T71read": ("RIENG.so_dai_4400", (VA, "Decimal(value)", "value")),
    "T71show": ("RIENG.so_dai_4400", (VA, 'Decimal(top)) / Fraction(Decimal(bottom or "1")', "text")),
    "T50over": ("RIENG.gio_gia", (SL, "(market_gate if schedule is None else schedule_gate)", "market_gate")),
    "T86json": ("RIENG.R37.A", (PA, 'gate["robustness_spec"]["fields"] = list(', 'gate["robustness_spec"]["fields"] = tuple(')),
}


class G2_ChungTuVaDoChinhXac(unittest.TestCase):
    def test_P10_khong_mien_theo_dau_khi_giao_sai_vai(self):
        """Giữ nguyên tiền tố sổ, chỉ chuyển phong bì v9 sai liên kết qua các vị trí."""
        for base in ("S0", "R59b", "R20b"):
            first = None
            for where in ("other_bodies", "shadow", "refutation_fact", "omitted"):
                with self.subTest(base=base, where=where):
                    fx = copy.deepcopy(g2_fx(base))
                    g2_written(("terms", {"id": "v9", "hypothesis_id": "0" * 64}), hand=True)(fx)
                    g2_sealed(fx["decide_args"]["context"]["evidence"]["other_bodies"][0])
                    w = G2World(fx)
                    self.assertEqual(w.register()["status"], "LOCKED")
                    ev = w.kw["context"]["evidence"]
                    if where != "other_bodies":
                        extra = ev.pop("other_bodies")[0]
                        if where == "shadow":
                            ev["RECEIVABLE_SCHEDULE"]["shadow"] = extra
                        elif where == "refutation_fact":
                            if ev["refutation_fact"]:
                                ev["other_bodies"] = [ev["refutation_fact"]]
                            ev["refutation_fact"] = extra
                    _, v = w.slice.decide(**w.kw)
                    first = first or v["decision_cut"]
                    self.assertEqual(v["decision_cut"], first)
                    self.assertEqual(v["audit"]["reason"], "Q06_BLOCKED")
                    if base == "R20b" and where in ("other_bodies", "refutation_fact"):
                        # Đủ thân để biết bản G chưa bị rút, vẫn phải giảm độc lập.
                        self.assertEqual((v["card"]["action"], v["q07"]["authorized_reduce_qty"]), ("EXIT", 400))
                    else:
                        self.assertEqual((v["route"], v["q07"]), ("STOP", None))
                    self.assertEqual(w.slice.desk.replay_from_record(json.loads(S.canon(v)), w.h)[0], "VERIFIED")

    def test_P10_co_khac_so(self):
        w = G2World(copy.deepcopy(g2_fx("S0")))
        self.assertEqual(w.register()["status"], "LOCKED")
        digest = w.kw["context"]["evidence"]["RECEIVABLE_SCHEDULE"]["terms"]["sha256"]
        row = next(r for r in w.store.artifact_registry._rows if r["entry"]["sha256"] == digest)
        row["entry"]["size"] += 1
        _, v = w.slice.decide(**w.kw)
        self.assertEqual((v["audit"]["reason"], v["route"]), ("Q06_BLOCKED", "STOP"))

    @staticmethod
    def cash_fixture(cfo, cff):
        # B03.20 + B03.30 + B03.40 = 0. Mọi liên kết được dựng lại từ báo cáo mới.
        fx = copy.deepcopy(g2_fx("S0"))
        fx["document"]["B03"].update({"20": cfo, "30": "-1000000", "40": cff})
        g2_role(fx)["free_cash"]["body"]["payload"].update(restricted="10000000", available="0")
        G2_ChungTuVaDoChinhXac.rebind(fx)
        return fx

    @staticmethod
    def rebind(fx):
        ids = {}
        for name, v in zip(fx["fact_ids"], fx["facts"]):
            statement, code = name.split(".")
            value = v["quantity"]["value"] = fx["document"][statement][code]
            v["locator"]["doc_sha256"] = S.jsha(fx["document"])
            if "." in value:
                v["rounding"]["step_exp"] = -len(value.split(".")[1])
            old = fx["fact_ids"][name]
            ids[old] = fx["fact_ids"][name] = g2_fact(v).version_id
        h = fx["hypothesis"]
        h["supporting_fact_ids"] = [ids[k] for k in h["supporting_fact_ids"]]
        hid = fx["profile"]["hypothesis_id"] = g2_hypothesis(h).id
        cash = g2_role(fx)["free_cash"]["body"]["payload"]
        for k in ("b01_id", "b03_id"):
            cash[k] = ids[cash[k]]
        ctx = fx["decide_args"]["context"]
        for env in (*g2_role(fx).values(), ctx["evidence"]["refutation_fact"]):
            if env:
                body = env["body"]
                body.update(hypothesis_id=hid, anchor_id=ids[body["anchor_id"]])
                g2_sealed(env)
        ctx["profile_sha256"] = S.jsha(fx["profile"])

    def test_tien_tung_ngay_doc_lap_voi_do_chinh_xac_ben_goi(self):
        from decimal import localcontext

        for cfo, cff, short in (("51000000", "-50000000", False), ("50999999", "-49999999", True),
                                ("50999999." + "9" * 21, "-49999999." + "9" * 21, True)):
            fx = self.cash_fixture(cfo, cff)
            locks = set()
            for digits in (7, 28, 60):
                w = G2World(copy.deepcopy(fx))
                self.assertEqual(w.register()["status"], "LOCKED")
                with localcontext() as ctx:
                    ctx.prec = digits
                    _, v = w.slice.decide(**w.kw)
                    self.assertEqual(ctx.prec, digits)
                    ctx.prec = 60 if digits < 60 else 7
                    self.assertEqual(w.slice.desk.replay_from_record(v, w.h)[0], "VERIFIED")
                locks.add(v["lock_sha256"])
                self.assertEqual(v["q06_gate"]["status"], "PASS")
                if short:
                    self.assertEqual(v["audit"]["frames"][0]["liquidity"][0]["first_negative"], "2031-01-08")
                    self.assertEqual((v["audit"]["reason"], v["route"], v["q07"]), ("CASH_SHORTFALL", "STOP", None))
                else:
                    self.assertEqual((v["card"]["action"], v["card"]["proposed_quantity"]), ("BUY", 600))
            self.assertEqual(len(locks), 1)


    def test_basis_invalid_phai_xet_cach_doc_con_song(self):
        for flip in (False, True):
            fx = copy.deepcopy(g2_fx("R33b"))
            doc = fx["document"]["B03"]
            doc.update({"20": "40000000", "30": "-50000000", "40": "10000000"})
            if flip:
                doc["30"], doc["40"] = doc["40"], doc["30"]
            fx.setdefault("exercise", {})["line_item_unverified"] = ["B03.30"]
            fx["profile"]["policy"]["max_position_weight"] = "0.03"
            fx["hypothesis"]["supporting_fact_ids"] = [fx["fact_ids"]["B01.110"]]
            self.rebind(fx)
            w = G2World(fx)
            self.assertEqual(w.register()["status"], "LOCKED")
            before = g2_books(w.slice)
            rec, v = w.slice.decide(**w.kw)
            self.assertEqual(g2_delta(before, g2_books(w.slice)), [1, 1, 0])
            self.assertEqual((rec["status"], v["intent"], v["qualified"]), ("NOT_QUALIFIED", "NEEDS_REVIEW", False))
            self.assertEqual((v["audit"]["reason"], v["audit"]["frames"], v["eligible_quantity"]), ("Q06_BLOCKED", [], 0))
            self.assertEqual((v["route"], v["q07"]["authorized_reduce_qty"]), ("Q12", 300))
            self.assertFalse(any("ROBUST_WITHIN" in note for note in v["q06_gate"]["notes"]))
            self.assertEqual(w.slice.desk.replay_from_record(v, w.h)[0], "VERIFIED")

    def test_p10_hong_truoc_dat_sau_khong_mien_theo_vi_tri(self):
        for base, positive in (("S0", False), ("R59b", False), ("R20b", True), ("R20b", False)):
            cut = None
            for direct in (0, 1):
                fx = copy.deepcopy(g2_fx(base))
                good = fx["decide_args"]["context"]["evidence"].pop("refutation_fact")
                if positive:
                    good["body"]["payload"]["value"] = "1000000"
                    g2_sealed(good)
                bad = copy.deepcopy(good)
                bad["body"]["known_at"] = good["body"]["known_at"][:11] + "09:04:00+07:00"
                bad["body"]["hypothesis_id"] = "0" * 64
                g2_sealed(bad)
                both = (bad, good)
                fx.setdefault("exercise", {})["ledger_rows"] = [e["body"] for e in both]
                w = G2World(fx)
                self.assertEqual(w.register()["status"], "LOCKED")
                w.kw["context"]["evidence"].update(refutation_fact=both[direct], other_bodies=[both[1 - direct]])
                before = g2_books(w.slice)
                _, v = w.slice.decide(**w.kw)
                cut = cut or v["decision_cut"]
                self.assertEqual(v["decision_cut"], cut)
                self.assertEqual((v["audit"]["reason"], v["q06_gate"]["status"]), ("Q06_BLOCKED", "BLOCKED"))
                self.assertEqual(g2_delta(before, g2_books(w.slice)), [1, 1, 0])
                if base == "R20b" and not positive:
                    self.assertEqual((v["card"]["action"], v["q07"]["authorized_reduce_qty"]), ("EXIT", 400))
                else:
                    self.assertEqual((v["route"], v["q07"]), ("STOP", None))
                self.assertEqual(w.slice.desk.replay_from_record(v, w.h)[0], "VERIFIED")

    def test_cong_va_hau_kiem_khong_phu_thuoc_prec(self):
        from decimal import localcontext

        fx = copy.deepcopy(g2_fx("R33b"))
        fx["declaration_args"]["portfolio_kw"].update(cash="96000060", nav="102600060")
        fx["decide_args"]["context"]["state"]["balances"].update(C="96000060", cash_available="96000060", NAV="102600060")
        g2_profile(lambda p: p["policy"].update(max_position_weight="0.03"))(fx)
        locks = set()
        for digits in (7, 28, 60):
            w = G2World(fx)
            with localcontext() as ctx:
                ctx.prec = digits
                r = G2Review(w, "2031-01-09T09:05:00+07:00").decide().seal()
                self.assertEqual(ctx.prec, digits)
                self.assertEqual((r.v3["intent"], r.v3["q07"]["authorized_reduce_qty"]), ("REDUCE", 300))
                locks.add(r.v3["lock_sha256"])
                ctx.prec = 7 if digits > 7 else 60
                r.run()
                self.assertEqual(r.pm["slice_authenticity"]["market_gate_replay"], "VERIFIED")
                self.assertEqual(ctx.prec, 7 if digits > 7 else 60)
        self.assertEqual(len(locks), 1)

    def test_hau_kiem_chi_lam_tron_hien_thi_loi_suat(self):
        # Kiểm trực tiếp V3. Các giá sát ngưỡng không phải đầu vào giá qua K5.
        from decimal import Inexact, Rounded, ROUND_DOWN, localcontext
        from decision_support.q0607.postmortem import postmortem

        w = G2World(g2_fx("S0"))
        r = G2Review(w, "2034-02-01T10:00:00+07:00").decide().seal()
        spec = r.v3["outcome_spec"]
        self.assertEqual((spec["entry_price"], spec["round_trip_cost"]), ("10000", "0.01"))
        end = spec["horizon_end"]
        for price, want in (("10099." + "9" * 48, "-1E-52"), ("10100", "0"),
                            ("10100." + "0" * 47 + "1", "1E-52"), ("12000", "0.19")):
            outcome = dict(exit_price=price, exit_observed_for=end, price_known_at=end, price_evidence="SYNTHETIC_FIXTURE")
            with localcontext() as ctx:
                ctx.prec, ctx.rounding = 2, ROUND_DOWN
                ctx.traps[Inexact] = ctx.traps[Rounded] = True
                pm = postmortem(record=r.v3, hypothesis=w.h, store=w.store, review_at=r.review_at, replay_desk=w.slice.desk,
                                retained_log=w.slice.v3_log, retained_pin=r.pins["v3"], review_cut=r.cut, outcome=outcome)
                self.assertEqual(ctx.prec, 2)
            self.assertEqual(pm["evidence"]["NET_PAPER_RETURN_AFTER_COST"], want)
            self.assertEqual("PNL_NOT_ATTRIBUTABLE" in pm["labels"], want in ("1E-52", "0.19"))
            self.assertEqual(pm["evidence"]["RECORD_AUTHENTICITY"]["replay"], "VERIFIED")

    def test_p10_ky_truoc_phai_dua_vao_terms_hien_hanh(self):
        # Chỉ khác thân giao tại vai terms. Dòng ở 09:05 đứng sau G,
        # không được miễn theo P10.b trừ khi đối chiếu được terms D1.
        for case in ("v9", "absent", "withdrawn", "superseded", "bad_shape", "current"):
            cut = None
            for substitute in (False, True):
                with self.subTest(case=case, substitute=substitute):
                    fx = copy.deepcopy(g2_fx("R20b"))
                    g = fx["decide_args"]["context"]["evidence"]["refutation_fact"]
                    g["body"]["known_at"] = "2031-01-08T09:03:00+07:00"
                    g2_sealed(g)
                    item = dict(id="v9" if case == "v9" else "terms", decision_id="D0",
                                known_at="2031-01-08T09:05:00+07:00",
                                payload=dict(old_due="2032-01-08", effective_due="2032-01-08"))
                    g2_written(("terms", item))(fx)
                    rows = fx["exercise"]["ledger_rows"]
                    old = rows[0]
                    if case == "absent":
                        old["payload"]["amount"] = "50000001"
                    elif case == "superseded":
                        old.update(known_at="2031-01-08T09:04:00+07:00", anchor_id=fx["fact_ids"]["B03.20"])
                    elif case == "withdrawn":
                        old["status"] = "WITHDRAWN"
                    elif case == "bad_shape":
                        old["payload"]["extra"] = False
                    other = {**old, "decision_id": "D1"}
                    if case in ("superseded", "withdrawn", "bad_shape"):
                        rows.append(other)
                    w = G2World(fx)
                    self.assertEqual(w.register()["status"], "LOCKED")
                    if substitute:
                        ev = w.kw["context"]["evidence"]
                        role = ev["RECEIVABLE_SCHEDULE"]
                        ev["other_bodies"] = [role["terms"]]
                        role["terms"] = {"body": other}
                        g2_sealed(role["terms"])
                    before = g2_books(w.slice)
                    _, v = w.slice.decide(**w.kw)
                    cut = cut or v["decision_cut"]
                    self.assertEqual(v["decision_cut"], cut)
                    if case == "current":
                        self.assertEqual((v["card"]["action"], v["q07"]["authorized_reduce_qty"]), ("EXIT", 400))
                    else:
                        self.assertEqual((v["route"], v["q07"], v["qualified"]), ("STOP", None, False))
                        self.assertEqual(g2_delta(before, g2_books(w.slice)), [1, 1, 0])
                    self.assertEqual(w.slice.desk.replay_from_record(json.loads(S.canon(v)), w.h)[0], "VERIFIED")

    def test_gia_mua_tran_giam_va_dinh_chinh_mot_dong(self):
        from decimal import localcontext

        for digits in (7, 28, 60):
            with localcontext() as ctx:
                ctx.prec = digits
                for cid in ("R44unita", "R48nava"):
                    out = g2_fx_case(cid)
                    self.assertEqual((out["card"]["action"], out["q07"]["buy"]), ("BUY", 500))

                fx = copy.deepcopy(g2_fx("R48nava"))
                g2_profile(lambda p: p["policy"].update(max_position_weight="0.001"))(fx)
                r = G2Review(G2World(fx), "2031-01-09T09:05:00+07:00").decide().seal()
                q = r.v3["q07"]
                self.assertEqual((r.v3["route"], r.v3["intent"], q["cap"], q["authorized_reduce_qty"]), ("Q12", "REDUCE", 9, 400))
                ctx.prec = 7 if digits != 7 else 60
                r.run()
                self.assertEqual(r.pm["slice_authenticity"]["market_gate_replay"], "VERIFIED")
                self.assertTrue(r.pm["grading_eligible"])

                ctx.prec = digits
                fx = copy.deepcopy(g2_fx("D07_P1a"))
                fx["exercise"]["document"]["B03"]["20"] = "51000001"
                out = g2_fx_case("D07_P1a", fx)
                self.assertEqual(out["fact_labels"], ["PUBLIC_BUT_NOT_RECORDED_AT_DECISION",
                                                      "FACT_ERROR_KNOWABLE_AT_DECISION", "RESTATED_AFTER_DECISION"])
                self.assertEqual(len(out["fact_refs"]), 2)
                self.assertEqual(ctx.prec, digits)

    def test_tham_so_dinh_gia_va_mua_hong_chan_mua_va_ban_tu_nguyen_nhung_giu_tran_doc_lap(self):
        for cid, action in (("R51b", "REDUCE"), ("R52b", "REDUCE"), ("R20b", "EXIT"),
                            ("S0", "NEEDS_REVIEW"), ("R59b", "NEEDS_REVIEW")):
            mandatory = action in ("REDUCE", "EXIT")
            for field, value in (("max_financial_age_days", 800), ("max_financial_age_days", 2**2048),
                                 ("max_balance_age_days", 371), ("max_balance_age_days", False),
                                 ("target_weight", "1.1")):
                with self.subTest(cid=cid, field=field, value=value):
                    fx = copy.deepcopy(g2_fx(cid))
                    g2_profile(lambda p: p["policy"].update({field: value}))(fx)
                    out = g2_fx_case(cid, fx)
                    self.assertTrue(out["audit"]["reason"].startswith(f"INPUT_REVIEW_REQUIRED: {field}:"))
                    self.assertEqual(out["audit"]["frames"], [])
                    self.assertEqual(out["card"]["action"], action)
                    self.assertEqual(out["route"], "Q12" if mandatory else "STOP")
                    self.assertEqual(out["q07"], g2_data("03_answers.json")[cid]["q07"] if mandatory else None)
        # Tuổi của chính nguồn giá vẫn phải qua bước 1 trước cả khi có trần.
        fx = copy.deepcopy(g2_fx("R51b"))
        g2_profile(lambda p: p["policy"].update(max_market_age_days=11, max_financial_age_days=800))(fx)
        out = g2_fx_case("R51b", fx)
        self.assertTrue(out["audit"]["reason"].startswith("INPUT_REVIEW_REQUIRED: max_market_age_days:"))
        self.assertEqual((out["route"], out["q07"]), ("STOP", None))

    def test_R01_gio_quyet_dinh_khong_doi_duoc_sang_UTC(self):
        w = G2P1()
        w.slice.register_hypothesis(w.h)
        self.assertEqual(w.slice.register_profile(G2_LEGACY)["status"], "LOCKED")
        before = g2_books(w.slice)
        for at in ("0001-01-01T00:00:00+07:00", "9999-12-31T23:59:59-07:00"):
            rec, v3 = w.slice.decide(**w.call(w.h, decision_at=at))
            self.assertEqual((rec["status"], rec["reason"], v3), ("REJECTED", "REGISTRATION_INVALID", None))
            self.assertEqual(g2_delta(before, g2_books(w.slice)), [0, 0, 0])
        self.assertEqual(w.slice.decide(**w.call(w.h))[1]["intent"], "BUY")

    def test_R85_gio_xem_lai_tran_UTC_co_va_khong_co_gia_thoat(self):
        w = G2World(g2_fx("S0"))
        r = G2Review(w, w.args["decision_at"]).decide().seal()
        xb, xm = F.exit_window(4592)
        xd = F.declaration(xm["latest_known"][F.EXIT_SESSIONS[-1]], purpose="EXIT")
        before = g2_books(w.slice)
        for at, why in (("0001-01-01T00:00:00+07:00", "REVIEW_BEFORE_DECISION"),
                        ("9999-12-31T23:59:59-07:00", "REVIEW_HISTORY_MISMATCH")):
            for data in ({}, dict(exit_bundle=xb, exit_declaration=xd)):
                pm = w.slice.postmortem(slice_record=r.rec, v3_record=r.v3, hypothesis=w.h, review_at=at,
                                         retained_k5_bundle=w.kw["k5_bundle"], declaration=w.kw["declaration"], mapping=w.kw["mapping"],
                                         slice_pin=r.pins["slice"], v3_pin=r.pins["v3"], review_cut=r.cut, **data)
                self.assertEqual((pm["review_at"], pm["audit"]["history_status"], pm["grading_eligible"]), (at, why, False))
                self.assertIn("EXIT_PRICE_NOT_BOUND", pm["labels"])
                if data:
                    self.assertEqual(pm["exit_gate"]["status"], "BLOCKED")
                    self.assertEqual(pm["exit_gate"]["reasons"], ["DECISION_TIME_INVALID"])
                else:
                    self.assertIsNone(pm["exit_gate"])
                self.assertEqual(g2_delta(before, g2_books(w.slice)), [0, 0, 0])

    def test_sai_gio_khong_mat_quyen_giam(self):
        for group, field, value in (("borrowing", "at", {}), ("free_cash", "at", None),
                                    ("borrowing", "due_at", "0001-01-01T00:00:00+07:00")):
            fx = copy.deepcopy(g2_fx("R51b"))
            env = g2_role(fx)[group]
            events = env["body"]["payload"]["events"]
            if not events:
                events.extend(copy.deepcopy(g2_role(g2_fx("R130a"))[group]["body"]["payload"]["events"]))
            events[0][field] = value
            g2_sealed(env)
            out = g2_fx_case("R51b", fx)
            self.assertEqual(out["audit"]["reason"], "BRIDGE_WINDOW" if group == "free_cash" else "DEBT_MISMATCH")
            self.assertEqual(out["q07"], g2_data("03_answers.json")["R51b"]["q07"])
            self.assertEqual(out["delta"], [1, 1, 0])


class G2_BanSai(unittest.TestCase):
    """Bộ kiểm phải trượt khi mã sai: mỗi bản sai chạy qua đúng ca phân biệt của nó, trên mã nạp lại trong bộ nhớ."""

    def test_G2_moi_ban_sai_dai_dien_deu_bi_bat(self):
        across = {k: v for k, v in G2_BAN_SAI.items() if v[0].startswith(("S82", "L81", "L86"))}
        plain = sorted((k for k in G2_BAN_SAI if k not in across), key=lambda k: not G2_BAN_SAI[k][0].startswith("L"))
        old = sorted({G2_BAN_SAI[k][0] for k in plain if G2_BAN_SAI[k][0].startswith("L")})
        raw = g2_remote(G2Trees.get("B0"), [("g2_l_raw", (c, g2_inputs()[c]["input"]), {}) for c in old], workers=g2_workers())
        base = dict(zip(old, raw))
        jobs = [("g2_seen", (edits, [cid], {cid: base[cid]} if cid in base else None), {}) for cid, *edits in map(G2_BAN_SAI.get, plain)]
        got = dict(zip(plain, g2_remote(MAIN, jobs, workers=g2_workers())))
        sent = g2_remote(MAIN, [("g2_locked", ("S0",), {})])[0]
        for kind in ("B0", "G"):
            g2_made(kind)

        def reader(key):
            cid, *edits = across[key]
            return {c: e for c, e in (g2_changed_module([cid], sent, edits) if cid.startswith("S82") else g2_across([cid], edits)).items() if e}
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            got.update(zip(across, pool.map(reader, across)))
        self.assertEqual({k: g["worker_error"] for k, g in got.items() if "worker_error" in g}, {})
        self.assertEqual([k for k, g in got.items() if not g], [], "bản sai lọt")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--g2-worker"]:
        g2_worker(*sys.argv[2:4])
    else:
        unittest.main(verbosity=2)
