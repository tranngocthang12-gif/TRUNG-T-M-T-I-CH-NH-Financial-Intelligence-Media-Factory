"""Q05-A: read-only market evidence diagnostics and unverified revision candidates.

A valid shape, hash, or positive volume is not proof of a trade. No source is
promoted to decision-grade here; no network, ledger, raw-store write or order.
"""
from copy import deepcopy
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import re
from zoneinfo import ZoneInfo

from .facts import instant, number

PRICE_FIELDS = ("open", "high", "low", "close", "volume")
RAW_FIELDS = ("date", "ticker", *PRICE_FIELDS, "observed_at", "source")
CALENDAR_FIELDS = ("date", "is_session", "source_id")
REVISION_FIELDS = frozenset({
    "venue", "ticker", "session", "session_end_at", "source_available_at",
    "received_at", "recorded_at", "source_id", "source_locator", "source_sha256",
    "rights_ref", "reason", "parent_id", "ohlcv",
})
VENUES = frozenset({"HOSE", "HNX", "UPCOM"})
VN = ZoneInfo("Asia/Ho_Chi_Minh")


def sha256(raw):
    if not isinstance(raw, bytes):
        raise ValueError("Expected original bytes")
    return hashlib.sha256(raw).hexdigest()


def _day(value):
    if not isinstance(value, str):
        raise ValueError("Session date must be YYYY-MM-DD")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Session date must be YYYY-MM-DD")
    return value


def _ticker(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z0-9]{1,16}", value):
        raise ValueError("Invalid ticker")
    return value


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing provenance text")
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("SHA-256 must be lowercase hexadecimal")
    return value


def _rows(raw, fields):
    sha256(raw)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if reader.fieldnames is None or len(reader.fieldnames) != len(fields) or set(reader.fieldnames) != set(fields):
        raise ValueError("CSV schema mismatch")
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError("Malformed CSV row")
        yield row


def _ohlcv(values, *, from_csv=False):
    if not isinstance(values, dict) or set(values) != set(PRICE_FIELDS):
        raise ValueError("Exact OHLCV fields required")
    try:
        if from_csv:
            p = {k: Decimal(values[k]) for k in PRICE_FIELDS}
        else:
            for k in PRICE_FIELDS:
                number(values[k], k)
            p = {k: Decimal(str(values[k])) for k in PRICE_FIELDS}
        if not all(v.is_finite() for v in p.values()):
            raise ValueError("Nonfinite OHLCV")
        if any(p[k] <= 0 for k in PRICE_FIELDS[:4]):
            raise ValueError("Nonpositive price")
        if not p["low"] <= min(p["open"], p["close"]) <= max(p["open"], p["close"]) <= p["high"]:
            raise ValueError("Inconsistent OHLC range")
        if p["volume"] < 0 or p["volume"] != p["volume"].to_integral_value():
            raise ValueError("Volume must be nonnegative whole shares")
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError("Invalid OHLCV number") from exc
    return p


def blocked_uses():
    """Separate diagnosis/reference from execution, returns and PIT decisions."""
    return {"raw_diagnosis": "DIAGNOSTIC_ONLY", "valuation_reference": "REVIEW_REQUIRED",
            "trade_price": "BLOCKED", "traded_volume": "BLOCKED",
            "realized_return": "BLOCKED", "pit_decision": "BLOCKED"}


