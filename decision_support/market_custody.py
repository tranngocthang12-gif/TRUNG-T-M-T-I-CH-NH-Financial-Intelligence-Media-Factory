"""K3b-1: replay against an externally retained catalog-checkpoint tip.

A checkpoint commits to the whole receipt catalog, not merely a revision-log
prefix. The pin, custodian and observation clock still require independent
authentication (K3b-2). This module is read-only and never grants PIT uses.
"""
import json

from .facts import instant
from .market_evidence import _bad_constant, _canonical, _digest, _key, _text, _unique, blocked_uses, sha256
from .market_temporal import _catalog, _identifier, audit_anchored_revision_as_of

CHECKPOINT_KIND = "TTC_CATALOG_CHECKPOINT_V1"
CHECKPOINT_FIELDS = {"kind", "log_id", "custodian_id", "observed_at",
                     "catalog_sha256", "parent_id", "evidence_ref"}
# Explicit resource bounds for the candidate replay API, not data eligibility.
MAX_CHECKPOINTS = 4096
MAX_CHECKPOINT_LINE_BYTES = 16384
MAX_CATALOG_BYTES = 8 * 1024 * 1024
MAX_TOTAL_CATALOG_BYTES = 64 * 1024 * 1024


def seal_catalog_checkpoint(body):
    """Content address for a claim; NOT a signature or trusted timestamp."""
    if not isinstance(body, dict) or set(body) != CHECKPOINT_FIELDS or body["kind"] != CHECKPOINT_KIND:
        raise ValueError("Exact checkpoint fields and domain required")
    _identifier(body["log_id"])
    _identifier(body["custodian_id"])
    _text(body["evidence_ref"])
    instant(body["observed_at"])
    _digest(body["catalog_sha256"])
    if body["parent_id"] is not None:
        _digest(body["parent_id"])
    return dict(body, checkpoint_id=sha256(_canonical(body)))


def _chain(raw, tip, log_id, custodian_id):
    """Validate from genesis through the externally supplied tip; ignore suffix."""
    if not isinstance(raw, bytes):
        raise ValueError("Expected original checkpoint journal bytes")
    _digest(tip)
    _identifier(log_id)
    _identifier(custodian_id)
    chain, parent, previous, pos = [], None, None, 0
    while pos < len(raw):
        if len(chain) >= MAX_CHECKPOINTS:
            raise ValueError("Checkpoint count limit exceeded")
        end = raw.find(b"\n", pos, pos + MAX_CHECKPOINT_LINE_BYTES + 1)
        if end < 0:
            raise ValueError("Incomplete or oversized checkpoint line before retained tip")
        try:
            row = json.loads(raw[pos:end].decode("utf-8"), object_pairs_hook=_unique,
                             parse_constant=_bad_constant)
        except (RecursionError, UnicodeError) as exc:
            raise ValueError("Invalid checkpoint JSON") from exc
        if not isinstance(row, dict) or set(row) != CHECKPOINT_FIELDS | {"checkpoint_id"}:
            raise ValueError("Exact checkpoint fields required")
        body = {k: v for k, v in row.items() if k != "checkpoint_id"}
        stamp = instant(body["observed_at"])
        if (row != seal_catalog_checkpoint(body) or body["log_id"] != log_id
                or body["custodian_id"] != custodian_id or body["parent_id"] != parent
                or (previous is not None and stamp <= previous)):
            raise ValueError("Checkpoint hash, identity, parent or time conflict")
        chain.append(row)
        parent, previous, pos = row["checkpoint_id"], stamp, end + 1
        if parent == tip:
            return chain
    raise ValueError("Retained checkpoint tip missing (possible rollback or wrong journal)")


def _declared_checkpoint_span(chain, eligible, cutoff):
    """Describe only the retained chain's claimed observation times.

    A cutoff within this span does NOT establish a complete or fresh feed.
    Do not consult journal suffixes, future catalog bytes or a local clock.
    """
    first_at = instant(chain[0]["observed_at"])
    tip_at = instant(chain[-1]["observed_at"])
    next_cp = chain[len(eligible)] if len(eligible) < len(chain) else None
    if cutoff < first_at:
        status = "CUTOFF_BEFORE_RETAINED_GENESIS"
    elif cutoff > tip_at:
        status = "CUTOFF_AFTER_RETAINED_TIP"
    elif cutoff == instant(eligible[-1]["observed_at"]):
        status = "CUTOFF_AT_RETAINED_CHECKPOINT"
    else:
        status = "CUTOFF_BETWEEN_RETAINED_CHECKPOINTS"
    return {
        "basis": "DECLARED_OBSERVED_AT",
        "status": status,
        "first_retained_checkpoint_observed_at": first_at.isoformat(),
        "retained_tip_observed_at": tip_at.isoformat(),
        "next_retained_checkpoint_observed_at": (
            None if next_cp is None else instant(next_cp["observed_at"]).isoformat()
        ),
        "coverage_evidence": "UNKNOWN",
    }


