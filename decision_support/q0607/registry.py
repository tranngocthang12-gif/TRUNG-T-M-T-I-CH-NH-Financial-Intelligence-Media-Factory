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

Q06 SR1 (ADR-0042, quarantine slot): `MappingEntry.presentation` declares the B03 cash-flow method
(CF_DIRECT / CF_INDIRECT); None is the omitted legacy profile. Lookup matches the method exactly
(no generic fallback). A method-bearing canonical metric is bound to exactly one
(regime, statement, row, presentation, dim, source text) over the whole registry history. The
canonical entry payload (log ids, snapshots) omits `presentation` only when it is None.
"""
from dataclasses import asdict, dataclass, field
from datetime import date
import re

HEX64 = re.compile(r"[0-9a-f]{64}")
B03_PRESENTATIONS = frozenset({"CF_DIRECT", "CF_INDIRECT"})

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


def check_presentation(statement, presentation):
    """ADR-0042: only B03 may declare a method, exactly the str CF_DIRECT or CF_INDIRECT; None is the
    omitted legacy profile (never read as INDIRECT; no bool, alias or empty string)."""
    if presentation is not None and (type(presentation) is not str or presentation not in B03_PRESENTATIONS
                                     or statement != "B03"):
        raise ValueError(f"B03_PRESENTATION_INVALID: {statement!r} cannot declare presentation {presentation!r}")


def entry_payload(entry) -> dict:
    """Canonical payload of a mapping entry or fact line (registry log id, snapshot and version_id use
    this one representation): a declared presentation is kept as its exact string, an omitted one
    (None) is dropped so that legacy ids, chains and snapshots stay byte-identical. Nothing else is dropped."""
    payload = asdict(entry)
    if "presentation" in payload and payload["presentation"] is None:
        del payload["presentation"]
    return payload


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
    presentation: str | None = None     # SR1: declared B03 method of this line; None = legacy profile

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
        check_presentation(self.statement, self.presentation)


def _binding(e: MappingEntry):
    """SR1: what a method-bearing canonical metric is bound to (independent of windows/known_at)."""
    return (e.regime, e.statement, e.row_code, e.presentation, e.dim, e.source_text_sha256)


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
        if self._store is not None and self._store is not store:
            raise ValueError("a registry belongs to exactly one store")
        self._store = store
        for row in self._rows:
            self._check(row["entry"])
            if row["seq"] is None:
                row["seq"] = store._log_registry(self.kind, row["entry"], row["known_at"])

    def _check(self, entry):
        pass

    def _add(self, entry, known_at):
        if self._store is not None:
            self._check(entry)
        row = {"entry": entry, "known_at": known_at, "seq": None}
        if self._store is not None:
            row["seq"] = self._store._log_registry(self.kind, entry, known_at)
        self._rows.append(row)

    def _known(self, at, pending=None):
        """Entries known at `at` (None = current registered state). `pending`: time of an entry
        about to be appended right after (it bounds undated rows that precede it)."""
        out = []
        for row in self._rows:
            if at is None:
                out.append(row)
                continue
            bound = self._store._known_bound(row["seq"]) if self._store is not None and row["seq"] is not None else None
            if bound is None and pending is not None and row["seq"] is not None:
                from .facts_v2 import ts
                bound = ts(pending)
            if bound is None and self._store is None and row["known_at"] is not None:
                from .facts_v2 import ts
                bound = ts(row["known_at"])
            if bound is not None:
                from .facts_v2 import ts
                if bound <= ts(at):
                    out.append(row)
        return out

    def snapshot(self, at):
        from .facts_v2 import sha
        return sha(sorted(sha(entry_payload(r["entry"])) for r in self._known(at)))


class MappingRegistry(_AsOfRegistry):
    kind = "MAPPING"

    def add(self, e: MappingEntry, known_at=None):
        for row in self._rows:
            o = row["entry"]
            same = (o.regime, o.statement, o.row_code, o.presentation) == (e.regime, e.statement, e.row_code, e.presentation)
            overlap = (o.effective_to is None or e.effective_from <= o.effective_to) and \
                      (e.effective_to is None or o.effective_from <= e.effective_to)
            if same and overlap and o.canonical_metric != e.canonical_metric:
                raise ValueError("conflicting mapping for the same code in an overlapping window")
            # SR1: no cross-coordinate canonical alias among method-bearing entries, whatever the windows
            # or registration order (legacy entries are never compared with method-bearing ones).
            if (e.presentation is not None and o.presentation is not None and o.canonical_metric == e.canonical_metric
                    and _binding(o) != _binding(e)):
                raise ValueError(f"B03_CANONICAL_IDENTITY_COLLISION: {e.canonical_metric} is already bound to {_binding(o)}")
        self._add(e, known_at)

    @property
    def entries(self):
        return [r["entry"] for r in self._rows]

    def lookup(self, regime, statement, row_code, on_date, as_of=None, pending=None, *, presentation=None):
        hits = [r["entry"] for r in self._known(as_of, pending)
                if (r["entry"].regime, r["entry"].statement, r["entry"].row_code, r["entry"].presentation)
                == (regime, statement, row_code, presentation)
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

    def _check(self, v):
        if isinstance(v, Revocation):
            return
        if v.namespace != "SYNTHETIC":
            raise ValueError("no trust root for REAL verifiers exists (BLOCKED: K3b / identity service)")
        if self._store is not None and self._store.namespace != v.namespace:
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

    def _check(self, a):
        if a.namespace != "SYNTHETIC":
            raise ValueError("no merged ADR accepts an NL-09 checker (BLOCKED)")
        if self._store is not None and self._store.namespace != a.namespace:
            raise ValueError("acceptance may only apply in its own namespace")
        if not HEX64.fullmatch(a.checker_sha256):
            raise ValueError("checker hash must be lowercase SHA-256")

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
