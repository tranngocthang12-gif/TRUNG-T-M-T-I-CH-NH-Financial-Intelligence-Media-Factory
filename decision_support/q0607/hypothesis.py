"""Q07 v3 (R4): a supporting fact is current only if it IS the head version (same version id)
that the as-of resolver selects for its economic key at decision time. Equal numbers do not
validate an old version: a revision that changes only locator, rounding or authority makes the
old id stale; to use the new version the hypothesis is revised (parent + change_note) before the
decision. No REPEAT-equivalence policy exists: citing a REPEAT observation (which the resolver
treats as support of the original, not as head) is reported as not current.
Q07 v2 hypotheses: typed, censored, as-of falsifiers; lock rules; trial registry.

v2 (G3): `validate_for_decision` checks every dependency of a hypothesis AT DECISION TIME and
returns explicit issues (never drops a missing id): namespace/entity, created<=decision<expiry,
supporting facts exist, are known and current at decision, assumptions are well-formed and not
already realized, falsifiers are typed, unit-consistent with their key, have a deadline in
(decision, expiry], and are not already known (a VALIDITY condition already refuted is reported
as such). Falsifier evaluation resolves through the store, i.e. through the one kernel (G2).

v1 changes (arbitration 2026-12-02):
* Falsifiers carry a typed unit; untyped or unit-mismatched falsifiers evaluate to UNDETERMINED
  statuses and cannot be locked (D-Q07-2). Missing evidence after the deadline is CENSORED.
* Statuses are prediction statuses (SUPPORTED/REFUTED/...), not causal verdicts (D-Q07-3).
* Non-triviality: at creation every falsifier must still be unknown, and deadline <= expiry.
* TrialRegistry counts every version selected/tested per protocol, separating technical
  iterations from economic trials, by family (D-Q07-4). It never touches the legacy registry.
"""
from dataclasses import asdict, dataclass
from decimal import Decimal

from .facts_v2 import AmbiguousFact, FactStore, sha, ts
from .units import Unit


@dataclass(frozen=True)
class Falsifier:
    id: str
    kind: str                 # MECHANISM | OUTCOME | VALIDITY
    key: tuple
    comparator: str           # ">=" or "<="
    threshold_base: Decimal   # base units of `unit`
    deadline: str
    meaning: str
    unit: Unit | None = None  # REQUIRED for locking; None => UNTYPED

    def __post_init__(self):
        if self.kind not in {"MECHANISM", "OUTCOME", "VALIDITY"} or self.comparator not in {">=", "<="}:
            raise ValueError("bad falsifier")
        if not isinstance(self.threshold_base, Decimal) or not self.threshold_base.is_finite():
            raise ValueError("threshold must be a finite Decimal")
        ts(self.deadline)


@dataclass(frozen=True)
class Assumption:
    name: str
    value: Decimal
    low: Decimal
    high: Decimal
    basis: str
    realized_key: tuple | None = None


@dataclass(frozen=True)
class HypothesisVersion:
    namespace: str
    entity: str
    mechanism: str
    mechanism_steps: tuple
    supporting_fact_ids: tuple
    assumptions: tuple
    implied_expectation: str
    competing_scenarios: tuple
    falsifiers: tuple
    decision_changing_facts: tuple
    created_at: str
    expires_at: str
    parent: str | None = None
    change_note: str | None = None

    def __post_init__(self):
        if not self.falsifiers or not any(f.kind == "MECHANISM" for f in self.falsifiers):
            raise ValueError("a hypothesis needs at least one mechanism falsifier")
        if not self.competing_scenarios:
            raise ValueError("competing scenarios are required")
        if ts(self.expires_at) <= ts(self.created_at):
            raise ValueError("expiry must follow creation")
        if (self.parent is None) != (self.change_note is None):
            raise ValueError("a revision needs parent and change_note")
        if len({f.id for f in self.falsifiers}) != len(self.falsifiers):
            raise ValueError("falsifier ids must be unique")

    @property
    def id(self):
        return sha(asdict(self))


