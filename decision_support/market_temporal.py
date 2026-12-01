"""Q05-B2b: cutoff-bounded revision selection, conditional on a pinned receipt catalog.

Receipts and their timestamps remain claims until an independent custodian and
trusted time source have actually been authenticated. No caller-supplied flag,
hash, Git date or witness name can grant verified PIT or market uses here.
"""
import hashlib
import json
import re

from .facts import instant
from .market_evidence import (
    _bad_constant, _canonical, _digest, _key, _text, _unique, blocked_uses,
    read_revisions, sha256,
)

CATALOG_FIELDS = {"schema_version", "log_id", "receipts"}
RECEIPT_FIELDS = {"receipt_id", "witness_id", "witnessed_at", "receipt_ref",
                  "log_id", "byte_count", "prefix_sha256"}


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value):
        raise ValueError("Invalid log/witness/receipt identifier")
    return value


def _catalog(raw, expected_sha256, log_id):
    _digest(expected_sha256)
    if sha256(raw) != expected_sha256:
        raise ValueError("Receipt catalog pin mismatch")
    catalog = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=_bad_constant)
    if (not isinstance(catalog, dict) or set(catalog) != CATALOG_FIELDS
            or type(catalog["schema_version"]) is not int or catalog["schema_version"] != 1
            or catalog["log_id"] != log_id or not isinstance(catalog["receipts"], list)):
        raise ValueError("Invalid receipt catalog or wrong log")
    seen = set()
    for receipt in catalog["receipts"]:
        if not isinstance(receipt, dict) or set(receipt) != RECEIPT_FIELDS:
            raise ValueError("Exact receipt fields required")
        rid = _identifier(receipt["receipt_id"])
        _identifier(receipt["witness_id"])
        _text(receipt["receipt_ref"])
        instant(receipt["witnessed_at"])
        _digest(receipt["prefix_sha256"])
        if (receipt["log_id"] != log_id or rid in seen
                or type(receipt["byte_count"]) is not int or receipt["byte_count"] < 0):
            raise ValueError("Invalid, duplicate or wrong-log receipt")
        seen.add(rid)
    return catalog["receipts"]


def audit_anchored_revision_as_of(raw, *, log_id, receipt_catalog_bytes,
                                  expected_catalog_sha256, venue, ticker,
                                  session, as_of):
    """Return only a candidate in the largest prefix claimed witnessed by cutoff.

    expected_catalog_sha256 is a separately retained pin, NOT authentication of
    the custodian or clock. The caller must archive the original pin/catalog.
    The result deliberately excludes the full-log hash and later receipts, so a
    valid append or an unreadable suffix after the selected prefix cannot
    change an earlier selection. No eligible receipt means unknown, not proof
    that no revision existed. Every eligible receipt must match; never fall back
    to a shorter receipt after a mismatch. Future receipt metadata must have
    valid schema, but its prefix bytes are not inspected.
    """
    if not isinstance(raw, bytes):
        raise ValueError("Expected original log bytes")
    _identifier(log_id)
    key = _key({"venue": venue, "ticker": ticker, "session": session})
    cutoff = instant(as_of)
    receipts = _catalog(receipt_catalog_bytes, expected_catalog_sha256, log_id)
    eligible = sorted((r for r in receipts if instant(r["witnessed_at"]) <= cutoff),
                      key=lambda r: r["receipt_id"])
    report = {
        "schema_version": 1, "log_id": log_id, "venue": key[0],
        "ticker": key[1], "session": key[2], "as_of": cutoff.isoformat(),
        "status": "NO_ELIGIBLE_PREFIX", "candidate": None, "selected_receipt": None,
        "eligible_receipts_sha256": sha256(_canonical(eligible)),
        "eligible_receipt_count": len(eligible),
        "receipt_catalog_integrity": "SUPPLIED_BYTES_MATCH_PIN",
        "temporal_evidence": "UNKNOWN", "witness_verification": "NOT_PERFORMED",
        "source_verification": "NOT_PERFORMED", "rights": "UNKNOWN",
        "semantic_review": "NOT_PERFORMED", "uses": blocked_uses(),
        "real_case_authorized": False,
    }
    if not eligible:
        return report

    # Hash incrementally, stopping exactly at the largest eligible byte count.
    # Never inspect the suffix; even an invalid future JSON line is irrelevant.
    digest = hashlib.sha256()
    pos = 0
    for receipt in sorted(eligible, key=lambda r: (r["byte_count"], r["receipt_id"])):
        size = receipt["byte_count"]
        if size > len(raw) or (size and raw[size-1:size] != b"\n"):
            raise ValueError("Eligible receipt prefix is truncated or not line-boundary")
        digest.update(raw[pos:size])
        pos = size
        if digest.hexdigest() != receipt["prefix_sha256"]:
            raise ValueError("Eligible receipt prefix hash mismatch")

    selected = min(eligible, key=lambda r: (-r["byte_count"],
                                           instant(r["witnessed_at"]), r["receipt_id"]))
    prefix = raw[:selected["byte_count"]]
    rows = read_revisions(prefix)
    # read_revisions validates monotone recording order. For each receipt,
    # reject an impossible claim that bytes existed before their declared
    # recorded_at. This is a consistency test, not clock authentication.
    last_stamp = {0: None}
    offset = 0
    for line, row in zip(prefix.split(b"\n")[:-1], rows):
        offset += len(line) + 1
        last_stamp[offset] = instant(row["recorded_at"])
    for receipt in eligible:
        size = receipt["byte_count"]
        stamp = last_stamp[size]
        if stamp is not None and stamp > instant(receipt["witnessed_at"]):
            raise ValueError("Receipt time precedes recorded_at within its prefix")

    row = next((r for r in reversed(rows) if _key(r) == key), None)
    report.update(
        selected_receipt=selected,
        candidate=row,
        status=("NO_CANDIDATE_IN_PREFIX" if row is None else
                "ZERO_VOLUME_CANDIDATE_ONLY" if row["ohlcv"]["volume"] == 0 else
                "PREFIX_BOUND_CANDIDATE_ONLY"),
    )
    return report
