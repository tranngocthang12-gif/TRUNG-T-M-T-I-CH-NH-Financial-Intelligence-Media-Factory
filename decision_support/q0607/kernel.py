"""G2: ONE semantic resolution kernel for every reading of a fact.

FactStore.resolve, the desk lookup, confuser alternatives, derived inputs and falsifier
evaluation all call `resolve_observations`. There is no second subset of the restatement logic.

An observation is any object exposing: oid, value_base(), econ_key(), dim, currency, relation,
relates_to (oid of the earlier observation or None), authority, available_at, recorded_at.
V3 (R1): `target_of` must come from the SAME semantic context as `obs` (view.SemanticContext);
a related target whose economic key differs from the observation's is refused (hard reason).
`backed(obs)` says whether a claimed authority above UNKNOWN is attested by an as-of
registry (G1); an unbacked higher claim can never supersede anything.

ADR-0056 (Q06_TIME_US_1): `_ts` is the ONE pure reader of an instant for every Q06 path and
`facts_v2.ts` delegates to it. The SOURCE TEXT is checked before any conversion: ASCII digits,
`YYYY-MM-DDThh:mm:ss`, an optional fraction of 1-9 digits whose digits after the sixth are all 0,
then `Z` or `+HH:MM` / `-HH:MM` (never `-00:00`). Nothing is rounded, truncated, defaulted or read
as a float. A refusal is a ValueError whose class is machine readable (attribute `code`, also the
first word of the message), decided in this order: FORMAT, PRECISION, UTC_RANGE.
`resolve_observations` reads both instants of every observation, and of every related target that
`target_of` returns, before it orders or branches.
ADR-0057: a closed REPEAT chain cannot supply a head, but its value can still contradict one.
"""
from datetime import date, datetime, timedelta, timezone
import re

AUTHORITY_RANK = {"UNKNOWN": 0, "VENDOR": 1, "EXCHANGE": 2, "ISSUER": 3}

_INSTANT = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})"
                      r"(?:\.([0-9]{1,9}))?(?:Z|([+-])([0-9]{2}):([0-9]{2}))")
_UTC_MIN = datetime(1, 1, 1, tzinfo=timezone.utc)
_UTC_SPAN = datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=timezone.utc) - _UTC_MIN
_NO_SPAN = timedelta(0)


def _refusal(code, detail):
    """A ValueError whose class is machine readable: attribute `code` and first word of the message."""
    exc = ValueError(f"{code}: {detail}")
    exc.code = code
    return exc


def _named(exc, path):
    """The same refusal with the field path in its reason (the source text is never printed)."""
    return _refusal(exc.code, f"{path}: {str(exc)[len(exc.code) + 2:]}")


def _ts(value):
    """The instant written in `value` as a timezone-aware UTC datetime, exact to the microsecond."""
    if not isinstance(value, str):
        raise _refusal("FORMAT", "an instant is a string that names its zone")
    m = _INSTANT.fullmatch(value)
    if m is None:
        raise _refusal("FORMAT", "expected YYYY-MM-DDThh:mm:ss, an optional fraction of 1-9 digits, then Z or +HH:MM / -HH:MM")
    year, month, day, hour, minute, second, fraction, sign, off_h, off_m = m.groups()
    # ADR-0056 section 2.2: the remainder is checked on the source text BEFORE any datetime or span is built from it.
    # Until then the calendar day is tested with `date`, the time of day and the zone offset as plain integers.
    try:
        date(int(year), int(month), int(day))
    except ValueError:
        raise _refusal("FORMAT", "not a calendar date with a time of day up to 23:59:59") from None
    if int(hour) > 23 or int(minute) > 59 or int(second) > 59:
        raise _refusal("FORMAT", "not a calendar date with a time of day up to 23:59:59")
    if sign is not None and (int(off_h) > 23 or int(off_m) > 59 or (sign, off_h, off_m) == ("-", "00", "00")):
        raise _refusal("FORMAT", "the zone offset is +HH:MM or -HH:MM up to 23:59, and -00:00 is not accepted")
    if fraction is not None and fraction[6:].strip("0"):
        raise _refusal("PRECISION", "fraction digits after the sixth must all be 0 (microsecond domain)")
    # Conversion starts only here: the fraction padded to six digits is the microseconds, any later digit is a checked 0.
    local = datetime(int(year), int(month), int(day), int(hour), int(minute), int(second),
                     int((fraction or "0").ljust(6, "0")[:6]), tzinfo=timezone.utc)
    offset = _NO_SPAN
    if sign is not None:
        offset = timedelta(hours=int(off_h), minutes=int(off_m))
        if sign == "-":
            offset = -offset
    span = local - _UTC_MIN - offset
    if span < _NO_SPAN or span > _UTC_SPAN:
        raise _refusal("UTC_RANGE", "the instant in UTC is outside the years 0001-9999")
    return _UTC_MIN + span


