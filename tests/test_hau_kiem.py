"""V23: dữ liệu tổng hợp; không dùng hồ sơ thật hoặc chấm hiệu quả đầu tư."""
import copy
import hashlib
import json
import pathlib
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from tools.hoso import hau_kiem as hk


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class HauKiemTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.hoso = self.root / "ho_so.md"
        self.ds = self.root / "danh_sach.json"
        self.kq = self.root / "ket_qua.json"
        self.raw = (
            "# Hồ sơ giả\r\n"
            "## Mục 9. Thị trường chung\r\n"
            "| Lãi suất | Nợ vay tăng khi lãi suất không giảm. |\r\n"
            "## Mục 10. Mục khác\r\n"
            "Nội dung khác.\r\n"
            "## Mục 11. Ba giả thuyết\r\n"
            "| H1 | Dòng tiền không thấp hơn lợi nhuận. |\r\n"
            "| H2 | Nợ phải thu giảm. |\r\n"
            "| H0 | Không đủ căn cứ. |\r\n"
            "## Mục 12. Ca tương tự\r\n"
            "Kết thúc.\r\n"
        ).encode("utf-8")
        self.hoso.write_bytes(self.raw)
        self.sha = digest(self.raw)
        self.rows = [
            dict(muc=9, ma="LS", ky="2027Q1", dong_dau=3, dong_cuoi=3,
                 nguyen_van="Nợ vay tăng khi lãi suất không giảm."),
            dict(muc=11, ma="H1", ky="2027Q1", dong_dau=7, dong_cuoi=7,
                 nguyen_van="Dòng tiền không thấp hơn lợi nhuận."),
            dict(muc=11, ma="H2", ky="2027Q1", dong_dau=8, dong_cuoi=8,
                 nguyen_van="Nợ phải thu giảm."),
            dict(muc=11, ma="H0", ky="2027Q1", dong_dau=9, dong_cuoi=9,
                 nguyen_van="Không đủ căn cứ."),
        ]
        self.manifest = dict(sha256_ho_so=self.sha, muc9="CO_DANH_SACH",
                             ly_do_muc9="", dieu_kien=self.rows)
        self.judgments = [
            dict(muc=row["muc"], ma=row["ma"], ky=row["ky"],
                 trang_thai=hk.STATES[min(i, 2)],
                 can_cu=[] if i >= 2 else [{"ma_tep": "SYNTH", "trang": 1}],
                 ly_do="Dữ liệu tổng hợp")
            for i, row in enumerate(self.rows)
        ]
        self.save()

    def save(self):
        raw = json.dumps(self.manifest, ensure_ascii=False).encode("utf-8")
        self.ds.write_bytes(raw)
        self.ds_sha = digest(raw)
        self.kq.write_text(json.dumps(dict(sha256_ho_so=self.sha,
                            sha256_danh_sach=self.ds_sha, ket_qua=self.judgments),
                            ensure_ascii=False), encoding="utf-8")

    def run_lap(self):
        return hk.lap(self.hoso, self.sha, self.ds, self.ds_sha, self.kq)

    def test_extract_exact_crlf_and_boundaries(self):
        r = hk.trich(self.hoso, self.sha)
        self.assertEqual(r["muc"][0]["dong_dau"], 2)
        self.assertEqual(r["muc"][1]["dong_cuoi"], 9)
        self.assertIn("không giảm. |\r\n", r["muc"][0]["nguyen_van"])
        self.assertNotIn("Mục 10", r["muc"][0]["nguyen_van"])

    def test_all_states_and_raw_hashes_read_only(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        r = self.run_lap()
        self.assertEqual(r["so_dong"], 4)
        self.assertEqual([len(r["danh_sach"][s]) for s in hk.STATES], [1, 1, 2])
        self.assertEqual(r["sha256_ket_qua"], digest(before["ket_qua.json"]))
        self.assertIn("không thấp hơn", r["danh_sach"][hk.STATES[1]][0]["nguyen_van"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual(r, self.run_lap())

    def test_changed_one_byte_or_line_end(self):
        for raw in (self.raw.replace(b"H1", b"H3"), self.raw.replace(b"\r\n", b"\n")):
            self.hoso.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.run_lap()

    def test_changed_manifest_even_if_valid_json(self):
        self.ds.write_bytes(self.ds.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_wrong_dossier_reference(self):
        self.manifest["sha256_ho_so"] = "0" * 64
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_wrong_results_reference(self):
        result = json.loads(self.kq.read_text(encoding="utf-8"))
        result["sha256_danh_sach"] = "f" * 64
        self.kq.write_text(json.dumps(result), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_changed_condition_negation(self):
        self.rows[1]["nguyen_van"] = "Dòng tiền thấp hơn lợi nhuận."
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_quote_wrong_section(self):
        self.rows[1]["dong_dau"] = self.rows[1]["dong_cuoi"] = 3
        self.rows[1]["nguyen_van"] = self.rows[0]["nguyen_van"]
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_quote_wrong_line(self):
        self.rows[1]["dong_dau"] = self.rows[1]["dong_cuoi"] = 8
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_duplicate_condition_key(self):
        self.rows.append(copy.deepcopy(self.rows[1]))
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_duplicate_result_key(self):
        self.judgments.append(copy.deepcopy(self.judgments[0]))
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_missing_result_not_silently_unknown(self):
        self.judgments.pop()
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_extra_result(self):
        row = copy.deepcopy(self.judgments[0])
        row["ma"] = "INVENTED"
        self.judgments.append(row)
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_unknown_without_reason(self):
        self.judgments[-1]["ly_do"] = ""
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_known_without_evidence(self):
        self.judgments[0]["can_cu"] = []
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_boolean_page_rejected(self):
        self.judgments[0]["can_cu"][0]["trang"] = True
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_no_automatic_verdict(self):
        self.judgments[0]["trang_thai"] = "SAI"
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_legacy_without_muc9_table(self):
        self.manifest["muc9"] = "KHONG_AP_DUNG"
        self.manifest["ly_do_muc9"] = "Người đọc xác định hồ sơ cũ không có bảng"
        self.rows.pop(0)
        self.judgments.pop(0)
        self.save()
        self.assertEqual(self.run_lap()["muc9_khai_bao"], "KHONG_AP_DUNG")

    def test_legacy_not_applicable_but_rows_present(self):
        self.manifest["muc9"] = "KHONG_AP_DUNG"
        self.manifest["ly_do_muc9"] = "Khai sai"
        self.save()
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_duplicate_heading(self):
        raw = self.raw + "## Mục 11. Bản khác\n".encode()
        self.hoso.write_bytes(raw)
        with self.assertRaises(ValueError):
            hk.trich(self.hoso, digest(raw))

    def test_missing_heading(self):
        raw = self.raw.replace("Mục 9".encode(), "Mục X".encode())
        self.hoso.write_bytes(raw)
        with self.assertRaises(ValueError):
            hk.trich(self.hoso, digest(raw))

    def test_duplicate_json_field(self):
        raw = self.ds.read_bytes().replace(b'"muc9":', b'"muc9":"KHONG_AP_DUNG","muc9":')
        self.ds.write_bytes(raw)
        self.ds_sha = digest(raw)
        with self.assertRaises(ValueError):
            self.run_lap()

    def test_same_condition_multiple_periods(self):
        row = copy.deepcopy(self.rows[1])
        row["ky"] = "2027Q2"
        self.rows.append(row)
        j = copy.deepcopy(self.judgments[1])
        j["ky"] = "2027Q2"
        self.judgments.append(j)
        self.save()
        self.assertEqual(self.run_lap()["so_dong"], 5)

    def test_cli_failure_no_partial_output(self):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = hk.main(["trich", "--ho-so", str(self.hoso), "--sha256", "0" * 64])
        self.assertEqual(rc, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("DỪNG", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
