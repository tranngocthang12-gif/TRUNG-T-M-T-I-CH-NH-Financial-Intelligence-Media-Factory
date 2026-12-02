"""Delta K5 đề xuất (G10/G11/G12 của bản chấm L-09 #161) — test tối thiểu, chạy trong cây main đã áp delta.
Không phải PR riêng. Chạy từ gốc cây: python -m pytest -q k5_delta/test_market_window_k5_delta.py (sau khi chép vào tests/).
"""
import copy
import unittest

from decision_support.market_custody import CHECKPOINT_KIND, seal_catalog_checkpoint
from decision_support.market_evidence import _canonical, sha256
from test_market_window import SESSIONS, CUTOFF, fixture, run, wire, evaluate


def late_claim_world():
    w, ctx, _ = wire(fixture())
    lines = w["raw"].split(b"\n")[:-1]
    p1 = b"".join(l + b"\n" for l in lines[:2])
    r1 = {"receipt_id": "r1", "witness_id": "w", "witnessed_at": "2026-12-01T10:00:00Z", "receipt_ref": "x",
          "log_id": "synthetic-log", "byte_count": len(p1), "prefix_sha256": sha256(p1)}
    r2 = {"receipt_id": "r2", "witness_id": "w", "witnessed_at": "2026-12-01T10:30:00Z", "receipt_ref": "x",
          "log_id": "synthetic-log", "byte_count": len(w["raw"]), "prefix_sha256": sha256(w["raw"])}
    c1 = _canonical({"schema_version": 1, "log_id": "synthetic-log", "receipts": [r1]})
    c2 = _canonical({"schema_version": 1, "log_id": "synthetic-log", "receipts": [r1, r2]})
    cp1 = seal_catalog_checkpoint({"kind": CHECKPOINT_KIND, "log_id": "synthetic-log", "custodian_id": "fixture-custodian",
                                   "observed_at": "2026-12-01T11:00:00Z", "catalog_sha256": sha256(c1), "parent_id": None,
                                   "evidence_ref": "e1"})
    cp2 = seal_catalog_checkpoint({"kind": CHECKPOINT_KIND, "log_id": "synthetic-log", "custodian_id": "fixture-custodian",
                                   "observed_at": CUTOFF, "catalog_sha256": sha256(c2), "parent_id": cp1["checkpoint_id"],
                                   "evidence_ref": "e2"})
    w2 = dict(w, checkpoint_journal_bytes=_canonical(cp1) + b"\n" + _canonical(cp2) + b"\n",
              catalog_versions={sha256(c1): c1, sha256(c2): c2})
    return w2, dict(ctx, retained_tip_id=cp2["checkpoint_id"])


class K5DeltaTests(unittest.TestCase):
    def test_G11_volume_float_so_mu_ADV_chinh_xac(self):
        f = fixture()
        for o in f["observations"]:
            o["volume"] = 1e23
        self.assertEqual(evaluate(f)["conditional_adv_shares"], {"numerator": 10 ** 23, "denominator": 1})

    def test_G11_doi_chung_volume_nguyen(self):
        self.assertEqual(evaluate(fixture())["conditional_adv_shares"], {"numerator": 600, "denominator": 1})

    def test_G10_xung_dot_timestamp_thanh_ly_do_theo_ngay(self):
        f = fixture(); f["observations"][1]["payload_as_of"] = SESSIONS[1] + "T20:00:00Z"
        r = evaluate(f)
        self.assertIn("TIMESTAMP_CONFLICT", r["blocking_by_date"][SESSIONS[1]]["shared"])
        self.assertIsNone(r["conditional_adv_shares"])
        self.assertFalse(r["complete_declared_window"])
        self.assertIsNotNone(r["raw_close_endpoint_ratio_minus_one"])

    def test_G10_xung_dot_o_dau_mut_chan_ratio(self):
        f = fixture(); f["observations"][-1]["payload_as_of"] = SESSIONS[-1] + "T20:00:00Z"
        r = evaluate(f)
        self.assertIn("TIMESTAMP_CONFLICT", r["blocking_by_date"][SESSIONS[-1]]["shared"])
        self.assertIsNone(r["raw_close_endpoint_ratio_minus_one"])

    def test_G12_receipt_duoc_chon_la_late_claim_chan_dai_luong_co_dieu_kien(self):
        w, ctx = late_claim_world()
        r = run(w, ctx)
        self.assertEqual(r["late_claim_receipt_ids"], ["r2"])
        self.assertEqual(r["conditional_blocked_by"], ["SELECTED_RECEIPT_LATE_CLAIM"])
        self.assertIsNone(r["conditional_adv_shares"])
        self.assertIsNone(r["conditional_comparable_close_ratio"])
        self.assertTrue(r["complete_declared_window"])            # đủ khai báo vẫn tách khỏi bằng chứng thời gian
        self.assertIsNotNone(r["raw_close_endpoint_ratio_minus_one"])

    def test_G12_doi_chung_khong_late_claim(self):
        r = evaluate(fixture())
        self.assertEqual(r["conditional_blocked_by"], [])
        self.assertIsNotNone(r["conditional_adv_shares"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
