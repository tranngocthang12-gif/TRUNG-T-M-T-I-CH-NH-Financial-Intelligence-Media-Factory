"""G1: registries are versioned, logged and read AS OF a time, never from current state.

V3 additions (R2): `DocMeta.amends` names the document an amended filing amends (filing-index
evidence of a report cohort, read as of the query time); `TrustRegistry.revoke` logs a revocation
of a verifier (as of its known time all its claims stop counting; history before is unchanged).

Every registry entry (mapping, trust, NL-09 acceptance, filing index/authority, artifact)
becomes an entry of the owning FactStore's hash-chained log. An entry is KNOWN at time T iff
it is dated <= T, or, if undated, a LATER dated log entry <= T bounds it (the append-only log
proves it existed before that entry). An undated entry with no later dated entry is unknown.
This is the checkpoint principle of K3b-1 applied to registries; it is not a trusted clock
(K3b-2): timestamps stay self-declared and AVAILABILITY stays TIMESTAMPED_UNANCHORED.

REAL namespace: no trust root and no accepted NL-09 checker exist, so a REAL store refuses
trust/acceptance entries, and a SYNTHETIC verifier can never be registered on a REAL store.

ADR-0056 (Q06_TIME_US_1): every supplied instant is read by the one kernel rule before it is used:
`known_at` on every insert path (attached or not), `accepted_at` of an accepted checker, and the
`at` / `pending` of a reading even when the registry is empty or would not use them (`at=None` still
means the current registered state). `_bind_group` attaches registries to a store all or nothing.
"""
from dataclasses import dataclass, field
from datetime import date
import re

from .kernel import _ts, _ts_of

HEX64 = re.compile(r"[0-9a-f]{64}")

METHOD_CAPABILITY = {
    "INDEPENDENT_REEXTRACT": frozenset({"ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN"}),
    "PAGE_REVIEW": frozenset({"ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN"}),
    "NL09_TOKEN": frozenset({"VALUE_TOKEN"}),
    "SOURCE_SIGNATURE": frozenset({"SOURCE_AUTHENTIC"}),
    "K3B_WITNESS": frozenset({"AVAILABILITY"}),
}


def _iso(d):
    if not isinstance(d, str) or date.fromisoformat(d).isoformat() != d:
        raise ValueError("date must be YYYY-MM-DD")
    return d


@dataclass(frozen=True)
class MappingEntry:
    regime: str
    statement: str
    row_code: str
    canonical_metric: str
    effective_from: str
    effective_to: str | None
    source_text_sha256: str
    status: str
    reviewed_by: str | None = None
    dim: str | None = None              # G2: the template's dimension for this line, when known

    def __post_init__(self):
        _iso(self.effective_from)
        if self.effective_to is not None and _iso(self.effective_to) < self.effective_from:
            raise ValueError("mapping effective window inverted")
        if not HEX64.fullmatch(self.source_text_sha256):
            raise ValueError("mapping needs the hash of the official/source text")
        if self.status not in {"SYNTHETIC_FIXTURE", "OFFICIAL_UNREVIEWED", "OFFICIAL_REVIEWED"}:
            raise ValueError("unknown mapping status")
        if self.status == "OFFICIAL_REVIEWED" and not self.reviewed_by:
            raise ValueError("a reviewed mapping names its independent reviewer")


@dataclass(frozen=True)
class TrustedVerifier:
    verifier_id: str
    provider: str
    methods: frozenset
    namespace: str
    credential_ref: str


@dataclass(frozen=True)
class AcceptedChecker:
    checker_sha256: str
    adr_ref: str
    accepted_at: str
    namespace: str


@dataclass(frozen=True)
class DocMeta:
    """Independent filing-index record: period, scope and the role (authority) of a document."""
    doc_sha256: str
    period_end: str
    scope: str
    source: str
    independent: bool = True
    role: str = "ISSUER"
    amends: str | None = None           # V3 (R2): doc_sha256 of the filing this one amends (cohort evidence)


@dataclass(frozen=True)
class Revocation:
    """V3 (R2): a logged revocation of a verifier's trust."""
    verifier_id: str
    reason: str


@dataclass(frozen=True)
class ArtifactBinding:
    """What an evidence artifact attests (G1): never 'any artifact'."""
    fact_version_id: str
    locator_sha256: str
    method: str
    dimensions: tuple
    outcome: str
    verifier_id: str


