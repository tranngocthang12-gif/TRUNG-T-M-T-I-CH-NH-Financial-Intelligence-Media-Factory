"""Independent BH-18 tests on the native synthetic Q06 store."""
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

from decision_support import experience
from decision_support.q0607 import facts_v2 as Q
from decision_support.q0607.synth import populate
from decision_support.q10_debt_growth import build_report


_ENTITY = "SYNTH_MFG_NEXT_18"
_POSTED = "2026-04-10T08:00:00+07:00"
_CUT = "2026-04-15T09:00:00+07:00"
_EDIT = "2026-04-16T08:00:00+07:00"
_RESTORE = "2026-04-17T08:00:00+07:00"


def _store(debt=(40, 60, 90), revenue=(200, 240, 288), ebit=(50, 60, 72),
           *, changes=(), unit=None, separate=False, ebitda=False, authority=True):
    rows, filings = {}, []
    for name, amounts in (("DEBT", debt), ("REV", revenue), ("EBIT", ebit)):
        for year, amount in enumerate(amounts, 2023):
            if amount is None:
                continue
            alias = name + str(year)[-2:]
            metric = "EBITDA" if ebitda and alias == "EBIT24" else name
            stock = name == "DEBT"
            table = "B01" if stock else "B02"
            basis = "INSTANT" if stock else "FY"
            end = f"{year}-12-31"
            start = end if stock else f"{year}-01-01"
            scope = "SEPARATE" if separate and alias == "REV25" else "CONSOLIDATED"
            units = unit if unit and alias == "REV25" else Q.Unit("money", "VND", 9)
            code = "MFG_" + metric
            doc = Q.sha([alias, str(amount), scope, metric, units.dim, units.currency, units.scale_exp])
            if authority or alias != "DEBT24":
                filings.append(Q.DocMeta(doc, end, scope, "SYNTHETIC_FILING_INDEX"))
            rows[alias] = Q.FactVersion(
                "SYNTHETIC", _ENTITY, Q.LineItem(table, "MFG_NEXT_01", code),
                Q.Period(start, end, basis), scope, Q.Quantity(Decimal(amount), units),
                Q.Locator(doc, 1, table, metric, code, end, f"{start}..{end}|{basis}", scope),
                Q.Times(*([_POSTED] * 4)), "SYNTHETIC_MFG_" + alias, "deterministic_tool",
                relation="ORIGINAL", authority="ISSUER", rounding=Q.Rounding("EXACT"),
            )
    for i, (amount, timestamp) in enumerate(changes):
        old = rows["DEBT25" if i == 0 else i - 1]
        rows[i] = replace(old, times=replace(old.times, recorded_at=timestamp),
                          quantity=replace(old.quantity, value=Decimal(amount)),
                          supersedes=old.version_id, revision_reason="SYNTHETIC_EXTRACTION_CORRECTION")
    return populate(Q.FactStore("SYNTHETIC"), rows, filings)


def _run(**kwargs):
    return build_report(_store(**kwargs), _CUT, _ENTITY)


