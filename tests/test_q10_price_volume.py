"""BH-20. Kiểm trên các lịch sử Q06 tạo tại chỗ, không cần bộ đề ngoài kho."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from decision_support import q10_price_volume as pv
from decision_support.q0607 import facts_v2 as q06, registry, units


ENTITY = "SYNTH_MFG_NEXT_20"
FILED = "2026-04-12T08:00:00+07:00"
CUT = "2026-04-15T09:00:00+07:00"
LATER = "2026-04-16T08:00:00+07:00"
ALIAS = ("REV24", "REV25", "PRICE25", "VOLUME25")
DEPENDENCIES = {
    "delta": {"REV24", "REV25"}, "growth": {"REV24", "REV25"},
    "price_effect": {"REV24", "PRICE25"}, "volume_effect": {"REV24", "VOLUME25"},
    "interaction": {"REV24", "PRICE25", "VOLUME25"}, "residual": set(ALIAS),
}


def _store(amounts=("1000", "1200", "1.5", "0.8"), *, omit=(), alter=None, no_index=False):
    store = q06.FactStore("SYNTHETIC")
    rows = {}
    for alias, value in zip(ALIAS, amounts, strict=True):
        if alias in omit:
            continue
        year, metric = "20" + alias[-2:], alias[:-2]
        statement = "B02" if metric == "REV" else "NOTE"
        unit = units.Unit("money", "VND", 9) if metric == "REV" else units.Unit("ratio", None)
        period = q06.Period(year + "-01-01", year + "-12-31", "FY")
        doc = sha256(("synthetic/" + alias + "/" + value).encode()).hexdigest()
        line = q06.LineItem(statement, "MFG_NEXT_01", "MFG_" + metric)
        fact = q06.FactVersion(
            "SYNTHETIC", ENTITY, line, period, "CONSOLIDATED", units.Quantity(Decimal(value), unit),
            q06.Locator(doc, 1, statement, metric, line.row_code, period.end,
                        period.start + ".." + period.end + "|FY", "CONSOLIDATED"),
            q06.Times(FILED, FILED, FILED, FILED), "SYNTHETIC_MFG_" + alias,
            "deterministic_tool", authority="ISSUER", relation="ORIGINAL", rounding=units.Rounding("EXACT"),
        )
        if alter is not None:
            fact = alter(alias, fact)
        if not no_index:
            meta = registry.DocMeta(doc, fact.period.end, fact.scope, "SYNTHETIC_FILING_INDEX")
            store.docmeta.add(meta, known_at=FILED)
        store.append(fact)
        rows[alias] = fact
    return store, rows


def _revise(store, fact, amount):
    corrected = replace(fact, quantity=replace(fact.quantity, value=Decimal(amount)),
                        times=replace(fact.times, recorded_at=LATER), supersedes=fact.version_id,
                        revision_reason="SYNTHETIC_EXTRACTION_CORRECTION")
    return store.append(corrected)


def _run(*args, **kwargs):
    return pv.build_report(_store(*args, **kwargs)[0], CUT, ENTITY)


class PriceVolumeTests(unittest.TestCase):
    def test_source_and_evaluation(self):
        with patch.object(pv.exp, "evaluate_application", wraps=pv.exp.evaluate_application) as evaluate:
            report = _run()
        evaluate.assert_called_once()
        rule, app = evaluate.call_args.args
        self.assertEqual(rule.required_fact_ids, ALIAS)
        self.assertEqual(app.context.as_of, CUT[:10])
        self.assertIs(app.exception_checks[0].triggered, False)
        self.assertEqual(report["question_status"], "APPLICABLE_FOR_RESEARCH")
        controls = report["controls"]
        self.assertIn(controls["question"], report["owner_text"])
        self.assertEqual(controls["source_tier"], "NHỚ")
        self.assertEqual(controls["requested_output"], "RESEARCH_QUESTION")
        self.assertEqual(controls["profitability_status"], "UNTESTED")
        self.assertEqual(controls["economic_edge"], "NOT_VALIDATED")
        self.assertIs(controls["financial_fact_verified"], False)
        self.assertIs(controls["execution_authorized"], False)
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)

    def test_single_input_dependencies(self):
        original = _run()
        for field, needs in DEPENDENCIES.items():
            ids = original["trace"]["resolved"]
            self.assertEqual(original["evidence"][field], sorted(ids[a] for a in needs))
        for i, value in enumerate(("900", "1199", "1.4", "0.9")):
            with self.subTest(alias=ALIAS[i]):
                inputs = ["1000", "1200", "1.5", "0.8"]
                inputs[i] = value
                other = _run(inputs)
                self.assertEqual(other["question_status"], "EXCLUDED")
                self.assertTrue(other["exception"])
                self.assertNotIn(other["controls"]["question"], other["owner_text"])
                for field, needs in DEPENDENCIES.items():
                    for part in ("values", "evidence"):
                        changed = other[part][field] != original[part][field]
                        self.assertEqual(changed, ALIAS[i] in needs, (field, part))

    def test_missing_observation_is_local(self):
        for alias in ALIAS:
            with self.subTest(alias=alias):
                report = _run(omit=(alias,))
                self.assertIsNone(report["exception"])
                self.assertEqual(report["question_status"], "INSUFFICIENT_EVIDENCE")
                self.assertEqual(report["excluded"], {})
                for field, needs in DEPENDENCIES.items():
                    self.assertEqual(report["values"][field] is None, alias in needs)
                    self.assertEqual(field in report["evidence"], alias not in needs)
                    if alias in needs:
                        self.assertIn(alias, report["null_reasons"][field])

    def test_bad_units_do_not_remove_independent_fields(self):
        for alias, bad, code in (
            ("REV25", units.Unit("money", "USD", 9), "CURRENCY"),
            ("REV25", units.Unit("money", "VND", 6), "SCALE"),
            ("VOLUME25", units.Unit("shares", None), "UNIT"),
            ("PRICE25", units.Unit("ratio_change_pp", None), "UNIT"),
        ):
            with self.subTest(alias=alias, code=code):
                def alter(a, v):
                    return replace(v, quantity=replace(v.quantity, unit=bad)) if a == alias else v
                report = _run(alter=alter)
                self.assertEqual(report["excluded"], {alias: code})
                rejected = report["trace"]["resolved"][alias]
                self.assertEqual(set(report["evidence"]), {k for k, d in DEPENDENCIES.items() if alias not in d})
                for ids in report["evidence"].values():
                    self.assertNotIn(rejected, ids)

    def test_stock_is_not_an_annual_flow(self):
        def alter(a, v):
            if a != "VOLUME25":
                return v
            end = v.period.end
            return replace(v, period=q06.Period(end, end, "INSTANT"),
                           locator=replace(v.locator, period_header=end + ".." + end + "|INSTANT"))
        report = _run(alter=alter)
        self.assertEqual(report["excluded"], {"VOLUME25": "PERIOD"})
        self.assertIsNone(report["values"]["interaction"])
        self.assertEqual(report["values"]["price_effect"], "500")

    def test_signed_fraction_and_interaction_once(self):
        report = _run(("7", "6.72", "1.28", "0.75"))
        values = report["values"]
        self.assertEqual(values["volume_effect"], "-7/4")
        self.assertEqual(values["price_effect"], "49/25")
        self.assertEqual(values["interaction"], "-49/100")
        self.assertEqual(values["growth"], "-1/25")
        self.assertEqual(values["residual"], "0")
        self.assertEqual(sum(Fraction(values[k]) for k in ("price_effect", "volume_effect", "interaction")),
                         Fraction(values["delta"]))

    def test_zero_base_is_distinct_from_unchanged(self):
        zero = _run(("0", "9", "1", "1"))
        self.assertEqual(zero["values"]["delta"], "9")
        self.assertEqual(set(zero["evidence"]), {"delta"})
        self.assertIs(zero["exception"], True)
        flat = _run(("9", "9", "1", "1"))
        self.assertEqual(set(flat["evidence"]), set(DEPENDENCIES))
        for field in DEPENDENCIES:
            self.assertEqual(flat["values"][field], "0")

    def test_two_distinct_revisions_and_exact_cutoff(self):
        for alias, corrected in (("VOLUME25", "0.8"), ("REV25", "1350")):
            with self.subTest(alias=alias):
                store, rows = _store(("1000", "1200", "1.5", "0.9"))
                before = pv.build_report(store, CUT, ENTITY)
                self.assertEqual(before["values"]["residual"], "-150")
                new_id = _revise(store, rows[alias], corrected)
                self.assertEqual(pv.build_report(store, CUT, ENTITY), before)
                after = pv.build_report(store, LATER, ENTITY)
                self.assertEqual(after["values"]["residual"], "0")
                self.assertEqual(after["trace"]["resolved"][alias], new_id)
                for field, needs in DEPENDENCIES.items():
                    self.assertEqual(new_id in after["evidence"][field], alias in needs)
                    if alias not in needs:
                        self.assertEqual(after["values"][field], before["values"][field])

    def test_same_value_still_changes_evidence(self):
        store, rows = _store()
        before = pv.build_report(store, CUT, ENTITY)
        _revise(store, rows["PRICE25"], "1.5")
        after = pv.build_report(store, LATER, ENTITY)
        self.assertEqual(before["values"], after["values"])
        self.assertNotEqual(before["trace"]["head_at"], after["trace"]["head_at"])
        for field, needs in DEPENDENCIES.items():
            self.assertEqual(before["evidence"][field] != after["evidence"][field], "PRICE25" in needs)

    def test_returned_conflict_is_not_an_input(self):
        store, rows = _store()
        old = pv.build_report(store, CUT, ENTITY)
        checker = "d" * 64
        store.acceptance.add(registry.AcceptedChecker(checker, "SYNTHETIC_TEST", LATER, "SYNTHETIC"),
                             known_at=LATER)
        for result in ("FAIL", "PASS"):
            store.add_nl09(q06.Nl09Evidence(
                fact_version_id=rows["PRICE25"].version_id, checker_sha256=checker,
                checker_accepted=False, acceptance_ref=None, result=result, recorded_at=LATER,
            ))
            status = store.status(rows["PRICE25"].version_id, at=LATER)
            self.assertEqual(status["VALUE_TOKEN"], "CONTRADICTED" if result == "FAIL" else "CONFLICTED")
            current = pv.build_report(store, LATER, ENTITY)
            self.assertIsNone(current["values"]["price_effect"])
            self.assertEqual(current["values"]["volume_effect"], "-200")
            self.assertEqual(current["question_status"], "INSUFFICIENT_EVIDENCE")
            self.assertEqual(pv.build_report(store, CUT, ENTITY), old)

    def test_entity_namespace_and_authority(self):
        with self.assertRaisesRegex(ValueError, "namespace"):
            pv.build_report(q06.FactStore("REAL"), CUT, ENTITY)
        with self.assertRaisesRegex(ValueError, "entity"):
            _run(alter=lambda a, f: replace(f, entity="SYNTH_OTHER"))
        with self.assertRaisesRegex(ValueError, "REV24"):
            _run(no_index=True)

    def test_invalid_request_never_reads_store(self):
        class Guard:
            def __getattribute__(self, key):
                raise AssertionError(key)
        store = Guard()
        with self.assertRaisesRegex(TypeError, "cutoff"):
            pv.build_report(store, entity=ENTITY)
        for bad in (None, "NOT_ISO_8601", "2026-04-15T09:00:00", "2026-04-15T09:00:00.0000001Z"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "cutoff"):
                pv.build_report(store, bad, ENTITY)
        with self.assertRaisesRegex(ValueError, "entity"):
            pv.build_report(store, CUT, "SYNTH_MFG_OTHER")

    def test_price_metric_requires_full_line_identity(self):
        original = _run()
        for statement, form, metric, expected in (
            ("NOTE", "MFG_NEXT_01", "PRICE", "OK"),
            ("NOTE", "MFG_NEXT_01", "MIXED_PRICE", "MIX_CHANGE"),
            ("NOTE", "MFG_NEXT_01", "UNIT_COST", "PRICE25_METRIC"),
            ("NOTE", "MFG_NEXT_01", "STOCK_PRICE", "PRICE25_METRIC"),
            ("B02", "MFG_NEXT_01", "MIXED_PRICE", "PRICE25_METRIC"),
            ("NOTE", "MFG_NEXT_02", "MIXED_PRICE", "PRICE25_METRIC"),
            ("B02", "MFG_NEXT_01", "PRICE", "PRICE25_METRIC"),
            ("NOTE", "MFG_NEXT_02", "PRICE", "PRICE25_METRIC"),
        ):
            with self.subTest(statement=statement, form=form, metric=metric):
                def alter(alias, fact):
                    if alias != "PRICE25":
                        return fact
                    line = q06.LineItem(statement, form, "MFG_" + metric)
                    locator = replace(fact.locator, table_id=statement, row_label=metric,
                                      row_code_on_page=line.row_code)
                    return replace(fact, line=line, locator=locator)

                store, rows = _store(alter=alter)
                report = pv.build_report(store, CUT, ENTITY)
                self.assertEqual(report["values"]["reason"], expected)
                self.assertEqual(report["trace"]["resolved"]["PRICE25"], rows["PRICE25"].version_id)
                if expected == "OK":
                    self.assertEqual(report, original)
                    continue
                self.assertEqual(report["excluded"], {"PRICE25": "METRIC"})
                self.assertEqual(report["question_status"], "INSUFFICIENT_EVIDENCE")
                self.assertIsNone(report["exception"])
                mixed = expected == "MIX_CHANGE"
                self.assertEqual("giỏ hàng thay đổi cơ cấu" in report["withdraw"], mixed)
                if not mixed:
                    self.assertIn("sai dòng báo cáo hoặc định nghĩa", report["withdraw"])
                for field, needs in DEPENDENCIES.items():
                    if "PRICE25" in needs:
                        self.assertIsNone(report["values"][field])
                        self.assertNotIn(field, report["evidence"])
                        self.assertEqual("giỏ" in report["null_reasons"][field], mixed)
                    else:
                        for part in ("values", "evidence"):
                            self.assertEqual(report[part][field], original[part][field])


if __name__ == "__main__":
    unittest.main()
