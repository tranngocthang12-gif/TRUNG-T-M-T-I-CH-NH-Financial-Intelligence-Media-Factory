"""Q06 v3 (R1: resolve() reads through view.LineageIndex, the context shared with the desk,
falsifiers, constraints and alternatives; R2: a TRUSTED verifier revoked as of the query time no
longer counts). Q06 v2 (round 2: G1-G3 on top of v1): economic identity, observation identity, explicit relations,
as-of evidence with logged registries, one resolution kernel.

ADR-0056 (Q06_TIME_US_1): `ts` delegates to the one rule in kernel._ts (the source text is checked
before conversion, microsecond domain, classified refusals; the text itself stays in ids, hashes and
the log). Every supplied instant is read before a branch, filter, order or write: `backed` also for
UNKNOWN, `status`/`claims_not_counted` also when no evidence would be compared, `registry_snapshot`
needs its cut. Registries attach to a store as one group, all or nothing (registry._bind_group).

v2 (G1): artifacts, trust, acceptance, mapping and filing-index entries are LOGGED and read as of
the query time; evidence must bind to fact/locator/method/outcome/verifier. v2 (G2): resolution
runs only through kernel.resolve_observations. Period windows must fit their basis.

v1 notes:

Changes from v0 (each tied to the arbitration):
* Economic key = (namespace, entity, metric_id, full period, scope, dimension, currency).
  metric_id is a registry-validated canonical metric, else "UNMAPPED:<regime>:<statement>:<code>"
  so TT200/TT99 codes never collide silently (D-Q06-1, D-Q06-3, A02, A08).
* Observation identity = document BYTES (doc_sha256) + locator + extraction revision. One
  document's bytes may not be registered under two source ids (alias) (D-Q06-1).
* Documents relate explicitly: ORIGINAL / REPEAT / RESTATEMENT / UNCLASSIFIED, with authority.
  Arrival order never overwrites; unresolved conflicts are AMBIGUOUS (D-Q06-7, A07, A09).
* Evidence events and NL-09 evidence are logged claims; status counts a claim only if the
  verifier is in the TrustRegistry for that method, the method can establish the dimension,
  the artifact bytes are registered, and the event was recorded by the as-of time.
  PASS and FAIL from trusted sources -> CONFLICTED, never overwritten (D-Q06-4, A04-A06).
* Strict namespaces: REAL may carry no synthetic marker anywhere (A03). Dates validated (A01).
"""
from dataclasses import dataclass, asdict
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json

from .kernel import _ts, _ts_of, resolve_observations
from .registry import (AcceptanceRegistry, ArtifactBinding, ArtifactRegistry, DocMeta, DocMetaRegistry, HEX64,
                       METHOD_CAPABILITY, MappingRegistry, TrustRegistry, _bind_group)
from .units import Quantity, Rounding, Unit

PERIOD_BASES = frozenset({"FY", "Q", "YTD", "INSTANT", "TTM"})
SCOPES = frozenset({"CONSOLIDATED", "SEPARATE"})
RELATIONS = frozenset({"ORIGINAL", "REPEAT", "RESTATEMENT", "UNCLASSIFIED"})
AUTHORITY_RANK = {"UNKNOWN": 0, "VENDOR": 1, "EXCHANGE": 2, "ISSUER": 3}
DIMENSIONS = ("ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN", "AVAILABILITY", "SOURCE_AUTHENTIC")
PROVIDERS = frozenset({"anthropic", "openai", "google", "xai", "owner", "deterministic_tool"})


class AmbiguousFact(ValueError):
    """Raised instead of choosing between unresolved conflicting observations."""


def ts(value: str) -> datetime:
    """ADR-0056: the one Q06 rule is kernel._ts; this reader only delegates (same signature, UTC datetime)."""
    return _ts(value)


def iso_date(value) -> str:
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("date must be a valid YYYY-MM-DD")
    return value


