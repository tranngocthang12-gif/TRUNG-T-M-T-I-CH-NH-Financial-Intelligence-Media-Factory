"""K5: synthetic window arithmetic over one K3b replay, never PIT authorization.

The pinned context binds missing calendar, phase, unit and action declarations
to a window and revision IDs. It is not independent evidence of those claims.
"""
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
import json
import re

from .facts import instant
from .market_custody import audit_checkpointed_revision_as_of
from .market_evidence import (
    VN, _bad_constant, _digest, _key, _unique, blocked_uses, read_revisions, sha256,
)
from .market_snapshot import _bound, _calendar, _exact, _phase

KIND = "TTC_SYNTHETIC_MARKET_WINDOW_V1"
CONTEXT_FIELDS = {
    "kind", "log_id", "custodian_id", "retained_tip_id", "venue", "ticker",
    "start", "end", "as_of", "basis_observed_at", "calendar",
    "action_coverage", "observation_claims",
}
CLAIM_FIELDS = {
    "revision_id", "known_at", "source_phase", "payload_as_of", "price_unit",
    "price_basis", "volume_unit", "volume_scope", "volume_basis",
}
MAX_CONTEXT_BYTES = 1024 * 1024
MAX_CALENDAR_BYTES = 1024 * 1024
MAX_CLAIMS = 1024


def _rational(value):
    return None if value is None else {"numerator": value.numerator,
                                       "denominator": value.denominator}


