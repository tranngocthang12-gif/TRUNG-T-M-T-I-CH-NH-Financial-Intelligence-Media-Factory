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


class Q10BH16ConditionalReportTests(unittest.TestCase):
    """TTC-Q10-BH16-S1-20261223: báo cáo có điều kiện BH-16 của Q10 (SYNTHETIC ONLY, diagnostic_only).

    Đề khóa trước mã ở #148/7977200449: D1–D5 và X1–X6. Mỗi ca dựng mới từ steel_fixture và build_store, không mock trạng
    thái. X6 ở đây chỉ là phần trong cây; phép so nguyên byte trên ba bản sao (nền, ứng viên, hoàn nguyên) đo ngoài cây.
    Các ca Z bổ sung cho yêu cầu truy đến CLI, lưu dấu đầu vào tại mốc và bác phát lại sai dấu; không thuộc mẫu số 11 ca.
    Các kiểm thử này không chứng minh lợi ích đầu tư.
    """
    T = "2026-04-15T09:00:00+07:00"
    T_PLUS_1S = "2026-04-15T09:00:01+07:00"
    D1 = {"capex_positive": "9000", "da": "5000", "gap": "4000", "ratio": "9/5"}
    NO_DA = {"capex_positive": "9000", "da": None, "gap": None, "ratio": None}
    NEEDS_MORE = "required or supporting case facts are unavailable"
    NOT_ASSESSED = "every exception must be assessed; missing or unknown does not mean false"

    @classmethod
    def setUpClass(cls):
        from decimal import Decimal
        from decision_support import q08q10_slice as S
        from decision_support import q10_conditional_report as R
        from decision_support.q0607 import facts_v2, registry, units
        cls.S, cls.R, cls.F2, cls.REG, cls.U, cls.Decimal = S, R, facts_v2, registry, units, Decimal

    def _fresh(self, change=None):
        """Mỗi ca bắt đầu mới từ steel_fixture và build_store; `change` chỉ thay đúng yếu tố của ca."""
        versions, docmeta, known = self.S.steel_fixture()
        docmeta, known = list(docmeta), dict(known)
        if change is not None:
            change(versions, docmeta, known)
        return self.S.build_store(versions, docmeta, known), versions

    def _set_value(self, versions, name, value):
        fact = versions[name]
        versions[name] = replace(fact, quantity=self.U.Quantity(self.Decimal(value), fact.quantity.unit))

    def _late_da(self, versions, docmeta, known):
        fact = versions["da"]                              # D5: chỉ thay times.recorded_at của da sang t + 1 giây
        t = fact.times
        versions["da"] = replace(fact, times=self.F2.Times(t.published_at, t.available_at, t.received_at, self.T_PLUS_1S))

    def _report(self, store, cutoff=None):
        """Dựng báo cáo tại mốc; kiểm read-only, tất định, JSON thuần, giới hạn, lý do riêng của null và tự phát lại."""
        cutoff = self.T if cutoff is None else cutoff
        before = (len(store.log), store.chain_head())
        report = self.R.build_report(store, cutoff=cutoff)
        self.assertEqual((len(store.log), store.chain_head()), before)
        self.assertEqual(report, self.R.build_report(store, cutoff=cutoff))
        self.assertEqual(report, json.loads(json.dumps(report, ensure_ascii=False, allow_nan=False)))
        self.assertEqual((report["schema"], report["status"]), ("Q10_BH16_DIAGNOSTIC_v1", "DIAGNOSTIC_ONLY"))
        self.assertEqual(list(report["values"]), ["capex_positive", "da", "gap", "ratio"])
        self.assertEqual(list(report["value_reasons"]), list(report["values"]))
        for key, value in report["values"].items():
            reason = report["value_reasons"][key]
            if value is None:
                self.assertTrue(isinstance(reason, str) and reason, key)
            else:
                self.assertIsNone(reason, key)
                self.assertRegex(value, r"^-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?$")
        self.assertEqual((report["decision_effect"], report["probability_adjustment"], report["profitability_status"]),
                         ("NONE", "NONE", "UNTESTED"))
        self.assertIs(report["execution_authorized"], False)
        self.assertIs(report["financial_fact_verified"], False)
        lim = report["limits"]
        self.assertEqual((lim["namespace"], lim["q07_gate"], lim["effect_on_q08_fcff"], lim["effect_on_q09"],
                          lim["effect_on_prior"], lim["effect_on_q07_authority"]),
                         ("SYNTHETIC", "NOT_INVOKED_UNCHANGED", "NONE_NOT_DEDUCTED_AGAIN", "NONE", "NONE", "NONE"))
        self.assertIs(lim["decision_authorized"], False)
        self.assertEqual(lim["one_year_does_not_establish"], ["TREND", "MAINTENANCE_CAPEX", "ISSUER_ADJUSTED_METRIC",
                                                              "EARNINGS_QUALITY", "INVESTMENT_ADVANTAGE"])
        head = store.head_at(cutoff)
        self.assertEqual((report["as_of"]["cutoff"], report["as_of"]["store_head_at_cutoff"]), (cutoff, head))
        self.assertEqual(report["trace"]["input_pins"]["store_head_at_cutoff"], head)
        exp = report["experience"]
        self.assertEqual((exp["lesson_id"], exp["source_tier"], exp["attribution_status"], exp["status"]),
                         ("BH-16", "NHỚ", "UNVERIFIED", "INSUFFICIENT_EVIDENCE"))
        self.assertIsNone(exp["question"])                  # chưa đủ chứng cứ thì không phát câu hỏi như đã áp dụng được
        self.assertEqual((exp["profitability_status"], exp["probability_adjustment"], exp["decision_effect"]),
                         ("UNTESTED", "NONE", "NONE"))
        for flag in ("execution_authorized", "financial_fact_verified", "prior_created"):
            self.assertIs(exp[flag], False, flag)
        self.assertEqual(exp["source_locator"],
                         {"letter_year": None, "page": None, "status": "NOT_VERIFIED_LETTER_YEAR_AND_PAGE_UNKNOWN"})
        self.assertEqual(report["multi_year_question"]["status"], "INSUFFICIENT_EVIDENCE")
        for item in report["q06"]["inputs"].values():
            if item["state"] == "RESOLVED":
                self.assertLessEqual(self.F2.ts(item["available_at"]), self.F2.ts(cutoff))
                self.assertLessEqual(self.F2.ts(item["recorded_at"]), self.F2.ts(cutoff))
            else:                                           # dòng bị chặn chỉ mang lý do, không mang trị số hay phiên bản
                self.assertEqual(sorted(set(item) - {"line", "entity", "scope", "unit", "period"}), ["reason", "state"])
        for part in ("measured", "missing", "could_change_conclusion", "limits"):
            sentences = report["explanation_vi"][part]
            self.assertTrue(sentences and all(isinstance(s, str) and s.strip() for s in sentences), part)
        self.assertEqual(self.R.replay_report(report, store)["status"], "REPLAY_MATCH")
        return report

    def _assert_da_withdrawn(self, report, reason):
        """Giữ C; rút D, chênh và tỷ số với lý do riêng; kinh nghiệm không được coi ngoại lệ là đã xét."""
        self.assertEqual(report["values"], self.NO_DA)
        self.assertEqual(report["value_reasons"], {"capex_positive": None, "da": reason, "gap": "GAP_NOT_COMPUTED:" + reason,
                                                   "ratio": "RATIO_NOT_COMPUTED:" + reason})
        inputs = report["q06"]["inputs"]
        self.assertEqual(report["q06"]["blocked"], [reason])
        self.assertEqual((inputs["da"]["state"], inputs["da"]["reason"]), ("BLOCKED", reason))
        self.assertEqual((inputs["capex_cash"]["state"], inputs["capex_cash"]["value"]), ("RESOLVED", "-9000"))
        self.assertEqual(report["one_year_result"]["measurement"], "PARTIAL")
        self.assertEqual(report["multi_year_question"]["fiscal_years_with_usable_pair"], 0)
        exp = report["experience"]
        self.assertEqual(exp["reasons"], [self.NOT_ASSESSED])
        self.assertIsNone(exp["exception_checks"][0]["triggered"])
        self.assertEqual(exp["available_evidence"], ["Q06:capex_cash"])

    def test_D1_one_year_pair_is_computed_and_multi_year_question_stays_open(self):
        store, versions = self._fresh()
        report = self._report(store)
        self.assertEqual(report["values"], self.D1)
        self.assertEqual(report["value_reasons"], dict.fromkeys(self.D1))
        self.assertEqual(report["q06"]["blocked"], [])
        inputs = report["q06"]["inputs"]
        self.assertEqual([(inputs[n]["line"], inputs[n]["value"]) for n in ("capex_cash", "da")],
                         [("B03.21", "-9000"), ("B03.02", "5000")])       # dữ kiện giữ dấu gốc, chỉ C đổi dấu một lần
        for name in ("capex_cash", "da"):
            item, fact = inputs[name], versions[name]
            self.assertEqual((item["state"], item["resolution"], item["version_id"]),
                             ("RESOLVED", "RESOLVED", fact.version_id))
            self.assertEqual((item["entity"], item["scope"], item["unit"], item["period"]),
                             ("SYNTH_STEEL", "CONSOLIDATED", "VND_BN", {"start": "2025-01-01", "end": "2025-12-31", "basis": "FY"}))
            self.assertEqual(item["provenance"], {"kind": "Q06_RESOLVED_SYNTHETIC", "ref": fact.version_id})
            self.assertEqual((item["available_at"], item["recorded_at"]), (fact.times.available_at, fact.times.recorded_at))
            self.assertEqual((item["evidence_label"], item["supersedes"]), ("SYNTHETIC_UNVERIFIED", None))
            self.assertFalse(any(str(s).startswith("VERIFIED") for s in item["evidence_status"].values()))
        self.assertEqual(report["one_year_result"]["measurement"], "COMPLETE")
        self.assertEqual(report["multi_year_question"]["fiscal_years_with_usable_pair"], 1)
        exp = report["experience"]
        self.assertEqual(exp["reasons"], [self.NEEDS_MORE])
        self.assertEqual(exp["exception_checks"], [{"exception_id": "INPUTS_NOT_SAME_ENTITY_SCOPE_PERIOD_UNIT",
                                                    "triggered": False, "case_fact_ids": ["Q06:capex_cash", "Q06:da"]}])
        self.assertEqual(exp["available_evidence"], ["Q06:capex_cash", "Q06:da"])
        self.assertEqual(exp["missing_evidence"], ["Q06:CAPEX_AND_DA_OTHER_FISCAL_YEARS_SAME_SCOPE",
                                                   "DISCLOSURE:ISSUER_DEFINED_NON_STANDARD_PROFIT_METRIC_ASOF"])
        data = (ROOT / NOTEBOOK).read_bytes()               # dòng BH-16 lấy bằng parse_lessons, ghim hash sổ và hash dòng
        row = next(x for x in parse_lessons(data.decode("utf-8")) if x.id == "BH-16")
        self.assertEqual((exp["ledger_sha256"], exp["ledger_row_sha256"]),
                         (hashlib.sha256(data).hexdigest(), hashlib.sha256(row.original_line.encode("utf-8")).hexdigest()))
        self.assertEqual((exp["source_as_written"], exp["ledger_lesson"], exp["ledger_question"], exp["ledger_line_number"]),
                         (row.source, row.lesson, row.question, row.line_number))
        self.assertEqual(report["trace"]["input_pins"]["ledger_sha256"], exp["ledger_sha256"])

    def test_D2_zero_da_keeps_gap_and_refuses_ratio(self):
        store, _ = self._fresh(lambda v, d, k: self._set_value(v, "da", "0"))
        report = self._report(store)
        self.assertEqual(report["values"], {"capex_positive": "9000", "da": "0", "gap": "9000", "ratio": None})
        self.assertEqual(report["value_reasons"],
                         {"capex_positive": None, "da": None, "gap": None, "ratio": "UNDEFINED_ZERO_DENOMINATOR:da"})
        self.assertEqual(report["q06"]["blocked"], [])
        self.assertEqual(report["experience"]["reasons"], [self.NEEDS_MORE])

    def test_D3_missing_da_keeps_capex_only(self):
        store, _ = self._fresh(lambda v, d, k: v.pop("da"))
        self._assert_da_withdrawn(self._report(store), "NOT_AVAILABLE:da")

    def test_D4_positive_b03_21_is_not_flipped_or_made_absolute(self):
        store, _ = self._fresh(lambda v, d, k: self._set_value(v, "capex_cash", "9000"))
        report = self._report(store)
        why = "SIGN_NOT_OUTFLOW:capex_cash"
        self.assertEqual(report["values"], {"capex_positive": None, "da": "5000", "gap": None, "ratio": None})
        self.assertEqual(report["value_reasons"], {"capex_positive": why, "da": None, "gap": "GAP_NOT_COMPUTED:" + why,
                                                   "ratio": "RATIO_NOT_COMPUTED:" + why})
        self.assertEqual(report["q06"]["inputs"]["capex_cash"]["value"], "9000")       # dữ kiện Q06 vẫn RESOLVED, giữ dấu gốc
        self.assertEqual(report["q06"]["blocked"], [])
        self.assertEqual(report["experience"]["reasons"], [self.NEEDS_MORE])

    def test_D5_da_recorded_one_second_after_cutoff_is_not_used(self):
        store, versions = self._fresh(self._late_da)
        self.assertEqual((versions["da"].times.recorded_at, versions["da"].supersedes), (self.T_PLUS_1S, None))
        report = self._report(store)
        self._assert_da_withdrawn(report, "NOT_AVAILABLE:da")
        self.assertNotIn(versions["da"].version_id, json.dumps(report))     # không đưa sự kiện sau mốc vào dấu vết

    def test_X1_same_observation_revision_changes_reference_not_values(self):
        store, versions = self._fresh()
        original = self._report(store)
        old = versions["da"]
        t = old.times
        new = replace(old, times=self.F2.Times(t.published_at, t.available_at, t.received_at, "2026-04-02T10:00:00+07:00"),
                      supersedes=old.version_id, revision_reason="SYNTHETIC: trích lại cùng dòng B03.02, trị số không đổi")
        new_id = store.append(new)
        self.assertNotEqual(new_id, old.version_id)
        report = self._report(store)
        self.assertEqual(report["values"], self.D1)
        self.assertEqual(report["value_reasons"], dict.fromkeys(self.D1))
        item = report["q06"]["inputs"]["da"]
        self.assertEqual((item["version_id"], item["provenance"]["ref"], item["supersedes"], item["candidates"]),
                         (new_id, new_id, old.version_id, [new_id]))
        self.assertEqual((item["revision_reason"], item["recorded_at"]), (new.revision_reason, "2026-04-02T10:00:00+07:00"))
        self.assertEqual((original["q06"]["inputs"]["da"]["version_id"], original["q06"]["inputs"]["da"]["supersedes"]),
                         (old.version_id, None))
        self.assertEqual(report["q06"]["inputs"]["capex_cash"], original["q06"]["inputs"]["capex_cash"])
        self.assertNotEqual(report["report_sha256"], original["report_sha256"])
        self.assertEqual(self.R.replay_report(original, store)["status"], "INPUT_PIN_MISMATCH")    # dấu tại mốc đã khác
        earlier = self._report(store, "2026-04-01T09:00:00+07:00")           # trước giờ ghi bản sửa: lịch sử còn nguyên
        self.assertEqual((earlier["values"], earlier["q06"]["inputs"]["da"]["version_id"]), (self.D1, old.version_id))

    def test_X2_missing_price_blocks_v2_card_but_not_this_report(self):
        S = self.S
        store, _ = self._fresh()
        before = self._report(store)
        kw = dict(assumptions=S.demo_assumptions(), ledger=S.load_ledger())
        with_price = S.analyze(store, cutoff=self.T, price=S.demo_price(), **kw)
        without_price = S.analyze(store, cutoff=self.T, price=None, **kw)
        self.assertEqual(with_price["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual((without_price["status"], without_price["blocked_reasons"]), ("BLOCKED", ["METADATA_INVALID:price"]))
        self.assertNotIn("q09", without_price)
        report = self._report(store)
        self.assertEqual(report, before)                    # báo cáo không đọc giá nên không đổi
        self.assertEqual(report["values"], self.D1)
        self.assertEqual(report["value_reasons"], dict.fromkeys(self.D1))
        self.assertEqual((store.events, store.nl09, report["q06"]["blocked"]), ([], [], []))     # không có sự kiện thu hồi
        self.assertEqual(report["limits"]["unread_inputs_rule"], "ABSENCE_OF_AN_UNREAD_INPUT_IS_NOT_A_WITHDRAWAL_EVENT")
        names, leaves = set(), set()

        def walk(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    names.add(key)
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
            elif isinstance(node, str):
                leaves.add(node)
        walk(report)
        banned = {"price", "valuation", "equity", "reverse", "implied", "enterprise", "share", "shares", "comparison",
                  "date", "target"}
        self.assertFalse(sorted(k for k in names if banned & set(k.lower().replace("/", "_").replace(".", "_").split("_"))))
        price = S.demo_price()
        self.assertFalse(leaves & {price["value"], price["price_date"], price["available_at"], price["provenance"]["ref"]})
        text = json.dumps(report, ensure_ascii=False).lower()
        for word in ("price", "per_share"):
            self.assertNotIn(word, text)
        self.assertNotIn("giá", json.dumps(report["explanation_vi"], ensure_ascii=False))

    def test_X3_late_recorded_da_is_indistinguishable_from_missing_at_cutoff(self):
        missing_store, _ = self._fresh(lambda v, d, k: v.pop("da"))
        late_store, late = self._fresh(self._late_da)
        missing, at_t = self._report(missing_store), self._report(late_store)
        self.assertEqual(at_t, missing)                     # toàn bộ nội dung khả kiến tại t, kể cả lý do và dấu đầu vào
        self.assertEqual(json.dumps(at_t, sort_keys=True, ensure_ascii=False),
                         json.dumps(missing, sort_keys=True, ensure_ascii=False))
        later = self._report(late_store, self.T_PLUS_1S)
        self.assertEqual(later["values"], self.D1)
        self.assertEqual(later["value_reasons"], dict.fromkeys(self.D1))
        item = later["q06"]["inputs"]["da"]
        self.assertEqual((item["version_id"], item["recorded_at"]), (late["da"].version_id, self.T_PLUS_1S))
        self.assertEqual(self.R.build_report(late_store, cutoff=self.T), at_t)          # phát lại t không đổi
        self.assertEqual(self.R.replay_report(at_t, late_store)["status"], "REPLAY_MATCH")
        self.assertEqual(self.R.replay_report(later, missing_store)["status"], "INPUT_PIN_MISMATCH")

    def test_X4_parent_only_da_is_not_substituted_for_consolidated(self):
        doc = hashlib.sha256(b"SYNTHETIC_STEEL_FY2025_SEPARATE_REPORT").hexdigest()

        def parent_only(versions, docmeta, known):          # chứng từ riêng: phạm vi, chỉ mục tài liệu và locator nhất quán
            fact = versions["da"]
            versions["da"] = replace(fact, scope="SEPARATE", source_doc_id="SYNTHETIC_STEEL_FY2025_SEPARATE",
                                     locator=replace(fact.locator, doc_sha256=doc, scope_header="SEPARATE"))
            docmeta.append(self.REG.DocMeta(doc, self.S.BASE_END, "SEPARATE", "SYNTHETIC_FILING_INDEX"))
            known[doc] = fact.times.recorded_at
        store, versions = self._fresh(parent_only)
        separate = versions["da"]
        self.assertEqual((separate.scope, separate.locator.scope_header, separate.locator.doc_sha256),
                         ("SEPARATE", "SEPARATE", doc))
        self.assertIn(separate.version_id, {v.version_id for v in store.known_observations(self.T)})     # có và đã biết tại t
        self.assertEqual([m.scope for m in store.docmeta.as_of(self.T) if m.doc_sha256 == doc], ["SEPARATE"])
        self.assertTrue(store.docmeta.backs(doc, "ISSUER", self.T))
        report = self._report(store)
        self._assert_da_withdrawn(report, "NOT_AVAILABLE:da")
        self.assertNotIn(separate.version_id, json.dumps(report))            # không lấy số riêng công ty mẹ thay số hợp nhất

    def test_X5_contradicted_da_evidence_is_distinct_from_missing(self):
        from dataclasses import asdict
        store, versions = self._fresh()
        da = versions["da"]
        when, verifier = "2026-04-10T09:00:00+07:00", "SYNTH_VERIFIER_BH16_X5"
        store.trust.add(self.REG.TrustedVerifier(verifier, "openai", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC",
                                                 "synthetic-credential"), known_at=when)
        binding = self.REG.ArtifactBinding(da.version_id, self.F2.sha(asdict(da.locator)), "INDEPENDENT_REEXTRACT",
                                           ("LINE_ITEM",), "FAIL", verifier)
        artifact = store.add_artifact(b"SYNTHETIC independent re-extraction FAIL of " + da.version_id.encode(),
                                      recorded_at=when, binding=binding)
        store.add_event(self.F2.VerificationEvent(da.version_id, ("LINE_ITEM",), "INDEPENDENT_REEXTRACT", "openai", artifact,
                                                  "FAIL", when, verifier_id=verifier))
        self.assertEqual(store.status(da.version_id, at=self.T)["LINE_ITEM"], "CONTRADICTED")      # trạng thái thật của Q06
        self.assertEqual(store.claims_not_counted(da.version_id, at=self.T), {})
        report = self._report(store)
        self._assert_da_withdrawn(report, "EVIDENCE_CONTRADICTED:da")
        self.assertNotEqual(report["value_reasons"]["da"], "NOT_AVAILABLE:da")                     # phân biệt với thiếu
        self.assertNotIn(da.version_id, json.dumps(report))                 # không lấy dữ kiện có chứng cứ bị bác
        earlier = "2026-04-05T09:00:00+07:00"               # trước giờ ghi lời bác: trùng báo cáo của nền chưa có lời bác
        clean, _ = self._fresh()
        before_fail = self._report(store, earlier)
        self.assertEqual(before_fail["values"], self.D1)
        self.assertEqual(before_fail, self._report(clean, earlier))

    def test_X6_v2_card_and_code_pins_are_untouched_in_tree(self):
        S = self.S
        store = S.demo_store()
        kw = dict(assumptions=S.demo_assumptions(), price=S.demo_price(), ledger=S.load_ledger())
        card = S.analyze(store, cutoff=self.T, **kw)
        report = self._report(store)
        self.assertEqual(report["values"], self.D1)
        self.assertEqual(S.analyze(store, cutoff=self.T, **kw), card)       # dựng báo cáo mới không đổi thẻ cũ
        self.assertEqual(S.replay(card, store, **kw)["status"], "REPLAY_MATCH")
        self.assertEqual((card["schema"], card["adapter_version"], card["status"]),
                         ("Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2", "q08q10-slice-2", "DIAGNOSTIC_ONLY"))
        self.assertEqual(S.LESSONS, ("BH-21", "BH-25", "BH-48"))            # không ép BH-16 vào thẻ cũ
        self.assertEqual(set(card["q10"]["lessons"]), set(S.LESSONS))
        pins = S.code_pins()
        self.assertEqual(card["trace"]["code_pins"], pins)
        self.assertFalse([name for group in pins.values() for name in group if "q10_conditional_report" in name])
        mine = report["trace"]["code_pins"]
        path = "decision_support/q10_conditional_report.py"
        self.assertEqual(mine["report"], {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()})
        self.assertEqual(mine["q0607"], pins["q0607"])
        self.assertEqual((mine["reused"]["decision_support/q08q10_slice.py"], mine["reused"]["decision_support/experience.py"]),
                         (pins["modules"]["q08q10_slice.py"], pins["modules"]["experience.py"]))

    def test_Z1_cli_prints_the_same_report_bytes_and_it_replays(self):
        import contextlib
        import io
        import os
        import subprocess
        import sys
        S, R = self.S, self.R
        expected = json.dumps(R.build_report(S.demo_store(), cutoff=S.DEMO_CUTOFF), sort_keys=True, ensure_ascii=False,
                              indent=1) + "\n"
        proc = subprocess.run([sys.executable, "-B", "-m", "decision_support.q10_conditional_report", "--demo"], cwd=ROOT,
                              capture_output=True, timeout=300, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, expected.encode("utf-8"))
        printed = json.loads(proc.stdout.decode("utf-8"))
        self.assertEqual(printed["values"], self.D1)
        self.assertEqual(R.replay_report(printed, S.demo_store())["status"], "REPLAY_MATCH")
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(R.main(["--demo"]), 0)
        self.assertEqual(buffer.getvalue(), expected)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            R.main([])

    def test_Z2_replay_names_the_first_difference_and_rejects_wrong_pins(self):
        S, R = self.S, self.R
        store, _ = self._fresh()
        report = self._report(store)
        frozen = copy.deepcopy(report)

        def resealed(changed):
            changed["report_sha256"] = S.jsha({k: v for k, v in changed.items() if k != "report_sha256"})
            return changed
        tampered = copy.deepcopy(report)
        tampered["values"]["gap"] = "1"
        got = R.replay_report(tampered, store)
        self.assertEqual((got["status"], got["differences"]), ("REPORT_HASH_MISMATCH", ["values.gap"]))
        self.assertEqual(got["first_difference"], {"path": "values.gap", "in_report": "1", "recomputed": "4000"})
        got = R.replay_report(resealed(copy.deepcopy(tampered)), store)     # nội dung giả có hash tự khớp vẫn bị tính lại bác
        self.assertEqual((got["status"], got["differences"]), ("RECOMPUTATION_DIFFERS", ["values.gap"]))
        other, _ = self._fresh(lambda v, d, k: self._set_value(v, "da", "0"))
        got = R.replay_report(report, other)                                # sai dấu đầu vào tại mốc
        self.assertEqual((got["status"], got["reasons"]), ("INPUT_PIN_MISMATCH", ["store_head_at_cutoff"]))
        self.assertEqual(got["first_difference"], {"path": "trace.input_pins.store_head_at_cutoff",
                                                   "in_report": store.head_at(self.T), "recomputed": other.head_at(self.T)})
        repinned = copy.deepcopy(report)
        repinned["trace"]["code_pins"]["report"]["decision_support/q10_conditional_report.py"] = "0" * 64
        got = R.replay_report(resealed(repinned), store)
        self.assertEqual((got["status"], got["differences"]),
                         ("RUNNING_CODE_DIFFERS", ["trace.code_pins.report.decision_support/q10_conditional_report.py"]))
        self.assertEqual(R.replay_report(dict(report, schema="Q10_BH16_DIAGNOSTIC_v0"), store)["status"], "NOT_A_REPORT")
        self.assertEqual(R.replay_report(None, store)["status"], "NOT_A_REPORT")
        self.assertEqual(report, frozen)                    # phát lại không sửa báo cáo
        with self.assertRaises(ValueError):
            R.build_report(store, cutoff="2026-04-15T09:00:00")             # mốc thiếu múi giờ bị từ chối

    def test_Z3_values_are_computed_from_the_facts_not_literals(self):
        def both(capex, da):
            def change(versions, docmeta, known):
                self._set_value(versions, "capex_cash", capex)
                self._set_value(versions, "da", da)
            return change
        store, _ = self._fresh(both("-7001.5", "3000"))
        self.assertEqual(self._report(store)["values"],
                         {"capex_positive": "14003/2", "da": "3000", "gap": "8003/2", "ratio": "14003/6000"})
        store, _ = self._fresh(both("0", "5000"))
        self.assertEqual(self._report(store)["values"], {"capex_positive": "0", "da": "5000", "gap": "-5000", "ratio": "0"})

    def test_Z4_revision_recorded_after_cutoff_does_not_change_the_report_at_cutoff(self):
        store, versions = self._fresh()
        report = self._report(store)
        old = versions["da"]
        t = old.times
        new = replace(old, quantity=self.U.Quantity(self.Decimal("5200"), old.quantity.unit),
                      times=self.F2.Times(t.published_at, t.available_at, t.received_at, "2026-04-16T10:00:00+07:00"),
                      supersedes=old.version_id, revision_reason="SYNTHETIC: sửa trị số sau mốc")
        store.append(new)
        self.assertEqual(self.R.build_report(store, cutoff=self.T), report)
        self.assertEqual(self.R.replay_report(report, store)["status"], "REPLAY_MATCH")
        after = self._report(store, "2026-04-17T09:00:00+07:00")
        self.assertEqual(after["values"], {"capex_positive": "9000", "da": "5200", "gap": "3800", "ratio": "45/26"})
        self.assertEqual(after["q06"]["inputs"]["da"]["supersedes"], old.version_id)

    def test_Z5_missing_replay_cutoff_is_named_and_never_substituted(self):
        """FIX1: mất riêng trace.input_pins.cutoff thì vẫn bác, nêu đúng trường vắng, không mượn mốc nào khác."""
        S, R = self.S, self.R
        store, _ = self._fresh()
        report = self._report(store)
        named = {"path": "trace.input_pins.cutoff", "in_report": "<ABSENT>", "recomputed": "<NOT_RECOMPUTED>"}
        altered = copy.deepcopy(report)
        removed = altered["trace"]["input_pins"].pop("cutoff")              # xóa duy nhất mốc phát lại
        self.assertEqual((removed, altered["as_of"]["cutoff"], altered["report_sha256"], S.DEMO_CUTOFF),
                         (self.T, self.T, report["report_sha256"], self.T))   # as_of.cutoff và report_sha256 giữ nguyên
        frozen, before = copy.deepcopy(altered), (len(store.log), store.chain_head())
        got = R.replay_report(altered, store)
        self.assertEqual(got, {"status": "REPORT_HASH_MISMATCH", "reasons": ["nội dung báo cáo không khớp report_sha256"],
                               "first_difference": named, "differences": ["trace.input_pins.cutoff"]})
        self.assertEqual((altered, (len(store.log), store.chain_head())), (frozen, before))    # không sửa, không ghi, không đóng dấu lại
        self.assertNotIn(self.T, json.dumps(got, ensure_ascii=False))       # không mượn as_of.cutoff hay mốc demo
        resealed = copy.deepcopy(altered)                                   # vẫn mất mốc, nhưng hash được đóng lại cho tự khớp
        resealed["report_sha256"] = S.jsha({k: v for k, v in resealed.items() if k != "report_sha256"})
        self.assertEqual(R.replay_report(resealed, store),
                         {"status": "INPUT_PIN_MISMATCH", "reasons": ["cutoff"], "first_difference": named,
                          "differences": ["trace.input_pins.cutoff"]})
        tampered = copy.deepcopy(report)                                    # còn mốc, trị sai: là trị tính lại, không phải dấu thiếu
        tampered["values"]["gap"] = "1"
        self.assertEqual(R.replay_report(tampered, store)["first_difference"],
                         {"path": "values.gap", "in_report": "1", "recomputed": "4000"})
        self.assertEqual(R.replay_report(report, store)["status"], "REPLAY_MATCH")      # báo cáo hợp lệ không bị ảnh hưởng

    def test_Z6_invalid_replay_cutoff_is_redacted_and_never_recomputed(self):
        R = self.R
        store, _ = self._fresh()
        report = self._report(store)
        path = "trace.input_pins.cutoff"
        named = {"path": path, "in_report": "<INVALID>", "recomputed": "<NOT_RECOMPUTED>"}
        invalid = (None, False, 0, [], {"cutoff": self.T}, "", "2026-04-15T09:00:00",
                   "2026-04-15T09:00:00-00:00", "2026-04-15T02:00:00.123456001Z",
                   "0001-01-01T00:00:00+00:01", "9999-12-31T23:59:59-00:01")
        with mock.patch.object(R, "build_report", wraps=R.build_report) as build, \
                mock.patch.object(R, "input_pins", wraps=R.input_pins) as inputs:
            for cutoff in invalid:
                with self.subTest(cutoff=cutoff):
                    altered = copy.deepcopy(report)
                    altered["trace"]["input_pins"]["cutoff"] = cutoff
                    frozen = copy.deepcopy(altered)
                    self.assertEqual(R.replay_report(altered, store),
                                     {"status": "REPORT_HASH_MISMATCH", "reasons": ["nội dung báo cáo không khớp report_sha256"],
                                      "first_difference": named, "differences": [path]})
                    self.assertEqual(altered, frozen)
                    altered["report_sha256"] = self.S.jsha({k: v for k, v in altered.items() if k != "report_sha256"})
                    self.assertEqual(R.replay_report(altered, store),
                                     {"status": "INPUT_PIN_MISMATCH", "reasons": ["cutoff"],
                                      "first_difference": named, "differences": [path]})
            build.assert_not_called()
            inputs.assert_not_called()

    def test_Z7_replay_keeps_refusal_order_and_accepts_exact_microseconds(self):
        R = self.R
        store, _ = self._fresh()
        report = self._report(store, cutoff="2026-04-15T02:00:00.123456000Z")
        altered = copy.deepcopy(report)
        altered["trace"]["input_pins"]["cutoff"] = "2026-04-15T02:00:00.123456001Z"
        altered["trace"]["code_pins"]["report"]["decision_support/q10_conditional_report.py"] = "0" * 64
        self.assertEqual(R.replay_report(dict(altered, schema="wrong"), store),
                         {"status": "NOT_A_REPORT", "reasons": ["schema"], "first_difference": None, "differences": []})
        self.assertEqual(R.replay_report(altered, store)["status"], "REPORT_HASH_MISMATCH")
        altered["report_sha256"] = self.S.jsha({k: v for k, v in altered.items() if k != "report_sha256"})
        got = R.replay_report(altered, store)
        self.assertEqual((got["status"], got["reasons"], got["differences"]),
                         ("RUNNING_CODE_DIFFERS", ["mã đang chạy khác pin trong báo cáo; không repin"],
                          ["trace.code_pins.report.decision_support/q10_conditional_report.py"]))

    def _split_document(self, name, *, keep_original=False):
        versions, meta, known = self.S.steel_fixture()
        original = versions[name]
        doc = hashlib.sha256(b"SYNTHETIC_STEEL_FY2025_SECOND_REPORT").hexdigest()
        other = replace(original, source_doc_id="SYNTHETIC_STEEL_FY2025_SECOND",
                        locator=replace(original.locator, doc_sha256=doc))
        versions[name + "_other" if keep_original else name] = other
        return self.S.build_store(versions, meta, known), other, replace(meta[0], doc_sha256=doc)

    def test_R3_delayed_index_grants_access_only_from_its_first_known_microsecond(self):
        store, da, index = self._split_document("da")
        later = "2026-04-15T02:00:00.000001Z"
        self.assertEqual(self.S.read_q06(store, self.T)[0]["da"]["resolution"], "RESOLVED")
        self.assertFalse(store.backed(index.doc_sha256, "ISSUER", self.T))
        before = self._report(store)
        self._assert_da_withdrawn(before, "INDEX_NOT_ATTESTED:da")
        for token in (da.version_id, index.doc_sha256, '"5000"', "D = 5000", "9/5"):
            self.assertNotIn(token, json.dumps(before, ensure_ascii=False))
        store.docmeta.add(index, known_at=later)
        self.assertEqual(self._report(store), before)
        self.assertEqual(self.R.replay_report(before, store)["status"], "REPLAY_MATCH")
        at_grant = self._report(store, "2026-04-15T09:00:00.000001000+07:00")
        self.assertEqual(at_grant["values"], self.D1)
        self.assertEqual(at_grant["q06"]["inputs"]["da"]["version_id"], da.version_id)

    def test_R3_wrong_or_conflicting_index_does_not_authorize_the_line(self):
        for changes, reason in (({"independent": False}, "INDEX_NOT_ATTESTED:da"),
                                ({"role": "VENDOR"}, "INDEX_NOT_ATTESTED:da"),
                                ({"period_end": "2024-12-31"}, "INDEX_MISMATCH:da"),
                                ({"scope": "SEPARATE"}, "INDEX_MISMATCH:da")):
            with self.subTest(changes=changes):
                store, da, index = self._split_document("da")
                store.docmeta.add(replace(index, **changes), known_at=self.T)
                report = self._report(store)
                self._assert_da_withdrawn(report, reason)
                self.assertNotIn(da.version_id, json.dumps(report))
        store, capex, index = self._split_document("capex_cash")
        store.docmeta.add(index, known_at=self.T)
        before = self._report(store)
        self.assertEqual(before["values"], self.D1)
        store.docmeta.add(replace(index, scope="SEPARATE"), known_at=self.T_PLUS_1S)
        self.assertTrue(store.backed(index.doc_sha256, "ISSUER", self.T_PLUS_1S))
        after = self._report(store, self.T_PLUS_1S)
        self.assertEqual(after["values"], {"capex_positive": None, "da": "5000", "gap": None, "ratio": None})
        self.assertEqual(after["q06"]["blocked"], ["INDEX_MISMATCH:capex_cash"])
        self.assertEqual(after["experience"]["available_evidence"], ["Q06:da"])
        self.assertNotIn(capex.version_id, json.dumps(after))
        self.assertEqual(self._report(store), before)

    def test_R3_unknown_authority_and_unindexed_candidate_do_not_inherit_access(self):
        def unknown(versions, meta, known):
            versions["da"] = replace(versions["da"], authority="UNKNOWN")
        store, versions = self._fresh(unknown)
        self.assertTrue(store.backed(versions["da"].locator.doc_sha256, "UNKNOWN", self.T))
        self._assert_da_withdrawn(self._report(store), "SOURCE_MISMATCH:da")
        store, other, _ = self._split_document("da", keep_original=True)
        self.assertIn(other.version_id, self.S.read_q06(store, self.T)[0]["da"]["candidates"])
        report = self._report(store)
        self.assertEqual(report["values"], self.D1)
        self.assertNotIn(other.version_id, json.dumps(report))

    def test_R3_wrong_form_is_not_the_requested_metric_on_either_line(self):
        for name in ("da", "capex_cash"):
            with self.subTest(name=name):
                versions, meta, known = self.S.steel_fixture()
                old = versions[name]
                versions[name] = replace(old, line=replace(old.line, form_version="OTHER_FORM"))
                store = self.S.build_store(versions, meta, known)
                self.assertEqual(self.S.read_q06(store, self.T)[0][name]["resolution"], "RESOLVED")
                report = self._report(store)
                self.assertEqual(report["q06"]["blocked"], ["NOT_AVAILABLE:" + name])
                self.assertNotIn(versions[name].version_id, json.dumps(report))
                expected = self.NO_DA if name == "da" else dict.fromkeys(self.D1) | {"da": "5000"}
                self.assertEqual(report["values"], expected)

    def test_R3_equivalent_vnd_scales_are_normalized_before_comparison(self):
        def rescale(versions, meta, known):
            for name, value, scale in (("da", "5000000", 6), ("capex_cash", "-9000000000000", 0)):
                quantity = self.U.Quantity(self.Decimal(value), self.U.Unit("money", "VND", scale))
                versions[name] = replace(versions[name], quantity=quantity)
        store, _ = self._fresh(rescale)
        report = self._report(store)
        self.assertEqual(report["values"], self.D1)
        for name, value in (("da", "5000"), ("capex_cash", "-9000")):
            item = report["q06"]["inputs"][name]
            self.assertEqual((item["unit"], item["value"]), ("VND_BN", value))

    def _r4_extra(self, store, base, *, form="OTHER_FORM", metric=None, indexed=True, value=None):
        source = "SYNTHETIC_R4_" + form
        doc = hashlib.sha256(source.encode()).hexdigest()
        line = replace(base.line, form_version=form)
        if metric is not None:
            entry = self.REG.MappingEntry(form, line.statement, line.row_code, metric, base.period.start, None,
                                          doc, "SYNTHETIC_FIXTURE")
            store.mapping.add(entry, known_at=self.T)
        if indexed:
            store.docmeta.add(self.REG.DocMeta(doc, base.period.end, base.scope, "SYNTHETIC_INDEX"), known_at=self.T)
        available = "2026-03-30T09:00:00+07:00" if base.relation == "REPEAT" else "2026-03-29T08:00:00+07:00"
        extra = replace(base, line=line, canonical_metric=metric, source_doc_id=source,
                        quantity=base.quantity if value is None else replace(base.quantity, value=self.Decimal(value)),
                        locator=replace(base.locator, doc_sha256=doc),
                        times=replace(base.times, available_at=available, recorded_at=self.T))
        return store.append(extra)

    def test_R4_earlier_other_form_cannot_displace_conflict_or_add_support(self):
        expected = self._report(self.S.demo_store())
        for name, different in (("da", "4800"), ("capex_cash", "-8800")):
            for value in (different, None):
                for indexed in (True, False):
                    with self.subTest(name=name, value=value, indexed=indexed):
                        store, versions = self._fresh()
                        other = self._r4_extra(store, versions[name], value=value, indexed=indexed)
                        report = self._report(store)
                        for part in ("q06", "values", "value_reasons", "experience"):
                            self.assertEqual(report[part], expected[part])
                        self.assertNotIn(other, json.dumps(report))

    def test_R4_mapped_metric_never_substitutes_for_a_raw_line(self):
        for name, different in (("da", "4800"), ("capex_cash", "-8800")):
            for form in ("TT200", "OTHER_FORM"):
                for present in (True, False):
                    with self.subTest(name=name, form=form, present=present):
                        versions, meta, known = self.S.steel_fixture()
                        base = versions[name] if present else versions.pop(name)
                        store = self.S.build_store(versions, meta, known)
                        before = self._report(store)
                        metric = "SYNTHETIC.MAPPED." + name if form == "TT200" else base.metric_id
                        other = self._r4_extra(store, base, form=form, metric=metric, value=different)
                        report = self._report(store)
                        self.assertEqual(report["q06"], before["q06"])
                        self.assertEqual(report["values"], before["values"])
                        self.assertNotIn(other, json.dumps(report))

    def test_R4_wrong_unit_is_diagnostic_only_for_the_requested_form(self):
        for name in ("da", "capex_cash"):
            for present in (True, False):
                with self.subTest(name=name, present=present):
                    versions, meta, known = self.S.steel_fixture()
                    base = versions.pop(name)
                    usd = replace(base, quantity=replace(base.quantity, unit=self.U.Unit("money", "USD", 6)))
                    if present:
                        versions[name] = usd
                    store = self.S.build_store(versions, meta, known)
                    other = self._r4_extra(store, base if present else usd, indexed=False)
                    report = self._report(store)
                    reason = "UNIT_MISMATCH:" if present else "NOT_AVAILABLE:"
                    self.assertEqual(report["q06"]["blocked"], [reason + name])
                    self.assertNotIn(other, json.dumps(report))
                    self.assertNotIn(usd.version_id, json.dumps(report))

    def test_R4_conflicting_unindexed_observation_of_the_same_key_still_blocks(self):
        for name, different in (("da", "4800"), ("capex_cash", "-8800")):
            with self.subTest(name=name):
                store, versions = self._fresh()
                other = self._r4_extra(store, versions[name], form="TT200", value=different, indexed=False)
                report = self._report(store)
                self.assertEqual(report["q06"]["blocked"], [f"AMBIGUOUS:{name}:CONFLICTING_UNRESOLVED_OBSERVATIONS"])
                self.assertNotIn(other, json.dumps(report))
                self.assertNotIn(versions[name].version_id, json.dumps(report))

    def test_R4_repeat_follows_revised_lineage_but_cannot_borrow_a_target_from_another_form(self):
        for name in ("da", "capex_cash"):
            with self.subTest(name=name):
                store, versions = self._fresh()
                base = versions[name]
                revision = replace(base, times=replace(base.times, recorded_at="2026-04-02T10:00:00+07:00"),
                                   supersedes=base.version_id, revision_reason="SYNTHETIC_R4")
                store.append(revision)
                self._r4_extra(store, replace(base, relation="REPEAT", relates_to=base.version_id), form="TT200")
                report = self._report(store)
                self.assertEqual(report["values"], self.D1)
                self.assertEqual(report["q06"]["inputs"][name]["candidates"], [revision.version_id])
                store, versions = self._fresh()
                base = versions[name]
                target = self._r4_extra(store, base, metric=base.metric_id)
                repeat = self._r4_extra(store, replace(base, relation="REPEAT", relates_to=target), form="TT200")
                report = self._report(store)
                self.assertEqual(report["q06"]["blocked"], [f"AMBIGUOUS:{name}:REPEAT_MISMATCH"])
                for vid in (target, repeat):
                    self.assertNotIn(vid[:12], json.dumps(report))

    R5_NEXT = "2026-04-15T02:00:00.000001Z"

    def _r5_file(self, store, base, label, day, *, value=None, target=None, repeat=False, source="SYNTHETIC_INDEX"):
        """Thêm một tài liệu tại ngày đã định. source=None hoãn đăng ký chỉ mục."""
        at = f"2026-04-{day:02d}T09:00:00+07:00"
        doc_id = "SYNTHETIC_R5_" + label
        doc = hashlib.sha256(doc_id.encode()).hexdigest()
        v = replace(base, source_doc_id=doc_id, locator=replace(base.locator, doc_sha256=doc),
                    quantity=base.quantity if value is None else replace(base.quantity, value=self.Decimal(value)),
                    times=self.F2.Times(at, at, at, at),
                    relation="REPEAT" if repeat else ("RESTATEMENT" if target else "ORIGINAL"),
                    relates_to=target.version_id if target else None)
        if source is not None:
            store.docmeta.add(self.REG.DocMeta(doc, v.period.end, v.scope, source), known_at=at)
        store.append(v)
        return v

    def _r5_withdrawn(self, report, name, *hidden):
        reason = "RESTATEMENT_NOT_AUTHORIZED:" + name
        if name == "da":
            self._assert_da_withdrawn(report, reason)
        else:
            self.assertEqual(report["values"], dict.fromkeys(self.D1) | {"da": "5000"})
            self.assertEqual(report["q06"]["blocked"], [reason])
            self.assertEqual(report["experience"]["available_evidence"], ["Q06:da"])
        text = json.dumps(report, ensure_ascii=False)
        for fact in hidden:
            for token in (fact.version_id[:12], fact.locator.doc_sha256[:12], f'"{fact.quantity.value}"'):
                self.assertNotIn(token, text)
        for token in ('"4000"', "9/5", "D = 5000" if name == "da" else "C = 9000"):
            self.assertNotIn(token, text)

    def test_R5_restating_an_old_id_needs_rights_at_the_cut_even_on_a_repeat_cycle(self):
        for name, other in (("da", "4800"), ("capex_cash", "-8800")):
            for cycle in (False, True):
                for valid in (False, True):
                    with self.subTest(name=name, cycle=cycle, valid=valid):
                        store, versions = self._fresh()
                        x = versions[name]
                        y = self._r5_file(store, x, "Y", 1, value=other)
                        if cycle:
                            b = self._r5_file(store, x, "B", 2, value=other, target=y, repeat=True)
                            store.append(replace(y, supersedes=y.version_id, revision_reason="SYNTHETIC_R5",
                                                 times=replace(y.times, recorded_at="2026-04-03T09:00:00+07:00"),
                                                 relation="REPEAT", relates_to=b.version_id))
                        z = self._r5_file(store, x, "Z", 4, target=x)
                        w = self._r5_file(store, x, "W", 5, target=y, source=None)
                        before = self._report(store)
                        self.assertIn("RESTATEMENT_AUTHORITY_NOT_ATTESTED", before["q06"]["blocked"][0])
                        self.assertNotIn(w.version_id[:12], json.dumps(before))
                        end = x.period.end if valid else "2024-12-31"
                        store.docmeta.add(self.REG.DocMeta(w.locator.doc_sha256, end, x.scope, "SYNTHETIC_INDEX"),
                                          known_at=self.R5_NEXT)
                        self.assertEqual(self._report(store), before)
                        self.assertEqual(self.R.replay_report(before, store)["status"], "REPLAY_MATCH")
                        self.assertEqual(store.resolve(x.key, self.R5_NEXT)["head"], z)
                        after = self._report(store, self.R5_NEXT)
                        if valid:
                            self.assertEqual(after["values"], self.D1)
                            self.assertEqual(after["q06"]["inputs"][name]["version_id"], z.version_id)
                        else:
                            self._r5_withdrawn(after, name, y, z, w)

    def test_R5_two_denied_corrections_of_one_target_including_a_superseded_one(self):
        store, versions = self._fresh()
        x = versions["da"]
        y = self._r5_file(store, x, "Y", 1, value="4800")
        z = self._r5_file(store, x, "Z", 2, target=x)
        w1 = self._r5_file(store, x, "W1", 3, target=y, source="  ")
        w2 = self._r5_file(store, x, "W2", 4, target=y, source="\t")
        v = self._r5_file(store, x, "V", 5, target=w1)
        earlier = "2026-04-05T09:00:00+07:00"
        original = store.resolve(x.key, earlier)
        self.assertEqual(original["head"], z)
        self.assertNotIn(w1.version_id, original["candidates"])
        before = self._report(store, earlier)
        self._r5_withdrawn(before, "da", y, z, w1, w2, v)
        # U đủ quyền sửa Y. Phải giữ W1 làm đích cho V dù W1 thiếu quyền loại Y.
        u = self._r5_file(store, x, "U", 6, target=y)
        report = self._report(store)
        self.assertEqual(report["values"], self.D1)
        self.assertEqual(report["q06"]["inputs"]["da"]["candidates"], sorted([z.version_id, v.version_id, u.version_id]))
        self.assertNotIn(w2.version_id[:12], json.dumps(report))
        self.assertEqual(self._report(store, earlier), before)

    def test_R5_equal_values_do_not_authorize_a_change_of_head(self):
        store, versions = self._fresh()
        x = versions["da"]
        y = self._r5_file(store, x, "Y", 1, target=x)
        z = self._r5_file(store, x, "Z", 2, target=x)
        self.assertEqual(store.resolve(x.key, "2026-04-02T09:00:00+07:00")["head"], y)
        w = self._r5_file(store, x, "W", 3, target=y, source="")
        self.assertEqual(store.resolve(x.key, self.T)["head"], z)
        self._r5_withdrawn(self._report(store), "da", y, z, w)

    def test_R5_evidence_against_one_correction_does_not_revoke_the_other_in_the_same_document(self):
        store, versions = self._fresh()
        lines = {name: versions[name] for name in ("da", "capex_cash")}
        y = {n: self._r5_file(store, x, "Y", 1, value="4800" if n == "da" else "-8800") for n, x in lines.items()}
        z = {n: self._r5_file(store, x, "Z", 2, target=x) for n, x in lines.items()}
        w = {n: self._r5_file(store, x, "W", 3, target=y[n]) for n, x in lines.items()}
        before = self._report(store)
        self.assertEqual(before["values"], self.D1)
        checker = hashlib.sha256(b"SYNTHETIC_R5_CHECKER").hexdigest()
        store.acceptance.add(self.REG.AcceptedChecker(checker, "SYNTHETIC_R5", self.R5_NEXT, "SYNTHETIC"),
                             known_at=self.R5_NEXT)
        store.add_nl09(self.F2.Nl09Evidence(w["da"].version_id, checker, False, None, "FAIL", self.R5_NEXT))
        self.assertEqual(store.status(w["da"].version_id, at=self.R5_NEXT)["VALUE_TOKEN"], "CONTRADICTED")
        after = self._report(store, self.R5_NEXT)
        self._assert_da_withdrawn(after, "RESTATEMENT_NOT_AUTHORIZED:da")
        self.assertEqual(after["q06"]["inputs"]["capex_cash"], before["q06"]["inputs"]["capex_cash"])
        for fact in (y["da"], z["da"], w["da"]):
            self.assertNotIn(fact.version_id[:12], json.dumps(after))
        self.assertEqual(self._report(store, "2026-04-15T01:59:59.999999Z")["values"], self.D1)
        self.assertEqual(self._report(store), before)
        self.assertEqual(self.R.replay_report(before, store)["status"], "REPLAY_MATCH")


if __name__ == "__main__":
    unittest.main()