def audit_checkpointed_revision_as_of(raw, *, log_id, custodian_id,
                                     checkpoint_journal_bytes, retained_tip_id,
                                     catalog_versions, venue, ticker, session, as_of):
    """Select only the catalog observed by a checkpoint no later than cutoff.

    The independently retained tip is mandatory; never derive it from the
    supplied journal. Validate all eligible versions as an append-only receipt
    sequence. Later catalog versions cannot make a newly inserted receipt
    usable at an earlier cutoff, even when its declared witnessed_at is earlier.
    A missing tip or inconsistent eligible version fails closed, not fallback.

    Authentication, freshness, completeness and independence of the retained
    tip/clock/custodian are NOT established here. An attacker controlling the
    pin and clock can still fabricate history. The result is a diagnostic
    candidate only, and the external provider evidence must be kept separately.
    Schema 2 adds a declared checkpoint span and the genesis late-claim
    limitation; it does not change candidate selection or authenticate time.
    """
    if not isinstance(raw, bytes) or not isinstance(catalog_versions, dict):
        raise ValueError("Expected original log bytes and catalog-version mapping")
    key = _key({"venue": venue, "ticker": ticker, "session": session})
    cutoff = instant(as_of)
    chain = _chain(checkpoint_journal_bytes, retained_tip_id, log_id, custodian_id)
    eligible = [cp for cp in chain if instant(cp["observed_at"]) <= cutoff]
    result = {
        "schema_version": 2, "log_id": log_id, "venue": key[0],
        "ticker": key[1], "session": key[2], "as_of": cutoff.isoformat(),
        "status": "NO_CHECKPOINT_BY_CUTOFF", "selected_checkpoint": None,
        "retained_tip_id": retained_tip_id, "eligible_checkpoint_count": len(eligible),
        "checkpoint_integrity": "CHAIN_MATCHES_SUPPLIED_TIP",
        "declared_checkpoint_span": _declared_checkpoint_span(chain, eligible, cutoff),
        "genesis_late_claim_assessment": "NOT_INSPECTED",
        "genesis_receipt_count": None,
        "custodian_verification": "NOT_PERFORMED",
        "checkpoint_time_evidence": "UNKNOWN", "temporal_evidence": "UNKNOWN",
        "source_verification": "NOT_PERFORMED", "rights": "UNKNOWN",
        "semantic_review": "NOT_PERFORMED", "uses": blocked_uses(),
        "real_case_authorized": False, "candidate_report": None,
        "late_claim_receipt_ids": [], "selected_receipt_first_checkpoint": None,
    }
    if not eligible:
        return result
    prior, previous_stamp, first_seen, late = [], None, {}, []
    total_bytes = 0
    for cp in eligible:
        version = cp["catalog_sha256"]
        blob = catalog_versions.get(version)
        if not isinstance(blob, bytes) or len(blob) > MAX_CATALOG_BYTES:
            raise ValueError("Missing or oversized eligible catalog version")
        total_bytes += len(blob)
        if total_bytes > MAX_TOTAL_CATALOG_BYTES:
            raise ValueError("Eligible catalog replay byte budget exceeded")
        try:
            receipts = _catalog(blob, version, log_id)
        except (RecursionError, UnicodeError) as exc:
            raise ValueError("Invalid eligible catalog JSON") from exc
        if receipts[:len(prior)] != prior:
            raise ValueError("Catalog removed, rewrote or reordered retained receipts")
        stamp = instant(cp["observed_at"])
        if previous_stamp is None:
            # No predecessor exists against which to flag genesis receipts.
            result["genesis_late_claim_assessment"] = "NO_PRIOR_CHECKPOINT"
            result["genesis_receipt_count"] = len(receipts)
        for receipt in receipts[len(prior):]:
            declared = instant(receipt["witnessed_at"])
            if declared > stamp:
                raise ValueError("Receipt claims witness time after catalog observation")
            rid = receipt["receipt_id"]
            first_seen[rid] = cp["checkpoint_id"]
            if previous_stamp is not None and declared < previous_stamp:
                late.append(rid)  # Delayed delivery OR backdating; not proof of either.
        prior, previous_stamp = receipts, stamp

    selected = eligible[-1]
    version = selected["catalog_sha256"]
    try:
        candidate = audit_anchored_revision_as_of(
            raw, log_id=log_id, receipt_catalog_bytes=catalog_versions[version],
            expected_catalog_sha256=version, venue=venue, ticker=ticker,
            session=session, as_of=as_of,
        )
    except (RecursionError, UnicodeError) as exc:
        raise ValueError("Invalid eligible revision JSON") from exc
    receipt = candidate["selected_receipt"]
    result.update(
        status="CHECKPOINT_BOUND_CANDIDATE_ONLY", selected_checkpoint=selected,
        candidate_report=candidate, late_claim_receipt_ids=late,
        selected_receipt_first_checkpoint=None if receipt is None else first_seen[receipt["receipt_id"]],
    )
    return result
