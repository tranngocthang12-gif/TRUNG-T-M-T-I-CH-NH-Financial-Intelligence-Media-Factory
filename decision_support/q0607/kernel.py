"""G2: ONE semantic resolution kernel for every reading of a fact.

FactStore.resolve, the desk lookup, confuser alternatives, derived inputs and falsifier
evaluation all call `resolve_observations`. There is no second subset of the restatement logic.

An observation is any object exposing: oid, value_base(), econ_key(), dim, currency, relation,
relates_to (oid of the earlier observation or None), authority, available_at, recorded_at.
V3 (R1): `target_of` must come from the SAME semantic context as `obs` (view.SemanticContext);
a related target whose economic key differs from the observation's is refused (hard reason).
`backed(obs)` says whether a claimed authority above UNKNOWN is attested by an as-of
registry (G1); an unbacked higher claim can never supersede anything.
"""
from datetime import datetime, timezone

AUTHORITY_RANK = {"UNKNOWN": 0, "VENDOR": 1, "EXCHANGE": 2, "ISSUER": 3}


def _ts(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc)


def resolve_observations(obs, *, backed, target_of):
    """obs: observations of ONE economic fact as known at the cut.
    target_of(oid) -> the current reading of the related observation (or None if unknown).
    Returns {status: NONE|RESOLVED|AMBIGUOUS, head, candidates, reasons}."""
    obs = list(obs)
    if not obs:
        return {"status": "NONE", "head": None, "candidates": [], "reasons": []}
    reasons, superseded, support = [], set(), set()
    for o in sorted(obs, key=lambda x: (_ts(x.available_at), _ts(x.recorded_at), x.oid)):
        if o.relation in ("RESTATEMENT", "REPEAT"):
            tgt0 = target_of(o.relates_to)
            if tgt0 is not None and tgt0.econ_key() != o.econ_key():
                reasons.append(f"RELATION_TARGET_KEY_MISMATCH:{o.oid[:12]}")
                continue
        if o.relation == "RESTATEMENT":
            tgt = target_of(o.relates_to)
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
            tgt = target_of(o.relates_to)
            if tgt is not None and (tgt.value_base(), tgt.dim, tgt.currency) == (o.value_base(), o.dim, o.currency):
                support.add(o.oid)
            else:
                reasons.append(f"REPEAT_MISMATCH:{o.oid[:12]}")
    for oid in sorted(support):
        o = next(x for x in obs if x.oid == oid)
        tgt = target_of(o.relates_to)
        if tgt is not None and tgt.oid in superseded:
            reasons.append(f"STALE_REPEAT_IGNORED:{oid[:12]}")
    cands = [o for o in obs if o.oid not in superseded and o.oid not in support]
    values = {(o.value_base(), o.dim, o.currency) for o in cands}
    hard = ("REPEAT_MISMATCH", "INVALID_RESTATEMENT", "RESTATEMENT_TARGET", "RESTATEMENT_AUTHORITY_NOT_ATTESTED",
            "RELATION_TARGET_KEY_MISMATCH")
    if len(values) > 1 or any(r.startswith(hard) for r in reasons):
        return {"status": "AMBIGUOUS", "head": None, "candidates": sorted(o.oid for o in cands),
                "reasons": reasons + (["CONFLICTING_UNRESOLVED_OBSERVATIONS"] if len(values) > 1 else [])}
    head = sorted(cands, key=lambda o: (-(AUTHORITY_RANK[o.authority] if backed(o) else 0),
                                        o.relation != "RESTATEMENT", _ts(o.available_at), o.oid))[0]
    return {"status": "RESOLVED", "head": head, "candidates": sorted(o.oid for o in cands), "reasons": reasons}
