"""Q05-B2a (K1/K2): read-only, venue-scoped snapshot diagnostics.

Hashes bind supplied bytes, not the truth of calendar, venue, universe, phase
or timestamp claims. This is neither a PIT adapter nor a revision-log writer.
"""
from datetime import date
import json
import re

from .facts import instant
from .market_evidence import (
    RAW_FIELDS, PRICE_FIELDS, VENUES, VN, _bad_constant, _day, _digest,
    _ohlcv, _rows, _text, _ticker, _unique, blocked_uses, sha256,
)

CAL_FIELDS = ("date", "is_session", "source_id", "session_end_at")
STAMP_FIELDS = ("payload_as_of", "source_available_at", "received_at", "recorded_at")
CLAIM_FIELDS = {"path", "session", "ticker", "source_phase", *STAMP_FIELDS}


def _exact(obj, fields):
    if not isinstance(obj, dict) or set(obj) != set(fields):
        raise ValueError("Snapshot schema mismatch")


def _bound(raw, spec):
    _digest(spec["sha256"])
    if type(spec["byte_count"]) is not int or spec["byte_count"] < 0:
        raise ValueError("Invalid byte_count")
    if sha256(raw) != spec["sha256"] or len(raw) != spec["byte_count"]:
        raise ValueError("Snapshot byte/hash mismatch")


