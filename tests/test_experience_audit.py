"""Evidence and scope invariants; these tests do not establish investment benefit."""
import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from decision_support.experience import (
    ApplicabilityContext, AttributionVerification, ConflictResolution,
    ExceptionCheck, ExceptionCondition, ExperienceApplication, ExperienceRule,
    SourceAttribution, evaluate_application,
)
from tools.experience_audit import (
    AuditError, BASELINE_LESSON_IDS, NOTEBOOK, audit_repository, index_sources, parse_lessons,
)


ROOT = Path(__file__).resolve().parents[1]


class NotebookAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / NOTEBOOK).read_text(encoding="utf-8")
        cls.rows = parse_lessons(cls.text)

    def test_actual_snapshot_inventory_is_not_a_reading_claim(self):
        report = audit_repository(ROOT)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["lessons"]["count"], 56)
        self.assertEqual(report["lessons"]["groups"], {"A": 5, "B": 7, "C": 7, "D": 2, "E": 4, "F": 6, "G": 3, "KL": 22})
        self.assertEqual(report["lessons"]["declared_source_tiers"], {"NHỚ": 56})
        self.assertEqual(report["lessons"]["verified_book_page_locators"], 0)
        self.assertEqual(report["bibliography"]["distinct_named_book_titles"], 38)
        self.assertEqual(report["bibliography"]["distinct_named_people"], 40)
        self.assertEqual(report["bibliography"]["book_associated_named_people"], 36)
        self.assertIsNone(report["bibliography"]["verified_author_count"])
        self.assertEqual(report["reading_queue"]["count"], 30)
        self.assertEqual(report["reading_queue"]["status_counts"], {"SOURCED": 1, "QUEUED": 29})
        self.assertEqual(report["reading_queue"]["book_items"], 0)
        self.assertEqual(report["source_manifest"]["kind_counts"], {"LAW": 2})
        self.assertEqual(report["source_manifest"]["original_asset_count"], 3)
        self.assertEqual(report["notes"]["book_note_count"], 0)
        self.assertEqual(report["notes"]["status_counts"], {"DRAFT": 1})
        self.assertEqual(report["academy"]["declared_levels"], {"NOT_STARTED": 18, "SYNTHESIZED": 2})
        self.assertEqual(report["learning_evidence"]["whole_book_reading"], "NOT_ESTABLISHED_BY_AVAILABLE_ARTIFACTS")

    def test_original_ids_source_text_and_kl_rows_are_preserved(self):
        self.assertEqual({row.id for row in self.rows}, BASELINE_LESSON_IDS)
        lines = self.text.splitlines()
        for row in self.rows:
            self.assertEqual(row.original_line, lines[row.line_number - 1])
            self.assertEqual(row.source, row.original_line.split("|")[2].strip())
            self.assertEqual(row.question is None, row.group == "KL")
        row = next(x for x in self.rows if x.id == "BH-46")
        self.assertIn("Facts and Fallacies of Economics", row.source)  # Preserve an unverified label; do not silently correct.

    def test_multititle_rows_count_titles_individually_without_substring_inflation(self):
        selected = tuple(x for x in self.rows if x.id in {"BH-19", "BH-36"})
        titles = {x["title_as_written"] for x in index_sources(selected)["titles"]}
        self.assertEqual(titles, {"How to Make Money in Stocks", "The Successful Investor",
                                  "How to Make Money in Stocks Getting Started", "Market Wizards", "Unknown Market Wizards"})
        only_long = replace(self.rows[0], source="Jack Schwager, Unknown Market Wizards")
        self.assertEqual([x["title_as_written"] for x in index_sources((only_long,))["titles"]], ["Unknown Market Wizards"])

    def test_duplicate_missing_malformed_and_unknown_rows_fail_closed(self):
        first = self.rows[0]
        corruptions = (
            self.text + "\n" + first.original_line,
            self.text.replace(next(x.original_line for x in self.rows if x.id == "BH-56"), ""),
            self.text.replace(first.original_line, first.original_line.replace("| NHỚ |", "| NHỚ")),
            self.text.replace(first.source, "A different author, One Up on Wall Street", 1),
            self.text.replace(first.original_line, first.original_line.replace("| NHỚ |", "| PROVEN |")),
            self.text.replace("## Nhóm B", "## Nhóm H"),
        )
        for text in corruptions:
            with self.subTest(text=text[-60:]), self.assertRaises(AuditError):
                parse_lessons(text)

    def test_changing_remembered_label_does_not_create_a_page_locator(self):
        first = self.rows[0]
        promoted = self.text.replace(first.original_line, first.original_line.replace("| NHỚ |", "| CÓ TRANG |"))
        with self.assertRaisesRegex(AuditError, "reviewed source locator"):
            parse_lessons(promoted)

    def test_audit_is_read_only_for_sources_notebook_and_ledger(self):
        paths = [ROOT / NOTEBOOK, ROOT / "library/reading_queue.yaml", ROOT / "library/SOURCE_MANIFEST.json",
                 ROOT / "academy/competency_map.yaml", ROOT / "ledger/predictions.jsonl", ROOT / "ledger/resolutions.jsonl"]
        before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        self.assertTrue(audit_repository(ROOT)["ok"])
        self.assertEqual(before, {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


class CorruptedAuditInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("library/kinh_nghiem", "library/notes", "library/sources/law", "academy"):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        (self.root / NOTEBOOK).write_text((ROOT / NOTEBOOK).read_text(encoding="utf-8"), encoding="utf-8")
        self.pdf = self.root / "library/sources/law/original.pdf"
        self.pdf.write_bytes(b"synthetic source fixture, not an actual book")
        self.manifest = {"files": {"law": {"kind": "LAW", "original_path": "library/sources/law/original.pdf",
                                           "original_sha256": hashlib.sha256(self.pdf.read_bytes()).hexdigest()}}}
        self._json("library/SOURCE_MANIFEST.json", self.manifest)
        self._json("library/reading_queue.yaml", {"items": [{"doc_id": "law", "kind": "LAW", "status": "SOURCED"}]})
        (self.root / "academy/competency_map.yaml").write_text("last_reviewed: 2026-11-30\ncompetencies: {}\n", encoding="utf-8")

    def _json(self, name, value):
        (self.root / name).write_text(json.dumps(value), encoding="utf-8")

    def _fails(self):
        report = audit_repository(self.root)
        self.assertFalse(report["ok"], report)
        self.assertFalse(report["counts_available"])
        self.assertNotIn("lessons", report)
        return report["errors"]

    def test_valid_fixture_then_changed_pdf_cannot_keep_source_attestation(self):
        self.assertTrue(audit_repository(self.root)["ok"])
        self.pdf.write_bytes(b"changed after pinning")
        self.assertIn("SHA-256", " ".join(self._fails()))

    def test_duplicate_json_keys_and_nan_are_rejected(self):
        for corrupt in ('{"items": [], "items": []}', '{"items": [], "x": NaN}', '{"items": null}'):
            (self.root / "library/reading_queue.yaml").write_text(corrupt)
            self._fails()

    def test_claim_sourced_without_manifest_entry_and_missing_note_source(self):
        self._json("library/reading_queue.yaml", {"items": [{"doc_id": "ghost", "kind": "BOOK", "status": "SOURCED"}]})
        self.assertIn("absent from manifest", " ".join(self._fails()))
        self._json("library/reading_queue.yaml", {"items": []})
        self._json("library/notes/fake.json", {"id": "fake", "status": "CITED", "doc_ids": ["ghost"], "points": []})
        self.assertIn("unpinned", " ".join(self._fails()))

    def test_bad_yaml_and_paths_outside_repo_fail_closed(self):
        (self.root / "academy/competency_map.yaml").write_text("competencies: {}\ncompetencies: {}\n")
        self._fails()
        (self.root / "academy/competency_map.yaml").write_text("competencies: {}\n")
        bad = copy.deepcopy(self.manifest)
        bad["files"]["law"]["original_path"] = "../outside.pdf"
        self._json("library/SOURCE_MANIFEST.json", bad)
        self.assertIn("outside", " ".join(self._fails()))

    def _audit_without_external_reads(self):
        """Assert that rejection happens before opening or listing an external target."""
        def guarded(method):
            def call(path, *args, **kwargs):
                self.assertTrue(path.resolve().is_relative_to(self.root.resolve()),
                                f"attempted external read or directory listing: {path}")
                return method(path, *args, **kwargs)
            return call

        with mock.patch.object(Path, "read_bytes", guarded(Path.read_bytes)), \
                mock.patch.object(Path, "read_text", guarded(Path.read_text)), \
                mock.patch.object(Path, "glob", guarded(Path.glob)):
            result = audit_repository(self.root)
        self.assertFalse(result["ok"], result)
        self.assertFalse(result["counts_available"])
        self.assertIn("outside repository", " ".join(result["errors"]))
        self.assertNotIn("lessons", result)
        return result

    def test_every_input_file_symlink_is_bounded_before_reading(self):
        self._json("library/notes/sample.json", {"id": "sample", "status": "DRAFT", "doc_ids": ["law"], "points": []})
        paths = (NOTEBOOK, "library/reading_queue.yaml", "library/SOURCE_MANIFEST.json",
                 "academy/competency_map.yaml", "library/notes/sample.json",
                 "library/sources/law/original.pdf")
        with tempfile.TemporaryDirectory() as outside:
            for relative in paths:
                with self.subTest(path=relative):
                    local = self.root / relative
                    content = local.read_bytes()
                    target = Path(outside) / "external-input"
                    target.write_bytes(content)  # Valid data; old unbounded readers would accept it.
                    local.unlink()
                    local.symlink_to(target)
                    try:
                        self._audit_without_external_reads()
                    finally:
                        local.unlink()
                        local.write_bytes(content)

    def test_notes_directory_symlink_is_rejected_before_glob(self):
        directory = self.root / "library/notes"
        directory.rmdir()
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "sample.json").write_text(json.dumps({
                "id": "EXTERNAL_CONTENT_MUST_NOT_APPEAR", "status": "DRAFT", "doc_ids": ["law"], "points": []}))
            directory.symlink_to(outside, target_is_directory=True)
            report = self._audit_without_external_reads()
            self.assertNotIn("EXTERNAL_CONTENT_MUST_NOT_APPEAR", json.dumps(report))

    def test_audit_root_itself_may_be_a_symlink_to_the_canonical_repository(self):
        with tempfile.TemporaryDirectory() as aliases:
            alias = Path(aliases) / "repository"
            alias.symlink_to(self.root, target_is_directory=True)
            report = audit_repository(alias)
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["lessons"]["count"], 56)


