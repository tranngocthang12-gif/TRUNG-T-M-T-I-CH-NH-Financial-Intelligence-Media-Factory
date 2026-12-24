"""BH-12. Lịch sử tổng hợp riêng trên FactStore Q06, không cần tệp đề."""

from dataclasses import replace
from decimal import Decimal
import json
from unittest import TestCase
from unittest.mock import patch

from decision_support import experience, q10_debt_service as service
from decision_support.q0607 import facts_v2 as Q, registry
from decision_support.q0607.synth import populate


_ENTITY = "SYNTH_MFG_NEXT_12"
_FILED = "2026-04-09T13:00:00+07:00"
_CUT = "2026-04-12T12:00:00+07:00"
_EDIT = "2026-04-13T12:00:00.012345000+07:00"
_RESTORE = "2026-04-14T12:00:00+07:00"
_AMOUNTS = dict(CFO25=76, PAID25=7, PRINCIPAL25=65, DUE25=11, OPEN25=9, CASHJ25=50)
_NEEDS = {
    "reported_cfo": {"CFO25"},
    "before_interest": {"CFO25", "PAID25"},
    "service": {"PRINCIPAL25", "DUE25"},
    "coverage": {"CFO25", "PAID25", "DUE25", "PRINCIPAL25"},
    "annual_gap": {"CFO25", "PAID25", "DUE25", "PRINCIPAL25"},
    "dated_gap": {"OPEN25", "CASHJ25", "DUE25", "PRINCIPAL25"},
}


def _store(*, cfo="CFO_AFTER", changes=(), alter=None, unbacked=None, **amounts):
    rows, docs = {}, []
    for alias, number in sorted((_AMOUNTS | amounts).items()):
        if number is None:
            continue
        metric = cfo if alias == "CFO25" else alias[:-2]
        table, start, end, basis = "B03", "2025-01-01", "2025-12-31", "FY"
        if alias == "OPEN25":
            table, start, end, basis = "B01", "2024-12-31", "2024-12-31", "INSTANT"
        elif alias in ("DUE25", "PRINCIPAL25"):
            table, start, end, basis = "NOTE", "2025-06-30", "2025-06-30", "INSTANT"
        elif alias == "CASHJ25":
            end, basis = "2025-06-29", "YTD"
        digest = Q.sha([alias, metric, str(number)])
        line = Q.LineItem(table, "MFG_NEXT_01", "MFG_" + metric)
        row = Q.FactVersion(
            "SYNTHETIC", _ENTITY, line, Q.Period(start, end, basis), "CONSOLIDATED",
            Q.Quantity(Decimal(number), Q.Unit("money", "VND", 9)),
            Q.Locator(digest, 1, table, metric, line.row_code, end, f"{start}..{end}|{basis}", "CONSOLIDATED"),
            Q.Times(*([_FILED] * 4)), "SYNTHETIC_MFG_" + alias, "deterministic_tool",
            relation="ORIGINAL", authority="ISSUER", rounding=Q.Rounding("EXACT"),
        )
        if alter and alter[0] == alias:
            row = alter[1](row)
        rows[alias] = row
        if alias != unbacked:
            docs.append(Q.DocMeta(digest, row.period.end, row.scope, "SYNTHETIC_FILING_INDEX"))
    for i, (amount, stamp) in enumerate(changes):
        prev = rows["CASHJ25" if i == 0 else i - 1]
        rows[i] = replace(prev, times=replace(prev.times, recorded_at=stamp),
                          quantity=replace(prev.quantity, value=Decimal(amount)), supersedes=prev.version_id,
                          revision_reason="SYNTHETIC_EXTRACTION_CORRECTION")
    return populate(Q.FactStore("SYNTHETIC"), rows, docs)


def _report(**kwargs):
    return service.build_report(_store(**kwargs), _CUT, _ENTITY)