def audit_legacy_session(price_bytes, calendar_bytes, session, *, expected_tickers=None):
    """Retrospective inspection of raw files, NOT a historical as-of reconstruction.

    Calendar labels are claims from the supplied file, not verified venue truth.
    Missing/zero-volume rows never become fabricated prices or zero returns.
    """
    day = _day(session)
    calendar = {}
    for row in _rows(calendar_bytes, CALENDAR_FIELDS):
        d = _day(row["date"])
        if d in calendar or row["is_session"] not in {"0", "1"}:
            raise ValueError("Invalid/duplicate calendar row")
        calendar[d] = (row["is_session"] == "1", _text(row["source_id"]))
    previous = max((d for d, (is_open, _) in calendar.items() if d < day and is_open), default=None)
    claim = calendar.get(day)
    all_keys, records = set(), {}
    for row in _rows(price_bytes, RAW_FIELDS):
        key = (_day(row["date"]), _ticker(row["ticker"]))
        if key in all_keys:
            raise ValueError("Duplicate raw date/ticker")
        all_keys.add(key)
        if key[0] in (day, previous):
            try:
                records[key] = _ohlcv({k: row[k] for k in PRICE_FIELDS}, from_csv=True)
            except ValueError:
                records[key] = None

    day_rows = {t: p for (d, t), p in records.items() if d == day}
    present = set(day_rows)
    expected = None
    if expected_tickers is not None:
        if not isinstance(expected_tickers, (list, tuple)):
            raise ValueError("Expected tickers must be an explicit list")
        expected = {_ticker(t) for t in expected_tickers}
        if not expected or len(expected) != len(expected_tickers):
            raise ValueError("Expected universe must be nonempty and unique")
    missing = None if expected is None else sorted(expected - present)
    unexpected = None if expected is None else sorted(present - expected)
    invalid = sorted(t for t, p in day_rows.items() if p is None)
    zero = sorted(t for t, p in day_rows.items() if p is not None and p["volume"] == 0)
    flat = sorted(t for t, p in day_rows.items() if p is not None and len({p[k] for k in PRICE_FIELDS[:4]}) == 1)
    repeated = sorted(t for t, p in day_rows.items()
                      if p is not None and records.get((previous, t)) is not None
                      and p["close"] == records[(previous, t)]["close"])
    if claim is None:
        status = "CALENDAR_UNKNOWN"
    elif not claim[0]:
        status = "NON_SESSION_WITH_ROWS" if present else "NON_SESSION"
    elif not present:
        status = "MISSING_SESSION"
    elif len(zero) == len(present):
        status = "SUSPECT_ALL_OBSERVED_ZERO_VOLUME"
    elif invalid or zero or missing or unexpected:
        status = "PARTIAL_OR_INVALID_OBSERVATIONS"
    else:
        status = "OBSERVATIONS_PRESENT_UNVERIFIED"
    rows = {}
    for ticker in sorted(present | (expected or set())):
        if ticker not in present:
            kind = "MISSING"
        elif ticker in invalid:
            kind = "INVALID_OHLCV"
        elif status == "SUSPECT_ALL_OBSERVED_ZERO_VOLUME":
            kind = "UNCONFIRMED_SESSION"
        elif ticker in zero:
            kind = "ZERO_VOLUME_NOT_TRADE"
        elif claim is None or not claim[0]:
            kind = "CALENDAR_UNCONFIRMED"
        else:
            kind = "POSITIVE_VOLUME_UNVERIFIED"
        rows[ticker] = kind
    return {
        "schema_version": 1, "session": day, "mode": "RETROSPECTIVE_RAW_DIAGNOSIS",
        "price_sha256": sha256(price_bytes), "calendar_sha256": sha256(calendar_bytes),
        "calendar_claim": None if claim is None else {"is_session": claim[0], "source_id": claim[1]},
        "previous_declared_session": previous, "status": status,
        "observed_count": len(present), "zero_volume_count": len(zero), "flat_ohlc_count": len(flat),
        "repeated_close_count": len(repeated), "invalid_tickers": invalid,
        "zero_volume_tickers": zero, "repeated_close_tickers": repeated,
        "missing_tickers": missing, "unexpected_tickers": unexpected,
        "universe_basis": "UNKNOWN" if expected is None else "CALLER_DECLARED_NOT_VERIFIED",
        "row_status": rows, "uses": blocked_uses(),
        "limitations": ["Calendar/coverage/source not independently verified",
                        "Legacy observed_at lacks explicit timezone; no PIT availability claimed",
                        "Zero volume alone does not prove suspension or market holiday"],
    }


