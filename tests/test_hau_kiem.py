"""V23: dữ liệu tổng hợp; không dùng hồ sơ thật hoặc chấm hiệu quả đầu tư."""
import copy
import hashlib
import json
import os
import subprocess
import sys
import unicodedata
import pathlib
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from io import StringIO

from tools.hoso import hau_kiem as hk


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pending_review():
    return dict(trang_thai="CHƯA KIỂM", nha_cung_cap=None, ghe=None, ngay=None,
                pham_vi=None, y_phan_tich=None, y_doi_chieu=None)


def disagrees(scope):
    return dict(trang_thai="KHÔNG ĐỒNG Ý", nha_cung_cap="OpenAI",
                ghe="ChatGPT (OpenAI)", ngay="2027-05-03", pham_vi=scope,
                y_phan_tich="Ý A", y_doi_chieu="Ý B")


def cause():
    return dict(loai="LỖI DỮ KIỆN", nguon_truoc=[dict(ma_tep="D1", trang=1)],
                nguon_sau=[dict(ma_tep="D2", trang=2)], ly_do="Căn cứ tổng hợp",
                loi_phu=["Lỗi phụ giả"], thieu_nguon="")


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
        self.manifest = dict(ma_ck="SYNTH", ban="bản giả", sha256_ho_so=self.sha, muc9="CO_DANH_SACH",
                             ly_do_muc9="", dieu_kien=self.rows)
        self.judgments = [
            dict(muc=row["muc"], ma=row["ma"], ky=row["ky"],
                 trang_thai=hk.STATES[min(i, 2)],
                 can_cu=[] if i >= 2 else [{"ma_tep": "SYNTH", "trang": 1}],
                 ly_do="Dữ liệu tổng hợp", ngay_cham="2027-05-02",
                 phan_quyet=("ĐỔI" if i == 0 else "ĐÚNG" if i == 1 else "CHƯA RÕ"),
                 nguyen_nhan=None, doi_chieu=pending_review(),
                 tai_lieu_con_thieu=["SYNTH thiếu"] if i >= 2 else [])
            for i, row in enumerate(self.rows)
        ]
        self.event = dict(ma_bao_cao="R1", ky_bao_cao="2027Q1",
                          hinh_thuc="THEO SỰ KIỆN", ngay_cong_bo="2027-05-01",
                          ngay_phat_hien="2027-05-02", ngay_gui=None)
        self.save()

    def save(self):
        raw = json.dumps(self.manifest, ensure_ascii=False).encode("utf-8")
        self.ds.write_bytes(raw)
        self.ds_sha = digest(raw)
        self.kq.write_text(json.dumps(dict(sha256_ho_so=self.sha,
                            sha256_danh_sach=self.ds_sha, lan_hau_kiem=self.event,
                            ket_qua=self.judgments),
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
            with self.assertRaisesRegex(ValueError, "Hồ sơ: lệch SHA-256"):
                self.run_lap()

    def test_changed_manifest_even_if_valid_json(self):
        self.ds.write_bytes(self.ds.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Danh sách: lệch SHA-256"):
            self.run_lap()

    def test_wrong_dossier_reference(self):
        self.manifest["sha256_ho_so"] = "0" * 64
        self.save()
        with self.assertRaisesRegex(ValueError, "Danh sách không thuộc bản hồ sơ này"):
            self.run_lap()

    def test_wrong_results_reference(self):
        result = json.loads(self.kq.read_text(encoding="utf-8"))
        result["sha256_danh_sach"] = "f" * 64
        self.kq.write_text(json.dumps(result), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Kết quả không thuộc cặp hồ sơ/danh sách này"):
            self.run_lap()

    def test_changed_condition_negation(self):
        self.rows[1]["nguyen_van"] = "Dòng tiền thấp hơn lợi nhuận."
        self.save()
        with self.assertRaisesRegex(ValueError, "Điều kiện không khớp nguyên văn duy nhất"):
            self.run_lap()

    def test_quote_wrong_section(self):
        self.rows[1]["dong_dau"] = self.rows[1]["dong_cuoi"] = 3
        self.rows[1]["nguyen_van"] = self.rows[0]["nguyen_van"]
        self.save()
        with self.assertRaisesRegex(ValueError, "Dòng trích nằm ngoài thân mục"):
            self.run_lap()

    def test_quote_wrong_line(self):
        self.rows[1]["dong_dau"] = self.rows[1]["dong_cuoi"] = 8
        self.save()
        with self.assertRaisesRegex(ValueError, "Điều kiện không khớp nguyên văn duy nhất"):
            self.run_lap()

    def test_duplicate_condition_key(self):
        self.rows.append(copy.deepcopy(self.rows[1]))
        self.save()
        with self.assertRaisesRegex(ValueError, "Khóa điều kiện/kỳ trùng"):
            self.run_lap()

    def test_duplicate_result_key(self):
        self.judgments.append(copy.deepcopy(self.judgments[0]))
        self.save()
        with self.assertRaisesRegex(ValueError, "Khóa kết quả trùng hoặc không có trong danh sách"):
            self.run_lap()

    def test_missing_result_not_silently_unknown(self):
        self.judgments.pop()
        self.save()
        with self.assertRaisesRegex(ValueError, "Thiếu kết quả: mọi khóa phải có dòng"):
            self.run_lap()

    def test_extra_result(self):
        row = copy.deepcopy(self.judgments[0])
        row["ma"] = "INVENTED"
        self.judgments.append(row)
        self.save()
        with self.assertRaisesRegex(ValueError, "Khóa kết quả trùng hoặc không có trong danh sách"):
            self.run_lap()

    def test_unknown_without_reason(self):
        self.judgments[-1]["ly_do"] = ""
        self.save()
        with self.assertRaisesRegex(ValueError, "Thiếu trường chữ"):
            self.run_lap()

    def test_known_without_evidence(self):
        self.judgments[0]["can_cu"] = []
        self.save()
        with self.assertRaisesRegex(ValueError, "Đã/chưa chạm phải có căn cứ"):
            self.run_lap()

    def test_boolean_page_rejected(self):
        self.judgments[0]["can_cu"][0]["trang"] = True
        self.save()
        with self.assertRaisesRegex(ValueError, "Số dòng/trang phải là số nguyên dương"):
            self.run_lap()

    def test_no_automatic_verdict(self):
        self.judgments[0]["trang_thai"] = "SAI"
        self.save()
        with self.assertRaisesRegex(ValueError, "Trạng thái chạm không hợp lệ"):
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
        with self.assertRaisesRegex(ValueError, "Danh sách Mục 9 mâu thuẫn trạng thái khai báo"):
            self.run_lap()

    def test_duplicate_heading(self):
        raw = self.raw + "## Mục 11. Bản khác\n".encode()
        self.hoso.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "Mục 9/11 xuất hiện nhiều lần"):
            hk.trich(self.hoso, digest(raw))

    def test_missing_heading(self):
        raw = self.raw.replace("Mục 9".encode(), "Mục X".encode())
        self.hoso.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "Không nhận diện duy nhất Mục 9 rồi Mục 11"):
            hk.trich(self.hoso, digest(raw))

    def test_duplicate_json_field(self):
        raw = self.ds.read_bytes().replace(b'"muc9":', b'"muc9":"KHONG_AP_DUNG","muc9":')
        self.ds.write_bytes(raw)
        self.ds_sha = digest(raw)
        result = json.loads(self.kq.read_text(encoding="utf-8"))
        result["sha256_danh_sach"] = self.ds_sha
        self.kq.write_text(json.dumps(result), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "khóa lặp"):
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

    def test_history_fields_and_no_count(self):
        r = self.judgments[1]
        r.update(phan_quyet="SAI", nguyen_nhan=cause(), trang_thai=hk.STATES[0])
        r["doi_chieu"] = disagrees("NGUYÊN NHÂN")
        self.event["ngay_gui"] = "2027-05-04"
        self.save()
        out = self.run_lap()
        row = out["danh_sach"][hk.STATES[0]][1]
        self.assertEqual(row["khoa_so"], ["SYNTH", self.sha, "H1", "2027Q1"])
        self.assertEqual(row["phan_quyet"], "SAI")
        self.assertEqual(row["nguyen_nhan"], cause())
        self.assertEqual(row["doi_chieu"], disagrees("NGUYÊN NHÂN"))
        self.assertEqual(row["trang_thai_theo_doi_chieu"]["phan_quyet"], "SAI")
        self.assertEqual(row["trang_thai_theo_doi_chieu"]["loai_nguyen_nhan"], "CHƯA RÕ")
        self.assertEqual(row["trang_thai_theo_doi_chieu"]["ghi_chu"], "bất đồng giữa hai ghế")
        self.assertEqual(out["lan_hau_kiem"], self.event)
        self.assertFalse(out["gui_qua_7_ngay"])
        old_id = row["lan_hau_kiem_id"]
        self.event["hinh_thuc"] = "ĐỊNH KỲ"
        self.save()
        self.assertEqual(self.run_lap()["danh_sach"][hk.STATES[0]][1]["lan_hau_kiem_id"], old_id)

    def test_disagreement_verdict_preserved_and_effective_unknown(self):
        self.judgments[0]["doi_chieu"] = disagrees("PHÁN QUYẾT")
        self.judgments[1]["doi_chieu"] = disagrees("PHÁN QUYẾT")
        self.save()
        rows = self.run_lap()["danh_sach"][hk.STATES[2]]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["phan_quyet"], "ĐỔI")
        self.assertEqual(rows[1]["phan_quyet"], "ĐÚNG")
        self.assertEqual(rows[0]["trang_thai_theo_doi_chieu"]["phan_quyet"], "CHƯA CHẤM ĐƯỢC")
        self.assertEqual(rows[1]["trang_thai_theo_doi_chieu"]["phan_quyet"], "CHƯA RÕ")
        for row in rows[:2]:
            self.assertEqual(row["trang_thai_theo_doi_chieu"]["ghi_chu"], "bất đồng giữa hai ghế")

    def test_cause_required_only_for_false(self):
        for verdict, value, msg in (
            ("SAI", None, "Trường JSON"),
            ("ĐÚNG", cause(), "Chỉ giả thuyết SAI"),
            ("SAI", dict(cause(), loai="MỚI"), "Loại nguyên nhân"),
        ):
            with self.subTest(verdict=verdict, msg=msg):
                self.judgments[1].update(phan_quyet=verdict, nguyen_nhan=value)
                self.save()
                with self.assertRaisesRegex(ValueError, msg):
                    self.run_lap()

    def test_cause_missing_source_explicit(self):
        self.judgments[1].update(phan_quyet="SAI", nguyen_nhan=dict(cause(), nguon_truoc=[]))
        self.save()
        with self.assertRaisesRegex(ValueError, "Thiếu trường chữ"):
            self.run_lap()
        self.judgments[1]["nguyen_nhan"]["thieu_nguon"] = "Không có tài liệu trước"
        self.save()
        self.assertEqual(self.run_lap()["so_dong"], 4)

    def test_review_fields_and_provider(self):
        for review, msg in (
            (dict(pending_review(), ghe="Grok (xAI)"), "CHƯA KIỂM"),
            (dict(disagrees("PHÁN QUYẾT"), nha_cung_cap="Anthropic"), "khác Anthropic"),
            (dict(disagrees("PHÁN QUYẾT"), y_doi_chieu=""), "Thiếu trường chữ"),
            (dict(disagrees("PHÁN QUYẾT"), ngay="2027-04-30"), "trước ngày chấm"),
            (disagrees("NGUYÊN NHÂN"), "chỉ áp dụng"),
        ):
            with self.subTest(msg=msg):
                self.judgments[1]["doi_chieu"] = review
                self.save()
                with self.assertRaisesRegex(ValueError, msg):
                    self.run_lap()

    def test_agreed_review(self):
        self.judgments[1]["doi_chieu"] = dict(
            pending_review(), trang_thai="ĐỒNG Ý", nha_cung_cap="Google",
            ghe="Gemini (Google)", ngay="2027-05-03")
        self.save()
        self.assertEqual(self.run_lap()["danh_sach"][hk.STATES[1]][0]["doi_chieu"]["trang_thai"], "ĐỒNG Ý")

    def test_dates_and_late_flags(self):
        self.event.update(ngay_cong_bo="2027-04-01", ngay_gui="2027-05-12")
        self.save()
        r = self.run_lap()
        self.assertTrue(r["phat_hien_muon"])
        self.assertTrue(r["gui_qua_7_ngay"])
        for value, message in (("2027-02-30", "Ngày không tồn tại"),
                               ("20270501", "YYYY-MM-DD"),
                               ("2027-06-01", "Thứ tự ngày")):
            self.event["ngay_cong_bo"] = value
            self.save()
            with self.assertRaisesRegex(ValueError, message):
                self.run_lap()

    def test_verdict_kind_and_missing_document(self):
        self.judgments[0]["phan_quyet"] = "SAI"
        self.save()
        with self.assertRaisesRegex(ValueError, "Phán quyết không thuộc"):
            self.run_lap()
        self.judgments[0]["phan_quyet"] = "ĐỔI"
        self.judgments[-1]["tai_lieu_con_thieu"] = []
        self.save()
        with self.assertRaisesRegex(ValueError, "tài liệu còn thiếu"):
            self.run_lap()

    def test_disguised_identifier_keys(self):
        for field, value, msg in (
            ("ma", "H  1", "NFC"),
            ("ma", "H1 ", "NFC"),
            ("ky", unicodedata.normalize("NFD", "Quý IV/2026"), "NFC"),
            ("ma", "H\u200b1", "điều khiển/vô hình"),
            ("ky", "\u200b", "điều khiển/vô hình"),
            ("ma", "H\u202e1", "điều khiển/vô hình"),
            ("ky", "Quý\u00a0IV", "NFC"),
        ):
            with self.subTest(field=field, value=value):
                original = self.rows[1][field]
                self.rows[1][field] = value
                self.save()
                with self.assertRaisesRegex(ValueError, msg):
                    self.run_lap()
                self.rows[1][field] = original
        self.save()
        self.assertEqual(self.run_lap()["so_dong"], 4)

    def test_invisible_reason_and_source(self):
        self.judgments[0]["ly_do"] = "ABC\u202eDEF"
        self.save()
        with self.assertRaisesRegex(ValueError, "điều khiển/vô hình"):
            self.run_lap()
        self.judgments[0]["ly_do"] = "ABC"
        self.judgments[0]["can_cu"][0]["ma_tep"] = "D1\u200b"
        self.save()
        with self.assertRaisesRegex(ValueError, "điều khiển/vô hình"):
            self.run_lap()

    def test_same_anchor_different_id(self):
        self.rows.append(dict(self.rows[1], ma="H1-1"))
        self.judgments.append(dict(self.judgments[1], ma="H1-1"))
        self.save()
        with self.assertRaisesRegex(ValueError, "nhiều mã"):
            self.run_lap()

    def test_ambiguous_section_and_line_separators(self):
        for old, new, message in (
            ("Mục 11. ", "Mục 11.5 ", "không đúng khuôn"),
            ("## Mục 11.", "Ghi chú\u2028## Mục 11.", "xuống dòng không hỗ trợ"),
            ("Lãi suất", "Lãi\x0c suất", "xuống dòng không hỗ trợ"),
            ("## Mục 11.", "  ## Mục 11.", "thụt đầu dòng"),
            ("## Mục 11.", "<!--\r\n## Mục 11.", "HTML"),
        ):
            with self.subTest(new=new):
                raw = self.raw.replace(old.encode(), new.encode())
                self.hoso.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, message):
                    hk.trich(self.hoso, digest(raw))

    def test_json_constant_error(self):
        for bad in (b"NaN", b"Infinity", b"-Infinity"):
            with self.assertRaisesRegex(ValueError, "không hữu hạn"):
                hk._json(b'{"n":' + bad + b'}')

    def test_unique_quote_not_just_present(self):
        raw = self.raw.replace(b"| H1 |", b"| H1 | H1 |")
        self.hoso.write_bytes(raw)
        self.sha = digest(raw)
        self.manifest["sha256_ho_so"] = self.sha
        self.rows[1]["nguyen_van"] = "H1"
        self.save()
        with self.assertRaisesRegex(ValueError, "duy nhất"):
            self.run_lap()

    def test_fenced_code_and_wrong_order(self):
        for raw, msg in (
            (self.raw + b"\x60\x60\x60\ntext\n\x60\x60\x60\n", "khối mã"),
            (self.raw.replace("Mục 9.".encode(), "Mục 12.".encode())
                     .replace("Mục 12. Ca".encode(), "Mục 9. Ca".encode()), "Mục 9 rồi Mục 11"),
        ):
            self.hoso.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, msg):
                hk.trich(self.hoso, digest(raw))

    def test_size_limit(self):
        self.hoso.write_bytes(b"x" * (hk.LIMIT + 1))
        with self.assertRaisesRegex(ValueError, "16 MiB"):
            hk._read(self.hoso)

    def test_missing_muc11(self):
        self.rows[:] = self.rows[:1]
        self.judgments[:] = self.judgments[:1]
        self.save()
        with self.assertRaisesRegex(ValueError, "Thiếu điều kiện Mục 11"):
            self.run_lap()

    def test_bad_muc9_reasons_and_enum(self):
        for state, reason, msg in (
            ("KHONG_AP_DUNG", "", "Thiếu trường chữ"),
            ("CO_DANH_SACH", "có lý do", "Mục 9 có danh sách thì lý do không áp dụng phải rỗng"),
            ("SAI", "", "Trạng thái Mục 9"),
        ):
            self.manifest.update(muc9=state, ly_do_muc9=reason)
            self.save()
            with self.assertRaisesRegex(ValueError, msg):
                self.run_lap()

    def test_bad_sha_and_extra_fields(self):
        with self.assertRaisesRegex(ValueError, "SHA-256 không hợp lệ"):
            hk.trich(self.hoso, "x" * 64)
        self.manifest["extra"] = True
        self.save()
        with self.assertRaisesRegex(ValueError, "Trường JSON thiếu/thừa"):
            self.run_lap()

    def test_invalid_muc(self):
        self.rows[1]["muc"] = 10
        self.save()
        with self.assertRaisesRegex(ValueError, "Mục chỉ nhận"):
            self.run_lap()

    def test_cli_utf8_bytes_in_other_encodings(self):
        command = [sys.executable, "-B", "-m", "tools.hoso.hau_kiem", "lap",
                   "--ho-so", str(self.hoso), "--sha256", self.sha,
                   "--danh-sach", str(self.ds), "--sha256-danh-sach", self.ds_sha,
                   "--ket-qua", str(self.kq)]
        outputs = []
        for encoding in ("utf-8", "cp1252", "cp1258"):
            result = subprocess.run(command, cwd=pathlib.Path(__file__).resolve().parents[1],
                                    env=dict(os.environ, PYTHONIOENCODING=encoding),
                                    capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout.decode("utf-8")), self.run_lap())
            outputs.append(result.stdout)
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0], outputs[2])

    def test_output_failure_not_input_failure(self):
        stderr = StringIO()
        def fail_stdout(stream, message):
            if stream is sys.stdout:
                raise OSError("synthetic")
            stream.write(message)
        with redirect_stderr(stderr), patch.object(hk, "_write_utf8", side_effect=fail_stdout):
            rc = hk.main(["trich", "--ho-so", str(self.hoso), "--sha256", self.sha])
        self.assertEqual(rc, 1)
        self.assertIn("không ghi được đầu ra", stderr.getvalue())
        self.assertNotIn("không đọc được", stderr.getvalue())

    def test_hidden_identifier_duplicate_and_blank(self):
        # B01-B04: valid hashes, both manifest/result present, no accidental
        # missing-result error. Each malicious identifier must fail itself.
        for field, value, duplicate in (
            ("ky", "2027Q1\uFE0F", True),
            ("ma", "H1\u034F", True),
            ("ky", "\u3164", False),
            ("ma", "\u2800", False),
            ("ma", "H1\u0903", False),  # Mc
            ("ma", "H1\u20DD", False),  # Me
        ):
            with self.subTest(field=field, value=value):
                old = copy.deepcopy(self.rows[1])
                old_j = copy.deepcopy(self.judgments[1])
                if duplicate:
                    self.rows.append(dict(old, **{field: value}))
                    self.judgments.append(dict(old_j, **{field: value},
                                               trang_thai=hk.STATES[0]))
                else:
                    self.rows[1][field] = value
                    self.judgments[1][field] = value
                self.save()
                with self.assertRaisesRegex(ValueError, "dấu kết hợp hoặc ký tự trống/vô hình"):
                    self.run_lap()
                if duplicate:
                    self.rows.pop()
                    self.judgments.pop()
                else:
                    self.rows[1] = old
                    self.judgments[1] = old_j
        self.save()
        self.assertEqual(self.run_lap()["so_dong"], 4)
        self.assertEqual(hk._identifier("Quý IV/2026"), "Quý IV/2026")

    def test_cross_section_ledger_key_collision(self):
        self.rows[0]["ma"] = self.rows[1]["ma"]
        self.judgments[0]["ma"] = self.judgments[1]["ma"]
        self.save()
        with self.assertRaisesRegex(ValueError, "Khóa điều kiện/kỳ trùng"):
            self.run_lap()

    def test_manifest_identity_fields(self):
        for field in ("ma_ck", "ban"):
            with self.subTest(field=field):
                old = self.manifest[field]
                self.manifest[field] = old + " "
                self.save()
                with self.assertRaisesRegex(ValueError, "NFC"):
                    self.run_lap()
                self.manifest[field] = old
        self.save()
        self.assertEqual(self.run_lap()["so_dong"], 4)

    def test_event_kind_and_judgment_date(self):
        self.event["hinh_thuc"] = "SAI"
        self.save()
        with self.assertRaisesRegex(ValueError, "Hình thức hậu kiểm không hợp lệ"):
            self.run_lap()
        self.event["hinh_thuc"] = "THEO SỰ KIỆN"
        self.judgments[1]["ngay_cham"] = "2027-05-01"
        self.save()
        with self.assertRaisesRegex(ValueError, "Ngày chấm trước ngày phát hiện"):
            self.run_lap()

    def test_known_touch_and_known_verdict_need_separate_evidence(self):
        row = self.judgments[1]
        row.update(trang_thai=hk.STATES[0], phan_quyet="CHƯA RÕ",
                   can_cu=[], tai_lieu_con_thieu=["SYNTH thiếu"])
        self.save()
        with self.assertRaisesRegex(ValueError, "Đã/chưa chạm phải có căn cứ"):
            self.run_lap()
        row.update(trang_thai=hk.STATES[2], phan_quyet="ĐÚNG")
        self.save()
        with self.assertRaisesRegex(ValueError, "Phán quyết đã rõ phải có căn cứ"):
            self.run_lap()

    def test_review_enum_scope_and_agreement_fields(self):
        for review, msg in (
            (dict(pending_review(), trang_thai="SAI"), "Trạng thái đối chiếu không hợp lệ"),
            (disagrees(None), "Thiếu phạm vi bất đồng"),
            (dict(disagrees(None), trang_thai="ĐỒNG Ý"), "ĐỒNG Ý không mang trường bất đồng"),
            (dict(disagrees("PHÁN QUYẾT"), ghe="Grok "), "NFC"),
        ):
            with self.subTest(msg=msg):
                self.judgments[1]["doi_chieu"] = review
                self.save()
                with self.assertRaisesRegex(ValueError, msg):
                    self.run_lap()

    def test_false_secondary_errors_are_text(self):
        self.judgments[1].update(phan_quyet="SAI", nguyen_nhan=dict(cause(), loi_phu=[42]))
        self.save()
        with self.assertRaisesRegex(ValueError, "Thiếu trường chữ"):
            self.run_lap()

    def test_delay_exact_boundaries(self):
        for detected, sent, expected in (
            ("2027-05-15", "2027-05-22", (False, False)),
            ("2027-05-16", "2027-05-24", (True, True)),
        ):
            with self.subTest(detected=detected, sent=sent):
                self.event.update(ngay_phat_hien=detected, ngay_gui=sent)
                for row in self.judgments:
                    row["ngay_cham"] = detected
                self.save()
                out = self.run_lap()
                self.assertEqual((out["phat_hien_muon"], out["gui_qua_7_ngay"]), expected)


if __name__ == "__main__":
    unittest.main()