class DebtServiceTests(TestCase):
    def test_question_and_controls(self):
        with patch.object(experience, "evaluate_application", wraps=experience.evaluate_application) as evaluate:
            row = _report()
        evaluate.assert_called_once()
        rule, app = evaluate.call_args.args
        self.assertEqual(rule.required_fact_ids, ("CFO25", "PRINCIPAL25", "DUE25", "CASHJ25", "OPEN25"))
        self.assertEqual(rule.lesson_ids, ("BH-12",))
        self.assertEqual(app.context.as_of, _CUT[:10])
        self.assertEqual(app.supporting_case_fact_ids, tuple(sorted(_AMOUNTS)))
        self.assertIs(app.exception_checks[0].triggered, False)
        self.assertEqual(row["question_status"], "APPLICABLE_FOR_RESEARCH")
        controls = row["controls"]
        self.assertIn(controls["question"], row["owner_text"])
        self.assertEqual(controls["source_tier"], "NHỚ")
        self.assertEqual(controls["attribution_status"], "UNVERIFIED")
        self.assertEqual(controls["profitability_status"], "UNTESTED")
        self.assertEqual(controls["requested_output"], "RESEARCH_QUESTION")
        self.assertIs(controls["execution_authorized"], False)
        self.assertIs(controls["financial_fact_verified"], False)
        self.assertEqual(json.loads(json.dumps(row, allow_nan=False)), row)

    def test_interest_and_deadline(self):
        base = _report()
        self.assertEqual(base["values"], dict(reported_cfo="76", before_interest="83", service="76",
                                              annual_gap="7", coverage="83/76", dated_gap="-17"))
        self.assertIn("thiếu 17 tỷ VND", base["owner_text"])
        self.assertIn("dư 7 tỷ VND", base["owner_text"])
        self.assertIn("4 tỷ VND", base["owner_text"])
        self.assertIn("quá hạn", base["withdraw"])
        self.assertIn("vỡ nợ", base["withdraw"])
        self.assertIn("giấy báo nợ", base["next_evidence"])
        early = _report(CASHJ25=74)
        self.assertEqual(early["values"], base["values"] | {"dated_gap": "7"})

    def test_change_each_input(self):
        base = _report()
        ids = base["trace"]["resolved"]
        for field, aliases in _NEEDS.items():
            self.assertEqual(base["evidence"][field], sorted(ids[a] for a in aliases))
        for alias, value in _AMOUNTS.items():
            with self.subTest(alias=alias):
                other = _report(**{alias: value + 1})
                for field, aliases in _NEEDS.items():
                    for part in ("values", "evidence"):
                        self.assertEqual(other[part][field] != base[part][field], alias in aliases)

    def test_omit_each_input(self):
        base = _report()
        for alias in _AMOUNTS:
            with self.subTest(alias=alias):
                row = _report(**{alias: None})
                self.assertNotIn(alias, row["trace"]["resolved"])
                self.assertFalse(row["excluded"])
                self.assertIsNone(row["exception"])
                self.assertEqual(row["question_status"], "INSUFFICIENT_EVIDENCE")
                self.assertNotIn(row["controls"]["question"], row["owner_text"])
                affected = {k for k, deps in _NEEDS.items() if alias in deps}
                self.assertEqual(set(row["null_reasons"]), affected)
                self.assertEqual(set(row["evidence"]), set(_NEEDS) - affected)
                for key in affected:
                    self.assertIsNone(row["values"][key])
                    self.assertIn(alias, row["null_reasons"][key])
                for key in set(_NEEDS) - affected:
                    for part in ("values", "evidence"):
                        self.assertEqual(row[part][key], base[part][key])

    def test_already_before_interest_never_requires_paid(self):
        one = _report(cfo="CFO_BEFORE", PAID25=None)
        other = _report(cfo="CFO_BEFORE", PAID25=19)
        self.assertIs(one["exception"], False)
        self.assertEqual(one["values"]["annual_gap"], "0")
        self.assertEqual(one["values"]["coverage"], "1")
        self.assertEqual(one["values"], other["values"])
        self.assertEqual(one["evidence"], other["evidence"])
        self.assertEqual(other["evidence"]["before_interest"], [other["trace"]["resolved"]["CFO25"]])
        self.assertIn("tính trùng", other["owner_text"])

    def test_unknown_is_distinct_from_missing_and_wrong_metric(self):
        unknown = _report(cfo="CFO_UNKNOWN")
        self.assertIsNone(unknown["exception"])
        self.assertEqual(unknown["values"]["reported_cfo"], "76")
        self.assertEqual(unknown["values"]["dated_gap"], "-17")
        self.assertFalse(unknown["excluded"])
        self.assertIn("trước hay sau lãi", unknown["null_reasons"]["coverage"])
        wrong = _report(cfo="FREE_CASH_FLOW")
        self.assertEqual(wrong["excluded"], {"CFO25": "METRIC"})
        self.assertIsNone(wrong["values"]["reported_cfo"])
        self.assertEqual(wrong["evidence"]["dated_gap"], unknown["evidence"]["dated_gap"])

    def test_zero_obligations_and_missing_terms(self):
        zero = _report(PRINCIPAL25=0, DUE25=0, PAID25=0)
        self.assertIs(zero["exception"], True)
        self.assertEqual(zero["question_status"], "EXCLUDED")
        self.assertEqual(zero["values"]["service"], "0")
        self.assertEqual(zero["values"]["annual_gap"], "76")
        self.assertEqual(zero["values"]["dated_gap"], "59")
        self.assertIsNone(zero["values"]["coverage"])
        self.assertNotIn("coverage", zero["evidence"])
        self.assertIn("không chia", zero["null_reasons"]["coverage"])
        self.assertEqual(len(zero["evidence"]["service"]), 2)
        for alias in ("PAID25", "CASHJ25", "OPEN25"):
            partial = _report(PRINCIPAL25=0, DUE25=0, **{alias: None})
            self.assertIsNone(partial["exception"])
            self.assertEqual(partial["question_status"], "INSUFFICIENT_EVIDENCE")
        self.assertIs(_report(PRINCIPAL25=0)["exception"], False)
        self.assertIs(_report(DUE25=0)["exception"], False)

    def test_negative_flows_and_wrong_sign_on_obligations_or_cash(self):
        loss = _report(CFO25=-12, CASHJ25=-10)
        self.assertEqual(loss["values"]["coverage"], "-5/76")
        self.assertEqual(loss["values"]["dated_gap"], "-77")
        self.assertEqual(loss["values"]["annual_gap"], "-81")
        for alias in ("PRINCIPAL25", "DUE25", "PAID25", "OPEN25"):
            with self.subTest(alias=alias):
                row = _report(**{alias: -1})
                self.assertEqual(row["excluded"], {alias: "SIGN"})
                self.assertIsNone(row["exception"])
                self.assertEqual(set(row["null_reasons"]), {k for k, deps in _NEEDS.items() if alias in deps})

    def test_exact_decimal_at_the_boundary(self):
        row = _report(CASHJ25="67." + "0" * 29 + "1")
        self.assertEqual(row["values"]["dated_gap"], f"1/{10**30}")

    def test_scope_period_and_units(self):
        def separate(f):
            return replace(f, scope="SEPARATE", locator=replace(f.locator, scope_header="SEPARATE"))

        def late(f):
            return replace(f, period=Q.Period("2025-01-01", "2025-06-30", "YTD"),
                           locator=replace(f.locator, col_label="2025-06-30",
                                           period_header="2025-01-01..2025-06-30|YTD"))

        for code, alias, edit in (
            ("SCOPE", "PRINCIPAL25", separate),
            ("PERIOD", "CASHJ25", late),
            ("CURRENCY", "DUE25", lambda f: replace(f, quantity=Q.Quantity(Decimal(11), Q.Unit("money", "USD", 9)))),
            ("SCALE", "OPEN25", lambda f: replace(f, quantity=Q.Quantity(Decimal(9), Q.Unit("money", "VND", 6)))),
            ("DIMENSION", "CASHJ25", lambda f: replace(f, quantity=Q.Quantity(Decimal(50), Q.Unit("ratio", None)))),
        ):
            with self.subTest(code=code):
                row = _report(alter=(alias, edit))
                self.assertEqual(row["excluded"], {alias: code})
                vid = row["trace"]["resolved"][alias]
                self.assertFalse(any(vid in ids for ids in row["evidence"].values()))
                self.assertEqual(row["values"]["before_interest"], "83")
                self.assertIsNone(row["values"]["dated_gap"])
                self.assertIn(alias, row["null_reasons"]["dated_gap"])

    def test_replay_and_return_to_first_amount(self):
        first = ((67, _EDIT),)
        store = _store(changes=first + ((50, _RESTORE),))
        head = store.chain_head()
        old, mid, last = [service.build_report(store, t, _ENTITY) for t in (_CUT, _EDIT, _RESTORE)]
        self.assertEqual(old, _report())
        self.assertEqual(mid, service.build_report(_store(changes=first), _EDIT, _ENTITY))
        self.assertEqual(mid["values"]["dated_gap"], "0")
        self.assertEqual(last["values"], old["values"])
        self.assertEqual(last["evidence"]["coverage"], old["evidence"]["coverage"])
        self.assertEqual(len({r["trace"]["head_at"] for r in (old, mid, last)}), 3)
        self.assertEqual(len({r["trace"]["resolved"]["CASHJ25"] for r in (old, mid, last)}), 3)
        self.assertNotEqual(last["evidence"]["dated_gap"], old["evidence"]["dated_gap"])
        self.assertIn(_EDIT, last["owner_text"])
        self.assertNotIn(_RESTORE, mid["owner_text"])
        self.assertEqual(store.chain_head(), head)
        before = service.build_report(store, "2026-04-13T05:00:00.012344Z", _ENTITY)
        self.assertEqual(before["evidence"], old["evidence"])

    def test_public_but_not_yet_recorded_flow_is_absent(self):
        def delayed(f):
            return replace(f, times=replace(f.times, recorded_at=_EDIT))

        store = _store(alter=("CASHJ25", delayed))
        early = service.build_report(store, _CUT, _ENTITY)
        self.assertEqual(early, _report(CASHJ25=None))
        late = service.build_report(store, _EDIT, _ENTITY)
        self.assertEqual(late["values"]["dated_gap"], "-17")
        self.assertEqual(early["evidence"]["coverage"], late["evidence"]["coverage"])

    def test_invalid_request_never_reads_store(self):
        class Guard:
            def __getattribute__(self, key):
                raise AssertionError(key)

        with self.assertRaisesRegex(TypeError, "cutoff"):
            service.build_report(Guard(), entity=_ENTITY)
        for cut in (None, "malformed", _CUT[:19], _CUT[:19] + "-00:00", _CUT[:19] + ".0000001Z",
                    "0001-01-01T00:00:00+01:00"):
            with self.assertRaisesRegex(ValueError, "cutoff"):
                service.build_report(Guard(), cut, _ENTITY)
        with self.assertRaisesRegex(ValueError, "entity"):
            service.build_report(Guard(), _CUT, "SYNTH_MFG_OTHER")

    def test_identity_authority_and_history_integrity(self):
        with self.assertRaisesRegex(ValueError, "namespace"):
            service.build_report(Q.FactStore("REAL"), _CUT, _ENTITY)
        with self.assertRaisesRegex(ValueError, "entity"):
            _report(alter=("OPEN25", lambda f: replace(f, entity="SYNTH_OTHER")))
        with self.assertRaisesRegex(ValueError, "DUE25"):
            _report(unbacked="DUE25")
        with self.assertRaisesRegex(ValueError, "CFO25"):
            _report(alter=("CFO25", lambda f: replace(f, line=replace(f.line, form_version="MFG_OTHER"))))
        store = _store()
        store.log[0]["chain"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "store.log"):
            service.build_report(store, _CUT, _ENTITY)

    def test_revision_cannot_change_unit_scale(self):
        store = _store()
        row = next(f for f in store.versions.values() if f.source_doc_id.endswith("_CASHJ25"))
        store.append(replace(row, quantity=Q.Quantity(Decimal(50000), Q.Unit("money", "VND", 6)),
                             times=replace(row.times, recorded_at=_EDIT), supersedes=row.version_id,
                             revision_reason="SYNTHETIC_EXTRACTION_CORRECTION"))
        self.assertEqual(service.build_report(store, _CUT, _ENTITY), _report())
        with self.assertRaisesRegex(ValueError, "CASHJ25"):
            service.build_report(store, _EDIT, _ENTITY)

    def test_contradiction_and_conflict_apply_only_as_of_recording(self):
        store = _store()
        old = service.build_report(store, _CUT, _ENTITY)
        vid = old["trace"]["resolved"]["DUE25"]
        checker = "a" * 64
        store.acceptance.add(registry.AcceptedChecker(checker, "SYNTHETIC_TEST", _EDIT, "SYNTHETIC"),
                             known_at=_EDIT)
        for result in ("FAIL", "PASS"):
            store.add_nl09(Q.Nl09Evidence(vid, checker, False, None, result, _EDIT))
            with self.assertRaisesRegex(ValueError, "DUE25"):
                service.build_report(store, _EDIT, _ENTITY)
            self.assertEqual(service.build_report(store, _CUT, _ENTITY), old)

    def test_guard_against_attribution_or_permission_changes(self):
        with patch.object(service, "_ROW_SHA", "0" * 64), self.assertRaisesRegex(ValueError, "BH-12"):
            _report()
        unsafe = experience.ExperienceEvaluation("EXCLUDED", (), execution_authorized=True)
        with patch.object(experience, "evaluate_application", return_value=unsafe):
            with self.assertRaisesRegex(ValueError, "BH-12"):
                _report()