def evidence_issue(store, version_id, at, *, verified_at=None):
    """Use only claims admitted by Q06 for this ID. A gap alone is not a negative verdict."""
    status = store.status(version_id, at=at)
    issues = []
    for state in ("CONFLICTED", "CONTRADICTED"):
        if state in status.values():
            issues.append(state + ":" + ",".join(sorted(d for d, s in status.items() if s == state)))
    if verified_at is not None:
        then = store.status(version_id, at=verified_at)
        lost = sorted(d for d, s in then.items() if s.startswith("VERIFIED:")
                      and status[d] not in {"CONFLICTED", "CONTRADICTED"} and not status[d].startswith("VERIFIED:"))
        if lost:
            issues.append("VERIFICATION_LOST:" + ",".join(lost))
    return "|".join(issues) or None


def evaluate_falsifier(f: Falsifier, store: FactStore, at: str):
    """Prediction status as known at `at` (never uses later facts)."""
    state, vid = assess_prediction(f, store, at)
    return state, None if state.startswith("UNDETERMINED_EVIDENCE:") else vid


def assess_prediction(f, store, at):
    """Internal resolution for the audit path. Never publish a rejected observation ID."""
    try:
        v = store.as_known_at(f.key, at)
    except AmbiguousFact:
        return "UNDETERMINED_AMBIGUOUS", None
    if v is None:
        return ("CENSORED" if ts(at) >= ts(f.deadline) else "NOT_YET_KNOWN"), None
    issue = evidence_issue(store, v.version_id, at)
    if issue:
        return "UNDETERMINED_EVIDENCE:" + issue, v.version_id
    if f.unit is None:
        return "UNTYPED", v.version_id
    if (v.quantity.unit.dim, v.quantity.unit.currency) != (f.unit.dim, f.unit.currency):
        return "UNIT_MISMATCH", v.version_id
    value = v.quantity.base()
    holds = value >= f.threshold_base if f.comparator == ">=" else value <= f.threshold_base
    late = ts(max(v.times.recorded_at, v.times.available_at, key=ts)) > ts(f.deadline)
    if late:
        return ("LATE_SUPPORTED" if holds else "LATE_REFUTED"), v.version_id
    return ("SUPPORTED" if holds else "REFUTED"), v.version_id


KEY_LEN = 9   # (namespace, entity, metric_id, start, end, basis, scope, dim, currency)


def _known_at(v, at):
    return ts(v.times.recorded_at) <= ts(at) and ts(v.times.available_at) <= ts(at)