def _key(body):
    if not isinstance(body["venue"], str) or body["venue"] not in VENUES:
        raise ValueError("Unsupported venue")
    return (body["venue"], _ticker(body["ticker"]), _day(body["session"]))


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def seal_revision(body):
    """Return a content-addressed candidate. The evidence/rights refs are declarations."""
    if not isinstance(body, dict) or set(body) != REVISION_FIELDS:
        raise ValueError("Exact revision fields required")
    _key(body)
    for k in ("source_id", "source_locator", "rights_ref", "reason"):
        _text(body[k])
    _digest(body["source_sha256"])
    if body["parent_id"] is not None:
        _digest(body["parent_id"])
    end, available, received, recorded = (instant(body[k]) for k in
        ("session_end_at", "source_available_at", "received_at", "recorded_at"))
    if end.astimezone(VN).date().isoformat() != body["session"] or not end <= available <= received <= recorded:
        raise ValueError("Revision timestamps out of order or wrong local session")
    _ohlcv(body["ohlcv"])
    return dict(deepcopy(body), revision_id=sha256(_canonical(body)))


def _unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("Duplicate JSON key")
        obj[k] = v
    return obj


def _bad_constant(_):
    raise ValueError("Non-standard JSON number")


def read_revisions(raw, *, sealed_prefix=None):
    """Validate JSONL and linear per-key ancestry; never modify storage.

    sealed_prefix=(byte_count, SHA-256) comes from an earlier independently
    kept snapshot. Without that anchor this checks internal consistency only.
    Even with an anchor, dates and source rights still need external evidence.
    """
    sha256(raw)
    if raw and not raw.endswith(b"\n"):
        raise ValueError("Incomplete revision log line")
    if sealed_prefix is not None:
        if not isinstance(sealed_prefix, tuple) or len(sealed_prefix) != 2:
            raise ValueError("Prefix seal requires size and hash")
        size, digest = sealed_prefix
        _digest(digest)
        if type(size) is not int or not 0 <= size <= len(raw) or (size and raw[size - 1:size] != b"\n"):
            raise ValueError("Invalid sealed prefix size")
        if sha256(raw[:size]) != digest:
            raise ValueError("Sealed prefix mismatch")
    result, last, seen = [], {}, set()
    latest_time = None
    for line in raw.split(b"\n")[:-1]:
        row = json.loads(line.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_bad_constant)
        if not isinstance(row, dict) or set(row) != REVISION_FIELDS | {"revision_id"}:
            raise ValueError("Exact revision fields required")
        body = {k: v for k, v in row.items() if k != "revision_id"}
        sealed = seal_revision(body)
        if row["revision_id"] != sealed["revision_id"]:
            raise ValueError("Revision content hash mismatch")
        key, stamp = _key(body), instant(body["recorded_at"])
        parent = last.get(key)
        if row["revision_id"] in seen or body["parent_id"] != (parent["revision_id"] if parent else None):
            raise ValueError("Duplicate revision or broken parent chain")
        if (latest_time is not None and stamp < latest_time) or (parent and stamp <= instant(parent["recorded_at"])):
            raise ValueError("Revision recording order is not monotone")
        last[key] = row
        seen.add(row["revision_id"])
        latest_time = stamp
        result.append(row)
    return result


def revision_as_of(raw, *, venue, ticker, session, as_of, sealed_prefix=None):
    """Latest recorded candidate known by cutoff, not a verified trading fact.

    Select the latest candidate even if its volume is zero. Do not resurrect an
    earlier positive-volume version when a later correction says otherwise.
    """
    key = _key({"venue": venue, "ticker": ticker, "session": session})
    cutoff = instant(as_of)
    known = [r for r in read_revisions(raw, sealed_prefix=sealed_prefix)
             if _key(r) == key and instant(r["recorded_at"]) <= cutoff]
    row = known[-1] if known else None
    status = ("NO_KNOWN_REVISION" if row is None else
              "ZERO_VOLUME_NOT_TRADE" if row["ohlcv"]["volume"] == 0 else
              "POSITIVE_VOLUME_UNVERIFIED")
    return {"schema_version": 1, "status": status, "candidate": row, "as_of": cutoff.isoformat(),
            "log_sha256": sha256(raw), "prefix_checked": sealed_prefix is not None,
            "uses": blocked_uses(), "source_verification": "NOT_PERFORMED"}