class DebtGrowthTests(TestCase):
    def test_research_only_with_actual_evaluator(self):
        with patch.object(experience, "evaluate_application", wraps=experience.evaluate_application) as ev:
            report = _run()
        ev.assert_called_once()
        self.assertEqual(report["question_status"], "APPLICABLE_FOR_RESEARCH")
        self.assertIs(report["exception"], False)
        self.assertEqual(report["controls"]["source_tier"], "NHỚ")
        self.assertIs(report["controls"]["execution_authorized"], False)
        self.assertIs(report["controls"]["financial_fact_verified"], False)
        self.assertIn(report["controls"]["question"], report["owner_text"])
        self.assertEqual(report["values"]["repeat_vs_revenue"], "YES")
        self.assertEqual(report["values"]["repeat_vs_ebit"], "YES")
        self.assertEqual(len(report["evidence"]["repeat_vs_ebit"]), 6)
        self.assertEqual(len(report["values"]), 16)
        self.assertFalse(report["null_reasons"])

    def test_path_and_independence(self):
        first = _run()
        other = _run(debt=(40, 100, 90))
        self.assertEqual(other["values"]["debt_growth_25"], "-1/10")
        self.assertEqual(other["values"]["repeat_vs_ebit"], "NO")
        for name in first["values"]:
            if name.startswith(("revenue_", "ebit_")):
                for part in ("values", "evidence"):
                    self.assertEqual(first[part][name], other[part][name])

    def test_strict_comparison_at_and_near_equality(self):
        tied = _run(debt=(40, 48, 90), ebit=(50, 55, 60))
        self.assertEqual(tied["values"]["debt_vs_revenue_24"], "EQ")
        self.assertEqual(tied["values"]["repeat_vs_revenue"], "NO")
        self.assertEqual(tied["values"]["repeat_vs_ebit"], "YES")
        self.assertEqual(tied["evidence"]["repeat_vs_revenue"], tied["evidence"]["debt_vs_revenue_24"])
        close = _run(debt=(40, "48.00000000000000001", 90))
        self.assertEqual(close["values"]["debt_vs_revenue_24"], "GT")
        self.assertEqual(close["values"]["repeat_vs_revenue"], "YES")

    def test_missing_middle_no_shortcut(self):
        report = _run(debt=(40, None, 90))
        self.assertIsNone(report["exception"])
        self.assertEqual(report["question_status"], "INSUFFICIENT_EVIDENCE")
        self.assertNotIn(report["controls"]["question"], report["owner_text"])
        self.assertNotIn("DEBT24", report["trace"]["resolved"])
        self.assertFalse(report["excluded"])
        self.assertEqual(report["values"]["revenue_growth_24"], "1/5")
        self.assertEqual(report["values"]["ebit_delta_25"], "12")
        self.assertEqual(len(report["null_reasons"]), 8)
        for key, reason in report["null_reasons"].items():
            self.assertIn("DEBT24", reason)
            self.assertIsNone(report["values"][key])
            self.assertNotIn(key, report["evidence"])

    def test_wrong_metric_still_tracks_observation(self):
        report = _run(ebitda=True)
        self.assertEqual(report["excluded"], {"EBIT24": "METRIC"})
        self.assertIn("EBITDA", report["null_reasons"]["ebit_growth_24"])
        self.assertEqual(report["values"]["ebit_state_25"], "POSITIVE")
        self.assertEqual(report["evidence"]["ebit_state_25"], [report["trace"]["resolved"]["EBIT25"]])
        self.assertEqual(report["values"]["repeat_vs_revenue"], "YES")
        self.assertIsNone(report["values"]["repeat_vs_ebit"])

    def test_excluded_scope_currency_dimension_scale(self):
        for code, kwargs in (
            ("SCOPE", dict(separate=True)), ("CURRENCY", dict(unit=Q.Unit("money", "USD", 9))),
            ("DIMENSION", dict(unit=Q.Unit("ratio", None))), ("SCALE", dict(unit=Q.Unit("money", "VND", 6))),
        ):
            with self.subTest(code=code):
                report = _run(**kwargs)
                self.assertEqual(report["excluded"], {"REV25": code})
                excluded = report["trace"]["resolved"]["REV25"]
                self.assertFalse(any(excluded in ids for ids in report["evidence"].values()))
                self.assertEqual(report["values"]["debt_vs_revenue_24"], "GT")
                self.assertEqual(report["values"]["repeat_vs_ebit"], "YES")
                self.assertIsNone(report["values"]["repeat_vs_revenue"])

    def test_loss_and_zero_as_endpoint_only(self):
        for end, rate, state, delta in ((-10, "-6/5", "LOSS", "30"), (0, "-1", "ZERO", "20")):
            with self.subTest(end=end):
                report = _run(ebit=(50, end, 20))
                values = report["values"]
                self.assertIs(report["exception"], True)
                self.assertEqual(report["question_status"], "EXCLUDED")
                self.assertEqual(values["ebit_growth_24"], rate)
                self.assertEqual(values["ebit_state_24"], state)
                self.assertEqual(values["ebit_delta_25"], delta)
                self.assertIsNone(values["ebit_growth_25"])
                self.assertIsNone(values["repeat_vs_ebit"])
                self.assertEqual(values["repeat_vs_revenue"], "YES")
        self.assertIs(_run(ebit=(50, 60, -10))["exception"], False)

    def test_one_counterexample_is_sufficient(self):
        report = _run(debt=(0, 60, 36))
        self.assertIsNone(report["values"]["debt_growth_24"])
        self.assertEqual(report["values"]["repeat_vs_revenue"], "NO")
        self.assertEqual(report["evidence"]["repeat_vs_revenue"], report["evidence"]["debt_vs_revenue_25"])
        self.assertEqual(report["values"]["repeat_vs_ebit"], "NO")
        self.assertEqual(_run(debt=(40, 30, None))["values"]["repeat_vs_ebit"], "NO")

    def test_declining_debt_can_have_a_higher_rate(self):
        report = _run(debt=(100, 90, 81), revenue=(500, 400, 320), ebit=(50, 40, 32))
        self.assertEqual(report["values"]["repeat_vs_revenue"], "YES")
        self.assertIn("giảm chậm hơn", report["owner_text"])
        self.assertIn("vay thêm", report["withdraw"])
        self.assertIn("phi tiền", report["next_evidence"])

    def test_reading_at_cutoff_and_reversion(self):
        one = ((66, _EDIT),)
        store = _store(changes=one + ((90, _RESTORE),))
        head = store.chain_head()
        old = build_report(store, _CUT, _ENTITY)
        new = build_report(store, _EDIT, _ENTITY)
        restored = build_report(store, _RESTORE, _ENTITY)
        self.assertEqual(old, _run())
        self.assertEqual(new, build_report(_store(changes=one), _EDIT, _ENTITY))
        self.assertEqual(new["values"]["debt_growth_25"], "1/10")
        self.assertEqual(old["values"], restored["values"])
        self.assertNotEqual(old["evidence"]["debt_growth_25"], restored["evidence"]["debt_growth_25"])
        self.assertEqual(old["evidence"]["debt_growth_24"], restored["evidence"]["debt_growth_24"])
        self.assertEqual(len({r["trace"]["head_at"] for r in (old, new, restored)}), 3)
        self.assertEqual(head, store.chain_head())

    def test_input_validation_precedes_read(self):
        class NoReads:
            def __getattribute__(self, key):
                raise AssertionError(key)
        for bad in (None, "NOT_ISO_8601", _CUT[:19], _CUT.replace("00+", "00.0000001+")):
            with self.assertRaisesRegex(ValueError, "cutoff"):
                build_report(NoReads(), bad, _ENTITY)
        with self.assertRaisesRegex(TypeError, "cutoff"):
            build_report(NoReads(), entity=_ENTITY)
        with self.assertRaisesRegex(ValueError, "entity"):
            build_report(NoReads(), _CUT, "SYNTH_MFG_OTHER")

    def test_reject_wrong_namespace_or_missing_authority(self):
        with self.assertRaisesRegex(ValueError, "namespace"):
            build_report(Q.FactStore("REAL"), _CUT, _ENTITY)
        with self.assertRaisesRegex(ValueError, "DEBT24"):
            _run(authority=False)