def _context(raw, pin):
    _digest(pin)
    if not isinstance(raw, bytes) or len(raw) > MAX_CONTEXT_BYTES or sha256(raw) != pin:
        raise ValueError("Missing, oversized or mismatched window context")
    try:
        ctx = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=_bad_constant)
    except (RecursionError, UnicodeError) as exc:
        raise ValueError("Invalid window context JSON") from exc
    _exact(ctx, CONTEXT_FIELDS)
    if ctx["kind"] != KIND:
        raise ValueError("Synthetic window context required")
    venue, ticker, start = _key({"venue": ctx["venue"], "ticker": ctx["ticker"],
                                "session": ctx["start"]})
    _, _, end = _key({"venue": venue, "ticker": ticker, "session": ctx["end"]})
    if not re.fullmatch(r"SYNTH[A-Z0-9]{1,11}", ticker):
        raise ValueError("Synthetic ticker namespace required")
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if b < a or (b - a).days > 366:
        raise ValueError("Invalid or oversized window")
    cutoff, basis = instant(ctx["as_of"]), instant(ctx["basis_observed_at"])
    if basis > cutoff:
        raise ValueError("Window basis declared observed after cutoff")
    _exact(ctx["calendar"], {"sha256", "byte_count"})
    if ctx["action_coverage"] not in ("NONE_DECLARED", "EVENT_DECLARED", "UNKNOWN"):
        raise ValueError("Invalid action coverage claim")
    items = ctx["observation_claims"]
    if not isinstance(items, list) or len(items) > MAX_CLAIMS:
        raise ValueError("Invalid observation claims list")
    claims = {}
    for item in items:
        _exact(item, CLAIM_FIELDS)
        rid = item["revision_id"]
        _digest(rid)
        if rid in claims or instant(item["known_at"]) > basis:
            raise ValueError("Duplicate or late observation claim")
        if item["source_phase"] not in ("FINAL", "INTRADAY", "PROVISIONAL", "UNKNOWN"):
            raise ValueError("Invalid phase claim")
        if item["payload_as_of"] is not None:
            instant(item["payload_as_of"])
        for field in ("price_unit", "price_basis", "volume_unit", "volume_scope", "volume_basis"):
            if not isinstance(item[field], str) or not item[field]:
                raise ValueError("Invalid price/volume basis claim")
        claims[rid] = item
    days = [(a + timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]
    return ctx, cutoff, days, claims


def audit_checkpointed_window(raw, *, context_bytes, expected_context_sha256,
                              calendar_bytes, checkpoint_journal_bytes, catalog_versions):
    """Candidate-only arithmetic from original bytes, never caller-supplied results.

    One checkpoint replay selects the shared prefix for all sessions. Reparse
    only that prefix with the existing revision parser; do not read suffixes.
    All times, mappings and absence-of-actions claims remain unverified.
    """
    ctx, cutoff, days, claims = _context(context_bytes, expected_context_sha256)
    if not isinstance(calendar_bytes, bytes) or len(calendar_bytes) > MAX_CALENDAR_BYTES:
        raise ValueError("Invalid or oversized calendar")
    _bound(calendar_bytes, ctx["calendar"])
    calendar = _calendar(calendar_bytes)
    if set(calendar) - set(days):
        raise ValueError("Calendar outside declared window")
    venue, ticker, start, end = (ctx[k] for k in ("venue", "ticker", "start", "end"))
    replay = audit_checkpointed_revision_as_of(
        raw, log_id=ctx["log_id"], custodian_id=ctx["custodian_id"],
        retained_tip_id=ctx["retained_tip_id"], checkpoint_journal_bytes=checkpoint_journal_bytes,
        catalog_versions=catalog_versions, venue=venue, ticker=ticker, session=start,
        as_of=ctx["as_of"],
    )
    if type(replay.get("schema_version")) is not int or replay["schema_version"] != 2:
        raise ValueError("Unsupported custody report schema")
    receipt = None if replay["candidate_report"] is None else replay["candidate_report"]["selected_receipt"]
    rows = {}
    if receipt is not None:
        prefix = raw[:receipt["byte_count"]]
        for row in read_revisions(prefix):
            v, t, d = _key(row)
            if v == venue and t == ticker and start <= d <= end:
                if not (row["source_id"].startswith("SYNTHETIC_")
                        and row["source_locator"].startswith("synthetic:")):
                    raise ValueError("Non-synthetic provenance in target window")
                rows[d] = row  # Latest retained revision, including zero-volume corrections.
    sessions = [d for d in days if d in calendar and calendar[d][0]]
    missing = [d for d in days if d not in calendar]
    reasons = {}
    for d in days:
        common, price, volume = [], [], []
        cal, row = calendar.get(d), rows.get(d)
        if date.fromisoformat(d) > cutoff.astimezone(VN).date():
            common.append("DATE_AFTER_CUTOFF")
        if cal is None:
            common.append("CALENDAR_UNKNOWN")
        elif not cal[0]:
            if row is not None:
                common.append("ROW_ON_DECLARED_CLOSED_DATE")
        else:
            if cal[1] is None:
                common.append("UNKNOWN_SESSION_END")
            elif cal[1] > cutoff:
                common.append("SESSION_NOT_ENDED")
            if row is None:
                common.append("MISSING_OBSERVATION")
            else:
                if cal[1] != instant(row["session_end_at"]):
                    common.append("SESSION_END_MISMATCH")
                if row["ohlcv"]["volume"] == 0:
                    common.append("ZERO_VOLUME_UNRESOLVED")
                claim = claims.get(row["revision_id"])
                if claim is None:
                    common.append("MISSING_REVISION_CLAIM")
                else:
                    if instant(claim["known_at"]) < instant(row["recorded_at"]):
                        common.append("CLAIM_PRECEDES_REVISION")
                    try:
                        phase = _phase({"session": d, "source_phase": claim["source_phase"],
                                        "payload_as_of": claim["payload_as_of"],
                                        **{k: row[k] for k in ("source_available_at", "received_at", "recorded_at")}}, cal)
                    except ValueError:
                        # G10 (#161 L-09): a timestamp conflict blocks THIS date with a reason, not the whole call.
                        phase = "TIMESTAMP_CONFLICT"
                    if phase != "CLOSE_CANDIDATE_UNVERIFIED":
                        common.append(phase)
                    if claim["price_unit"] != "VND_PER_SHARE":
                        price.append("PRICE_UNIT_MISMATCH")
                    if claim["price_basis"] != "RAW_UNADJUSTED":
                        price.append("PRICE_BASIS_MISMATCH")
                    if claim["volume_unit"] != "SHARES":
                        volume.append("VOLUME_UNIT_MISMATCH")
                    if claim["volume_scope"] != "NORMAL_MATCHED":
                        volume.append("VOLUME_SCOPE_MISMATCH")
                    if claim["volume_basis"] != "AS_TRADED":
                        volume.append("VOLUME_BASIS_MISMATCH")
        if common or price or volume:
            reasons[d] = {"shared": common, "price": price, "volume": volume}

    # The existing reference deliberately couples both dimensions unless their
    # source validity can be separated. Retain that conservative policy here.
    full = bool(sessions) and not reasons
    ratio = None
    if start != end and start in sessions and end in sessions and start not in reasons and end not in reasons:
        ratio = Fraction(str(rows[end]["ohlcv"]["close"])) / Fraction(str(rows[start]["ohlcv"]["close"])) - 1
    # G12 (#161 L-09): a selected late-claim receipt is not time evidence for the window;
    # withhold the conditional quantities (raw diagnostics and declared completeness stay separate).
    conditional_blocked_by = (["SELECTED_RECEIPT_LATE_CLAIM"] if receipt is not None
                              and receipt["receipt_id"] in replay["late_claim_receipt_ids"] else [])
    comparable = full and ctx["action_coverage"] == "NONE_DECLARED" and not conditional_blocked_by
    # G11 (#161 L-09): count shares in the validation domain of _ohlcv (Decimal(str(v))), never int(float).
    adv = (Fraction(sum(int(Decimal(str(rows[d]["ohlcv"]["volume"]))) for d in sessions), len(sessions))
           if comparable else None)
    return {
        "schema_version": 1, "mode": "SYNTHETIC_CHECKPOINTED_WINDOW_ONLY",
        "ticker": ticker, "venue": venue, "start": start, "end": end, "as_of": cutoff.isoformat(),
        "context_sha256": expected_context_sha256, "calendar_sha256": ctx["calendar"]["sha256"],
        "basis_observed_at": instant(ctx["basis_observed_at"]).isoformat(),
        "retained_tip_id": ctx["retained_tip_id"],
        "selected_checkpoint_id": None if replay["selected_checkpoint"] is None else replay["selected_checkpoint"]["checkpoint_id"],
        # Query-time pin metadata may contain declared times after cutoff.
        # Never treat the span as PIT observations or inputs to arithmetic.
        "selected_receipt": receipt, "declared_checkpoint_span": replay["declared_checkpoint_span"],
        "checkpoint_integrity": replay["checkpoint_integrity"],
        "checkpoint_time_evidence": replay["checkpoint_time_evidence"],
        "custodian_verification": replay["custodian_verification"],
        "genesis_late_claim_assessment": replay["genesis_late_claim_assessment"],
        "late_claim_receipt_ids": replay["late_claim_receipt_ids"],
        "selected_receipt_first_checkpoint": replay["selected_receipt_first_checkpoint"],
        "selected_revision_ids": {d: row["revision_id"] for d, row in sorted(rows.items())},
        "calendar_missing_dates": missing, "declared_session_count": None if missing else len(sessions),
        "observations_present_on_declared_sessions": sum(d in rows for d in sessions),
        "blocking_by_date": reasons, "dependency_policy": "SHARED_SOURCE_CONSERVATIVE",
        "raw_close_endpoint_ratio_minus_one": _rational(ratio), "complete_declared_window": full,
        "action_coverage_claim": ctx["action_coverage"], "conditional_blocked_by": conditional_blocked_by,
        "conditional_comparable_close_ratio": _rational(ratio if comparable else None),
        "conditional_adv_shares": _rational(adv), "actual_turnover": None,
        "total_return": None, "realized_return": None, "temporal_evidence": "UNKNOWN",
        "rights": "UNKNOWN", "source_verification": "NOT_PERFORMED", "semantic_review": "NOT_PERFORMED",
        "uses": blocked_uses(), "real_case_authorized": False,
    }
