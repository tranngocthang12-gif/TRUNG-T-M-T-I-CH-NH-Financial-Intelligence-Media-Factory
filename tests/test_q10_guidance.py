"""Lịch sử BH-8 tự chứa. Thay định danh, số liệu, trật tự ghi và văn bản độc lập."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from decision_support import q10_guidance as guidance


_KEY = dict(entity="SYNTH_MFG_NEXT_08", basis="FY", start="2025-01-01", end="2025-12-31",
            metric="NET_REVENUE", scope="CONSOLIDATED", dim="money", currency="VND", scale_exp=9)
_CUT = "2026-04-16T08:00:00+07:00"
_TIMES = ("published_at", "available_at", "received_at", "recorded_at")
_MISS = "Doanh thu thuần hợp nhất năm 2025 thấp hơn cận dưới kế hoạch ban đầu "
_SPECIFIC = (_MISS + "5 tỷ đồng. Lô N bị hoãn nghiệm thu từ tháng 11 sang tháng 2 năm sau "
             "nên chưa thể ghi nhận doanh thu trong năm 2025.")
_GENERIC = _MISS + "do nhiều khó khăn chung."
_GOOD = "Năm 2025 công ty mở thêm hai điểm bán và được khách hàng bình chọn là nhà cung cấp tiêu biểu."


def _request(amount="75", text=_SPECIFIC):
    def row(role, vid, date, **payload):
        return dict(_KEY, role=role, version_id=vid, source_doc_id="SYNTHETIC_" + vid,
                    **dict.fromkeys(_TIMES, date + "T01:00:00Z"), **payload)
    rows = [
        row("ORIGINAL_TARGET", "First", "2025-03-01", low="80", high="90"),
        row("REVISED_TARGET", "Update", "2025-10-01", low="70", high="80", revises="First"),
        row("ACTUAL", "Result", "2026-03-01", amount=amount),
        row("ANNUAL_REPORT", "Paragraph", "2026-04-16", locator="p.12 §2", text=text),
    ]
    return dict(namespace="SYNTHETIC", contract="BH08_PUBLIC_PREP_V1",
                entity=_KEY["entity"], comparison_key=_KEY.copy(), cutoff=_CUT, records=rows)


class GuidanceTests(unittest.TestCase):
    def test_both_plans_and_remembered_question(self):
        request = _request()
        original = deepcopy(request)
        with patch.object(guidance.exp, "evaluate_application", wraps=guidance.exp.evaluate_application) as call:
            report = guidance.build_report(request)
        call.assert_called_once()
        rule, app = call.call_args.args
        self.assertEqual(rule.lesson_ids, ("BH-8",))
        self.assertEqual(app.context.as_of, _CUT[:10])
        self.assertIs(app.exception_checks[0].triggered, False)
        self.assertEqual(report["question_status"], "APPLICABLE_FOR_RESEARCH")
        self.assertEqual(report["application"]["question"], rule.question)
        self.assertEqual(report["application"]["case_versions"]["REVISED_TARGET"], "Update")
        controls = report["controls"]
        self.assertEqual(controls["source_tier"], "NHỚ")
        self.assertEqual(controls["requested_output"], "RESEARCH_QUESTION")
        self.assertEqual(controls["attribution_status"], "UNVERIFIED")
        self.assertEqual(controls["decision_effect"], "NONE")
        self.assertEqual(controls["probability_adjustment"], "NONE")
        self.assertEqual(controls["causal_attribution"], "NOT_IDENTIFIED")
        self.assertIs(controls["financial_fact_verified"], False)
        self.assertIs(controls["execution_authorized"], False)
        self.assertEqual(report["values"], dict(actual="75", original_gap="-5", revised_gap="0"))
        self.assertEqual(report["evidence"], dict(actual=["Result"], original_gap=["Result", "First"],
                                                 revised_gap=["Result", "Update"], excerpt_used=["Paragraph"]))
        self.assertEqual(report["sources"]["Update"]["revises"], "First")
        self.assertEqual(report["annual_report_observation"], "SPECIFIC_LINK")
        self.assertIs(report["excerpt_check"]["matches_calculation"], True)
        self.assertIn("lô N", report["review_note"])
        self.assertNotIn("lô M", report["review_note"])
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)
        self.assertEqual(request, original)
        with patch.object(guidance.Path, "read_bytes", return_value=b"changed"):
            with self.assertRaises(ValueError):
                guidance.build_report(request)

    def test_closed_intervals_exact_arithmetic_and_no_shortfall(self):
        for amount, actual, first, revised in (
            ("69.875", "559/8", "-81/8", "-1/8"),
            ("70", "70", "-10", "0"), ("80.00", "80", "0", "0"),
            ("90", "90", "0", "10"), ("90.25", "361/4", "1/4", "41/4"),
        ):
            with self.subTest(amount=amount):
                request = _request(amount, _GENERIC)
                report = guidance.build_report(request)
                self.assertEqual(report["values"], dict(actual=actual, original_gap=first, revised_gap=revised))
                if first.startswith("-"):
                    self.assertEqual(report["annual_report_observation"], "GENERIC_ONLY")
                    self.assertEqual(report["question_status"], "APPLICABLE_FOR_RESEARCH")
                else:
                    self.assertEqual(report["annual_report_observation"], "OUT_OF_SCOPE")
                    self.assertEqual(report["evidence"]["excerpt_used"], [])
                    self.assertEqual(report["question_status"], "EXCLUDED")
                    request["records"] = request["records"][::2]
                    self.assertEqual(guidance.build_report(request)["question_status"], "EXCLUDED")

    def test_content_is_distinct_from_numerical_agreement(self):
        mismatch = guidance.build_report(_request("74.75"))
        self.assertEqual(mismatch["annual_report_observation"], "SPECIFIC_LINK")
        self.assertEqual(mismatch["values"]["original_gap"], "-21/4")
        self.assertIs(mismatch["excerpt_check"]["matches_calculation"], False)
        self.assertIn("không khớp", mismatch["review_note"])
        good = guidance.build_report(_request(text=_GOOD))
        self.assertEqual(good["annual_report_observation"], "POSITIVE_ONLY")
        self.assertEqual(good["question_status"], "APPLICABLE_FOR_RESEARCH")
        self.assertIn("các phần khác", good["review_note"])
        for text in (_SPECIFIC + " Công ty đã rút lại lời giải thích.", _SPECIFIC.replace("2025", "2024"),
                     _SPECIFIC.replace("bị hoãn", "không bị hoãn"), _GOOD + " " + _GENERIC):
            report = guidance.build_report(_request(text=text))
            self.assertEqual(report["annual_report_observation"], "NEEDS_MANUAL_REVIEW")
            self.assertEqual(report["question_status"], "INSUFFICIENT_EVIDENCE")
            self.assertEqual(report["values"], good["values"])
            self.assertIsNone(report["application"]["question"])
            self.assertNotIn("lô N", report["review_note"])

    def test_missing_evidence_only_withdraws_dependent_results(self):
        for index, missing, observation in (
            (0, {"original_gap"}, "NOT_ASSESSABLE"), (1, {"revised_gap"}, "SPECIFIC_LINK"),
            (2, {"actual", "original_gap", "revised_gap"}, "NOT_ASSESSABLE"), (3, set(), "NO_EXCERPT"),
        ):
            with self.subTest(index=index):
                request = _request()
                lost = request["records"].pop(index)
                report = guidance.build_report(request)
                self.assertEqual({k for k, v in report["values"].items() if v is None}, missing)
                self.assertEqual(set(report["null_reasons"]), missing)
                self.assertEqual(report["annual_report_observation"], observation)
                self.assertEqual(report["question_status"], "INSUFFICIENT_EVIDENCE")
                self.assertNotIn(lost["version_id"], report["sources"])
                for field in missing:
                    self.assertEqual(report["evidence"][field], [])

    def test_same_basis_and_excerpt_locator(self):
        for index, field, value, reason in (
            (0, "start", "2025-02-01", "START_MISMATCH"),
            (1, "basis", "TTM", "BASIS_MISMATCH"), (1, "scope", "SEPARATE", "SCOPE_MISMATCH"),
            (1, "currency", "USD", "CURRENCY_MISMATCH"), (1, "scale_exp", 6, "SCALE_EXP_MISMATCH"),
            (1, "dim", "count", "DIM_MISMATCH"), (2, "metric", "GROSS_PROFIT", "ACTUAL_METRIC_MISMATCH"),
            (3, "locator", "p.13 §2", "LOCATOR_MISMATCH"), (3, "end", "2025-12-30", "END_MISMATCH"),
        ):
            with self.subTest(field=field):
                request = _request()
                row = request["records"][index]
                row[field] = value
                report = guidance.build_report(request)
                self.assertEqual(report["excluded"], {row["version_id"]: reason})
                self.assertEqual(report["question_status"], "INSUFFICIENT_EVIDENCE")
                self.assertNotIn(row["role"], report["application"]["available_fact_ids"])
                self.assertIn(row["version_id"], report["trace"]["visible_versions"])
                request["records"].pop(index)
                without = guidance.build_report(request)
                for name in ("values", "evidence", "annual_report_observation"):
                    self.assertEqual(report[name], without[name])

    def test_replay_at_boundary_and_tie_break(self):
        request = _request()
        delayed = request["records"][1]
        delayed.update(received_at=_CUT, recorded_at="2026-04-16T01:00:00.000001000Z")
        early = guidance.build_report(request)
        self.assertNotIn("Update", json.dumps(early))
        request["records"].remove(delayed)
        self.assertEqual(early, guidance.build_report(request))
        request["records"].insert(0, delayed)
        later = guidance.build_report(dict(request, cutoff="2026-04-16T08:00:00.000001+07:00"))
        self.assertEqual(later["trace"]["visible_versions"], ["First", "Result", "Paragraph", "Update"])
        self.assertEqual(later["values"]["revised_gap"], "0")
        request["records"].reverse()
        self.assertEqual(early, guidance.build_report(request))
        delayed["recorded_at"] = _CUT
        self.assertEqual(guidance.build_report(request)["trace"]["visible_versions"],
                         ["First", "Result", "Paragraph", "Update"])

    def test_every_instant_checked_before_filter(self):
        for field in (*_TIMES, "cutoff"):
            request = _request()
            request["records"][0]["recorded_at"] = "2028-01-01T00:00:00Z"
            target = request if field == "cutoff" else request["records"][0]
            target[field] = "2026-04-16T01:00:00.000000100Z"
            with self.subTest(field=field), self.assertRaises(ValueError) as caught:
                guidance.build_report(request)
            self.assertEqual(caught.exception.code, "PRECISION")
            self.assertIn(field, str(caught.exception))
        for value in ("2026-04-16T01:00:00", "2026-04-16T01:00:00-00:00", None):
            with self.assertRaises(ValueError):
                guidance.build_report(dict(_request(), cutoff=value))

    def test_invalid_histories_refused(self):
        for index, change in (
            (0, dict(high="79")), (0, dict(low="1/2")), (0, dict(role=[])), (0, dict(entity="OTHER")),
            (1, dict(revises="Other")), (1, dict(revises="Update")), (1, dict(source_doc_id="SYNTHETIC_First")),
            (1, dict(published_at="2024-11-20T00:00:00Z")), (1, dict(received_at="2025-10-02T00:00:00Z")),
            (1, dict.fromkeys(_TIMES, "2026-03-01T01:00:00Z")), (2, dict(amount=75)), (2, dict(amount="NaN")),
            (2, dict(amount="1e3")), (2, dict(scale_exp=True)), (3, dict(text=" ")), (3, dict(extra="label")),
        ):
            request = _request()
            request["records"][index].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                guidance.build_report(request)
        request = _request()
        for invalid in (None, dict(request, namespace="REAL"), dict(request, contract="unknown"),
                        dict(request, comparison_key=dict(_KEY, scale_exp=6)), dict(request, extra=None),
                        dict(request, records=request["records"] * 2), dict(request, records=None)):
            with self.assertRaises(ValueError):
                guidance.build_report(invalid)


if __name__ == "__main__":
    unittest.main()