class ExperienceApplicationTests(unittest.TestCase):
    def setUp(self):
        # Illustrative project hypothesis from BH-14, not a verified book quote
        # and not a rule that an earnings/cash gap predicts losses or fraud.
        self.rule = ExperienceRule(
            id="EXP-CASH-RESEARCH-v1", lesson_ids=("BH-14",),
            question="Why do earnings and operating cash flow differ across matched periods?",
            source=SourceAttribution("NHỚ", "Peter Lynch", "One Up on Wall Street"),
            markets=("VN",), sectors=("MANUFACTURING",), business_types=("NON_FINANCIAL",),
            strategy_families=("FUNDAMENTAL_RESEARCH",), min_horizon_days=90, max_horizon_days=1825,
            applicability="Matched consolidated periods and reporting currency for a nonfinancial manufacturer.",
            exceptions=(ExceptionCondition("SCOPE_CHANGE", "Material acquisition or reporting-scope change makes periods incomparable."),),
            counterexample="A sound growing company can absorb cash in seasonal working capital.",
            observable_test="Reconcile reported net income to operating cash using the statement and working-capital notes.",
            required_fact_ids=("FACT-NI", "FACT-CFO"), conflicting_lesson_ids=(),
            conflict_search_note="No explicit opposing BH ID for this diagnostic; test seasonality and scope exceptions.",
        )
        self.context = ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL", "FUNDAMENTAL_RESEARCH", 365, "2026-11-30")
        self.application = ExperienceApplication(self.rule.id, self.context, ("FACT-NI", "FACT-CFO"),
                                                (ExceptionCheck("SCOPE_CHANGE", False, ("FACT-SCOPE",)),), ())
        self.facts = {"FACT-NI", "FACT-CFO", "FACT-SCOPE"}

    def _evaluate(self, rule=None, application=None, facts=None):
        return evaluate_application(rule or self.rule, application or self.application,
                                    available_fact_ids=self.facts if facts is None else facts,
                                    known_lesson_ids=BASELINE_LESSON_IDS)

    def _reviewed_source(self):
        return SourceAttribution("CÓ TRANG", "Synthetic Author", "Synthetic Book",
                                 AttributionVerification("Synthetic Author", "Synthetic Book", "test edition", 12,
                                                         "A synthetic quotation for a structural test only.",
                                                         "fixture://source", "a" * 64, "Anthropic", "OpenAI"))

    def test_remembered_and_model_prior_can_form_questions_without_relearning_or_promotion(self):
        for source in (self.rule.source, SourceAttribution("MODEL_PRIOR")):
            result = self._evaluate(replace(self.rule, source=source))
            self.assertEqual(result.status, "APPLICABLE_FOR_RESEARCH")
            self.assertEqual(result.question, self.rule.question)
            self.assertEqual(result.attribution_status, "UNVERIFIED")
            self.assertEqual(result.profitability_status, "UNTESTED")
            self.assertFalse(result.financial_fact_verified)
            self.assertFalse(result.execution_authorized)

    def test_book_review_does_not_establish_profit_or_execution_validity(self):
        rule = replace(self.rule, source=self._reviewed_source())
        result = self._evaluate(rule)
        self.assertEqual(result.status, "APPLICABLE_FOR_RESEARCH")
        self.assertEqual(result.attribution_status, "PAGE_REVIEW_ATTESTED")
        self.assertEqual(result.profitability_status, "UNTESTED")
        for output in ("VERIFIED_FINANCIAL_FACT", "EXECUTION_AUTHORIZATION", "PROVEN"):
            self.assertEqual(self._evaluate(rule, replace(self.application, requested_output=output)).status, "INVALID_RECORD")
        for claim in ("PROVEN", "SUPPORTED", "PRODUCTION_PROVEN"):
            self.assertEqual(self._evaluate(rule, replace(self.application, claimed_profitability=claim)).status, "INVALID_RECORD")

    def test_wrong_attribution_missing_locator_and_same_provider_are_rejected(self):
        source = self._reviewed_source()
        bad_sources = (
            replace(source, claimed_author="A different author"),
            replace(source, claimed_title="A different book"),
            replace(source, verification=None),
            replace(source, verification=replace(source.verification, page=0)),
            replace(source, verification=replace(source.verification, edition="")),
            replace(source, verification=replace(source.verification, source_sha256="unhashed")),
            replace(source, verification=replace(source.verification, verifier_provider="anthropic")),
            replace(source, verification=replace(source.verification, verifier_provider="Unknown AI")),
        )
        for bad in bad_sources:
            with self.subTest(source=bad):
                self.assertEqual(self._evaluate(replace(self.rule, source=bad)).status, "INVALID_RECORD")

    def test_model_prior_cannot_claim_an_author_and_memory_cannot_claim_a_verified_page(self):
        for source in (SourceAttribution("MODEL_PRIOR", "Someone", "A book"),
                       SourceAttribution("NHỚ", "Synthetic Author", "Synthetic Book", self._reviewed_source().verification),
                       SourceAttribution("MODEL_PRIOR", verification={}),
                       SourceAttribution("NHỚ", "Someone", "A book", verification=False)):
            self.assertEqual(self._evaluate(replace(self.rule, source=source)).status, "INVALID_RECORD")

    def test_scope_is_not_universal_across_banks_markets_strategies_or_horizons(self):
        contexts = (replace(self.context, sector="BANKING"), replace(self.context, business_type="BANK"),
                    replace(self.context, market="US"), replace(self.context, strategy_family="TREND"),
                    replace(self.context, horizon_days=1))
        for context in contexts:
            self.assertEqual(self._evaluate(application=replace(self.application, context=context)).status, "UNSUPPORTED_CONTEXT")
        self.assertEqual(self._evaluate(replace(self.rule, sectors=("*",))).status, "INVALID_RECORD")

    def test_missing_case_facts_or_unexamined_exception_prevent_application(self):
        self.assertEqual(self._evaluate(facts={"FACT-NI", "FACT-SCOPE"}).status, "INSUFFICIENT_EVIDENCE")
        cases = (replace(self.application, supporting_case_fact_ids=()),
                 replace(self.application, supporting_case_fact_ids=("FACT-NI",)),
                 replace(self.application, exception_checks=()),
                 replace(self.application, exception_checks=(ExceptionCheck("SCOPE_CHANGE", None, ("FACT-SCOPE",)),)),
                 replace(self.application, exception_checks=(ExceptionCheck("SCOPE_CHANGE", False, ()),)))
        for case in cases:
            self.assertEqual(self._evaluate(application=case).status, "INSUFFICIENT_EVIDENCE")

    def test_triggered_exception_excludes_even_with_all_facts(self):
        app = replace(self.application, exception_checks=(ExceptionCheck("SCOPE_CHANGE", True, ("FACT-SCOPE",)),))
        self.assertEqual(self._evaluate(application=app).status, "EXCLUDED")

    def test_competing_schools_require_an_explicit_evidence_linked_resolution(self):
        rule = replace(self.rule, conflicting_lesson_ids=("BH-32",), conflict_search_note="Illustrative strategy conflict requiring explicit handling.")
        self.assertEqual(self._evaluate(rule).status, "CONFLICT_UNRESOLVED")
        resolved = replace(self.application, conflict_resolutions=(ConflictResolution("BH-32", "This is a cash diagnostic, not an averaging-down decision.", ("FACT-SCOPE",)),))
        self.assertEqual(self._evaluate(rule, resolved).status, "APPLICABLE_FOR_RESEARCH")
        wrong = replace(resolved, conflict_resolutions=(ConflictResolution("BH-31", "Unrelated conflict", ("FACT-SCOPE",)),))
        self.assertEqual(self._evaluate(rule, wrong).status, "INVALID_RECORD")

    def test_corrupt_types_unknown_lesson_and_empty_test_fail_closed(self):
        bad_rules = (replace(self.rule, observable_test=""), replace(self.rule, counterexample=""),
                     replace(self.rule, applicability=""), replace(self.rule, exceptions=()),
                     replace(self.rule, lesson_ids=("BH-999",)), replace(self.rule, lesson_ids="BH-14"),
                     replace(self.rule, conflicting_lesson_ids=("BH-14",)),
                     replace(self.rule, source=None), replace(self.rule, min_horizon_days=True))
        for rule in bad_rules:
            self.assertEqual(self._evaluate(rule).status, "INVALID_RECORD")
        for app in (replace(self.application, context=None),
                    replace(self.application, context=replace(self.context, as_of="2026-02-30")),
                    replace(self.application, exception_checks=(ExceptionCheck("SCOPE_CHANGE", "false", ("FACT-SCOPE",)),))):
            self.assertEqual(self._evaluate(application=app).status, "INVALID_RECORD")
        self.assertEqual(evaluate_application(self.rule, self.application, available_fact_ids="FACT-NI", known_lesson_ids=BASELINE_LESSON_IDS).status, "INVALID_RECORD")


if __name__ == "__main__":
    unittest.main()