def canonical(obj) -> bytes:
    def default(o):
        if isinstance(o, Decimal):
            return format(o, "f")
        if isinstance(o, (set, frozenset)):
            return sorted(o)
        raise TypeError(type(o))
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=default).encode()


def sha(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


@dataclass(frozen=True)
class LineItem:
    statement: str
    form_version: str     # regime, e.g. TT200 / TT99; never mapped implicitly
    row_code: str


@dataclass(frozen=True)
class Period:
    start: str
    end: str
    basis: str

    def __post_init__(self):
        iso_date(self.start), iso_date(self.end)
        if self.basis not in PERIOD_BASES:
            raise ValueError("unknown period basis")
        if self.start > self.end or (self.basis == "INSTANT" and self.start != self.end):
            raise ValueError("invalid period window")
        days = (date.fromisoformat(self.end) - date.fromisoformat(self.start)).days
        limits = {"FY": (350, 380), "TTM": (350, 380), "Q": (80, 100), "YTD": (0, 380), "INSTANT": (0, 0)}
        lo, hi = limits[self.basis]
        if not lo <= days <= hi:
            raise ValueError(f"{self.basis} window of {days} days is not compatible with its basis")


@dataclass(frozen=True)
class Locator:
    doc_sha256: str
    page: int
    table_id: str
    row_label: str
    row_code_on_page: str | None
    col_label: str
    period_header: str | None = None   # SAME-PASS claim (D-Q06-4)
    scope_header: str | None = None    # SAME-PASS claim (D-Q06-4)


@dataclass(frozen=True)
class Times:
    published_at: str
    available_at: str
    received_at: str
    recorded_at: str

    def __post_init__(self):
        p, a, r, w = (_ts_of("times." + axis, getattr(self, axis))        # all four axes are read before they are compared
                      for axis in ("published_at", "available_at", "received_at", "recorded_at"))
        if not p <= a <= r <= w:
            raise ValueError("time axes must satisfy published <= available <= received <= recorded")


@dataclass(frozen=True)
class FactVersion:
    namespace: str
    entity: str
    line: LineItem
    period: Period
    scope: str
    quantity: Quantity
    locator: Locator
    times: Times
    source_doc_id: str
    extractor_provider: str
    supersedes: str | None = None          # extraction correction within the same observation
    revision_reason: str | None = None
    declared_review_status: str | None = None   # audit only, never used for status
    canonical_metric: str | None = None    # must match the MappingRegistry, else rejected
    relation: str = "UNCLASSIFIED"
    relates_to: str | None = None          # version_id of the earlier observation (REPEAT/RESTATEMENT)
    authority: str = "UNKNOWN"
    rounding: Rounding | None = None

    def __post_init__(self):
        if self.namespace not in {"SYNTHETIC", "REAL"}:
            raise ValueError("namespace must be SYNTHETIC or REAL")
        markers = [self.entity.upper().startswith("SYNTH"), self.source_doc_id.upper().startswith("SYNTHETIC")]
        if self.namespace == "SYNTHETIC" and not all(markers):
            raise ValueError("SYNTHETIC needs SYNTH_ entity and SYNTHETIC_ source")
        if self.namespace == "REAL" and any(markers):
            raise ValueError("REAL provenance may carry no synthetic marker (mixed provenance rejected)")
        if self.scope not in SCOPES:
            raise ValueError("unknown scope")
        if self.extractor_provider not in PROVIDERS:
            raise ValueError("unknown extractor provider")
        if not HEX64.fullmatch(self.locator.doc_sha256):
            raise ValueError("observation identity needs the document bytes hash")
        if ts(self.times.available_at).date().isoformat() < self.period.end:
            raise ValueError("a fact cannot be available before its period ends")
        if (self.supersedes is None) != (self.revision_reason is None):
            raise ValueError("an extraction correction needs both supersedes and a reason")
        if self.relation not in RELATIONS or self.authority not in AUTHORITY_RANK:
            raise ValueError("unknown relation or authority")
        if (self.relation in {"REPEAT", "RESTATEMENT"}) != (self.relates_to is not None):
            raise ValueError("REPEAT/RESTATEMENT must name the observation they relate to (and only they)")
        if self.rounding is not None and not isinstance(self.rounding, Rounding):
            raise ValueError("rounding must be a declared Rounding")

    @property
    def metric_id(self) -> str:
        return self.canonical_metric or f"UNMAPPED:{self.line.form_version}:{self.line.statement}:{self.line.row_code}"

    @property
    def key(self):
        u = self.quantity.unit
        return (self.namespace, self.entity, self.metric_id, self.period.start, self.period.end,
                self.period.basis, self.scope, u.dim, u.currency)

    @property
    def lineage(self):
        return self.key + (self.locator.doc_sha256,)

    @property
    def version_id(self) -> str:
        return sha(asdict(self))


@dataclass(frozen=True)
class VerificationEvent:
    fact_version_id: str
    dimensions: tuple[str, ...]
    method: str
    verifier_provider: str
    artifact_sha256: str
    result: str
    recorded_at: str
    verifier_id: str | None = None     # must resolve in the TrustRegistry to count


@dataclass(frozen=True)
class Nl09Evidence:
    fact_version_id: str
    checker_sha256: str
    checker_accepted: bool              # IGNORED: acceptance comes from the AcceptanceRegistry
    acceptance_ref: str | None
    result: str
    recorded_at: str | None = None      # undated evidence never changes an as-of status


class _Obs:
    """Kernel adapter for a stored FactVersion."""
    __slots__ = ("v", "oid")

    def __init__(self, v):
        self.v, self.oid = v, v.version_id

    def value_base(self):
        return self.v.quantity.base()

    def econ_key(self):
        return self.v.key

    dim = property(lambda s: s.v.quantity.unit.dim)
    currency = property(lambda s: s.v.quantity.unit.currency)
    relation = property(lambda s: s.v.relation)
    relates_to = property(lambda s: s.v.relates_to)
    authority = property(lambda s: s.v.authority)
    available_at = property(lambda s: s.v.times.available_at)
    recorded_at = property(lambda s: s.v.times.recorded_at)
    doc = property(lambda s: s.v.locator.doc_sha256)


class FactStore:
    def __init__(self, namespace: str, *, mapping: MappingRegistry | None = None, trust: TrustRegistry | None = None,
                 acceptance: AcceptanceRegistry | None = None, docmeta: DocMetaRegistry | None = None):
        if namespace not in {"SYNTHETIC", "REAL"}:
            raise ValueError("namespace required")
        self.namespace = namespace
        self.log: list[dict] = []
        self.versions: dict[str, FactVersion] = {}
        self.heads: dict[tuple, str] = {}
        self.doc_ids: dict[str, str] = {}
        self.events: list[VerificationEvent] = []
        self.nl09: list[Nl09Evidence] = []
        self.mapping = mapping or MappingRegistry()
        self.trust = trust or TrustRegistry()
        self.acceptance = acceptance or AcceptanceRegistry()
        self.docmeta = docmeta or DocMetaRegistry()
        self.artifact_registry = ArtifactRegistry()
        # ADR-0056: the whole group is checked before any link, seq or log entry changes; only then are the
        # pre-filled entries logged, in this order (undated unless they carry a time). A refusal changes nothing.
        _bind_group(self, (self.mapping, self.trust, self.acceptance, self.docmeta, self.artifact_registry))

    # ------------------------------------------------------------------ log
    def _append(self, kind, ident, recorded_at):
        if recorded_at is not None:
            when = _ts_of("recorded_at", recorded_at)
            dated = [e["recorded_at"] for e in self.log if e["recorded_at"] is not None]
            if dated and when < ts(dated[-1]):
                raise ValueError("recording order must be monotone (anti-backdate within the log)")
        prev = self.log[-1]["chain"] if self.log else "0" * 64
        chain = hashlib.sha256((prev + kind + ident).encode()).hexdigest()
        self.log.append({"kind": kind, "id": ident, "prev": prev, "chain": chain, "recorded_at": recorded_at})
        return len(self.log) - 1

    @staticmethod
    def _registry_ident(entry):
        return entry["sha256"] if isinstance(entry, dict) and "sha256" in entry else sha(asdict(entry))

    def _log_registry(self, kind, entry, known_at):
        return self._append(kind, self._registry_ident(entry), known_at)

    def _known_bound(self, seq):
        """Earliest time an entry is provably known: its own time, else the next dated entry."""
        for e in self.log[seq:]:
            if e["recorded_at"] is not None:
                return ts(e["recorded_at"])
        return None

    def chain_head(self) -> str:
        return self.log[-1]["chain"] if self.log else "0" * 64

    def head_at(self, at: str) -> str:
        head, cut = "0" * 64, ts(at)
        for i, entry in enumerate(self.log):
            b = self._known_bound(i)
            if b is not None and b <= cut:
                head = entry["chain"]
        return head

    def registry_snapshot(self, at: str) -> dict:
        _ts_of("at", at)                 # ADR-0056: the cut is required here; None is not read as "current state"
        return {"mapping": self.mapping.snapshot(at), "trust": self.trust.snapshot(at),
                "acceptance": self.acceptance.snapshot(at), "docmeta": self.docmeta.snapshot(at),
                "artifacts": self.artifact_registry.snapshot(at)}

    # ------------------------------------------------------------------ writing
    def append(self, v: FactVersion) -> str:
        if v.namespace != self.namespace:
            raise ValueError("synthetic and real facts cannot share a store")
        known_id = self.doc_ids.get(v.locator.doc_sha256)
        if known_id is not None and known_id != v.source_doc_id:
            raise ValueError("these document bytes are already registered under another source id (alias)")
        if v.canonical_metric is not None:
            entry = self.mapping.lookup(v.line.form_version, v.line.statement, v.line.row_code, v.period.end,
                                        as_of=v.times.recorded_at, pending=v.times.recorded_at)
            if entry is None or entry.canonical_metric != v.canonical_metric:
                raise ValueError("canonical metric is not backed by the mapping registry known at recording time")
            if entry.dim is not None and entry.dim != v.quantity.unit.dim:
                raise ValueError("dimension contradicts the mapping template for this line")
        if v.relates_to is not None:
            if v.relates_to not in self.versions:
                raise ValueError("relation target unknown")
            target = self.versions[v.relates_to]
            if target.key != v.key or target.locator.doc_sha256 == v.locator.doc_sha256:
                raise ValueError("a relation links observations of the same economic fact in different documents")
        vid = v.version_id
        if vid in self.versions:
            raise ValueError("duplicate fact version")
        head = self.heads.get(v.lineage)
        if v.supersedes != head:
            raise ValueError("revision must supersede the current head of its observation (no forks)")
        if head is not None and ts(v.times.recorded_at) <= ts(self.versions[head].times.recorded_at):
            raise ValueError("revision recorded no later than its parent")
        self._append("FACT", vid, v.times.recorded_at)
        self.versions[vid] = v
        self.heads[v.lineage] = vid
        self.doc_ids[v.locator.doc_sha256] = v.source_doc_id
        return vid

    def add_artifact(self, data: bytes, recorded_at: str | None = None, binding: ArtifactBinding | None = None) -> str:
        """Register artifact BYTES (logged). Unbound or undated artifacts are kept as claims only."""
        if not isinstance(data, bytes):
            raise ValueError("artifact must be bytes")
        if binding is not None and not isinstance(binding, ArtifactBinding):
            raise ValueError("binding must be an ArtifactBinding")
        h = hashlib.sha256(data).hexdigest()
        self.artifact_registry._add({"sha256": h, "size": len(data), "binding": binding}, recorded_at)
        return h

    @property
    def artifacts(self):
        return {r["entry"]["sha256"] for r in self.artifact_registry._rows}

    def add_event(self, e: VerificationEvent):
        _ts_of("recorded_at", e.recorded_at)             # ADR-0056: read first; nothing is logged for a refused instant
        if e.fact_version_id not in self.versions or e.result not in {"PASS", "FAIL"}:
            raise ValueError("verification of unknown fact or bad result")
        if not set(e.dimensions) <= set(DIMENSIONS):
            raise ValueError("unknown dimension")
        self._append("EVENT", sha(asdict(e)), e.recorded_at)
        self.events.append(e)

    def add_nl09(self, e: Nl09Evidence):
        if e.recorded_at is not None:                    # undated evidence stays allowed (it never counts as of a time)
            _ts_of("recorded_at", e.recorded_at)
        if e.fact_version_id not in self.versions:
            raise ValueError("NL-09 evidence for unknown fact version")
        self._append("NL09", sha(asdict(e)), e.recorded_at)
        self.nl09.append(e)

    # ------------------------------------------------------------------ reading
    def lineage_history(self, lineage):
        out, vid = [], self.heads.get(lineage)
        while vid is not None:
            out.append(self.versions[vid])
            vid = self.versions[vid].supersedes
        return list(reversed(out))

    def history(self, key):
        out = [v for lin in self.heads if lin[:-1] == key for v in self.lineage_history(lin)]
        return sorted(out, key=lambda v: (ts(v.times.available_at), ts(v.times.recorded_at)))

    def _known(self, lineage, cut, require_recorded):
        known = [v for v in self.lineage_history(lineage)
                 if ts(v.times.available_at) <= cut and (not require_recorded or ts(v.times.recorded_at) <= cut)]
        return known[-1] if known else None

    def known_observations(self, t: str, *, require_recorded=True):
        cut = ts(t)
        out = [self._known(lin, cut, require_recorded) for lin in self.heads]
        return [v for v in out if v is not None]

    def backed(self, doc_sha256, authority, t):
        _ts_of("t", t)                       # ADR-0056: the cut is read even when UNKNOWN needs no registry
        return authority == "UNKNOWN" or self.docmeta.backs(doc_sha256, authority, t)

    def resolve(self, key, t: str, *, require_recorded=True) -> dict:
        from .view import LineageIndex          # local import: view imports this module
        index = LineageIndex(self, t, require_recorded=require_recorded)
        frame = {v.version_id: _Obs(v) for v in self.known_observations(t, require_recorded=require_recorded)}
        ctx = index.context(frame)
        r = resolve_observations(ctx.observations(lambda o: o.v.key == key),
                                 backed=lambda o: self.backed(o.doc, o.authority, t), target_of=ctx.target_of)
        if r["head"] is not None:
            r["head"] = r["head"].v
        return r

    def as_known_at(self, key, t: str):
        r = self.resolve(key, t)
        if r["status"] == "AMBIGUOUS":
            raise AmbiguousFact("AMBIGUOUS_OBSERVATIONS: " + ",".join(r["reasons"]))
        return r["head"]

    def as_public_at(self, key, t: str):
        r = self.resolve(key, t, require_recorded=False)
        if r["status"] == "AMBIGUOUS":
            raise AmbiguousFact("AMBIGUOUS_OBSERVATIONS: " + ",".join(r["reasons"]))
        return r["head"], "RETROSPECTIVE_NOT_DECISION_GRADE"

    # ------------------------------------------------------------------ status (as of, G1)
    def _trusted(self, e: VerificationEvent, v: FactVersion, at):
        """Trust and the bound artifact must be KNOWN (per the log) when the claim was recorded:
        a later registration never validates earlier evidence (no post-hoc choice of verifier)."""
        claim_at = e.recorded_at
        tv = self.trust.get(e.verifier_id, as_of=claim_at) if e.verifier_id else None
        if tv is None:
            return False, "VERIFIER_NOT_TRUSTED_AS_OF"
        if tv.provider != e.verifier_provider or e.method not in tv.methods:
            return False, "VERIFIER_METHOD_NOT_TRUSTED"
        art = self.artifact_registry.get(e.artifact_sha256, as_of=claim_at) if HEX64.fullmatch(e.artifact_sha256 or "") else None
        if art is None:
            return False, "ARTIFACT_NOT_KNOWN_AS_OF"
        b = art["binding"]
        if (b is None or b.fact_version_id != e.fact_version_id or b.locator_sha256 != sha(asdict(v.locator))
                or b.method != e.method or not set(e.dimensions) <= set(b.dimensions) or b.outcome != e.result
                or b.verifier_id != e.verifier_id):
            return False, "ARTIFACT_NOT_BOUND_TO_THIS_EVIDENCE"
        if e.verifier_provider == v.extractor_provider and e.verifier_provider != "deterministic_tool":
            return False, "SELF_VERIFICATION"
        if self.trust.revoked(e.verifier_id, as_of=at):
            return False, "VERIFIER_REVOKED_AS_OF"
        return True, "TRUSTED"

    def status(self, version_id: str, *, at: str | None = None) -> dict:
        return self._status(version_id, at)[0]

    def claims_not_counted(self, version_id: str, *, at: str | None = None) -> dict:
        return self._status(version_id, at)[1]

    def _status(self, version_id, at):
        cut = None if at is None else _ts_of("at", at)   # ADR-0056: a supplied cut is read even with nothing to compare
        v = self.versions[version_id]
        out = {d: "UNCHECKED" for d in DIMENSIONS}
        out["AVAILABILITY"] = "TIMESTAMPED_UNANCHORED"
        out["VALUE_TOKEN"] = "GAP_NL09_NOT_ACCEPTED"
        results, claims = {}, {}
        for e in self.events:
            if e.fact_version_id != version_id or (cut is not None and ts(e.recorded_at) > cut):
                continue
            ok, why = self._trusted(e, v, at)
            for d in e.dimensions:
                if ok and d in METHOD_CAPABILITY.get(e.method, frozenset()):
                    results.setdefault(d, set()).add((e.result, e.method))
                else:
                    claims[d] = f"CLAIM_NOT_COUNTED:{why if not ok else 'METHOD_CANNOT_ESTABLISH_DIMENSION'}"
        for e in self.nl09:
            if e.fact_version_id != version_id:
                continue
            if e.recorded_at is None or (cut is not None and ts(e.recorded_at) > cut):
                claims.setdefault("VALUE_TOKEN", "CLAIM_NOT_COUNTED:UNDATED_OR_AFTER_AS_OF")
                continue
            acc = self.acceptance.get(e.checker_sha256, as_of=e.recorded_at)   # acceptance logged by evidence time
            if acc is None or ts(acc.accepted_at) > ts(e.recorded_at):
                claims["VALUE_TOKEN"] = "CLAIM_NOT_COUNTED:CHECKER_NOT_ACCEPTED_AS_OF_EVIDENCE_TIME"
                continue
            mapped = {"PASS": "PASS", "FAIL": "FAIL"}.get(e.result, "UNSUPPORTED")
            results.setdefault("VALUE_TOKEN", set()).add((mapped, "NL09_TOKEN"))
        for d, rs in results.items():
            kinds = {r for r, _ in rs}
            if "PASS" in kinds and "FAIL" in kinds:
                out[d] = "CONFLICTED"
            elif "FAIL" in kinds:
                out[d] = "CONTRADICTED"
            elif kinds == {"UNSUPPORTED"}:
                out[d] = "AMBIGUOUS:NL09_UNSUPPORTED"
            else:
                out[d] = "VERIFIED:" + "+".join(sorted(m for r, m in rs if r == "PASS"))
        return out, claims