class _AsOfRegistry:
    kind = "REGISTRY"

    def __init__(self):
        self._rows = []          # {"entry", "known_at", "seq"}
        self._store = None

    def _bind(self, store):
        _bind_group(store, (self,))

    def _check(self, entry, store=None):
        pass

    def _add(self, entry, known_at):
        if known_at is not None:
            _ts_of("known_at", known_at)     # ADR-0056: read on every insert path, attached to a store or not
        if self._store is not None:
            self._check(entry)
        row = {"entry": entry, "known_at": known_at, "seq": None}
        if self._store is not None:
            row["seq"] = self._store._log_registry(self.kind, entry, known_at)
        self._rows.append(row)

    def _known(self, at, pending=None):
        """Entries known at `at` (None = current registered state). `pending`: time of an entry
        about to be appended right after (it bounds undated rows that precede it).
        ADR-0056: a supplied `at` or `pending` is read first, also when no row would use it."""
        cut = None if at is None else _ts_of("as_of", at)
        ahead = None if pending is None else _ts_of("pending", pending)
        out = []
        for row in self._rows:
            if cut is None:
                out.append(row)
                continue
            bound = self._store._known_bound(row["seq"]) if self._store is not None and row["seq"] is not None else None
            if bound is None and ahead is not None and row["seq"] is not None:
                bound = ahead
            if bound is None and self._store is None and row["known_at"] is not None:
                bound = _ts_of("known_at", row["known_at"])
            if bound is not None and bound <= cut:
                out.append(row)
        return out

    def snapshot(self, at):
        from .facts_v2 import sha
        from dataclasses import asdict
        return sha(sorted(sha(asdict(r["entry"])) for r in self._known(at)))


def _bind_group(store, regs):
    """ADR-0056 section 2.6: attach a group of registries to one store, all or nothing.

    Checked BEFORE any link, seq or log entry changes: no registry object fills two slots; each registry
    is free or already owned by this store; every row (dated or not, old or new) passes its registry's own
    check for this store; every supplied `known_at` is a valid instant; the dated rows keep the recording
    order of the log across the whole group. Rows are then logged in the given order, never re-sorted.
    A refusal leaves every registry and the store exactly as they were, so a valid registry stays reusable."""
    regs = tuple(regs)
    if len({id(reg) for reg in regs}) != len(regs):
        raise ValueError("one registry object cannot fill two slots of a store")
    dated = [e["recorded_at"] for e in store.log if e["recorded_at"] is not None]
    last = _ts(dated[-1]) if dated else None
    plan = []
    for reg in regs:
        if reg._store is not None and reg._store is not store:
            raise ValueError("a registry belongs to exactly one store")
        for row in reg._rows:
            reg._check(row["entry"], store)
            if row["seq"] is not None:
                if reg._store is None:
                    raise ValueError("a registry that is not attached cannot hold rows already placed in a log")
                continue                         # already logged by this same store
            if row["known_at"] is not None:
                when = _ts_of(reg.kind + ".known_at", row["known_at"])
                if last is not None and when < last:
                    raise ValueError("recording order must be monotone (anti-backdate within the log)")
                last = when
            plan.append((reg, row, store._registry_ident(row["entry"])))
    for reg in regs:
        reg._store = store
    for reg, row, ident in plan:
        row["seq"] = store._append(reg.kind, ident, row["known_at"])


class MappingRegistry(_AsOfRegistry):
    kind = "MAPPING"

    def add(self, e: MappingEntry, known_at=None):
        for row in self._rows:
            o = row["entry"]
            same = (o.regime, o.statement, o.row_code) == (e.regime, e.statement, e.row_code)
            overlap = (o.effective_to is None or e.effective_from <= o.effective_to) and \
                      (e.effective_to is None or o.effective_from <= e.effective_to)
            if same and overlap and o.canonical_metric != e.canonical_metric:
                raise ValueError("conflicting mapping for the same code in an overlapping window")
        self._add(e, known_at)

    @property
    def entries(self):
        return [r["entry"] for r in self._rows]

    def lookup(self, regime, statement, row_code, on_date, as_of=None, pending=None):
        hits = [r["entry"] for r in self._known(as_of, pending)
                if (r["entry"].regime, r["entry"].statement, r["entry"].row_code) == (regime, statement, row_code)
                and r["entry"].effective_from <= on_date
                and (r["entry"].effective_to is None or on_date <= r["entry"].effective_to)]
        return hits[0] if len(hits) == 1 else None


