"""Kiểm A2 với CA.json gốc, Lệnh 199 khóa tại #148/8285125520.

Dữ liệu của doanh nghiệp giả. Các ca chỉ kiểm phép tính và cổng.
Chưa thay việc phát lại phiếu riêng và nghiệm thu thao tác của Chủ sở hữu.
"""
import base64
import copy
import hashlib
import json
import unittest
import zlib
from decimal import localcontext
from fractions import Fraction

from decision_support.real_card import MA_A1, MA_THU, card

# Dữ liệu nén để giữ nguyên từng byte và nằm trong trần bốn tệp của ADR-0070.
_SHA = "06b6bfd6a4b2e14e92cbe2c4dba2e1ae30e0fb7add181e0ee7621865daa470ef"
_CASES = (
    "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"
    "YBSLHKs4xuw5bQiDs5NSjMDqo8NH7x/9P+3d/Rg="
)


def _dataset():
    raw = zlib.decompress(base64.b64decode(_CASES, validate=True))
    if hashlib.sha256(raw).hexdigest() != _SHA:
        raise ValueError("Ca gốc Lệnh 199 đã đổi")
    return json.loads(raw)


def _change(data, path, new):
    keys = path[1:].split("/")
    row = data
    for key in keys[:-1]:
        row = row[int(key) if type(row) is list else key]
    if path == "/phieu/kich_ban/xau" and new is None:
        del row["xau"]
    else:
        row[int(keys[-1]) if type(row) is list else keys[-1]] = copy.deepcopy(new)


def _input(data, name):
    item = data["ca"][name]
    if item["tu"] is None:
        return copy.deepcopy(data["goc"])
    args = _input(data, item["tu"])
    _change(args, *item["doi"])
    return args


def _output(data, name):
    expected = copy.deepcopy(data["ca"][name]["ra"])
    if expected["o7"] is not None:
        for k in ("xau", "co_so", "tot"):
            expected["o7"][k] = copy.deepcopy(data["bang"][expected["o7"][k]])
    return expected


def _diff(left, right, path=""):
    if type(left) is not type(right):
        yield path
    elif type(left) is dict:
        for key in left.keys() | right.keys():
            child = f"{path}/{key}"
            if key in left and key in right:
                yield from _diff(left[key], right[key], child)
            else:
                yield child
    elif type(left) is list and len(left) == len(right):
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            yield from _diff(a, b, f"{path}/{i}")
    elif left != right:
        yield path


def _leaves(obj):
    if obj and isinstance(obj, (dict, list)):
        return sum(map(_leaves, obj.values() if isinstance(obj, dict) else obj))
    return 1