def _path(path):
    if (not isinstance(path, str)
            or not re.fullmatch(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*\.csv", path)):
        raise ValueError("Invalid relative CSV path")
    return path


def _calendar(raw):
    result = {}
    for row in _rows(raw, CAL_FIELDS):
        day = _day(row["date"])
        opened = row["is_session"]
        if day in result or opened not in {"0", "1"}:
            raise ValueError("Invalid/duplicate calendar row")
        end = instant(row["session_end_at"]) if row["session_end_at"] else None
        if end is not None and (opened == "0" or end.astimezone(VN).date().isoformat() != day):
            raise ValueError("Calendar close inconsistent with session")
        result[day] = (opened == "1", end, _text(row["source_id"]))
    return result


def _previous(calendar, day):
    if day not in calendar or not calendar[day][0]:
        return None
    prev = max((d for d, r in calendar.items() if d < day and r[0]), default=None)
    if prev is None:
        return None
    # Calendar must explicitly cover every intervening civil date; do not skip
    # a missing date as though it were a holiday.
    span = (date.fromisoformat(day) - date.fromisoformat(prev)).days + 1
    return prev if sum(prev <= d <= day for d in calendar) == span else None


def _universe(value):
    if not isinstance(value, dict):
        raise ValueError("Expected universe must be keyed by session")
    out = {}
    for day, tickers in value.items():
        _day(day)
        if not isinstance(tickers, list) or not tickers:
            raise ValueError("Expected tickers must be a nonempty list")
        ts = {_ticker(t) for t in tickers}
        if len(ts) != len(tickers):
            raise ValueError("Duplicate expected ticker")
        out[day] = ts
    return out


def _claim_times(claim):
    phase = claim["source_phase"]
    if not isinstance(phase, str) or phase not in {"UNKNOWN", "INTRADAY", "PROVISIONAL", "FINAL"}:
        raise ValueError("Unsupported source phase")
    times = [None if claim[k] is None else instant(claim[k]) for k in STAMP_FIELDS]
    known = [t for t in times if t is not None]
    if known != sorted(known):
        raise ValueError("Observation timestamps out of order")
    if times[0] is not None and times[0].astimezone(VN).date().isoformat() != claim["session"]:
        raise ValueError("Payload time has wrong local session")
    return times


def _phase(claim, calendar_row):
    if calendar_row is None or not calendar_row[0]:
        return "UNKNOWN_OR_NON_SESSION"
    if calendar_row[1] is None:
        return "UNKNOWN_SESSION_END"
    if claim is None:
        return "UNKNOWN_PAYLOAD_TIME"
    times = _claim_times(claim)
    payload, end, declared = times[0], calendar_row[1], claim["source_phase"]
    if payload is None:
        return "UNKNOWN_PAYLOAD_TIME"
    if payload < end:
        return "CONFLICTING_FINAL_CLAIM" if declared == "FINAL" else "INTRADAY_CANDIDATE"
    if declared == "INTRADAY":
        return "INTRADAY_CANDIDATE"
    if declared == "PROVISIONAL":
        return "PROVISIONAL_CANDIDATE"
    if declared != "FINAL":
        return "UNKNOWN_SOURCE_PHASE"
    if any(t is None for t in times):
        return "UNKNOWN_TIME_CHAIN"
    return "CLOSE_CANDIDATE_UNVERIFIED"


def _coverage(rows, expected):
    present = set(rows)
    invalid = sorted(t for t, r in rows.items() if r[1] is None)
    missing = None if expected is None else sorted(expected - present)
    extra = None if expected is None else sorted(present - expected)
    state = ("UNKNOWN_UNIVERSE" if expected is None else
             "INCOMPLETE_DECLARED" if missing or extra or invalid else "COMPLETE_DECLARED_UNVERIFIED")
    return {"state": state, "observed_count": len(present), "missing": missing,
            "unexpected": extra, "invalid_ohlcv": invalid}


def audit_market_snapshot(manifest_bytes, price_files, calendar_bytes, session):
    """Diagnose exact supplied bytes, one caller-declared venue per manifest.

    No filesystem access, implicit venue mapping, clock, network, or writes.
    An integrity/schema exception yields no eligible result. Missing evidence
    within a valid manifest remains UNKNOWN, never a clean zero.
    """
    manifest_id = sha256(manifest_bytes)
    manifest = json.loads(manifest_bytes.decode("utf-8"), object_pairs_hook=_unique,
                          parse_constant=_bad_constant)
    _exact(manifest, {"schema_version", "venue", "calendar", "files",
                      "universe_by_session", "observation_claims"})
    venue, day = manifest["venue"], _day(session)
    if (type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or not isinstance(venue, str) or venue not in VENUES):
        raise ValueError("Unsupported snapshot version or venue")
    _exact(manifest["calendar"], {"sha256", "byte_count"})
    _bound(calendar_bytes, manifest["calendar"])
    calendar = _calendar(calendar_bytes)
    previous = _previous(calendar, day)
    universe = _universe(manifest["universe_by_session"])

    specs = {}
    if not isinstance(manifest["files"], list):
        raise ValueError("Files must be a list")
    for spec in manifest["files"]:
        _exact(spec, {"path", "month", "sha256", "byte_count"})
        path, month = _path(spec["path"]), spec["month"]
        if not isinstance(month, str):
            raise ValueError("Invalid month")
        _day(month + "-01")
        if path in specs:
            raise ValueError("Duplicate manifest path")
        specs[path] = spec
    if not isinstance(price_files, dict) or set(price_files) != set(specs):
        raise ValueError("Supplied files do not match manifest")
    records = {}
    for path in sorted(specs):
        spec, raw = specs[path], price_files[path]
        _bound(raw, spec)
        for row in _rows(raw, RAW_FIELDS):
            d, ticker = _day(row["date"]), _ticker(row["ticker"])
            if d[:7] != spec["month"]:
                raise ValueError("Raw session outside declared month")
            _text(row["source"])
            key = (venue, ticker, d)
            if key in records:
                raise ValueError("Duplicate or conflicting raw venue/ticker/session")
            try:
                values = _ohlcv({k: row[k] for k in PRICE_FIELDS}, from_csv=True)
            except ValueError:
                values = None
            records[key] = (row, values, path)

    claims = {}
    if not isinstance(manifest["observation_claims"], list):
        raise ValueError("Observation claims must be a list")
    for claim in manifest["observation_claims"]:
        _exact(claim, CLAIM_FIELDS)
        key = (venue, _ticker(claim["ticker"]), _day(claim["session"]))
        path = _path(claim["path"])
        if key in claims or key not in records or records[key][2] != path:
            raise ValueError("Duplicate or unbound observation claim")
        _claim_times(claim)
        claims[key] = claim

    current = {t: r for (v, t, d), r in records.items() if d == day}
    prior = {t: r for (v, t, d), r in records.items() if d == previous}
    current_cov = _coverage(current, universe.get(day))
    prior_cov = None if previous is None else _coverage(prior, universe.get(previous))
    common = sorted(t for t in set(current) & set(prior)
                    if current[t][1] is not None and prior[t][1] is not None)
    identical = [t for t in common if current[t][1] == prior[t][1]]
    close_repeat = [t for t in common if current[t][1]["close"] == prior[t][1]["close"]]
    changed = (None if day not in universe or previous not in universe
               else universe[day] != universe[previous])
    if previous is None:
        comparison = "UNKNOWN_PREVIOUS_SESSION"
    elif not prior:
        comparison = "UNKNOWN_PREVIOUS_DATA"
    elif not current:
        comparison = "UNKNOWN_CURRENT_DATA"
    elif any(c["state"] != "COMPLETE_DECLARED_UNVERIFIED" for c in (current_cov, prior_cov)):
        comparison = "PARTIAL_OR_UNDECLARED_COVERAGE"
    elif not common:
        comparison = "NO_COMPARABLE_VALID_ROWS"
    elif len(identical) == len(common):
        comparison = "ALL_COMMON_OHLCV_IDENTICAL_SUSPECT"
    else:
        comparison = "COMPARED_UNVERIFIED"

    rows = {}
    for t, (row, values, path) in sorted(current.items()):
        claim = claims.get((venue, t, day))
        rows[t] = {
            "path": path, "source": row["source"], "legacy_observed_at": row["observed_at"],
            "ohlcv_valid": values is not None,
            "zero_volume": None if values is None else values["volume"] == 0,
            "flat_ohlc": None if values is None else len({values[k] for k in PRICE_FIELDS[:4]}) == 1,
            "observation_phase": _phase(claim, calendar.get(day)),
            "declared_observation": claim,
        }
    cal = calendar.get(day)
    return {
        "schema_version": 1, "mode": "RETROSPECTIVE_SNAPSHOT_DIAGNOSIS",
        "manifest_sha256": manifest_id, "venue": venue, "session": day,
        "calendar_claim": None if cal is None else {
            "is_session": cal[0], "session_end_at": None if cal[1] is None else cal[1].isoformat(),
            "source_id": cal[2]},
        "previous_declared_session": previous,
        "previous_month_listed": None if previous is None else any(
            s["month"] == previous[:7] for s in specs.values()),
        "comparison_status": comparison, "comparable_tickers": common,
        "identical_ohlcv_count": len(identical) if common else None,
        "identical_ohlcv_tickers": identical if common else None,
        "repeated_close_count": len(close_repeat) if common else None,
        "universe_changed": changed, "row_diagnostics": rows,
        "integrity": "SUPPLIED_BYTES_MATCH_MANIFEST",
        "coverage": {"current": current_cov, "previous": prior_cov},
        "temporal_evidence": "UNKNOWN", "rights": "UNKNOWN", "semantic_review": "NOT_PERFORMED",
        "uses": blocked_uses(), "real_case_authorized": False,
    }