class TrustRegistry(_AsOfRegistry):
    kind = "TRUST"

    def add(self, v: TrustedVerifier, known_at=None):
        self._check(v)
        self._add(v, known_at)

    def revoke(self, verifier_id, reason, known_at=None):
        if not isinstance(verifier_id, str) or not reason:
            raise ValueError("a revocation names the verifier and a reason")
        self._add(Revocation(verifier_id, reason), known_at)

    def _check(self, v, store=None):
        if isinstance(v, Revocation):
            return
        store = self._store if store is None else store      # the owning store, or the one about to attach
        if v.namespace != "SYNTHETIC":
            raise ValueError("no trust root for REAL verifiers exists (BLOCKED: K3b / identity service)")
        if store is not None and store.namespace != v.namespace:
            raise ValueError("a verifier may only be trusted in its own namespace (synthetic cannot upgrade REAL)")
        if not set(v.methods) <= set(METHOD_CAPABILITY):
            raise ValueError("unknown verification method")

    def get(self, verifier_id, as_of=None):
        hits = [r["entry"] for r in self._known(as_of)
                if isinstance(r["entry"], TrustedVerifier) and r["entry"].verifier_id == verifier_id]
        return hits[-1] if hits else None

    def revoked(self, verifier_id, as_of=None):
        return any(isinstance(r["entry"], Revocation) and r["entry"].verifier_id == verifier_id
                   for r in self._known(as_of))


class AcceptanceRegistry(_AsOfRegistry):
    kind = "ACCEPTANCE"

    def _check(self, a, store=None):
        store = self._store if store is None else store      # the owning store, or the one about to attach
        if a.namespace != "SYNTHETIC":
            raise ValueError("no merged ADR accepts an NL-09 checker (BLOCKED)")
        if store is not None and store.namespace != a.namespace:
            raise ValueError("acceptance may only apply in its own namespace")
        if not HEX64.fullmatch(a.checker_sha256):
            raise ValueError("checker hash must be lowercase SHA-256")
        _ts_of("accepted_at", a.accepted_at)     # ADR-0056: the acceptance instant is read on insert and on attach

    def add(self, a: AcceptedChecker, known_at=None):
        self._check(a)
        self._add(a, known_at)

    def get(self, checker_sha256, as_of=None):
        hits = [r["entry"] for r in self._known(as_of) if r["entry"].checker_sha256 == checker_sha256]
        return hits[-1] if hits else None


class DocMetaRegistry(_AsOfRegistry):
    kind = "DOCMETA"

    def add(self, m: DocMeta, known_at=None):
        if not HEX64.fullmatch(m.doc_sha256):
            raise ValueError("filing index entry needs the document bytes hash")
        self._add(m, known_at)

    def as_of(self, at):
        return [r["entry"] for r in self._known(at)]

    def backs(self, doc_sha256, authority, at):
        return any(m.doc_sha256 == doc_sha256 and m.role == authority and m.independent for m in self.as_of(at))

    def cohort(self, doc_sha256, at):
        """V3 (R2): the report cohort of a document as of `at`: the original filing plus the filings
        that amend it (transitively) through `amends`, using only independent ISSUER index entries
        of the SAME period end and scope. A document with more than one distinct index entry is
        CONFLICTING and ends the walk. Returns (frozenset(docs), trace) or (None, reason)."""
        metas = {}
        for m in self.as_of(at):
            if m.independent and m.role == "ISSUER":
                metas.setdefault(m.doc_sha256, set()).add(m)

        def one(d):
            ms = metas.get(d)
            if not ms:
                raise LookupError("DOC_NOT_IN_INDEX_AS_OF")
            if len(ms) > 1:
                raise LookupError("CONFLICTING_INDEX_ENTRIES")
            return next(iter(ms))
        try:
            root, seen = doc_sha256, {doc_sha256}
            while one(root).amends is not None:          # walk up to the original filing
                parent = one(root).amends
                if parent in seen:
                    return None, "AMENDMENT_CYCLE"
                if (one(parent).period_end, one(parent).scope) != (one(root).period_end, one(root).scope):
                    return None, "AMENDMENT_PERIOD_OR_SCOPE_MISMATCH"
                root = parent
                seen.add(root)
            anchor = (one(root).period_end, one(root).scope)
        except LookupError as exc:
            return None, str(exc)
        members, frontier = {root}, [root]
        while frontier:                                  # filings amending a member, same period and scope
            cur = frontier.pop()
            for d, ms in sorted(metas.items()):
                if d in members or len(ms) != 1:
                    continue
                m = next(iter(ms))
                if m.amends == cur and (m.period_end, m.scope) == anchor:
                    members.add(d)
                    frontier.append(d)
        return frozenset(members), f"COHORT_ROOT:{root[:12]}:SIZE:{len(members)}"


class ArtifactRegistry(_AsOfRegistry):
    kind = "ARTIFACT"

    def get(self, sha256, as_of=None):
        hits = [r["entry"] for r in self._known(as_of) if r["entry"]["sha256"] == sha256]
        return hits[-1] if hits else None

    def snapshot(self, at):
        from .facts_v2 import sha
        return sha(sorted(r["entry"]["sha256"] for r in self._known(at)))
