"""Q05-A regression suite; no network, price writes, model fitting or trials."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from decision_support.decision import evaluate_case
from decision_support.market_evidence import (
    audit_legacy_session, read_revisions, revision_as_of, seal_revision, sha256,
)
from decision_support.policy import load_policy

ROOT = Path(__file__).resolve().parents[1]
HEADER = "date,ticker,open,high,low,close,volume,observed_at,source\n"
CAL = (b"date,is_session,source_id\n2026-11-27,1,DECLARED\n"
       b"2026-11-28,0,DECLARED\n2026-11-29,0,DECLARED\n2026-11-30,1,DECLARED\n"
       b"2026-12-01,1,DECLARED\n")
PREV = ("2026-11-27,AAA,90,100,89,100,1000,2026-11-27 16:00:00,yahoo\n"
        "2026-11-27,BBB,200,201,199,200,2000,2026-11-27 16:00:00,yahoo\n")
STALE = ("2026-11-30,AAA,100,100,100,100,0,2026-11-30 22:45:00,yahoo\n"
         "2026-11-30,BBB,200,200,200,200,0,2026-11-30 22:45:00,yahoo\n")
TRADE = "2026-11-30,BBB,200,200,200,200,250,2026-11-30 22:45:00,yahoo\n"


def raw(rows=STALE):
    return (HEADER + PREV + rows).encode("ascii")


def candidate(parent=None, *, volume=0, stamp="2026-12-01T02:00:00Z",
              available="2026-11-30T09:00:00Z", received="2026-12-01T01:00:00Z",
              ticker="AAA", venue="HOSE"):
    return {
        "venue": venue, "ticker": ticker, "session": "2026-11-30",
        "session_end_at": "2026-11-30T08:00:00Z", "source_available_at": available,
        "received_at": received, "recorded_at": stamp, "source_id": "SYNTH_SOURCE",
        "source_locator": "fixture:row", "source_sha256": "a" * 64,
        "rights_ref": "synthetic fixture only", "reason": "synthetic correction",
        "parent_id": parent, "ohlcv": {"open": 100, "high": 100, "low": 100,
                                      "close": 100, "volume": volume},
    }


def lines(*rows):
    return b"".join(json.dumps(row, sort_keys=True, allow_nan=False).encode("utf-8") + b"\n"
                    for row in rows)


def at(blob, cutoff, **kwargs):
    return revision_as_of(blob, venue="HOSE", ticker="AAA", session="2026-11-30",
                          as_of=cutoff, **kwargs)


class MarketEvidenceTests(unittest.TestCase):
    def inspect(self, prices, day="2026-11-30", **kwargs):
        return audit_legacy_session(prices, CAL, day, **kwargs)

    def test_full_session_zero_volume_is_not_holiday(self):
        report = self.inspect(raw(), expected_tickers=["AAA", "BBB"])
        self.assertEqual(report["status"], "SUSPECT_ALL_OBSERVED_ZERO_VOLUME")
        self.assertTrue(report["calendar_claim"]["is_session"])
        self.assertEqual(report["previous_declared_session"], "2026-11-27")
        self.assertEqual((report["observed_count"], report["zero_volume_count"],
                          report["flat_ohlc_count"], report["repeated_close_count"]), (2, 2, 2, 2))
        self.assertEqual(report["row_status"], {"AAA": "UNCONFIRMED_SESSION", "BBB": "UNCONFIRMED_SESSION"})
        self.assertEqual(report["uses"]["trade_price"], "BLOCKED")
        self.assertEqual(report["uses"]["realized_return"], "BLOCKED")
        self.assertEqual(report["missing_tickers"], [])

    def test_zero_volume_one_ticker_and_flat_positive_trade_are_distinct(self):
        report = self.inspect(raw(STALE.splitlines(keepends=True)[0] + TRADE))
        self.assertEqual(report["status"], "PARTIAL_OR_INVALID_OBSERVATIONS")
        self.assertEqual(report["row_status"], {"AAA": "ZERO_VOLUME_NOT_TRADE", "BBB": "POSITIVE_VOLUME_UNVERIFIED"})
        self.assertEqual(report["flat_ohlc_count"], 2)
        self.assertIsNone(report["missing_tickers"])
        self.assertEqual(report["uses"]["traded_volume"], "BLOCKED")

    def test_positive_volume_is_not_source_verification(self):
        data = raw(STALE.splitlines(keepends=True)[0].replace(",0,", ",10,") + TRADE)
        report = self.inspect(data)
        self.assertEqual(report["status"], "OBSERVATIONS_PRESENT_UNVERIFIED")
        self.assertEqual(report["uses"]["pit_decision"], "BLOCKED")
        self.assertEqual(report["uses"]["valuation_reference"], "REVIEW_REQUIRED")

    def test_missing_session_holiday_and_unknown_calendar(self):
        self.assertEqual(self.inspect(raw(""), "2026-11-30")["status"], "MISSING_SESSION")
        self.assertEqual(self.inspect(raw(""), "2026-11-28")["status"], "NON_SESSION")
        self.assertEqual(self.inspect(raw(""), "2026-12-02")["status"], "CALENDAR_UNKNOWN")
        self.assertEqual(self.inspect(raw(STALE.replace("2026-11-30", "2026-11-28")),
                                     "2026-11-28")["status"], "NON_SESSION_WITH_ROWS")

    def test_missing_declared_ticker_and_no_forward_fill(self):
        out = self.inspect(raw(TRADE), expected_tickers=["AAA", "BBB"])
        self.assertEqual(out["status"], "PARTIAL_OR_INVALID_OBSERVATIONS")
        self.assertEqual(out["missing_tickers"], ["AAA"])
        self.assertEqual(out["row_status"]["AAA"], "MISSING")
        self.assertEqual(out["observed_count"], 1)
        self.assertEqual(out["uses"]["realized_return"], "BLOCKED")

    def test_invalid_ohlcv_is_quarantined(self):
        for field in ("NaN", "Infinity", "-1", "0.5"):
            with self.subTest(field=field):
                bad = TRADE.replace(",250,", f",{field},")
                out = self.inspect(raw(bad))
                self.assertEqual(out["invalid_tickers"], ["BBB"])
                self.assertEqual(out["row_status"]["BBB"], "INVALID_OHLCV")
        bad = TRADE.replace("200,200,200,200", "201,200,199,200")
        self.assertEqual(self.inspect(raw(bad))["row_status"]["BBB"], "INVALID_OHLCV")

    def test_duplicate_and_malformed_inputs_fail(self):
        with self.assertRaisesRegex(ValueError, "Duplicate raw"):
            self.inspect(raw(STALE + STALE))
        with self.assertRaisesRegex(ValueError, "Invalid/duplicate calendar"):
            audit_legacy_session(raw(), CAL + b"2026-11-30,0,OTHER\n", "2026-11-30")
        with self.assertRaisesRegex(ValueError, "Malformed CSV"):
            self.inspect(raw(STALE + "2026-12-01,AAA\n"))
        with self.assertRaisesRegex(ValueError, "unique"):
            self.inspect(raw(), expected_tickers=["AAA", "AAA"])

    def test_pinned_incident_raw_prefix(self):
        # Original evidence is already in the repository. No copied data fixture;
        # subsequent legal append-only ingestion must not alter this prefix.
        path = ROOT / "data/store/prices/2026-11.csv"
        original = path.read_bytes()[:32525]
        self.assertEqual(sha256(original), "f735ce371b3691894e398e74946a55b83c1f29161979f00b39c2a7a876a9a3e5")
        # The calendar below encodes the two claims recorded in Issue #151.
        out = audit_legacy_session(original, CAL, "2026-11-30")
        self.assertEqual(out["status"], "SUSPECT_ALL_OBSERVED_ZERO_VOLUME")
        self.assertEqual((out["observed_count"], out["zero_volume_count"],
                          out["flat_ohlc_count"], out["repeated_close_count"]), (35, 35, 35, 35))

    def test_cutoff_selects_late_correction_without_hindsight(self):
        first = seal_revision(candidate())
        second = seal_revision(candidate(first["revision_id"], volume=300,
                                         stamp="2026-12-02T02:00:00Z",
                                         received="2026-12-02T01:30:00Z"))
        prefix = lines(first)
        blob = prefix + lines(second)
        anchor = (len(prefix), sha256(prefix))
        self.assertIsNone(at(blob, "2026-12-01T01:59:59Z")["candidate"])
        self.assertEqual(at(blob, "2026-12-01T02:00:00Z", sealed_prefix=anchor)["candidate"], first)
        self.assertEqual(at(blob, "2026-12-02T08:59:59+07:00")["candidate"], first)
        late = at(blob, "2026-12-02T09:00:00+07:00", sealed_prefix=anchor)
        self.assertEqual(late["candidate"], second)
        self.assertEqual(late["status"], "POSITIVE_VOLUME_UNVERIFIED")
        self.assertEqual(late["source_verification"], "NOT_PERFORMED")
        self.assertEqual(late["uses"]["pit_decision"], "BLOCKED")

    def test_later_zero_volume_does_not_resurrect_old_positive(self):
        first = seal_revision(candidate(volume=250))
        second = seal_revision(candidate(first["revision_id"], stamp="2026-12-02T02:00:00Z"))
        report = at(lines(first, second), "2026-12-02T02:00:00Z")
        self.assertEqual(report["candidate"], second)
        self.assertEqual(report["status"], "ZERO_VOLUME_NOT_TRADE")

    def test_distinct_venue_and_ticker_never_share_parent(self):
        first = seal_revision(candidate())
        other = seal_revision(candidate(venue="HNX", ticker="AAA"))
        blob = lines(first, other)
        self.assertEqual(len(read_revisions(blob)), 2)
        self.assertEqual(at(blob, "2026-12-02T02:00:00Z")["candidate"], first)
        with self.assertRaisesRegex(ValueError, "parent chain"):
            read_revisions(lines(first, seal_revision(candidate(first["revision_id"], venue="HNX"))))

    def test_duplicate_fork_and_timestamp_order_rejected(self):
        first = seal_revision(candidate())
        second = seal_revision(candidate(first["revision_id"], stamp="2026-12-02T02:00:00Z"))
        with self.assertRaisesRegex(ValueError, "parent chain"):
            read_revisions(lines(first, first))
        with self.assertRaisesRegex(ValueError, "parent chain"):
            read_revisions(lines(first, second, seal_revision(candidate(first["revision_id"],
                                                                         stamp="2026-12-03T02:00:00Z"))))
        with self.assertRaisesRegex(ValueError, "not monotone"):
            read_revisions(lines(first, seal_revision(candidate(first["revision_id"]))))
        other = seal_revision(candidate(ticker="BBB", stamp="2026-12-01T01:30:00Z"))
        with self.assertRaisesRegex(ValueError, "not monotone"):
            read_revisions(lines(first, other))

    def test_record_hash_prefix_and_partial_line(self):
        first = seal_revision(candidate())
        blob = lines(first)
        self.assertEqual(read_revisions(blob, sealed_prefix=(len(blob), sha256(blob))), [first])
        changed = deepcopy(first)
        changed["ohlcv"]["close"] = 101
        changed["ohlcv"]["high"] = 101
        with self.assertRaisesRegex(ValueError, "content hash"):
            read_revisions(lines(changed))
        changed = seal_revision({k: v for k, v in changed.items() if k != "revision_id"})
        with self.assertRaisesRegex(ValueError, "Sealed prefix mismatch"):
            read_revisions(lines(changed), sealed_prefix=(len(blob), sha256(blob)))
        with self.assertRaisesRegex(ValueError, "Incomplete revision"):
            read_revisions(blob[:-1])
        with self.assertRaisesRegex(ValueError, "Invalid sealed prefix"):
            read_revisions(blob, sealed_prefix=(1, sha256(blob[:1])))

    def test_duplicate_json_keys_and_nonstandard_numbers(self):
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            read_revisions(b'{"a":1,"a":2}\n')
        with self.assertRaisesRegex(ValueError, "Non-standard JSON"):
            read_revisions(b'{"x":NaN}\n')

    def test_revision_bad_time_and_source_fields(self):
        for changes, msg in (
            ({"received_at": "2026-11-30T08:59:00Z"}, "timestamps out of order"),
            ({"recorded_at": "2026-12-01T00:59:00Z"}, "timestamps out of order"),
            ({"session_end_at": "2026-11-29T18:00:00Z", "session": "2026-11-29"}, "wrong local session"),
            ({"source_available_at": "2026-11-30T09:00:00"}, "Timezone is required"),
            ({"source_sha256": "a" * 63}, "SHA-256"),
            ({"rights_ref": ""}, "Missing provenance"),
        ):
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, msg):
                    seal_revision(dict(candidate(), **changes))

    def test_revision_rejects_bool_and_bad_volume(self):
        for v in (True, -1, 0.5, float("inf")):
            with self.subTest(v=v), self.assertRaises(ValueError):
                seal_revision(candidate(volume=v))

    def test_actual_case_has_no_qualified_action_until_pit_adapter(self):
        case = json.loads((ROOT / "examples/decision_case.synthetic.json").read_text())
        case.update(ticker="AAA", synthetic=False)
        case["market_evidence"] = {"verified": True, "volume": 1000000}
        for fact in case["facts"]:
            fact.update(review_status="REVIEWED", source_id="DECLARED", source_locator="row")
            if fact["entity"] == "SYNTH_DEMO":
                fact["entity"] = "AAA"
        card = evaluate_case(case, load_policy(), evaluated_at=case["as_of"])
        self.assertEqual(card["action"], "NEEDS_REVIEW")
        self.assertEqual(card["risk_gate"], "BLOCKED")
        self.assertEqual(card["proposed_quantity"], 0)
        self.assertIsNone(card["valid_until"])
        self.assertFalse(card["execution_available"])
        self.assertIn("REAL_CASE_PIT_ADAPTER_NOT_READY", card["reasons"][0])

    def test_cli_preserves_bytes_and_reports_diagnosis(self):
        with tempfile.TemporaryDirectory() as tmp:
            p, cal = Path(tmp) / "price.csv", Path(tmp) / "calendar.csv"
            p.write_bytes(raw())
            cal.write_bytes(CAL)
            before = (p.read_bytes(), cal.read_bytes())
            result = subprocess.run([sys.executable, "-B", "-m", "tools.market_evidence_audit",
                                     "--date", "2026-11-30", "--prices", str(p),
                                     "--calendar", str(cal)], cwd=ROOT, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "SUSPECT_ALL_OBSERVED_ZERO_VOLUME")
            self.assertEqual((p.read_bytes(), cal.read_bytes()), before)


if __name__ == "__main__":
    unittest.main()