class TestRealCard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = _dataset()

    def test_locked_cases(self):
        self.assertEqual(len(self.data["ca"]), 90)
        leaves = 0
        for name in self.data["ca"]:
            with self.subTest(name=name):
                args = _input(self.data, name)
                original = copy.deepcopy(args)
                want = _output(self.data, name)
                got = card(**args)
                self.assertEqual(list(_diff(got, want)), [])
                self.assertEqual(list(_diff(args, original)), [])
                self.assertEqual(list(_diff(card(**args), got)), [])
                leaves += _leaves(got)
        self.assertEqual(leaves, 8719)

    def test_locked_pairs(self):
        pairs = self.data["cap"]
        self.assertEqual(len(pairs), 88)
        self.assertEqual(len({(a, b) for a, b, _ in pairs}), 88)
        for a, b, path in pairs:
            with self.subTest(left=a, right=b):
                left, right = _input(self.data, a), _input(self.data, b)
                self.assertEqual(list(_diff(left, right)), [path])
                self.assertTrue(list(_diff(card(**left), card(**right))))

    def test_bad_shapes(self):
        for path, bad in (
            ("/phieu/ma", "SYNTH_OTHER"), ("/phieu/ma", MA_A1[:-1]),
            ("/phieu/ten", " "), ("/phieu/ghi_chu/truyen_dan", ["a"] * 4),
            ("/phieu/ghi_chu/kinh_nghiem", ["x"] * 6), ("/phieu/ky_khac", ["2032"]),
            ("/phieu/han", "2033-01-31T17:00:00Z"), ("/gia/phien", "2033-02-29"),
            ("/phieu/bao_cao_moi", "2033-01-12T24:00:00+07:00"), ("/gia/doc", ""),
            ("/phieu/nghi", {"2033": ["2032-12-30"]}), ("/phieu/nghi", {"2033": ["2033-01-12"] * 2}),
            ("/phieu/kich_ban/tot/lg", None), ("/phieu/kich_ban/xau/q/0", 0),
            ("/phieu/so/q0/v", False), ("/phieu/so/ql/nguon", []), ("/gia/extra", None),
            ("/quy_tac", []), ("/quy_tac", {"tham_do": 1}), ("/quy_tac", {"extra": "1"}),
            ("/gia/dong", True), ("/gia/dong", 7000), ("/gia/dong", 7000.0),
            *(("/gia/dong", n) for n in ["", "00", "-.3", "1.", "0/00", "1/0", "1/01", "7e3", "+2", "2\n", "nan"]),
        ):
            with self.subTest(path=path, value=bad), self.assertRaisesRegex(ValueError, "^SCHEMA$"):
                args = _input(self.data, "GOC")
                _change(args, path, bad)
                card(**args)
        for key, invalid in (("du", 1), ("can_cu", ["gia", "gia"]), ("dieu_kien", ["gia_khac"]), ("doc_lap", {})):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "^SCHEMA$"):
                args = _input(self.data, "F0")
                args["phieu"]["bac"][key] = invalid
                card(**args)

    def test_reviewer_names_and_missing_sources(self):
        args = _input(self.data, "F0")
        self.assertEqual(args["phieu"]["ma"], MA_THU)
        args["phieu"]["ma"] = MA_A1
        # Chỉ thử cách phân biệt hai không gian tên với dữ liệu hoàn toàn giả.
        got = card(**args)
        self.assertEqual(got["ly_do"], "REFUTE_UNPROVED")
        self.assertEqual([c["ma"] for c in got["cong"]], ["REVIEW", "OK", "OK", "OK", "PRICE"])
        for row in args["phieu"]["so"].values():
            row["hang"] = "  OpenAI "
        args["gia"]["hang"] = "Google"
        args["phieu"]["bac"]["hang"] = "xAI"
        self.assertEqual(card(**args)["ly_do"], "REFUTED")
        for name in ("Claude (Anthropic)", "unknown", "  ", None, "Anthropic", "SYNTH_KIEM"):
            args["phieu"]["so"]["q1"]["hang"] = name
            self.assertEqual(card(**args)["ly_do"], "REFUTE_BLOCKED")
        for key in ("hang", "luc", "nguon", "trang"):
            args = _input(self.data, "F0")
            del args["phieu"]["bac"][key]
            self.assertEqual(card(**args)["ly_do"], "REFUTE_UNPROVED")
        args = _input(self.data, "GOC")
        del args["phieu"]["so"]["bh"]["trang"]
        del args["phieu"]["so"]["cp"]["nguon"]
        del args["gia"]["doc"], args["gia"]["kiem_den"]
        self.assertEqual([c["ma"] for c in card(**args)["cong"]],
                         ["SOURCE", "OK", "OK", "RIGHTS_UNCHECKED", "PRICE"])

    def test_simultaneous_failures_and_waivers(self):
        args = _input(self.data, "FM")
        p = args["phieu"]
        del p["kich_ban"]["xau"]
        p["kich_ban"]["tot"]["g"] = "0.13"
        got = card(**args)
        self.assertEqual(got["mien"], [2, 3, 4, 5])
        self.assertEqual(got["dang_co"], "BAN")
        self.assertIsNone(got["o7"])
        for field in ("can_cu", "dieu_kien"):
            for dep in ("gia", "gia_tri"):
                p["bac"][field] = [dep]
                got = card(**args)
                self.assertEqual((got["ly_do"], got["mien"], got["dang_co"]), ("REFUTE_BLOCKED", [], None))
            p["bac"][field] = []
        p["so"]["bh"]["pv"] = None
        self.assertEqual(card(**args)["ly_do"], "REFUTE_BLOCKED")
        p["han"] = p["bao_cao_moi"] = "2033-01-01T00:00:00+07:00"
        got = card(**args)
        self.assertEqual(got["ly_do"], "NEW_REPORT")
        self.assertEqual([c["ma"] for c in got["cong"]], ["SCOPE", "NO_BEAR", "SPREAD", "RIGHTS_OPEN", "STALE"])

    def test_model_domain_and_unknown_labels(self):
        for path, value, stability in (
            ("/phieu/so/q0/v", "0", "UNTESTED"), ("/phieu/so/q1/v", "-2", "UNTESTED"),
            ("/phieu/so/cp/v", "7/2", "OK"), ("/phieu/so/bh/v", "-1", "UNTESTED"),
            ("/phieu/kich_ban/xau/lg", [], "OK"), ("/phieu/kich_ban/xau/lg", ["Y0", "Y0"], "OK"),
            ("/phieu/kich_ban/tot/q/3", "-1", "OK"), ("/phieu/kich_ban/tot/vl", "1.1", "OK"),
        ):
            args = _input(self.data, "GOC")
            _change(args, path, value)
            got = card(**args)
            self.assertEqual([c["ma"] for c in got["cong"][1:3]], ["MODEL", stability])
            self.assertIsNone(got["o7"])
            self.assertIsNone(got["nguong"])

    def test_fractions_override_and_stability(self):
        with localcontext() as ctx:
            ctx.prec = 3
            for name in ("M1", "M2", "M3", "S1", "S2", "S3", "V1", "V2", "V3", "A3"):
                self.assertEqual(card(**_input(self.data, name)), _output(self.data, name))
        args = _input(self.data, "T5")
        args["phieu"]["quy_tac"]["tham_do"] = True
        args["quy_tac"] = {"tham_do": False, "phi": "0"}
        got = card(**args)
        self.assertIsNone(got["nguong"]["tham_do"])
        self.assertEqual(Fraction(got["nguong"]["ban"]), Fraction(12400, 1) / Fraction("1.023"))
        args["quy_tac"] = {"phi": "-1.023"}
        self.assertEqual(card(**args)["ly_do"], "RULE")

    def test_long_numbers_exact_at_both_boundaries(self):
        import sys
        from decimal import Decimal

        limit = sys.get_int_max_str_digits()
        args = _input(self.data, "GOC")
        zeros = "0" * 4301
        with localcontext() as ctx:
            ctx.prec = 3
            for price in ("7000." + zeros, "7000" + zeros + "/1" + zeros):
                args["gia"]["dong"] = price
                self.assertEqual(card(**args), _output(self.data, "GOC"))
            args["gia"]["dong"] = "7199." + "9" * 4301
            self.assertEqual(card(**args)["ly_do"], "BUY")
            args["gia"]["dong"] = "7200." + zeros + "1"
            self.assertEqual(card(**args)["ly_do"], "MIDDLE")

            args["phieu"]["kich_ban"]["co_so"]["r"] = "0.1" + "0" * 870 + "7"
            value = card(**args)["o7"]["co_so"]["pv5"]
            num, den = value.split("/")
            self.assertGreater(min(len(num), len(den)), 4300)
            rate = Fraction(1, 10) + Fraction(7, 10**872)
            pv = 158400000000 * (1 - (1 + rate)**-5) / rate
            self.assertEqual(int(Decimal(num)), pv.numerator)
            self.assertEqual(int(Decimal(den)), pv.denominator)
        self.assertEqual(sys.get_int_max_str_digits(), limit)

    # #148/8286062134 · các phép kiểm bổ sung, tách khỏi đáp số Lệnh 199.
    def test_bear_annual_margins(self):
        args = _input(self.data, "GOC")
        scenarios = args["phieu"]["kich_ban"]
        want = _output(self.data, "GOC")
        margins = ["1500000.0", "3200000/2", "1700000", "1800000", "1900000"]
        scenarios["xau"]["lg"] = {"theo_nam": margins}
        got = card(**args)
        bear = got["o7"]["xau"]
        self.assertEqual(bear["lg"], ["1500000", "1600000", "1700000", "1800000", "1900000"])
        self.assertEqual(bear["ebit"], ["108000000000", "120000000000", "132000000000",
                                       "144000000000", "156000000000"])
        self.assertEqual((bear["fcff6"], bear["tv"]), ("124800000000", "1248000000000"))
        for key in ("co_so", "tot", "ham_y"):
            self.assertEqual(got["o7"][key], want["o7"][key])
        margins[-1] = "1700000"
        revised = card(**args)["o7"]["xau"]
        self.assertEqual(revised["fcff"][:4], bear["fcff"][:4])
        self.assertEqual(revised["fcff6"], "105600000000")

    def test_annual_margin_shape(self):
        for size in (0, 4, 6):
            args = _input(self.data, "GOC")
            args["phieu"]["kich_ban"]["xau"]["lg"] = {"theo_nam": ["1700000"] * size}
            got = card(**args)
            self.assertEqual(got["cong"][1]["ma"], "MODEL")
            self.assertIsNone(got["o7"])
        for name in ("co_so", "tot"):
            args = _input(self.data, "GOC")
            args["phieu"]["kich_ban"][name]["lg"] = {"theo_nam": ["1700000"] * 5}
            with self.assertRaisesRegex(ValueError, "^SCHEMA$"):
                card(**args)
        for bad in ({"theo_nam": [True] * 5}, {"theo_nam": ["1"] * 5, "extra": "1"}, {}):
            args = _input(self.data, "GOC")
            args["phieu"]["kich_ban"]["xau"]["lg"] = bad
            with self.assertRaisesRegex(ValueError, "^SCHEMA$"):
                card(**args)

    def test_working_capital_basis(self):
        args = _input(self.data, "GOC")
        basis = {"q": "120000", "dt_tan": "12000000"}
        args["phieu"]["nen_vld"] = basis
        self.assertEqual(card(**args), _output(self.data, "GOC"))
        basis["q"] = "125000"
        self.assertEqual(card(**args)["o7"]["co_so"]["delta"], ["-9000000000", "0", "0", "0", "0"])
        basis["dt_tan"] = "14000000"
        values = card(**args)["o7"]
        self.assertEqual((values["chi_phi"], values["dt_tan"]), ("600000", "12000000"))
        self.assertEqual(values["tot"]["delta"], ["14700000000", "-8400000000", "37800000000",
                                                  "14700000000", "25200000000"])
        self.assertEqual(values["co_so"]["fcff"][0], "168900000000")
        self.assertEqual(values["co_so"]["von"][1], "1019500000000")
        for key in basis:
            for invalid in ("0", "-1"):
                args["phieu"]["nen_vld"] = {**basis, key: invalid}
                got = card(**args)
                self.assertEqual(got["cong"][1]["ma"], "MODEL")
                self.assertIsNone(got["o7"])
        for bad in ({"q": "125000"}, {**basis, "q": 125000}, {**basis, "extra": "1"}):
            args["phieu"]["nen_vld"] = bad
            with self.assertRaisesRegex(ValueError, "^SCHEMA$"):
                card(**args)

    def test_separate_long_investment(self):
        args = _input(self.data, "GOC")
        rows = args["phieu"]["so"]
        key = "dau_tu_dai_duoc_tru"
        # Chia 22 tỷ thành hai khoản rời nhau, vẫn giữ nguyên mọi số ở ô 7.
        rows["dau_tu_ngan"]["v"] = "17000000000"
        rows[key] = {**rows["dau_tu_ngan"], "v": "5000000000", "trang": "27"}
        self.assertEqual(card(**args), _output(self.data, "GOC"))
        for field, bad, expected in (("nguon", None, "SOURCE"), ("trang", " ", "PAGE"),
                                     ("hang", "Anthropic", "REVIEW"), ("ky", "2032", "PERIOD"),
                                     ("dv", "TON", "UNIT"), ("pv", "RIENG", "SCOPE")):
            changed = copy.deepcopy(args)
            changed["phieu"]["so"][key][field] = bad
            self.assertEqual(card(**changed)["cong"][0]["ma"], expected)
        for delta in (-2, -1, 1, 2):
            rows[key]["v"] = str(5000000000 + delta)
            got = card(**args)
            self.assertEqual(got["cong"][0]["ma"], "OK" if abs(delta) == 1 else "NET_DEBT")
        rows[key]["v"] = "-1"
        rows["dau_tu_ngan"]["v"] = "22000000001"
        self.assertEqual(card(**args)["cong"][1]["ma"], "MODEL")

    def test_a1_price_source_must_match(self):
        args = _input(self.data, "GOC")
        args["phieu"]["ma"] = MA_A1
        for row in args["phieu"]["so"].values():
            row["hang"] = "OpenAI"
        quote = args["gia"]
        quote["hang"] = "Google"
        self.assertEqual(card(**args)["cong"][4]["ma"], "PRICE")
        for source in (None, "", "SYNTH/OTHER"):
            quote["nguon_kiem"] = source
            got = card(**args)
            self.assertEqual(got["cong"][4]["ma"], "PRICE")
            self.assertEqual((got["chua_co"], got["dang_co"]), ("CHO", "CHO"))
            self.assertIsNone(got["o7"]["ham_y"])
        quote["nguon_kiem"] = quote["nguon"]
        self.assertEqual(card(**args), _output(self.data, "GOC"))
        quote["nguon"] = "SYNTH/BANG-GIA-2"
        self.assertEqual(card(**args)["cong"][4]["ma"], "PRICE")

    def test_sessions_cross_year_and_weekend(self):
        args = _input(self.data, "GOC")
        args["phieu"]["nghi"] = {"2032": [], "2033": ["2033-01-01", "2033-01-03"]}
        args["gia"].update(phien="2032-12-31", doc="2032-12-31T15:00:00+07:00")
        args["luc"] = "2033-01-07T15:00:00+07:00"
        self.assertEqual(card(**args)["phien"], 4)
        del args["phieu"]["nghi"]["2032"]
        self.assertEqual(card(**args)["cong"][4]["ma"], "CALENDAR")


