"""BH-7. Kiểm lịch sử giả lập dựng tại chỗ và các biến đổi giữ hoặc rút căn cứ."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from decision_support import q10_volume_origins as volume


FIRM = "SYNTH_MFG_07"
EARLY = "2026-04-20T08:00:00+07:00"
CUT = "2026-04-20T09:00:00+07:00"
LATE = "2026-04-20T02:00:00.000001000Z"


def _doc(method="WEIGH", amount="125", **changes):
    doc = dict(publisher="NGUON_NGOAI", method_id=method, quoted_doc=None,
               amount=amount, unit="kg", basis="DEALER_RECEIPT", coverage="ALL",
               start="2026-01-01", end="2026-03-31", available_at=EARLY, recorded_at=EARLY)
    doc.update(changes)
    return doc


def _quote(parent, **changes):
    return _doc("QUOTE", quoted_doc=parent, **changes)


def _request(**others):
    methods = {
        "FIRM": "Doanh nghiệp tổng hợp phiếu giao nhận của mình.",
        "QUOTE": "Đăng lại số của quoted_doc, có thể đổi đơn vị. Không đo mới.",
        "WEIGH": "Hiệp hội trực tiếp cân hàng tại điểm nhận của đại lý, dùng cân và sổ riêng, "
                 "không dùng dữ liệu doanh nghiệp.",
        "CHECKOUT": "Hiệp hội ghi khối lượng tại quầy khi khách cuối mua, không dùng phiếu giao đại lý.",
        "COUNT": "Hiệp hội đếm thùng trực tiếp khi đại lý nhận hàng, không dùng phiếu doanh nghiệp. "
                 "Chưa biết khối lượng mỗi thùng.",
        "LOCAL": "Nhóm đại lý miền Bắc cân tại điểm nhận bằng cân và sổ riêng, "
                 "không lấy dữ liệu của doanh nghiệp hoặc hiệp hội.",
    }
    return dict(version="BH07-PUBLIC-DRAFT-1", namespace="SYNTHETIC", entity=FIRM,
                product="P07", market="VN", claim_doc="issuer", cutoff=CUT, methods=methods,
                kg_per_unit={"kg": "1", "t": "1000", "box": None},
                documents=dict(issuer=_doc("FIRM", publisher=FIRM), **others))


class VolumeOriginsTests(unittest.TestCase):
    def test_quotes_do_not_create_measurements(self):
        request = _request(press=_quote("issuer"), wire=_quote("press", amount="0.125", unit="t"),
                           copy=_quote("wire", publisher="HIEP_HOI"))
        before = deepcopy(request)
        report = volume.build_report(request)
        self.assertEqual(request, before)
        self.assertEqual(report["origin_groups"], {"issuer": ["issuer", "copy", "press", "wire"]})
        self.assertEqual(report["status"], "NO_EXTERNAL_ORIGIN")
        self.assertEqual(report["evidence"], {"claim_kg": ["issuer"]})
        self.assertEqual(report["application"]["status"], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(report["difference_kg"])
        self.assertEqual(report["trace"]["documents"]["wire"]["quoted_doc"], "press")
        self.assertEqual(report["trace"]["documents"]["copy"]["origin"], "issuer")
        request["documents"] = dict(reversed(list(request["documents"].items())))
        self.assertEqual(volume.build_report(request), report)
        request["documents"]["issuer"]["amount"] = "321"
        self.assertEqual(report["trace"]["documents"]["issuer"]["amount"], "125")

    def test_same_mass_has_a_real_zero_only_with_new_measurement(self):
        report = volume.build_report(_request(scale=_doc(amount="0.125", unit="t"),
                                              news=_quote("scale", recorded_at=CUT)))
        self.assertEqual(report["status"], "MATCH")
        self.assertEqual(report["origin_groups"]["scale"], ["scale", "news"])
        self.assertEqual(report["difference_kg"], "0")
        self.assertEqual(report["evidence"]["difference_kg"], ["issuer", "scale"])
        self.assertEqual(report["trace"]["documents"]["news"]["recorded_at"], CUT)
        report = volume.build_report(_request(news=_doc(None, publisher="HIEP_HOI"),
                                              repeat=_quote("news")))
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertEqual(report["unusable"], {"news": "UNKNOWN_ORIGIN", "repeat": "UNKNOWN_ORIGIN"})
        self.assertEqual(report["origin_groups"], {"issuer": ["issuer"]})
        self.assertIsNone(report["compared_origin"])
        self.assertIsNone(report["external_kg"])

    def test_local_scope_does_not_remove_valid_comparison(self):
        request = _request(regional=_doc("LOCAL", "55", coverage="NORTH"),
                           scale=_doc(amount="0.125125", unit="t"))
        report = volume.build_report(request)
        self.assertEqual(report["unusable"], {"regional": "COVERAGE_MISMATCH"})
        self.assertEqual(report["origin_groups"]["regional"], ["regional"])
        self.assertEqual(report["compared_origin"], "scale")
        self.assertEqual(report["external_kg"], "1001/8")
        self.assertEqual(report["difference_kg"], "-1/8")
        self.assertIn("-1/8 kg", report["owner_text"])
        self.assertIn("regional", report["withdraw"])
        self.assertEqual(report["evidence"]["external_kg"], ["scale"])
        self.assertEqual(report["application"]["supporting_case_fact_ids"], ["issuer", "scale"])
        request["documents"]["issuer"].update(unit="t", amount="0.15")
        changed = volume.build_report(request)
        self.assertEqual(changed["claim_kg"], "150")
        self.assertEqual(changed["difference_kg"], "199/8")
        self.assertEqual(changed["trace"]["documents"]["scale"], report["trace"]["documents"]["scale"])
        del request["documents"]["scale"]
        self.assertIsNone(volume.build_report(request)["difference_kg"])

    def test_exclusions_and_their_reprints(self):
        for source, reason in (
            (_doc("CHECKOUT", basis="RETAIL_SALE"), "RETAIL_NOT_DEALER_RECEIPT"),
            (_doc(start="2026-03-01"), "PERIOD_MISMATCH"),
            (_doc(end="2026-03-30"), "PERIOD_MISMATCH"),
            (_doc(coverage="NORTH"), "COVERAGE_MISMATCH"),
        ):
            with self.subTest(reason=reason):
                copy = dict(source, method_id="QUOTE", quoted_doc="survey")
                report = volume.build_report(_request(survey=source, press=copy))
                self.assertEqual(report["status"], "NOT_COMPARABLE")
                self.assertEqual(report["unusable"], {"survey": reason, "press": reason})
                self.assertEqual(report["application"]["status"], "EXCLUDED")
                self.assertEqual(report["claim_kg"], "125")
                self.assertIsNone(report["external_kg"])
                self.assertIsNone(report["difference_kg"])

    def test_conversion_must_be_supplied_even_for_zero_boxes(self):
        request = _request(boxes=_doc("COUNT", "0", unit="box"))
        report = volume.build_report(request)
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertEqual(report["unusable"], {"boxes": "UNKNOWN_KG_PER_BOX"})
        self.assertIsNone(report["external_kg"])
        request["kg_per_unit"]["box"] = "1.25"
        self.assertEqual(volume.build_report(request)["external_kg"], "0")
        request["documents"]["boxes"]["amount"] = "100"
        self.assertEqual(volume.build_report(request)["difference_kg"], "0")
        for factor in ("0", "NaN", "-1", True, "1/3"):
            request["kg_per_unit"]["box"] = factor
            with self.assertRaises(ValueError):
                volume.build_report(request)

    def test_replay_uses_both_instants_and_no_hidden_metadata(self):
        before = volume.build_report(_request(paper=_quote("issuer")))
        for field in ("available_at", "recorded_at"):
            request = _request(paper=_quote("issuer"), private=_doc(amount="77", **{field: LATE}))
            with self.subTest(field=field):
                self.assertEqual(volume.build_report(request), before)
                request["cutoff"] = "2026-04-20T09:00:00.000001+07:00"
                full = volume.build_report(request)
                self.assertEqual(full["status"], "DIFFERENT")
                self.assertEqual(full["difference_kg"], "48")
                self.assertEqual(full["trace"]["documents"]["private"][field], LATE)
                request["cutoff"] = CUT
                self.assertEqual(volume.build_report(request), before)

    def test_no_look_through_missing_link(self):
        request = _request(valid=_doc(amount="118"),
                           embargo=_quote("issuer", recorded_at=LATE),
                           wire=_quote("embargo"), copy=_quote("wire"))
        with_hidden = volume.build_report(request)
        del request["documents"]["embargo"]
        self.assertEqual(with_hidden, volume.build_report(request))
        self.assertNotIn("embargo", json.dumps(with_hidden))
        self.assertEqual(with_hidden["unusable"], {"wire": "UNKNOWN_ORIGIN", "copy": "UNKNOWN_ORIGIN"})
        self.assertEqual(with_hidden["difference_kg"], "7")
        self.assertEqual(with_hidden["origin_groups"]["issuer"], ["issuer"])

    def test_bad_times_never_round_into_cutoff(self):
        for field in ("cutoff", "available_at", "recorded_at"):
            for stamp, code in (("2026-04-20T09:00:00.0000001+07:00", "PRECISION"),
                                ("2026-04-20T09:00:00", "FORMAT"),
                                ("0001-01-01T00:00:00+07:00", "UTC_RANGE")):
                request = _request(unknown=_doc(available_at=LATE, recorded_at=LATE))
                target = request if field == "cutoff" else request["documents"]["unknown"]
                target[field] = stamp
                with self.subTest(field=field, stamp=stamp), self.assertRaises(ValueError) as error:
                    volume.build_report(request)
                self.assertEqual(error.exception.code, code)
                self.assertIn(field, str(error.exception))

    def test_inconsistent_provenance_is_refused(self):
        for docs in (
            dict(a=_quote("b"), b=_quote("a")), dict(a=_quote("a")),
            dict(a=_doc("QUOTE")), dict(a=_doc("FIRM", publisher=FIRM)),
            dict(a=_doc(quoted_doc="issuer")), dict(a=_doc("LOCAL")),
            dict(a=_doc("CHECKOUT")), dict(a=_doc("COUNT", "5.2", unit="box")),
            dict(a=_quote("issuer", amount="124")), dict(a=_quote("issuer", coverage="NORTH")),
            dict(a=_doc(), b=_doc(publisher="ALIAS")), dict(a=_doc(publisher=FIRM)),
            dict(a=_doc(available_at=CUT), b=_quote("a")),
        ):
            with self.subTest(docs=docs), self.assertRaises(ValueError):
                volume.build_report(_request(**docs))
        request = _request(a=_doc(), b=_doc("COUNT", "100", unit="box"))
        request["kg_per_unit"]["box"] = "1.25"
        with self.assertRaises(ValueError):
            volume.build_report(request)

    def test_input_domain(self):
        for field, bad in (("namespace", "REAL"), ("version", "other"), ("product", "other"),
                           ("market", "other"), ("entity", "other"), ("documents", []),
                           ("claim_doc", "missing"), ("methods", None), ("kg_per_unit", []),
                           ("case_id", "unsupported")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                volume.build_report(dict(_request(), **{field: bad}))
        for field, bad in (("amount", False), ("amount", 125.0), ("amount", "-125"),
                           ("amount", "0.1e3"), ("amount", "Infinity"), ("method_id", []),
                           ("method_id", "OTHER"), ("quoted_doc", {}), ("publisher", ""),
                           ("unit", "lb"), ("start", "2026-03-32"), ("end", "2025-03-31"),
                           ("coverage", None), ("basis", []), ("extra", True)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                volume.build_report(_request(measure=dict(_doc(), **{field: bad})))
        for section, key, value in (("methods", "WEIGH", "Sao chép lại số doanh nghiệp."),
                                    ("kg_per_unit", "kg", "2"), ("kg_per_unit", "t", "1")):
            request = _request(measure=_doc())
            request[section][key] = value
            with self.assertRaises(ValueError):
                volume.build_report(request)

    def test_real_notebook_and_evaluator_are_used(self):
        request = _request(measure=_doc())
        request["cutoff"] = "2026-04-20T18:00:00Z"
        with patch.object(volume.exp, "evaluate_application", wraps=volume.exp.evaluate_application) as evaluate:
            report = volume.build_report(request)
        evaluate.assert_called_once()
        rule, app = evaluate.call_args.args
        self.assertEqual(rule.lesson_ids, ("BH-7",))
        self.assertEqual(app.context.as_of, "2026-04-21")
        self.assertEqual(app.supporting_case_fact_ids, ("issuer", "measure"))
        self.assertEqual(report["application"]["status"], "APPLICABLE_FOR_RESEARCH")
        controls = report["controls"]
        self.assertEqual(controls["question"], report["application"]["question"])
        self.assertEqual(controls["source_tier"], "NHỚ")
        self.assertEqual(controls["attribution_status"], "UNVERIFIED")
        self.assertEqual(controls["decision_effect"], "NONE")
        self.assertEqual(controls["requested_output"], "RESEARCH_QUESTION")
        for field in ("execution_authorized", "build_authorized", "financial_fact_verified"):
            self.assertIs(controls[field], False)
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)
        with patch.object(volume.Path, "read_bytes", return_value=b"modified"), self.assertRaises(ValueError):
            volume.build_report(request)


if __name__ == "__main__":
    unittest.main()
