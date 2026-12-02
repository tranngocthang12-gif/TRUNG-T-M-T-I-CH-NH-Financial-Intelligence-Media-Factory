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



class MarketSnapshotTests(unittest.TestCase):
    """K1/K2: declared snapshots, never real trading or independent witnesses."""
    NOV = "2026-11-30"
    DEC = "2026-12-01"
    CAL2 = (b"date,is_session,source_id,session_end_at\n"
            b"2026-11-30,1,SYNTH_CAL,2026-11-30T08:00:00Z\n"
            b"2026-12-01,1,SYNTH_CAL,2026-12-01T08:00:00Z\n")
    P1 = "2026-11-30,AAA,100,100,100,100,250,2026-11-30 09:00:00,fixture\n"
    P2 = "2026-12-01,AAA,100,100,100,100,300,2026-12-01 09:00:00,fixture\n"

    def setup_snapshot(self, *, previous=True, current=True, nov=None, dec=None, cal=None):
        files = {}
        if previous:
            files["2026-11.csv"] = (HEADER + (self.P1 if nov is None else nov)).encode()
        if current:
            files["2026-12.csv"] = (HEADER + (self.P2 if dec is None else dec)).encode()
        cal = self.CAL2 if cal is None else cal
        def spec(b):
            return {"sha256": sha256(b), "byte_count": len(b)}
        manifest = {
            "schema_version": 1, "venue": "HOSE", "calendar": spec(cal),
            "files": [dict(spec(b), path=p, month=p[:7]) for p, b in files.items()],
            "universe_by_session": {self.NOV: ["AAA"], self.DEC: ["AAA"]},
            "observation_claims": [],
        }
        return manifest, files, cal

    def inspect_snapshot(self, manifest, files, cal):
        from decision_support.market_snapshot import audit_market_snapshot
        raw_manifest = json.dumps(manifest, sort_keys=True).encode()
        before = (deepcopy(manifest), dict(files), cal)
        out = audit_market_snapshot(raw_manifest, files, cal, self.DEC)
        self.assertEqual((manifest, files, cal), before)
        self.assertEqual(out["manifest_sha256"], sha256(raw_manifest))
        self.assertEqual(out["temporal_evidence"], "UNKNOWN")
        self.assertEqual(out["rights"], "UNKNOWN")
        self.assertEqual(out["uses"]["realized_return"], "BLOCKED")
        self.assertEqual(out["uses"]["pit_decision"], "BLOCKED")
        self.assertFalse(out["real_case_authorized"])
        return out

    def claim(self, **overrides):
        claim = {"path": "2026-12.csv", "ticker": "AAA", "session": self.DEC,
                 "source_phase": "FINAL", "payload_as_of": "2026-12-01T08:00:00Z",
                 "source_available_at": "2026-12-01T08:10:00Z",
                 "received_at": "2026-12-01T08:20:00Z",
                 "recorded_at": "2026-12-01T08:30:00Z"}
        return dict(claim, **overrides)

    def test_snapshot_cross_month_flat_positive_control(self):
        out = self.inspect_snapshot(*self.setup_snapshot())
        self.assertEqual(out["previous_declared_session"], self.NOV)
        self.assertTrue(out["previous_month_listed"])
        self.assertEqual(out["identical_ohlcv_count"], 0)
        self.assertEqual(out["repeated_close_count"], 1)
        self.assertEqual(out["comparison_status"], "COMPARED_UNVERIFIED")
        self.assertTrue(out["row_diagnostics"]["AAA"]["flat_ohlc"])
        self.assertFalse(out["row_diagnostics"]["AAA"]["zero_volume"])

    def test_snapshot_missing_month_and_missing_row_unknown_not_zero(self):
        for options in ({"previous": False}, {"nov": ""}):
            with self.subTest(options=options):
                out = self.inspect_snapshot(*self.setup_snapshot(**options))
                self.assertEqual(out["comparison_status"], "UNKNOWN_PREVIOUS_DATA")
                self.assertIsNone(out["identical_ohlcv_count"])
                self.assertIsNone(out["repeated_close_count"])

    def test_snapshot_identical_positive_ohlcv_is_suspicion_only(self):
        out = self.inspect_snapshot(*self.setup_snapshot(dec=self.P2.replace(",300,", ",250,")))
        self.assertEqual(out["identical_ohlcv_count"], 1)
        self.assertEqual(out["comparison_status"], "ALL_COMMON_OHLCV_IDENTICAL_SUSPECT")
        self.assertTrue(out["row_diagnostics"]["AAA"]["ohlcv_valid"])
        self.assertFalse(out["row_diagnostics"]["AAA"]["zero_volume"])

    def test_snapshot_calendar_gap_and_closed_days(self):
        for middle, expected in (
            (b"", None),
            (b"2026-11-29,0,SYNTH_CAL,\n", "2026-11-28"),
        ):
            # Nov 28 -> Dec 1 has Nov 29 and Nov 30 between; leave Nov 30
            # absent in both variants except the fully covered control below.
            cal = (b"date,is_session,source_id,session_end_at\n"
                   b"2026-11-28,1,SYNTH_CAL,2026-11-28T08:00:00Z\n" + middle
                   + b"2026-11-30,0,SYNTH_CAL,\n"
                   b"2026-12-01,1,SYNTH_CAL,2026-12-01T08:00:00Z\n")
            out = self.inspect_snapshot(*self.setup_snapshot(cal=cal,
                nov=self.P1.replace(self.NOV, "2026-11-28")))
            self.assertEqual(out["previous_declared_session"], expected)
        cal = self.CAL2.replace(b"2026-12-01,1,SYNTH_CAL,2026-12-01T08:00:00Z",
                               b"2026-12-01,0,SYNTH_CAL,")
        out = self.inspect_snapshot(*self.setup_snapshot(cal=cal))
        self.assertEqual(out["comparison_status"], "UNKNOWN_PREVIOUS_SESSION")
        self.assertEqual(out["row_diagnostics"]["AAA"]["observation_phase"], "UNKNOWN_OR_NON_SESSION")

    def test_snapshot_changed_universe_and_invalid_observations(self):
        bbb = self.P2.replace("AAA", "BBB")
        m, f, c = self.setup_snapshot(dec=self.P2 + bbb)
        m["universe_by_session"][self.DEC].append("BBB")
        out = self.inspect_snapshot(m, f, c)
        self.assertTrue(out["universe_changed"])
        self.assertEqual(out["comparable_tickers"], ["AAA"])
        self.assertEqual(out["coverage"]["current"]["state"], "COMPLETE_DECLARED_UNVERIFIED")
        m, f, c = self.setup_snapshot(dec=self.P2.replace(",300,", ",NaN,"))
        out = self.inspect_snapshot(m, f, c)
        self.assertEqual(out["coverage"]["current"]["invalid_ohlcv"], ["AAA"])
        self.assertIsNone(out["identical_ohlcv_count"])
        self.assertEqual(out["comparison_status"], "PARTIAL_OR_UNDECLARED_COVERAGE")

    def test_snapshot_missing_and_undeclared_universe(self):
        m, f, c = self.setup_snapshot()
        m["universe_by_session"][self.NOV].append("BBB")
        out = self.inspect_snapshot(m, f, c)
        self.assertEqual(out["coverage"]["previous"]["missing"], ["BBB"])
        self.assertEqual(out["comparison_status"], "PARTIAL_OR_UNDECLARED_COVERAGE")
        m["universe_by_session"] = {}
        self.assertEqual(self.inspect_snapshot(m, f, c)["coverage"]["current"]["state"],
                         "UNKNOWN_UNIVERSE")

    def test_snapshot_duplicate_conflict_across_files(self):
        for extra in (self.P2, self.P2.replace(",300,", ",301,")):
            m, f, c = self.setup_snapshot()
            raw2 = (HEADER + extra).encode()
            f["extra.csv"] = raw2
            m["files"].append({"path": "extra.csv", "month": "2026-12",
                               "sha256": sha256(raw2), "byte_count": len(raw2)})
            with self.assertRaisesRegex(ValueError, "Duplicate or conflicting"):
                self.inspect_snapshot(m, f, c)

    def test_snapshot_integrity_and_wrong_month(self):
        for change in ("bytes", "calendar", "missing", "size", "path", "month"):
            with self.subTest(change=change), self.assertRaises(ValueError):
                m, f, c = self.setup_snapshot()
                if change == "bytes":
                    f["2026-12.csv"] += b"x"
                elif change == "calendar":
                    c += b"x"
                elif change == "missing":
                    del f["2026-12.csv"]
                elif change == "size":
                    m["files"][0]["byte_count"] += 1
                elif change == "path":
                    m["files"][0]["path"] = "../2026-11.csv"
                else:
                    m["files"][0]["month"] = "2026-12"
                self.inspect_snapshot(m, f, c)

    def test_snapshot_intraday_rerun_cannot_become_eod(self):
        m, f, c = self.setup_snapshot()
        self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                         "UNKNOWN_PAYLOAD_TIME")
        m["observation_claims"] = [self.claim(source_phase="INTRADAY",
                                              payload_as_of="2026-12-01T03:51:00Z")]
        out = self.inspect_snapshot(m, f, c)
        self.assertEqual(out["row_diagnostics"]["AAA"]["observation_phase"], "INTRADAY_CANDIDATE")
        m["observation_claims"][0]["recorded_at"] = "2026-12-02T03:00:00Z"
        self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                         "INTRADAY_CANDIDATE")
        m["observation_claims"][0]["source_phase"] = "FINAL"
        self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                         "CONFLICTING_FINAL_CLAIM")

    def test_snapshot_close_boundary_and_short_session(self):
        for payload, expected in (
            ("2026-12-01T07:59:59Z", "CONFLICTING_FINAL_CLAIM"),
            ("2026-12-01T08:00:00Z", "CLOSE_CANDIDATE_UNVERIFIED"),
            ("2026-12-01T08:00:01Z", "CLOSE_CANDIDATE_UNVERIFIED"),
        ):
            with self.subTest(payload=payload):
                m, f, c = self.setup_snapshot()
                m["observation_claims"] = [self.claim(payload_as_of=payload)]
                self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                                 expected)
        short = self.CAL2.replace(b"2026-12-01T08:00:00Z", b"2026-12-01T04:00:00Z")
        m, f, c = self.setup_snapshot(cal=short)
        m["observation_claims"] = [self.claim(payload_as_of="2026-12-01T04:00:00Z")]
        self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                         "CLOSE_CANDIDATE_UNVERIFIED")

    def test_snapshot_missing_time_and_provisional(self):
        for changes, expected in (
            ({"payload_as_of": None}, "UNKNOWN_PAYLOAD_TIME"),
            ({"received_at": None}, "UNKNOWN_TIME_CHAIN"),
            ({"source_phase": "PROVISIONAL"}, "PROVISIONAL_CANDIDATE"),
            ({"source_phase": "UNKNOWN"}, "UNKNOWN_SOURCE_PHASE"),
        ):
            with self.subTest(changes=changes):
                m, f, c = self.setup_snapshot()
                m["observation_claims"] = [self.claim(**changes)]
                self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                                 expected)
        m, f, c = self.setup_snapshot(cal=self.CAL2.replace(b"2026-12-01T08:00:00Z", b""))
        m["observation_claims"] = [self.claim()]
        self.assertEqual(self.inspect_snapshot(m, f, c)["row_diagnostics"]["AAA"]["observation_phase"],
                         "UNKNOWN_SESSION_END")

    def test_snapshot_rejects_unbound_or_inconsistent_claims(self):
        for changes in (
            {"path": "2026-11.csv"}, {"ticker": "BBB"},
            {"received_at": "2026-12-01T07:00:00Z"},
            {"payload_as_of": "2026-12-01T08:00:00"},
            {"payload_as_of": "2026-11-30T08:00:00Z"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                m, f, c = self.setup_snapshot()
                m["observation_claims"] = [self.claim(**changes)]
                self.inspect_snapshot(m, f, c)

    def test_snapshot_output_deterministic_across_file_order(self):
        m, f, c = self.setup_snapshot()
        one = self.inspect_snapshot(m, f, c)
        two = self.inspect_snapshot(m, dict(reversed(list(f.items()))), c)
        self.assertEqual(one, two)


class AnchoredRevisionTests(unittest.TestCase):
    """K3 receipt-bound selection; all receipt identities/times are fixtures."""

    def setUp(self):
        self.a = seal_revision(candidate(volume=100))
        self.b = seal_revision(candidate(self.a["revision_id"], volume=0,
                                         stamp="2026-12-01T03:00:00Z"))
        self.one, self.two = lines(self.a), lines(self.a, self.b)
        self.cutoff = "2026-12-01T04:00:00Z"

    def receipt(self, prefix, rid="R1", stamp="2026-12-01T02:30:00Z", **kw):
        r = dict(receipt_id=rid, witness_id="SYNTH_WITNESS", receipt_ref="fixture:receipt",
                 witnessed_at=stamp, log_id="SYNTH_LOG", byte_count=len(prefix),
                 prefix_sha256=sha256(prefix))
        r.update(kw)
        return r

    def catalog(self, *receipts, **kw):
        body = dict(schema_version=1, log_id="SYNTH_LOG", receipts=list(receipts))
        body.update(kw)
        return json.dumps(body, sort_keys=True).encode("utf-8")

    def at(self, raw, *receipts, cutoff=None, catalog_bytes=None, pin=None, **kw):
        from decision_support.market_temporal import audit_anchored_revision_as_of
        blob = self.catalog(*receipts) if catalog_bytes is None else catalog_bytes
        args = dict(log_id="SYNTH_LOG", venue="HOSE", ticker="AAA",
                    session="2026-11-30", as_of=cutoff or self.cutoff,
                    receipt_catalog_bytes=blob,
                    expected_catalog_sha256=sha256(blob) if pin is None else pin)
        args.update(kw)
        return audit_anchored_revision_as_of(raw, **args)

    def test_clean_candidate_stays_unverified(self):
        out = self.at(self.one, self.receipt(self.one))
        self.assertEqual(out["candidate"], self.a)
        self.assertEqual(out["status"], "PREFIX_BOUND_CANDIDATE_ONLY")
        self.assertEqual(out["temporal_evidence"], "UNKNOWN")
        self.assertEqual(out["witness_verification"], "NOT_PERFORMED")
        self.assertEqual(out["source_verification"], "NOT_PERFORMED")
        self.assertFalse(out["real_case_authorized"])
        self.assertEqual(out["uses"]["pit_decision"], "BLOCKED")
        self.assertEqual(out["uses"]["trade_price"], "BLOCKED")

    def test_backdated_suffix_cannot_change_cutoff(self):
        r = self.receipt(self.one)
        self.assertEqual(at(self.two, self.cutoff, sealed_prefix=(len(self.one), sha256(self.one)))["candidate"], self.b)
        self.assertEqual(self.at(self.one, r), self.at(self.two, r))
        self.assertEqual(self.at(self.two, r)["candidate"], self.a)

    def test_unreadable_suffix_and_future_receipt_do_not_affect_result(self):
        r = self.receipt(self.one)
        future = self.receipt(self.two, "R2", "2026-12-01T05:00:00Z")
        self.assertEqual(self.at(self.one, r), self.at(self.two + b"\xff{broken", r, future))
        self.assertEqual(self.at(self.one, r), self.at(self.one, r, future))

    def test_no_receipt_or_future_only_is_unknown(self):
        future = self.receipt(self.two, stamp="2026-12-01T05:00:00Z")
        for receipts in ((), (future,)):
            out = self.at(b"not json", *receipts)
            self.assertEqual(out["status"], "NO_ELIGIBLE_PREFIX")
            self.assertIsNone(out["candidate"])
            self.assertEqual(out["temporal_evidence"], "UNKNOWN")

    def test_cutoff_boundary_and_later_zero_volume(self):
        r1 = self.receipt(self.one)
        r2 = self.receipt(self.two, "R2", "2026-12-01T11:00:00+07:00")
        early = self.at(self.two, r1, r2, cutoff="2026-12-01T03:59:59Z")
        exact = self.at(self.two, r1, r2)
        self.assertEqual(early["candidate"], self.a)
        self.assertEqual(exact["candidate"], self.b)
        self.assertEqual(exact["status"], "ZERO_VOLUME_CANDIDATE_ONLY")
        self.assertEqual(exact["uses"]["traded_volume"], "BLOCKED")

    def test_all_eligible_receipts_checked_no_shorter_fallback(self):
        r1 = self.receipt(self.one)
        bad = self.receipt(self.two, "R2", self.cutoff, prefix_sha256="0"*64)
        with self.assertRaises(ValueError):
            self.at(self.two, r1, bad)
        bad_early = self.receipt(self.one, prefix_sha256="0"*64)
        r2 = self.receipt(self.two, "R2", self.cutoff)
        with self.assertRaises(ValueError):
            self.at(self.two, bad_early, r2)

    def test_wrong_catalog_pin_and_log_rejected(self):
        r = self.receipt(self.one)
        with self.assertRaises(ValueError):
            self.at(self.one, r, pin="0"*64)
        with self.assertRaises(ValueError):
            self.at(self.one, r, log_id="OTHER_LOG")
        with self.assertRaises(ValueError):
            self.at(self.one, dict(r, log_id="OTHER_LOG"))

    def test_receipt_size_boundary_and_truncation(self):
        for r in (self.receipt(self.one[:-1]), self.receipt(self.two, stamp=self.cutoff),
                  self.receipt(self.one, byte_count=True),
                  self.receipt(self.one, byte_count=-1)):
            with self.subTest(receipt=r), self.assertRaises(ValueError):
                self.at(self.one, r)

    def test_receipt_cannot_predate_recording(self):
        with self.assertRaises(ValueError):
            self.at(self.one, self.receipt(self.one, stamp="2026-12-01T01:59:59Z"))
        with self.assertRaises(ValueError):
            self.at(self.two, self.receipt(self.one, stamp="2026-12-01T01:59:59Z"),
                    self.receipt(self.two, "R2", self.cutoff))

    def test_pinned_hash_does_not_excuse_invalid_chain(self):
        fork = seal_revision(candidate(volume=2, stamp="2026-12-01T03:00:00Z"))
        bad = lines(self.a, fork)
        with self.assertRaises(ValueError):
            self.at(bad, self.receipt(bad, stamp=self.cutoff))

    def test_duplicate_or_malformed_catalog_rejected(self):
        r = self.receipt(self.one)
        for blob in (self.catalog(r, r), self.catalog(r, schema_version=True),
                     b'{"schema_version":1,"log_id":"SYNTH_LOG","receipts":[],"receipts":[]}',
                     self.catalog(dict(r, witnessed_at="2026-12-01T02:30:00")),
                     self.catalog(dict(r, verified=True)),
                     self.catalog(dict(r, prefix_sha256="X"*64))):
            with self.subTest(blob=blob), self.assertRaises(ValueError):
                self.at(self.one, catalog_bytes=blob)

    def test_empty_prefix_and_unseen_ticker_are_distinct_from_no_receipt(self):
        out = self.at(self.two, self.receipt(b""))
        self.assertEqual(out["status"], "NO_CANDIDATE_IN_PREFIX")
        self.assertEqual(out["selected_receipt"]["byte_count"], 0)
        out = self.at(self.one, self.receipt(self.one), ticker="BBB")
        self.assertIsNone(out["candidate"])
        self.assertEqual(out["status"], "NO_CANDIDATE_IN_PREFIX")

    def test_receipt_order_and_tie_deterministic(self):
        a = self.receipt(self.one, "Z", "2026-12-01T02:15:00Z")
        b = self.receipt(self.one, "A", "2026-12-01T02:30:00Z")
        c = self.receipt(self.one, "B", "2026-12-01T09:15:00+07:00")
        first = self.at(self.one, a, b, c)
        self.assertEqual(first, self.at(self.one, c, a, b))
        self.assertEqual(first["selected_receipt"]["receipt_id"], "B")

    def test_witness_name_and_forged_pin_never_grant_pit(self):
        r = self.receipt(self.two, stamp=self.cutoff, witness_id="OfficialExchange",
                         receipt_ref="claimed independent verification")
        out = self.at(self.two, r)
        self.assertEqual(out["candidate"], self.b)
        self.assertEqual(out["temporal_evidence"], "UNKNOWN")
        self.assertEqual(out["rights"], "UNKNOWN")
        self.assertEqual(out["witness_verification"], "NOT_PERFORMED")
        self.assertFalse(out["real_case_authorized"])
        self.assertEqual(out["uses"]["realized_return"], "BLOCKED")


class CatalogCheckpointTests(unittest.TestCase):
    """K3b-1: independent pin/time remain fixture assumptions, never verified PIT."""

    def setUp(self):
        self.a = seal_revision(candidate(volume=100))
        self.b = seal_revision(candidate(self.a["revision_id"], volume=0,
                                         stamp="2026-12-01T03:00:00Z"))
        self.one, self.two = lines(self.a), lines(self.a, self.b)
        self.r1 = self.receipt(self.one, "R1", "2026-12-01T02:15:00Z")
        self.r2 = self.receipt(self.two, "R2", "2026-12-01T03:30:00Z")
        self.cat1, self.cat2 = self.catalog(self.r1), self.catalog(self.r1, self.r2)
        self.cp1 = self.checkpoint(self.cat1, "2026-12-01T02:30:00Z")
        self.cp2 = self.checkpoint(self.cat2, "2026-12-01T05:00:00Z", self.cp1)
        self.versions = {sha256(c): c for c in (self.cat1, self.cat2)}
        self.cutoff = "2026-12-01T04:00:00Z"

    def receipt(self, prefix, rid, stamp):
        return dict(receipt_id=rid, witness_id="SYNTH_WITNESS", receipt_ref="fixture:receipt",
                    log_id="SYNTH_LOG", witnessed_at=stamp, byte_count=len(prefix),
                    prefix_sha256=sha256(prefix))

    def catalog(self, *receipts):
        return json.dumps(dict(schema_version=1, log_id="SYNTH_LOG", receipts=list(receipts)),
                          sort_keys=True).encode()

    def checkpoint(self, catalog, stamp, parent=None, **overrides):
        from decision_support.market_custody import CHECKPOINT_KIND, seal_catalog_checkpoint
        body = dict(kind=CHECKPOINT_KIND, log_id="SYNTH_LOG", custodian_id="SYNTH_CUSTODIAN",
                    observed_at=stamp, catalog_sha256=sha256(catalog),
                    parent_id=None if parent is None else parent["checkpoint_id"],
                    evidence_ref="fixture:checkpoint")
        body.update(overrides)
        return seal_catalog_checkpoint(body)

    def audit(self, **overrides):
        from decision_support.market_custody import audit_checkpointed_revision_as_of
        kwargs = dict(raw=self.two, log_id="SYNTH_LOG", custodian_id="SYNTH_CUSTODIAN",
                      checkpoint_journal_bytes=lines(self.cp1, self.cp2),
                      retained_tip_id=self.cp2["checkpoint_id"], catalog_versions=self.versions,
                      venue="HOSE", ticker="AAA", session="2026-11-30", as_of=self.cutoff)
        kwargs.update(overrides)
        return audit_checkpointed_revision_as_of(**kwargs)

    def test_new_catalog_cannot_backfill_old_cutoff(self):
        from decision_support.market_temporal import audit_anchored_revision_as_of
        direct = audit_anchored_revision_as_of(
            self.two, log_id="SYNTH_LOG", receipt_catalog_bytes=self.cat2,
            expected_catalog_sha256=sha256(self.cat2), venue="HOSE", ticker="AAA",
            session="2026-11-30", as_of=self.cutoff)
        self.assertEqual(direct["candidate"], self.b)
        out = self.audit()
        self.assertEqual(out["selected_checkpoint"], self.cp1)
        self.assertEqual(out["candidate_report"]["candidate"], self.a)
        self.assertEqual(out["selected_receipt_first_checkpoint"], self.cp1["checkpoint_id"])

    def test_exact_checkpoint_cutoff_uses_new_revision(self):
        out = self.audit(as_of="2026-12-01T12:00:00+07:00")
        self.assertEqual(out["selected_checkpoint"], self.cp2)
        self.assertEqual(out["candidate_report"]["candidate"], self.b)
        self.assertEqual(out["candidate_report"]["status"], "ZERO_VOLUME_CANDIDATE_ONLY")
        self.assertEqual(out["selected_receipt_first_checkpoint"], self.cp2["checkpoint_id"])
        self.assertEqual(out["temporal_evidence"], "UNKNOWN")
        self.assertEqual(out["custodian_verification"], "NOT_PERFORMED")
        self.assertEqual(out["uses"]["pit_decision"], "BLOCKED")
        self.assertFalse(out["real_case_authorized"])

    def test_future_catalog_and_suffix_not_used(self):
        original = self.audit(checkpoint_journal_bytes=lines(self.cp1),
                              retained_tip_id=self.cp1["checkpoint_id"])
        with_future = self.audit(raw=self.one + b"\xff", catalog_versions={sha256(self.cat1): self.cat1})
        self.assertEqual(original["candidate_report"], with_future["candidate_report"])
        self.assertEqual(original["selected_checkpoint"], with_future["selected_checkpoint"])
        self.assertEqual(original, self.audit(checkpoint_journal_bytes=lines(self.cp1) + b"\xff{",
                                             retained_tip_id=self.cp1["checkpoint_id"]))

    def test_rollback_cannot_find_retained_tip(self):
        with self.assertRaises(ValueError):
            self.audit(checkpoint_journal_bytes=lines(self.cp1))
        with self.assertRaises(ValueError):
            self.audit(retained_tip_id="0"*64)
        # An older independently supplied tip is a different audit, not freshness proof.
        old = self.audit(retained_tip_id=self.cp1["checkpoint_id"], as_of="2026-12-01T06:00:00Z")
        self.assertEqual(old["candidate_report"]["candidate"], self.a)
        self.assertEqual(old["checkpoint_time_evidence"], "UNKNOWN")

    def test_catalog_rollback_rewrite_reorder_rejected(self):
        for bad in (self.catalog(), self.catalog(dict(self.r1, receipt_ref="changed"), self.r2),
                    self.catalog(self.r2, self.r1)):
            cp = self.checkpoint(bad, "2026-12-01T05:00:00Z", self.cp1)
            with self.subTest(catalog=bad), self.assertRaises(ValueError):
                self.audit(checkpoint_journal_bytes=lines(self.cp1, cp),
                           retained_tip_id=cp["checkpoint_id"], as_of="2026-12-01T06:00:00Z",
                           catalog_versions={**self.versions, sha256(bad): bad})

    def test_catalog_missing_or_wrong_bytes_no_fallback(self):
        for versions in ({sha256(self.cat1): self.cat1},
                         {sha256(self.cat1): self.cat1, sha256(self.cat2): self.cat1},
                         {sha256(self.cat2): self.cat2}):
            with self.subTest(versions=versions), self.assertRaises(ValueError):
                self.audit(as_of="2026-12-01T06:00:00Z", catalog_versions=versions)

    def test_checkpoint_tampering_fork_wrong_identity_or_nonmonotone_time(self):
        bad = [dict(self.cp1, evidence_ref="edited"),
               self.checkpoint(self.cat1, "2026-12-01T02:30:00Z", custodian_id="OTHER"),
               self.checkpoint(self.cat1, "2026-12-01T02:30:00Z", log_id="OTHER")]
        for cp in bad:
            with self.subTest(checkpoint=cp), self.assertRaises(ValueError):
                self.audit(checkpoint_journal_bytes=lines(cp, self.cp2))
        for cp in (self.checkpoint(self.cat2, "2026-12-01T05:00:00Z"),
                   self.checkpoint(self.cat2, "2026-12-01T09:30:00+07:00", self.cp1)):
            with self.subTest(checkpoint=cp), self.assertRaises(ValueError):
                self.audit(checkpoint_journal_bytes=lines(self.cp1, cp), retained_tip_id=cp["checkpoint_id"])

    def test_receipt_after_checkpoint_rejected(self):
        cp = self.checkpoint(self.cat2, "2026-12-01T03:29:59Z", self.cp1)
        with self.assertRaises(ValueError):
            self.audit(checkpoint_journal_bytes=lines(self.cp1, cp), retained_tip_id=cp["checkpoint_id"])

    def test_late_claim_flag_and_first_observed_checkpoint(self):
        r = dict(self.r2, witnessed_at="2026-12-01T02:20:00Z")
        # First appearance of a later-delivered receipt for the earlier prefix.
        r.update(byte_count=len(self.one), prefix_sha256=sha256(self.one))
        cat = self.catalog(self.r1, r)
        cp = self.checkpoint(cat, "2026-12-01T05:00:00Z", self.cp1)
        out = self.audit(checkpoint_journal_bytes=lines(self.cp1, cp), retained_tip_id=cp["checkpoint_id"],
                         catalog_versions={**self.versions, sha256(cat): cat},
                         as_of="2026-12-01T05:00:00Z")
        self.assertEqual(out["late_claim_receipt_ids"], ["R2"])
        self.assertEqual(out["candidate_report"]["candidate"], self.a)
        self.assertEqual(out["selected_receipt_first_checkpoint"], self.cp1["checkpoint_id"])

    def test_no_eligible_checkpoint_is_not_no_revision(self):
        out = self.audit(as_of="2026-12-01T02:29:59Z", raw=b"invalid", catalog_versions={})
        self.assertEqual(out["status"], "NO_CHECKPOINT_BY_CUTOFF")
        self.assertIsNone(out["candidate_report"])
        self.assertEqual(out["uses"]["realized_return"], "BLOCKED")

    def test_self_consistent_fabricated_custodian_and_clock_stay_unknown(self):
        cp = self.checkpoint(self.cat1, "2026-12-01T02:30:00Z", custodian_id="OfficialExchange",
                             evidence_ref="claimed certified time")
        out = self.audit(checkpoint_journal_bytes=lines(cp), retained_tip_id=cp["checkpoint_id"],
                         custodian_id="OfficialExchange")
        self.assertEqual(out["candidate_report"]["candidate"], self.a)
        self.assertEqual(out["custodian_verification"], "NOT_PERFORMED")
        self.assertEqual(out["checkpoint_time_evidence"], "UNKNOWN")
        self.assertFalse(out["real_case_authorized"])

    def test_duplicate_json_and_resource_bounds_fail_closed(self):
        from decision_support import market_custody
        from unittest.mock import patch
        bad = lines(self.cp1).replace(b'"kind":', b'"kind": "duplicate", "kind":', 1)
        with self.assertRaises(ValueError):
            self.audit(checkpoint_journal_bytes=bad + lines(self.cp2))
        deep = b"[" * 2000 + b"]" * 2000 + b"\n"
        with self.assertRaises(ValueError):
            self.audit(checkpoint_journal_bytes=deep + lines(self.cp1, self.cp2))
        with patch.object(market_custody, "MAX_CHECKPOINTS", 1), self.assertRaises(ValueError):
            self.audit()
        with patch.object(market_custody, "MAX_TOTAL_CATALOG_BYTES", 1), self.assertRaises(ValueError):
            self.audit()

    def test_declared_span_after_old_tip_is_not_coverage_proof(self):
        out = self.audit(retained_tip_id=self.cp1["checkpoint_id"])
        self.assertEqual(out["schema_version"], 2)
        self.assertEqual(out["candidate_report"]["candidate"], self.a)
        self.assertEqual(out["declared_checkpoint_span"], {
            "basis": "DECLARED_OBSERVED_AT",
            "status": "CUTOFF_AFTER_RETAINED_TIP",
            "first_retained_checkpoint_observed_at": "2026-12-01T02:30:00+00:00",
            "retained_tip_observed_at": "2026-12-01T02:30:00+00:00",
            "next_retained_checkpoint_observed_at": None,
            "coverage_evidence": "UNKNOWN",
        })
        self.assertEqual(out["temporal_evidence"], "UNKNOWN")
        self.assertEqual(out["uses"]["pit_decision"], "BLOCKED")
        self.assertFalse(out["real_case_authorized"])

    def test_declared_span_between_checkpoints_does_not_read_future_catalog(self):
        out = self.audit(raw=self.one + b"\xff", catalog_versions={sha256(self.cat1): self.cat1})
        span = out["declared_checkpoint_span"]
        self.assertEqual(span["status"], "CUTOFF_BETWEEN_RETAINED_CHECKPOINTS")
        self.assertEqual(span["next_retained_checkpoint_observed_at"], "2026-12-01T05:00:00+00:00")
        self.assertEqual(span["retained_tip_observed_at"], "2026-12-01T05:00:00+00:00")
        self.assertEqual(span["coverage_evidence"], "UNKNOWN")
        self.assertEqual(out["selected_checkpoint"], self.cp1)
        self.assertEqual(out["candidate_report"]["candidate"], self.a)
        self.assertFalse(out["real_case_authorized"])

    def test_declared_span_before_genesis_no_catalog_inspected(self):
        out = self.audit(as_of="2026-12-01T02:29:59Z", raw=b"invalid", catalog_versions={})
        span = out["declared_checkpoint_span"]
        self.assertEqual(span["status"], "CUTOFF_BEFORE_RETAINED_GENESIS")
        self.assertEqual(span["next_retained_checkpoint_observed_at"], "2026-12-01T02:30:00+00:00")
        self.assertEqual(span["coverage_evidence"], "UNKNOWN")
        self.assertIsNone(out["candidate_report"])
        self.assertIsNone(out["genesis_receipt_count"])
        self.assertEqual(out["genesis_late_claim_assessment"], "NOT_INSPECTED")

    def test_declared_span_exact_checkpoint_with_timezone_offsets(self):
        for cutoff, cp, next_at in (
                ("2026-12-01T09:30:00+07:00", self.cp1, "2026-12-01T05:00:00+00:00"),
                ("2026-12-01T12:00:00+07:00", self.cp2, None)):
            with self.subTest(cutoff=cutoff):
                out = self.audit(as_of=cutoff)
                self.assertEqual(out["selected_checkpoint"], cp)
                span = out["declared_checkpoint_span"]
                self.assertEqual(span["status"], "CUTOFF_AT_RETAINED_CHECKPOINT")
                self.assertEqual(span["next_retained_checkpoint_observed_at"], next_at)
                self.assertEqual(span["coverage_evidence"], "UNKNOWN")
                self.assertEqual(out["checkpoint_time_evidence"], "UNKNOWN")
                self.assertEqual(out["uses"]["pit_decision"], "BLOCKED")

    def test_declared_span_pinned_tip_ignores_suffix_even_if_valid(self):
        old = self.audit(checkpoint_journal_bytes=lines(self.cp1),
                         retained_tip_id=self.cp1["checkpoint_id"])
        with_suffix = self.audit(retained_tip_id=self.cp1["checkpoint_id"])
        self.assertEqual(old, with_suffix)
        later_pin = self.audit()
        self.assertEqual(old["candidate_report"], later_pin["candidate_report"])
        self.assertEqual(old["selected_checkpoint"], later_pin["selected_checkpoint"])
        self.assertNotEqual(old["declared_checkpoint_span"], later_pin["declared_checkpoint_span"])

    def test_genesis_receipts_have_no_prior_checkpoint_not_proven_timely(self):
        out = self.audit()
        self.assertEqual(out["genesis_receipt_count"], 1)
        self.assertEqual(out["genesis_late_claim_assessment"], "NO_PRIOR_CHECKPOINT")
        self.assertEqual(out["late_claim_receipt_ids"], [])
        self.assertEqual(out["declared_checkpoint_span"]["coverage_evidence"], "UNKNOWN")

    def test_self_declared_official_time_cannot_elevate_coverage(self):
        cp = self.checkpoint(self.cat1, "2026-12-01T02:30:00Z",
                             custodian_id="OfficialExchange", evidence_ref="claimed certified time")
        out = self.audit(checkpoint_journal_bytes=lines(cp), retained_tip_id=cp["checkpoint_id"],
                         custodian_id="OfficialExchange", as_of=cp["observed_at"])
        self.assertEqual(out["declared_checkpoint_span"]["status"], "CUTOFF_AT_RETAINED_CHECKPOINT")
        self.assertEqual(out["declared_checkpoint_span"]["coverage_evidence"], "UNKNOWN")
        self.assertEqual(out["custodian_verification"], "NOT_PERFORMED")
        self.assertEqual(out["checkpoint_time_evidence"], "UNKNOWN")
        self.assertEqual(out["source_verification"], "NOT_PERFORMED")
        self.assertFalse(out["real_case_authorized"])

if __name__ == "__main__":
    unittest.main()