class TestPrivateCopies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import runpy
        from pathlib import Path

        cls.ui = runpy.run_path(str(Path(__file__).resolve().parents[1] / "MO_PHIEU.pyw"))
        cls.data = _dataset()

    def sample(self, name="GOC"):
        args = _input(self.data, name)
        args["phieu"]["quy_tac"].update(args.pop("quy_tac") or {})
        return args

    def test_preview_all_cases(self):
        for name in self.data["ca"]:
            with self.subTest(name=name):
                output = self.ui["calculate"](self.sample(name))
                self.assertEqual(output["ket_qua"], _output(self.data, name))
                view = output["hien_thi"]
                for i in range(1, 9):
                    self.assertIn(f"\n{i}   ", view)
                if output["ket_qua"]["chua_co"] is None:
                    self.assertNotIn("Chưa có  →", view)
                    self.assertNotIn("Mua dưới", view)
                if output["ket_qua"]["ly_do"] in ("GATE", "REFUTED", "RULE", "OVERLAP"):
                    self.assertNotIn("Mua dưới", view)

    def test_separate_assumptions_and_quote_receipt(self):
        data = self.sample()
        p, price = data["phieu"], data["gia"]
        p["ma"] = MA_A1
        for row in p["so"].values():
            row["hang"] = "OpenAI"
        price.update(hang="xAI", nguon_kiem="SYNTH/AUTRE")
        p["nen_vld"] = {"q": "130000", "dt_tan": "11100000"}
        p["kich_ban"]["xau"]["lg"] = {"theo_nam": ["1800000"] * 3 + ["1700000"] * 2}
        calc, revise = self.ui["calculate"], self.ui["revise"]
        before = calc(data)
        self.assertEqual(before["ket_qua"]["cong"][4]["ma"], "PRICE")
        self.assertIn("đầu kỳ 130000 tấn", before["hien_thi"])
        self.assertIn("1800000 · 1800000 · 1800000 · 1700000 · 1700000", before["hien_thi"])
        form = self.ui["form_values"](data)
        ok = revise(data, form, quote_checked=True)
        self.assertTrue(calc(ok)["ket_qua"]["cong"][4]["dat"])
        for key, val in (("dong", "7500"), ("nguon", "SYNTH/B"), ("hang", "Google")):
            changed = revise(ok, {**form, key: val})
            self.assertIsNone(changed["gia"].get("nguon_kiem"))
            self.assertEqual(calc(changed)["ket_qua"]["cong"][4]["ma"], "PRICE")
        self.assertEqual(self.ui["amount"]("90001/3"), "≈ 30.000  (90001/3)")

    def test_copy_and_replay_ignore_cached_results(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            source = Path(tmp).resolve() / "thep.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            raw = source.read_bytes()
            path, args = self.ui["read_input"](source)
            output = self.ui["calculate"](args)
            output.update(ket_qua={"ly_do": "SELL"}, hien_thi="old text")
            one = self.ui["save_copy"](path, output)
            self.assertEqual(one.name, "thep.A2.1.json")
            old = one.read_bytes()
            _, reread = self.ui["read_input"](one)
            fresh = self.ui["calculate"](reread)
            self.assertEqual(fresh["ket_qua"]["ly_do"], "BUY")
            two = self.ui["save_copy"](path, fresh)
            self.assertEqual(two.name, "thep.A2.2.json")
            self.assertEqual(source.read_bytes(), raw)
            self.assertEqual(one.read_bytes(), old)
            with self.assertRaises(ValueError):
                self.ui["verify_original"](source)
            bad = source.with_name("bad.json")
            bad.write_text('{"gia": {"dong":"1","dong":"2"}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "trùng"):
                self.ui["read_input"](bad)
            from unittest.mock import patch
            private_path = self.ui["private_path"]
            # Kho giả trong thư mục tạm, kể cả đường dẫn qua liên kết khi máy cho phép.
            with patch.dict(private_path.__globals__, ROOT=source.parent):
                with self.assertRaises(ValueError):
                    private_path(source)
                with TemporaryDirectory() as outside:
                    link = Path(outside) / "link.json"
                    try:
                        link.symlink_to(source)
                    except OSError:
                        pass  # Windows có thể cần quyền tạo liên kết.
                    else:
                        with self.assertRaises(ValueError):
                            private_path(link)

    def test_changed_inputs_invalidate_attestations(self):
        data = self.sample()
        changes = self.ui["form_values"](data)
        changes["dong"] = "13000"
        amend = self.ui["revise"]
        changed = amend(data, changes)
        self.assertIsNone(changed["gia"]["hang"])
        self.assertEqual(card(**changed)["ly_do"], "GATE")
        self.assertEqual(card(**amend(data, changes, quote_checked=True))["ly_do"], "SELL")
        changes.update(phien="2033-01-10", doc="2033-01-10T16:00:00+07:00")
        changed = amend(data, changes, quote_checked=True)
        self.assertIsNone(changed["gia"]["kiem_den"])
        self.assertEqual(card(**changed)["cong"][3]["ma"], "RIGHTS_UNCHECKED")
        data = self.sample("F0")
        changes = self.ui["form_values"](data)
        changes["phi"] = "0.002"
        self.assertEqual(card(**amend(data, changes))["ly_do"], "REFUTE_UNPROVED")
        self.assertTrue(data["phieu"]["bac"]["du"])

    def test_time_never_reopens_known_report(self):
        data = self.sample()
        edits = self.ui["form_values"](data)
        earlier = dict(edits, luc="2033-01-09T15:00:00+07:00")
        with self.assertRaises(ValueError):
            self.ui["revise"](data, earlier)
        closed = self.ui["revise"](data, dict(edits, bao_cao_moi=data["luc"]))
        self.assertEqual(card(**closed)["ly_do"], "NEW_REPORT")
        for new_time in ("", "2033-01-12T15:00:00+07:00"):
            with self.assertRaises(ValueError):
                self.ui["revise"](closed, dict(edits, bao_cao_moi=new_time))


if __name__ == "__main__":
    unittest.main()