def validate_for_decision(h: HypothesisVersion, store: FactStore, decision_at: str, entity: str) -> list:
    issues = []
    if h.namespace != store.namespace:
        issues.append(f"NAMESPACE_MISMATCH:{h.namespace}!={store.namespace}")
    if h.entity != entity:
        issues.append("ENTITY_MISMATCH")
    if ts(decision_at) < ts(h.created_at):
        issues.append("HYPOTHESIS_CREATED_AFTER_DECISION")
    if ts(decision_at) >= ts(h.expires_at):
        issues.append("HYPOTHESIS_EXPIRED_AT_DECISION")
    if not h.supporting_fact_ids:
        issues.append("NO_SUPPORTING_FACT")
    for fid in h.supporting_fact_ids:
        v = store.versions.get(fid)
        if v is None:
            issues.append(f"SUPPORTING_FACT_NOT_FOUND:{fid[:16]}")
            continue
        if (v.namespace, v.entity) != (h.namespace, h.entity):
            issues.append(f"SUPPORTING_FACT_OTHER_ENTITY:{fid[:16]}")
        if not _known_at(v, decision_at):
            issues.append(f"SUPPORTING_FACT_NOT_KNOWN_AT_DECISION:{fid[:16]}")
            continue
        try:
            head = store.as_known_at(v.key, decision_at)
        except AmbiguousFact:
            issues.append(f"SUPPORTING_FACT_AMBIGUOUS_AT_DECISION:{fid[:16]}")
            continue
        if head is None or head.version_id != fid:
            issues.append(f"SUPPORTING_FACT_NOT_CURRENT_AT_DECISION:{fid[:16]}")

    def key_issue(tag, ident, key):
        if not isinstance(key, tuple) or len(key) != KEY_LEN:
            return f"{tag}_KEY_MALFORMED:{ident}"
        if (key[0], key[1]) != (h.namespace, h.entity):
            return f"{tag}_KEY_OTHER_ENTITY:{ident}"
        return None
    for a in h.assumptions:
        vals = (a.value, a.low, a.high)
        if not all(isinstance(x, Decimal) and x.is_finite() for x in vals) or not a.low <= a.value <= a.high:
            issues.append(f"ASSUMPTION_RANGE_INVALID:{a.name}")
        if a.realized_key is None:
            continue
        bad = key_issue("ASSUMPTION", a.name, a.realized_key)
        if bad:
            issues.append(bad)
            continue
        try:
            known = store.as_known_at(a.realized_key, decision_at) is not None
        except AmbiguousFact:
            known = True
        if known:
            issues.append(f"ASSUMPTION_ALREADY_REALIZED_AT_DECISION:{a.name}")
    for f in h.falsifiers:
        bad = key_issue("FALSIFIER", f.id, f.key)
        if bad:
            issues.append(bad)
            continue
        if f.unit is None:
            issues.append(f"FALSIFIER_UNTYPED:{f.id}")
        elif (f.unit.dim, f.unit.currency) != (f.key[7], f.key[8]):
            issues.append(f"FALSIFIER_UNIT_KEY_MISMATCH:{f.id}")
        if not ts(decision_at) < ts(f.deadline) <= ts(h.expires_at):
            issues.append(f"FALSIFIER_DEADLINE_OUTSIDE_DECISION_EXPIRY:{f.id}")
        st, _ = evaluate_falsifier(f, store, decision_at)
        if st != "NOT_YET_KNOWN":
            tag = "VALIDITY_ALREADY_REFUTED" if f.kind == "VALIDITY" and st in {"REFUTED", "LATE_REFUTED"} else "FALSIFIER_ALREADY_KNOWN"
            issues.append(f"{tag}:{f.id}:{st}")
    return issues


class HypothesisLedger:
    def __init__(self):
        self.versions, self.locked, self.children = {}, {}, {}

    def append(self, h: HypothesisVersion, *, store: FactStore | None = None) -> str:
        if h.id in self.versions:
            raise ValueError("duplicate hypothesis version")
        if h.parent is not None:
            if h.parent not in self.versions:
                raise ValueError("unknown parent")
            if ts(h.created_at) <= ts(self.versions[h.parent].created_at):
                raise ValueError("revision must be created after its parent")
        for f in h.falsifiers:
            if ts(f.deadline) > ts(h.expires_at):
                raise ValueError("falsifier deadline beyond hypothesis expiry")
            if store is not None and evaluate_falsifier(f, store, h.created_at)[0] not in {"NOT_YET_KNOWN", "UNDETERMINED_AMBIGUOUS"}:
                raise ValueError(f"trivial falsifier {f.id}: already observable at creation")
        self.versions[h.id] = h
        if h.parent:
            self.children.setdefault(h.parent, []).append(h.id)
        return h.id

    def lock(self, hid: str, decision_lock: str):
        h = self.versions.get(hid)
        if h is None:
            raise ValueError("unknown hypothesis")
        if any(f.unit is None for f in h.falsifiers):
            raise ValueError("UNTYPED_FALSIFIER_NOT_LOCKABLE")
        self.locked.setdefault(hid, []).append(decision_lock)

    def get(self, hid):
        return self.versions[hid]


class TrialRegistry:
    """Counts selections/tests; does not write or replace research/trial_registry.jsonl."""

    def __init__(self):
        self.rows = []

    def register(self, hypothesis_id, family, kind, *, selected, exposure):
        if kind not in {"TECHNICAL_ITERATION", "ECONOMIC_TRIAL"}:
            raise ValueError("kind must be TECHNICAL_ITERATION or ECONOMIC_TRIAL")
        self.rows.append({"hypothesis_id": hypothesis_id, "family": family, "kind": kind,
                          "selected": bool(selected), "exposure": exposure})

    def counts(self):
        out = {}
        for r in self.rows:
            k = (r["family"], r["kind"])
            out[k] = out.get(k, 0) + 1
        return out