def _ts_of(path, value):
    """`_ts(value)` for a named field: a refusal keeps its class and names the field path."""
    try:
        return _ts(value)
    except ValueError as exc:
        raise _named(exc, path) from None


def _instants(o, role):
    """(available_at, recorded_at) of one observation or related target, both read by `_ts`."""
    read = []
    for name in ("available_at", "recorded_at"):
        value = getattr(o, name)
        try:
            read.append(_ts(value))
        except ValueError as exc:
            raise _named(exc, f"{role} {str(o.oid)[:12]}.{name}") from None
    return tuple(read)


def _repeat_cycles(support):
    """Yield each closed suffix once. Only matched repeats in this frame have outgoing edges."""
    done = set()
    for node in support:
        if node in done:
            continue
        path = {}
        while node in support and node not in done and node not in path:
            path[node] = len(path)
            node = support[node].oid
        if node in path:
            yield tuple(path)[path[node]:]
        done.update(path)


def resolve_observations(obs, *, backed, target_of):
    """obs: observations of ONE economic fact as known at the cut.
    target_of(oid) -> the current reading of the related observation (or None if unknown).
    Returns {status: NONE|RESOLVED|AMBIGUOUS, head, candidates, reasons}."""
    obs = list(obs)
    if not obs:
        return {"status": "NONE", "head": None, "candidates": [], "reasons": []}
    # ADR-0056: every supplied instant is read first. That includes both instants of each non-empty related
    # target, also one that is refused below for its key, authority or order. No other target is looked up.
    order = [_instants(o, "observation") + (o.oid,) for o in obs]
    targets = {}
    for o in obs:
        if o.relation in ("RESTATEMENT", "REPEAT") and o.relates_to not in targets:
            tgt = targets[o.relates_to] = target_of(o.relates_to)
            if tgt is not None:
                _instants(tgt, "related target")
    reasons, superseded, support = [], set(), {}
    for _, o in sorted(zip(order, obs, strict=True), key=lambda pair: pair[0]):
        if o.relation in ("RESTATEMENT", "REPEAT"):
            tgt = targets[o.relates_to]
            if tgt is not None and tgt.econ_key() != o.econ_key():
                reasons.append(f"RELATION_TARGET_KEY_MISMATCH:{o.oid[:12]}")
                continue
        if o.relation == "RESTATEMENT":
            if tgt is None:
                reasons.append(f"RESTATEMENT_TARGET_NOT_KNOWN:{o.oid[:12]}")
            elif not backed(o):
                reasons.append(f"RESTATEMENT_AUTHORITY_NOT_ATTESTED:{o.oid[:12]}")
            elif (AUTHORITY_RANK[o.authority] >= AUTHORITY_RANK[tgt.authority]
                  and _ts(o.available_at) > _ts(tgt.available_at)):
                superseded.add(tgt.oid)
            else:
                reasons.append(f"INVALID_RESTATEMENT_AUTHORITY_OR_ORDER:{o.oid[:12]}")
        elif o.relation == "REPEAT":
            if tgt is not None and (tgt.value_base(), tgt.dim, tgt.currency) == (o.value_base(), o.dim, o.currency):
                support[o.oid] = tgt
            else:
                reasons.append(f"REPEAT_MISMATCH:{o.oid[:12]}")
    for oid in sorted(support):
        if support[oid].oid in superseded:
            reasons.append(f"STALE_REPEAT_IGNORED:{oid[:12]}")
    cands = [o for o in obs if o.oid not in superseded and o.oid not in support]
    values = {(o.value_base(), o.dim, o.currency) for o in cands}
    # A correction to a branch cannot retire a cycle. Even a retired cycle remains visible
    # in this frame, so warn once without exposing identifiers or promoting a repeat.
    has_cycle = False
    for cycle in _repeat_cycles(support):
        has_cycle = True
        if superseded.isdisjoint(cycle):
            member = support[cycle[0]]
            values.add((member.value_base(), member.dim, member.currency))
    if has_cycle:
        reasons.insert(0, "REPEAT_CYCLE")
    hard = ("REPEAT_MISMATCH", "INVALID_RESTATEMENT", "RESTATEMENT_TARGET", "RESTATEMENT_AUTHORITY_NOT_ATTESTED",
            "RELATION_TARGET_KEY_MISMATCH")
    if not cands or len(values) > 1 or any(r.startswith(hard) for r in reasons):
        return {"status": "AMBIGUOUS", "head": None, "candidates": sorted(o.oid for o in cands),
                "reasons": reasons + (["CONFLICTING_UNRESOLVED_OBSERVATIONS"] if len(values) > 1 else [])}
    head = sorted(cands, key=lambda o: (-(AUTHORITY_RANK[o.authority] if backed(o) else 0),
                                        o.relation != "RESTATEMENT", _ts(o.available_at), o.oid))[0]
    return {"status": "RESOLVED", "head": head, "candidates": sorted(o.oid for o in cands), "reasons": reasons}
