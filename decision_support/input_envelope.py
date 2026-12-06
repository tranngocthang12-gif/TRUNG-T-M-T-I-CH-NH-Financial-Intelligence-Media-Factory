"""ADR-0036 phase C: admission of a retained input envelope (UNIT_V1, contract ADR0036_INPUT_ENVELOPE_CONTRACT_V1R1).

SYNTHETIC ONLY. Contract: docs/PUBLIC_INPUT_ENVELOPE_CONTRACT.md. Normative fixtures: tests/_input_envelope_units.py
(never imported here). Two independent verdicts over the same wire bytes and an external expected pin:
  * admit_structure -> kind "P": C1-C10, then policy template and the native K5 + market gate;
  * admit_semantics -> kind "S": C1-C10, then S1-S11 (declaration, expected inventory, native reads, obligations,
    closure, alternatives, EVIDENCE_ONLY claims).
The retained prefix is replayed into a fresh scratch FactStore through the native public writers only; the caller's
store is never read or written, nothing is written to the filesystem, and no decision, valuation or analysis function
is called. A receipt is not a decision, not an availability anchor and not a source authentication.

Standing locks, never raised by an admission: economic_edge=NOT_VALIDATED, real_case_authorized=false,
decision_authorized=false, execution_available=false, actual_executable_quantity=0, causal_attribution=NOT_IDENTIFIED,
REAL_CASE_PIT_ADAPTER_NOT_READY, B1_NARROW_PREACTIVATION_STOP, Q15 NOT_RUN, Q16 NO_RELEASE.
"""
from dataclasses import asdict, fields, is_dataclass
from datetime import date, timedelta
from decimal import Decimal
from math import comb
import hashlib
import json
import pathlib
import re
import sys
import types
import typing

from . import q05q07_slice as _K5
from . import q08q10_slice as _Q8
from .q0607 import constraints as _C
from .q0607 import paper as _PP
from .q0607 import synth as _SY
from .q0607.constraints import interp_from
from .q0607.facts_v2 import FactStore, FactVersion, LineItem, Locator, Nl09Evidence, Period, Times, VerificationEvent, ts
from .q0607.facts_v2 import sha as _nsha
from .q0607.registry import (METHOD_CAPABILITY, AcceptedChecker, ArtifactBinding, DocMeta, MappingEntry, Revocation,
                             TrustedVerifier)
from .q0607.units import Quantity, Rounding, Unit

# ----------------------------------------------------------------------------------------------- identifiers (§1)
UNIT_ID = "UNIT_V1"
CONTRACT_ID = "ADR0036_INPUT_ENVELOPE_CONTRACT_V1R1"
ENVELOPE_SCHEMA = "Q0506_RETAINED_INPUT_ENVELOPE_V1"
PIN_SCHEMA = "Q0506_EXPECTED_PIN_V1"
RECEIPT_SCHEMA = "Q0506_ADMISSION_RECEIPT_V1R1"
REPLAY_SCHEMA = "Q0506_REPLAY_V1"
SOURCE_SCHEMA = "UNIT_V1_SOURCE_V1R1"
ARTIFACT_SCHEMA = "UNIT_V1_ARTIFACT_V1"
AUTHORITY_SCHEMA = "UNIT_V1_AUTHORITY_V1R1"
DECLARATION_SCHEMA = "UNIT_V1_DECLARATION_V1R1"
POLICY_SCHEMA = "UNIT_V1_POLICY_V1"
NAMESPACE = "SYNTHETIC"
ZERO = "0" * 64
LIMITS = {"wire_bytes": 16 * 2 ** 20, "blob_bytes": 2 * 2 ** 20, "blobs_total_bytes": 6 * 2 ** 20, "blob_records": 4096,
          "log_rows": 8192, "distinct_keys": 8192, "depth": 64, "alternatives": 20000}
FAMILIES = ("IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE", "ANCHORS", "HEADERS", "FILING", "DOMAIN")
ENABLED = frozenset(FAMILIES)
DIMS7 = ("ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN")
ROLE_MEDIA = {"SOURCE": "application/json", "ARTIFACT": "application/json", "AUTHORITY": "application/json",
              "DECLARATION": "application/json", "MAPPING_TEXT": "text/plain",
              "K5_RAW": "application/octet-stream", "K5_CALENDAR": "application/octet-stream",
              "K5_CHECKPOINT_JOURNAL": "application/octet-stream", "K5_CONTEXT": "application/octet-stream",
              "K5_CATALOG": "application/octet-stream", "MARKET_DECLARATION": "application/json",
              "MARKET_MAPPING": "application/json", "POLICY_TEMPLATE": "application/json"}
MARKET_ROLES = ("K5_RAW", "K5_CALENDAR", "K5_CHECKPOINT_JOURNAL", "K5_CONTEXT", "K5_CATALOG", "MARKET_DECLARATION",
                "MARKET_MAPPING")
JSON_ROLES = frozenset(r for r, m in ROLE_MEDIA.items() if m == "application/json")
CONSUMER_PURPOSE = {"V3_DERIVE_INPUTS": "ENTRY", "Q08_READ_Q06": "ANALYSIS"}
REQUIRED_RISKS = {"V3_DERIVE_INPUTS": ("V3_FCFF_PROXY", "V3_NET_DEBT_PROXY"),
                  "Q08_READ_Q06": ("Q08_DILUTION_DECLARED", "Q08_DOMESTIC_ALLOCATION_ASSUMED", "Q08_NWC_RATIO_ASSUMED")}
RECEIPT_LIMITS = {"admission_scope": "SYNTHETIC_UNIT_V1_ONLY", "economic_edge": "NOT_VALIDATED", "real_case_authorized": False,
                  "decision_authorized": False, "execution_available": False, "causal_attribution": "NOT_IDENTIFIED",
                  "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY", "source_authentic": "NOT_ESTABLISHED",
                  "availability": "TIMESTAMPED_UNANCHORED"}
FILING_SOURCE = "SYNTHETIC_FILING_INDEX"
POLICY_TEMPLATE_PATH = "examples/decision_case.synthetic.json"
STRING_MAX_BYTES = 4096
RELATIONS_PRINTED = ("ORIGINAL", "REPEAT", "RESTATEMENT", "UNCLASSIFIED")

# Reason code -> class (§10): "R" refuses, "B" blocks (unknown). Equal to the builder's REASON_CLASS.
REASON_CLASS = {
    "WIRE_LIMIT_BYTES": "B", "WIRE_BOM": "R", "WIRE_NOT_UTF8": "R", "WIRE_DEPTH_LIMIT": "B", "WIRE_JSON_INVALID": "R",
    "WIRE_DUPLICATE_KEY": "R", "WIRE_FLOAT_OR_CONSTANT": "R", "WIRE_NOT_CANONICAL": "R",
    "BLOB_LIMIT_COUNT": "B", "BLOB_LIMIT_BYTES": "B", "BLOB_LIMIT_TOTAL": "B", "PREFIX_LIMIT_ROWS": "B",
    "WIRE_SCHEMA": "R", "NAMESPACE_NOT_SUPPORTED": "R", "PURPOSE_NOT_SUPPORTED": "R", "CONSUMER_NOT_SUPPORTED": "R",
    "CONSUMER_CONFIG_MISMATCH": "R", "PIN_MISSING": "R", "PIN_MALFORMED": "R", "PIN_MISMATCH": "R",
    "BLOB_SHA256_MISMATCH": "R", "BLOB_SIZE_MISMATCH": "R", "BLOB_DUPLICATE": "R", "BLOB_ROLE_CARDINALITY": "R",
    "BLOB_MALFORMED": "R", "PREFIX_PAYLOAD_INVALID": "R", "ARTIFACT_BYTES_MISSING": "B",
    "PREFIX_COUNT_MISMATCH": "R", "PREFIX_SEQ_INVALID": "R", "PREFIX_IDENT_MISMATCH": "R", "PREFIX_CHAIN_MISMATCH": "R",
    "PREFIX_HEAD_MISMATCH": "R", "PREFIX_ROW_AFTER_CUTOFF": "R", "PREFIX_REPLAY_REJECTED": "R",
    "PREFIX_REPLAY_DIVERGED": "R", "BLOB_UNREFERENCED": "R", "SOURCE_BYTES_MISSING": "B", "MAPPING_TEXT_MISSING": "B",
    "AUTHORITY_ROW_UNDECLARED": "R", "ARTIFACT_CONTENT_MISMATCH": "R", "SOURCE_LOCATOR_NOT_FOUND": "R",
    "SOURCE_LOCATOR_NOT_UNIQUE": "R", "SOURCE_TOKEN_MISMATCH": "R", "SOURCE_FIELD_MISMATCH": "R",
    "POLICY_TEMPLATE_MISMATCH": "R", "MARKET_K5_ERROR": "R", "MARKET_GATE": "R",
    "DECLARATION_MISSING": "B", "DECLARATION_CONSUMER_MISMATCH": "R", "LIMIT_KEYS": "B",
    "SCOPE_COVERAGE_NOT_COMPLETE": "B", "FAMILY_UNDECLARED": "B", "APPLICABILITY_UNKNOWN": "B",
    "NOT_APPLICABLE_WITHOUT_BASIS": "B", "APPLICABILITY_CONTRADICTED": "R", "RISK_UNDECLARED": "B",
    "RISK_CERTIFICATION_NOT_SUPPORTED": "R", "REQUIRED_RELATION_OUTSIDE_NATIVE_CATALOGUE": "B",
    "SCOPE_CELL_WITHOUT_FACT": "R", "SCOPE_FACT_UNDECLARED": "B", "ROSTER_READ_COUNT": "R",
    "ROSTER_SELECTOR_MISMATCH": "R", "READ_NOT_RESOLVED": "B", "READ_HEAD_MISMATCH": "R",
    "CANDIDATE_SET_MISMATCH": "R", "ECONOMIC_KEY_MISMATCH": "R", "MAPPING_CROSSWALK_MISMATCH": "R",
    "READER_FAILED": "B", "READER_BLOCKED": "B", "DERIVED_LEAVES_MISMATCH": "R", "REQUIRED_OPERAND_ABSENT": "R",
    "OPERAND_ROLE_MISMATCH": "R", "REQUIRED_INSTANCE_ABSENT": "R", "INSTANCE_UNKNOWN": "B",
    "INSTANCE_CONTRADICTED": "R", "UNDECLARED_NATIVE_INSTANCE": "B", "CLOSURE_UNDECLARED_DEPENDENCY": "B",
    "DECLARED_SUPPORT_OUTSIDE_CLOSURE": "R", "LIMIT_ALTERNATIVES": "B", "ARTIFACT_LOCATOR_MISMATCH": "R",
    "EVIDENCE_NOT_ESTABLISHED": "B", "EVIDENCE_CONTRADICTED": "R", "EVIDENCE_CONFLICTED": "R",
    "NATIVE_STATUS_INCONSISTENT": "R",
    "AUTHORITY_DECLARATION_UNMATCHED": "R", "EVIDENCE_ADVERSE_UNRESOLVED": "B", "SCOPE_CELL_UNDECLARED": "B",
    "SCOPE_CELL_NOT_EXPECTED": "R", "OBLIGATION_UNDECLARED": "B", "OBLIGATION_NOT_EXPECTED": "R",
    "APPLICABILITY_AMBIGUOUS": "B"}

PIN_FIELDS = ("envelope_schema", "contract", "unit", "namespace", "purpose", "cutoff", "consumer_sha256", "prefix_count",
              "prefix_head", "envelope_sha256", "envelope_size", "blob_set_sha256", "authority_sha256",
              "declaration_sha256", "policy_sha256", "market_sha256")

MODULE_PATH = "decision_support/input_envelope.py"
NATIVE_CODE = ("decision_support/__init__.py", "decision_support/decision.py", "decision_support/experience.py",
               "decision_support/facts.py", "decision_support/macro_bridge.py", "decision_support/market_custody.py",
               "decision_support/market_evidence.py", "decision_support/market_snapshot.py",
               "decision_support/market_temporal.py", "decision_support/market_window.py",
               "decision_support/q05q07_slice.py", "decision_support/q0607/__init__.py",
               "decision_support/q0607/constraints.py", "decision_support/q0607/facts_v2.py",
               "decision_support/q0607/hypothesis.py", "decision_support/q0607/kernel.py",
               "decision_support/q0607/paper.py", "decision_support/q0607/postmortem.py",
               "decision_support/q0607/registry.py", "decision_support/q0607/synth.py", "decision_support/q0607/units.py",
               "decision_support/q0607/view.py", "decision_support/q08q10_slice.py", "decision_support/scenarios.py",
               "decision_support/valuation.py", "decision_support/valuation_constrained.py", POLICY_TEMPLATE_PATH)
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _read_root(rel) -> bytes:
    return (ROOT / rel).read_bytes()       # read only ("rb")


def _code_pin():
    return {"module": MODULE_PATH, "module_sha256": hashlib.sha256(_read_root(MODULE_PATH)).hexdigest(),
            "native": {p: hashlib.sha256(_read_root(p)).hexdigest() for p in NATIVE_CODE}}


CODE = _code_pin()          # computed once, at import (deterministic: content only, no clock/path/host)


# ----------------------------------------------------------------------------------------------- D1: canonical JSON
def cj(obj) -> bytes:
    """Canonical JSON (§2): UTF-8, no BOM, sorted keys, compact, no NaN."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def receipt_bytes(receipt: dict) -> bytes:
    return cj(receipt)


class WireError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _depth_scan(text: str) -> int:
    """Maximum nesting of [ and { outside JSON strings, before parsing (§2 step 4)."""
    depth = top = 0
    in_str = esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
            if depth > top:
                top = depth
        elif ch in "]}":
            depth -= 1
    return top


def _strict_load(data, *, depth_limit=LIMITS["depth"]):
    """Decoder order (§2): bytes, BOM, UTF-8, depth, JSON (duplicate key, float/constant), canonical round trip."""
    if not isinstance(data, (bytes, bytearray)):
        raise WireError("WIRE_JSON_INVALID")
    data = bytes(data)
    if data[:3] == b"\xef\xbb\xbf":
        raise WireError("WIRE_BOM")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise WireError("WIRE_NOT_UTF8") from None
    if _depth_scan(text) > depth_limit:
        raise WireError("WIRE_DEPTH_LIMIT")

    def pairs(ps):
        out = {}
        for k, v in ps:
            if k in out:
                raise WireError("WIRE_DUPLICATE_KEY")
            out[k] = v
        return out

    def refuse(_):
        raise WireError("WIRE_FLOAT_OR_CONSTANT")
    try:
        obj = json.loads(text, object_pairs_hook=pairs, parse_float=refuse, parse_constant=refuse)
    except WireError:
        raise
    except (ValueError, RecursionError):
        raise WireError("WIRE_JSON_INVALID") from None
    if cj(obj) != data:
        raise WireError("WIRE_NOT_CANONICAL")
    return obj


# ----------------------------------------------------------------------------------------------- typed codec (§2)
TYPED = {c.__name__: c for c in (FactVersion, LineItem, Period, Quantity, Unit, Rounding, Locator, Times,
                                 VerificationEvent, Nl09Evidence, MappingEntry, TrustedVerifier, Revocation,
                                 AcceptedChecker, DocMeta, ArtifactBinding)}
KIND_TYPES = {"FACT": ("FactVersion",), "EVENT": ("VerificationEvent",), "NL09": ("Nl09Evidence",),
              "MAPPING": ("MappingEntry",), "TRUST": ("TrustedVerifier", "Revocation"),
              "ACCEPTANCE": ("AcceptedChecker",), "DOCMETA": ("DocMeta",), "ARTIFACT": ("ArtifactEntry",)}
DECIMAL_RE = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
HEX64 = re.compile(r"[0-9a-f]{64}")


def enc(o):
    """Typed encoding of a native dataclass: {"@type": ClassName, field: value...}."""
    if is_dataclass(o) and not isinstance(o, type):
        out = {"@type": type(o).__name__}
        for f in fields(o):
            v = getattr(o, f.name)
            if isinstance(v, Decimal):
                out[f.name] = format(v, "f")
            elif isinstance(v, (set, frozenset)):
                out[f.name] = sorted(v)
            elif isinstance(v, tuple):
                out[f.name] = list(v)
            else:
                out[f.name] = enc(v)
        return out
    if o is None or isinstance(o, (str, bool, int)):
        return o
    raise TypeError(type(o).__name__)


def _dec_value(ann, v):
    origin = typing.get_origin(ann)
    if origin in (types.UnionType, typing.Union):
        args = typing.get_args(ann)
        if v is None and type(None) in args:
            return None
        rest = [a for a in args if a is not type(None)]
        if len(rest) != 1:
            raise ValueError("TYPED_UNION")
        return _dec_value(rest[0], v)
    if ann is Decimal:
        if type(v) is not str or not DECIMAL_RE.fullmatch(v) or v == "-0" or v.startswith("-0.") and Decimal(v) == 0:
            raise ValueError("TYPED_DECIMAL")
        return Decimal(v)
    if ann is str or ann is int or ann is bool:
        if type(v) is not ann:
            raise ValueError("TYPED_SCALAR")
        return v
    if ann is frozenset:
        if type(v) is not list or not all(type(x) is str for x in v) or v != sorted(set(v)):
            raise ValueError("TYPED_FROZENSET")
        return frozenset(v)
    if ann is tuple or origin is tuple:
        if type(v) is not list or not all(type(x) is str for x in v):
            raise ValueError("TYPED_TUPLE")
        return tuple(v)
    if isinstance(ann, type) and is_dataclass(ann):
        return dec(v, (ann.__name__,))
    raise ValueError("TYPED_ANNOTATION")


def dec(obj, want=None):
    """Strict typed decode: exact field set and scalar types, native constructor validation, enc(dec(x)) == x."""
    if type(obj) is not dict or type(obj.get("@type")) is not str:
        raise ValueError("TYPED_OBJECT")
    name = obj["@type"]
    if want is not None and name not in want:
        raise ValueError("TYPED_KIND")
    if name == "ArtifactEntry":
        if set(obj) != {"@type", "sha256", "size", "binding"} or type(obj["sha256"]) is not str \
                or type(obj["size"]) is not int or obj["size"] < 0:
            raise ValueError("TYPED_FIELDS")
        b = None if obj["binding"] is None else dec(obj["binding"], ("ArtifactBinding",))
        return {"sha256": obj["sha256"], "size": obj["size"], "binding": b}
    cls = TYPED.get(name)
    if cls is None:
        raise ValueError("TYPED_UNKNOWN")
    fs = fields(cls)
    if set(obj) != {"@type"} | {f.name for f in fs}:
        raise ValueError("TYPED_FIELDS")
    out = cls(**{f.name: _dec_value(f.type, obj[f.name]) for f in fs})
    if enc(out) != obj:
        raise ValueError("TYPED_ROUND_TRIP")
    return out


def _payload_enc(kind, p):
    if kind == "ARTIFACT":
        return {"@type": "ArtifactEntry", "sha256": p["sha256"], "size": p["size"],
                "binding": None if p["binding"] is None else enc(p["binding"])}
    return enc(p)


def _row_ident(kind, x):
    """Native row identity (§3): FACT version_id; ARTIFACT bytes sha; others sha(asdict(entry))."""
    if kind == "FACT":
        return x.version_id
    if kind == "ARTIFACT":
        return x["sha256"]
    return _nsha(asdict(x))


# ----------------------------------------------------------------------------------------------- tokens (§4)
_TOKEN = re.compile(r"\((0|[1-9][0-9]*)(\.[0-9]+)?\)|(-)?(0|[1-9][0-9]*)(\.[0-9]+)?")


def parse_token(tok):
    """Printed token grammar: NUM | '(' NUM ')' | '-' NUM; negative zero refused (None)."""
    m = _TOKEN.fullmatch(tok) if isinstance(tok, str) else None
    if m is None:
        return None
    if m.group(1) is not None:
        d, neg = Decimal(m.group(1) + (m.group(2) or "")), True
    else:
        d, neg = Decimal(m.group(4) + (m.group(5) or "")), m.group(3) is not None
    if neg and d == 0:
        return None
    return -d if neg else d


def _sign_of(d) -> str:
    return "+" if d > 0 else "-" if d < 0 else "0"


def _cs(cell) -> str:
    return "|".join(cell)


# ----------------------------------------------------------------------------------------------- observed identity (§5)
def _str_or_none(x):
    return x if type(x) is str else None


def observed_identity(wire: bytes) -> dict:
    """Identity of the wire bytes as observed (§5); equal to the builder's observed_identity."""
    if isinstance(wire, bytearray):
        wire = bytes(wire)
    if not isinstance(wire, bytes):
        return {"decoded": False, "envelope_sha256": None, "envelope_size": None}
    base = {"envelope_sha256": h(wire), "envelope_size": len(wire)}
    try:
        if len(wire) > LIMITS["wire_bytes"]:
            raise WireError("WIRE_LIMIT_BYTES")
        obj = _strict_load(wire)
    except WireError:
        return {"decoded": False, **base}
    if type(obj) is not dict:
        obj = {}
    out = {"decoded": True, "envelope_schema": _str_or_none(obj.get("schema"))}
    for k in ("contract", "unit", "namespace", "purpose", "cutoff"):
        out[k] = _str_or_none(obj.get(k))
    out["consumer_sha256"] = h(cj(obj["consumer"])) if "consumer" in obj else None
    prefix = obj.get("prefix") if type(obj.get("prefix")) is dict else {}
    rows = prefix.get("rows")
    if type(rows) is list:
        out["prefix_count"] = len(rows)
        if not rows:
            out["prefix_head"] = ZERO
        else:
            last = rows[-1]
            out["prefix_head"] = _str_or_none(last.get("chain")) if type(last) is dict else None
    else:
        out["prefix_count"] = out["prefix_head"] = None
    blobs = obj.get("blobs")
    ok = type(blobs) is list and all(type(b) is dict and type(b.get("role")) is str and type(b.get("sha256")) is str
                                     and type(b.get("size")) is int for b in blobs)
    out["blob_set_sha256"] = h(cj(sorted([b["role"], b["sha256"], b["size"]] for b in blobs))) if ok else None

    def single(role):
        if not ok:
            return None
        hits = [b["sha256"] for b in blobs if b["role"] == role]
        return hits[0] if len(hits) == 1 else None
    out["authority_sha256"] = single("AUTHORITY")
    out["declaration_sha256"] = single("DECLARATION")
    out["policy_sha256"] = single("POLICY_TEMPLATE")
    mk = sorted([b["role"], b["sha256"]] for b in blobs if b["role"] in MARKET_ROLES) if ok else None
    out["market_sha256"] = h(cj(mk)) if mk else None
    out.update(base)
    return out


# ----------------------------------------------------------------------------------------------- pack (§12)
def _log_payloads(store):
    by_seq = {}
    for reg in (store.mapping, store.trust, store.acceptance, store.docmeta, store.artifact_registry):
        for r in reg._rows:
            by_seq[r["seq"]] = r["entry"]
    events, nl09, out = iter(store.events), iter(store.nl09), []
    for i, e in enumerate(store.log):
        k = e["kind"]
        out.append(store.versions[e["id"]] if k == "FACT" else next(events) if k == "EVENT"
                   else next(nl09) if k == "NL09" else by_seq[i])
    return out


def _log_rows(store, n):
    rows = []
    for i, (e, p) in enumerate(zip(store.log, _log_payloads(store))):
        rows.append({"seq": i, "kind": e["kind"], "id": e["id"], "recorded_at": e["recorded_at"], "prev": e["prev"],
                     "chain": e["chain"], "payload": _payload_enc(e["kind"], p)})
    return rows[:n]


def pack(store, *, cutoff, purpose, consumer, blobs, prefix_count=None) -> bytes:
    """Producer packing (§12): stores only producer bytes. Refuses unknown roles, duplicate (role, bytes) records,
    a prefix count outside the log and any ARTIFACT row of the prefix whose bytes are not supplied."""
    n = len(store.log) if prefix_count is None else prefix_count
    if type(n) is not int or not 0 <= n <= len(store.log):
        raise ValueError("PACK_PREFIX_COUNT")
    rows = _log_rows(store, n)
    recs, seen = [], set()
    for role, data in blobs:
        if role not in ROLE_MEDIA or not isinstance(data, bytes):
            raise ValueError("PACK_BLOB_ROLE")
        if (role, h(data)) in seen:
            raise ValueError("PACK_BLOB_DUPLICATE")
        seen.add((role, h(data)))
        recs.append({"role": role, "media_type": ROLE_MEDIA[role], "sha256": h(data), "size": len(data),
                     "data_hex": data.hex()})
    have = {r["sha256"] for r in recs if r["role"] == "ARTIFACT"}
    for r in rows:
        if r["kind"] == "ARTIFACT" and r["id"] not in have:
            raise ValueError("PACK_ARTIFACT_BYTES_MISSING")
    recs.sort(key=lambda b: (b["role"], b["sha256"]))
    return cj({"schema": ENVELOPE_SCHEMA, "contract": CONTRACT_ID, "unit": UNIT_ID, "namespace": store.namespace,
               "purpose": purpose, "cutoff": cutoff, "consumer": consumer,
               "prefix": {"count": n, "head": rows[-1]["chain"] if rows else ZERO, "rows": rows}, "blobs": recs})


# ----------------------------------------------------------------------------------------------- small validators
def _is_int(x):
    return type(x) is int


def _is_hex64(x):
    return type(x) is str and HEX64.fullmatch(x) is not None


def _is_ts(x):
    if type(x) is not str:
        return False
    try:
        ts(x)
    except (ValueError, TypeError):
        return False
    return True


def _is_hex_bytes(x):
    return type(x) is str and len(x) % 2 == 0 and x.strip("0123456789abcdef") == ""


def _is_cell(x):
    return type(x) is list and len(x) == 3 and all(type(c) is str for c in x)


def _is_str_list(x):
    return type(x) is list and all(type(c) is str for c in x)


class _Malformed(Exception):
    pass


def _need(cond):
    if not cond:
        raise _Malformed()


def _exact(d, keys):
    _need(type(d) is dict and set(d) == set(keys))


# ----------------------------------------------------------------------------------------------- blob documents (§4)
def _v_unit(u):
    _exact(u, ("dim", "currency", "scale_exp"))
    _need(type(u["dim"]) is str and (u["currency"] is None or type(u["currency"]) is str) and _is_int(u["scale_exp"]))


def _v_round(r):
    _exact(r, ("policy", "step_exp"))
    _need(type(r["policy"]) is str and _is_int(r["step_exp"]))


def _v_source(d):
    _exact(d, ("schema", "namespace", "source_doc_id", "entity", "tables"))
    _need(d["schema"] == SOURCE_SCHEMA and d["namespace"] == NAMESPACE and type(d["source_doc_id"]) is str
          and type(d["entity"]) is str and type(d["tables"]) is list)
    for t in d["tables"]:
        _exact(t, ("table_id", "page", "statement", "regime", "scope", "period", "period_header", "scope_header",
                   "col_label", "row_codes_printed", "unit", "rounding", "relation", "rows"))
        _need(type(t["table_id"]) is str and _is_int(t["page"]) and type(t["statement"]) is str
              and type(t["regime"]) is str and type(t["scope"]) is str and type(t["col_label"]) is str
              and type(t["row_codes_printed"]) is bool and t["relation"] in RELATIONS_PRINTED
              and (t["period_header"] is None or type(t["period_header"]) is str)
              and (t["scope_header"] is None or type(t["scope_header"]) is str) and type(t["rows"]) is list)
        _exact(t["period"], ("start", "end", "basis"))
        _need(all(type(t["period"][k]) is str for k in ("start", "end", "basis")))
        _v_unit(t["unit"])
        if t["rounding"] is not None:
            _v_round(t["rounding"])
        for r in t["rows"]:
            _exact(r, ("row_label", "row_code", "token", "unit", "rounding"))
            _need(type(r["row_label"]) is str and type(r["row_code"]) is str and parse_token(r["token"]) is not None)
            if r["unit"] is not None:
                _v_unit(r["unit"])
            if r["rounding"] is not None:
                _v_round(r["rounding"])


def _v_artifact(d):
    _exact(d, ("schema", "fact_version_id", "locator_sha256", "method", "verifier_id", "outcome", "dimensions",
               "source", "readback"))
    _need(d["schema"] == ARTIFACT_SCHEMA and type(d["fact_version_id"]) is str and type(d["locator_sha256"]) is str
          and type(d["method"]) is str and (d["verifier_id"] is None or type(d["verifier_id"]) is str)
          and type(d["outcome"]) is str and _is_str_list(d["dimensions"]) and type(d["readback"]) is dict
          and set(d["readback"]) <= set(DIMS7))
    _exact(d["source"], ("doc_sha256", "page", "table_id", "row_label", "col_label"))
    s = d["source"]
    _need(type(s["doc_sha256"]) is str and _is_int(s["page"]) and type(s["table_id"]) is str
          and type(s["row_label"]) is str and (s["col_label"] is None or type(s["col_label"]) is str))


_GEN = []


def _generator_mappings():
    """V1R1 §4: the only authorized SYNTHETIC mapping content: synth.fixture_mapping(), generator order."""
    if not _GEN:
        _GEN.append([{"entry": enc(e), "recorded_at": _SY.MAPPING_KNOWN_AT} for e in _SY.fixture_mapping().entries])
    return _GEN[0]


def _v_authority(d):
    _exact(d, ("schema", "namespace", "verifiers", "accepted_checkers", "mapping_status", "mapping_texts",
               "filing_index_sources", "mappings", "filings"))
    _need(d["schema"] == AUTHORITY_SCHEMA and d["namespace"] == NAMESPACE and d["mapping_status"] == "SYNTHETIC_FIXTURE")
    _need(type(d["verifiers"]) is list and type(d["accepted_checkers"]) is list and type(d["mappings"]) is list
          and type(d["filings"]) is list and _is_str_list(d["filing_index_sources"])
          and type(d["mapping_texts"]) is list and all(_is_hex64(x) for x in d["mapping_texts"]))
    try:
        vs = [dec(v, ("TrustedVerifier",)) for v in d["verifiers"]]
        cs = [dec(a, ("AcceptedChecker",)) for a in d["accepted_checkers"]]
    except (ValueError, TypeError):
        raise _Malformed() from None
    _need([v.verifier_id for v in vs] == sorted(v.verifier_id for v in vs))
    _need([a.checker_sha256 for a in cs] == sorted(a.checker_sha256 for a in cs))
    if d["mappings"]:
        _need(d["mappings"] == _generator_mappings() and d["mapping_texts"] == [_SY.FIXTURE_TEXT_SHA])
    else:
        _need(d["mapping_texts"] == [])
    keys = []
    for f in d["filings"]:
        _exact(f, ("entry", "recorded_at"))
        _need(f["recorded_at"] is None or _is_ts(f["recorded_at"]))
        try:
            m = dec(f["entry"], ("DocMeta",))
        except (ValueError, TypeError):
            raise _Malformed() from None
        _need(m.source in d["filing_index_sources"])
        keys.append((f["entry"]["doc_sha256"], cj(f["entry"])))
    _need(keys == sorted(keys))


KIND_FAMILY = {**{k: "IDENTITY" for k in (*_C.B01_IDENTITIES, *_C.B02_IDENTITIES, *_C.B03_IDENTITIES)},
               "CASH_LINK": "CROSS_STATEMENT", "CASH_LINK_XREPORT": "CROSS_STATEMENT", "PERIOD_AGG": "PERIOD_AGG",
               "COMPARATIVE": "COMPARATIVE", "TEMPORAL": "ANCHORS", "ROW_CODE": "ANCHORS", "PAR": "ANCHORS",
               "SCOPE_SIGNATURE": "ANCHORS", "PERIOD_HEADER": "HEADERS", "SCOPE_HEADER": "HEADERS",
               "FILING_PERIOD": "FILING", "FILING_SCOPE": "FILING", "DOMAIN_NONNEG": "DOMAIN",
               "DOMAIN_PAR_POSITIVE": "DOMAIN", "DOMAIN_OUT_LE_ISSUED": "DOMAIN"}


def _v_declaration(d):
    _exact(d, ("schema", "consumer", "coverage", "families", "scope", "roster", "derived", "support", "obligations",
               "not_checked", "risks"))
    _need(d["schema"] == DECLARATION_SCHEMA and type(d["consumer"]) is str
          and d["coverage"] in ("COMPLETE", "PARTIAL", "UNKNOWN") and type(d["families"]) is dict)
    for fam, v in d["families"].items():
        _need(fam in FAMILIES)
        _exact(v, ("status", "basis"))
        _need(v["status"] in ("APPLICABLE", "NOT_APPLICABLE", "UNKNOWN") and type(v["basis"]) is str)
    _need(type(d["scope"]) is list)
    for s in d["scope"]:
        _exact(s, ("doc", "table_id", "rows"))
        _need(type(s["doc"]) is str and type(s["table_id"]) is str and _is_str_list(s["rows"]))
    _need(type(d["roster"]) is list)
    for r in d["roster"]:
        _exact(r, ("read", "selector", "head", "candidates", "economic_key", "metric"))
        _need(type(r["read"]) is str and _is_cell(r["head"]) and type(r["candidates"]) is list
              and all(_is_cell(c) for c in r["candidates"]) and type(r["economic_key"]) is list)
        sel = r["selector"]
        _exact(sel, ("key", "period", "entity", "scope", "currency", "dim"))
        _need(_is_str_list(sel["key"]) and len(sel["key"]) == 3 and _is_str_list(sel["period"])
              and len(sel["period"]) == 2 and all(type(sel[k]) is str for k in ("entity", "scope", "currency", "dim")))
        m = r["metric"]
        _need(type(m) is dict and m.get("kind") in ("CANONICAL", "UNMAPPED"))
        if m["kind"] == "CANONICAL":
            _exact(m, ("kind", "id", "mapping"))
            _exact(m["mapping"], ("regime", "statement", "row_code", "canonical_metric"))
            _need(all(type(x) is str for x in m["mapping"].values()))
        else:
            _exact(m, ("kind", "id"))
        _need(type(m["id"]) is str)
    _need(type(d["derived"]) is list)
    for x in d["derived"]:
        _exact(x, ("name", "inputs"))
        _need(type(x["name"]) is str and _is_str_list(x["inputs"]))
    _need(type(d["support"]) is list and all(_is_cell(c) for c in d["support"]))
    _need(type(d["obligations"]) is list)
    for o in d["obligations"]:
        _exact(o, ("id", "family", "kind", "operands"))
        _need(type(o["id"]) is str and o["family"] in FAMILIES and KIND_FAMILY.get(o["kind"]) == o["family"]
              and type(o["operands"]) is list)
        for op in o["operands"]:
            _exact(op, ("role", "cell"))
            _need(type(op["role"]) is str and _is_cell(op["cell"]))
    _need(type(d["not_checked"]) is list)
    for x in d["not_checked"]:
        _exact(x, ("id", "relation", "required", "reason"))
        _need(type(x["id"]) is str and type(x["relation"]) is str and type(x["required"]) is bool
              and x["reason"] == "OUTSIDE_NATIVE_CATALOGUE")
    _need(type(d["risks"]) is list)
    for x in d["risks"]:
        _exact(x, ("id", "certified", "basis"))
        _need(type(x["id"]) is str and type(x["certified"]) is bool and type(x["basis"]) is str)


def _v_policy(d):
    _exact(d, ("schema", "source_template", "source_template_sha256", "rules"))
    _need(d["schema"] == POLICY_SCHEMA and type(d["source_template"]) is str and type(d["source_template_sha256"]) is str)
    _exact(d["rules"], ("max_quote_age_hours", "max_market_age_days"))
    _need(all(_is_int(v) for v in d["rules"].values()))


DOC_VALIDATORS = {"SOURCE": _v_source, "ARTIFACT": _v_artifact, "AUTHORITY": _v_authority,
                  "DECLARATION": _v_declaration, "POLICY_TEMPLATE": _v_policy,
                  "MARKET_DECLARATION": lambda d: None, "MARKET_MAPPING": lambda d: None}


# ----------------------------------------------------------------------------------------------- S helpers (§8)
def _distinct_keys(decl):
    """§7 LIMIT_KEYS count: distinct cells (scope rows, support, operands, roster heads/candidates) + entries."""
    cells = {_cs([s["doc"], s["table_id"], r]) for s in decl["scope"] for r in s["rows"]}
    cells |= {_cs(c) for c in decl["support"]}
    cells |= {_cs(o["cell"]) for ob in decl["obligations"] for o in ob["operands"]}
    cells |= {_cs(r["head"]) for r in decl["roster"]} | {_cs(c) for r in decl["roster"] for c in r["candidates"]}
    return len(cells) + sum(len(decl[k]) for k in ("roster", "obligations", "derived", "not_checked", "risks"))


V3_TEMPLATE = {("B03", "FY"), ("B01", "INSTANT"), ("NOTE_SHARES", "INSTANT")}
IDENTITY_LIB = {"B01": _C.B01_IDENTITIES, "B02": _C.B02_IDENTITIES, "B03": _C.B03_IDENTITIES}


def _cell_unit(t, r):
    u = r["unit"] or t["unit"]
    return (u["dim"], u["currency"], u["scale_exp"])


def _next_day(d):
    return (date.fromisoformat(d) + timedelta(days=1)).isoformat()


def _expected_inventory(sources, auth, cons):
    """V1R1 §8 S2a, from the raw SOURCE blobs, the AUTHORITY typed filings and the consumer template only (never
    from the facts, the native instances or the declaration)."""
    docs = []
    for f in auth["filings"]:
        e = f["entry"]
        src = sources.get(e["doc_sha256"])
        if src is not None:
            docs.append({"sha": e["doc_sha256"], "filing": e, "src": src, "id": src["source_doc_id"],
                         "entity": src["entity"]})
    end = cons["fy"][1] if cons["name"] == "V3_DERIVE_INPUTS" else cons["period"][1]
    cdocs = [d for d in docs if d["entity"] == cons["entity"] and d["filing"]["period_end"] == end
             and d["filing"]["scope"] == cons["scope"]]
    if cons["name"] == "V3_DERIVE_INPUTS":
        tables = [(d, t) for d in cdocs for t in d["src"]["tables"]
                  if (t["statement"], t["period"]["basis"]) in V3_TEMPLATE and t["scope"] == cons["scope"]]
    else:
        tables = [(d, t) for d in cdocs for t in d["src"]["tables"]]

    def cell(d, t, r):
        return [d["id"], t["table_id"], r["row_label"]]
    cells = [(d, t, r) for d, t in tables for r in t["rows"]]
    ucells = [(d, t, r) for d in docs for t in d["src"]["tables"] for r in t["rows"]]
    obls, amb = {}, []

    def add(fam, kind, anchor, ops):
        oid = f"{fam}:{kind}:{anchor}"
        obls[oid] = {"id": oid, "family": fam, "kind": kind, "operands": [{"role": a, "cell": c} for a, c in ops]}
    for d, t in tables:                                                              # IDENTITY
        by = {r["row_code"]: r for r in t["rows"]}
        for kid, (lhs, terms) in IDENTITY_LIB.get(t["statement"], {}).items():
            if lhs in by and all(c in by for _s, c in terms):
                add("IDENTITY", kid, f"{d['id']}|{t['table_id']}", [("lhs", cell(d, t, by[lhs]))]
                    + [(f"t{n}", cell(d, t, by[c])) for n, (_s, c) in enumerate(terms, 1)])
    for d7, t7 in tables:                                                            # CROSS_STATEMENT
        r70 = [r for r in t7["rows"] if r["row_code"] == "70"]
        if (t7["statement"], t7["period"]["basis"]) != ("B03", "FY") or len(r70) != 1:
            continue
        for d1, t1 in tables:
            r110 = [r for r in t1["rows"] if r["row_code"] == "110"]
            if (t1["statement"], t1["period"]["basis"]) != ("B01", "INSTANT") or len(r110) != 1:
                continue
            if (t1["period"]["end"], d1["entity"], t1["scope"], _cell_unit(t1, r110[0])) == \
                    (t7["period"]["end"], d7["entity"], t7["scope"], _cell_unit(t7, r70[0])):
                k = "CASH_LINK" if d1["sha"] == d7["sha"] else "CASH_LINK_XREPORT"
                add("CROSS_STATEMENT", k, f"{d7['id']}|{t7['table_id']}",
                    [("b03_70", cell(d7, t7, r70[0])), ("b01_110", cell(d1, t1, r110[0]))])
    for d, t, r in cells:                                                            # PERIOD_AGG
        if r["row_code"] not in _C.FLOW_ROWS or t["period"]["basis"] != "FY":
            continue
        key = (d["entity"], t["regime"], t["statement"], r["row_code"], t["scope"], _cell_unit(t, r)[1])
        same = [x for x in ucells if (x[0]["entity"], x[1]["regime"], x[1]["statement"], x[2]["row_code"], x[1]["scope"],
                                      _cell_unit(x[1], x[2])[1]) == key]
        ytd = [x for x in same if x[1]["period"]["basis"] == "YTD" and x[1]["period"]["start"] == t["period"]["start"]
               and x[1]["period"]["end"] < t["period"]["end"]]
        q4 = [x for x in same if x[1]["period"]["basis"] == "Q" and x[1]["period"]["end"] == t["period"]["end"]]
        if not ytd and not q4:
            continue
        c = cell(d, t, r)
        if len(ytd) == 1 and len(q4) == 1 and _next_day(ytd[0][1]["period"]["end"]) == q4[0][1]["period"]["start"]:
            add("PERIOD_AGG", "PERIOD_AGG", _cs(c), [("fy", c), ("ytd", cell(*ytd[0])), ("q4", cell(*q4[0]))])
        else:
            amb.append(f"PERIOD_AGG:{_cs(c)}")
    amended = {d["filing"]["amends"] for d in docs if d["filing"]["amends"] is not None}
    for d, t, r in cells:                                                            # COMPARATIVE
        if t["relation"] != "REPEAT":
            continue
        tds = [x for x in docs if x["sha"] != d["sha"] and x["sha"] not in amended and x["entity"] == d["entity"]
               and x["filing"]["period_end"] == t["period"]["end"] and x["filing"]["scope"] == t["scope"]
               and x["filing"]["role"] == "ISSUER" and x["filing"]["independent"] is True]
        tg = [(x, tt, rr) for x in tds for tt in x["src"]["tables"]
              if (tt["statement"], tt["regime"], tt["period"], tt["scope"]) == (t["statement"], t["regime"], t["period"],
                                                                               t["scope"])
              and tt["relation"] in ("ORIGINAL", "RESTATEMENT")
              for rr in tt["rows"] if rr["row_code"] == r["row_code"] and _cell_unit(tt, rr) == _cell_unit(t, r)]
        c = cell(d, t, r)
        if len(tg) == 1:
            add("COMPARATIVE", "COMPARATIVE", _cs(c), [("target", cell(*tg[0])), ("repeat", c)])
        else:
            amb.append(f"COMPARATIVE:{_cs(c)}")
    for d, t, r in cells:                                                            # ANCHORS
        c = cell(d, t, r)
        add("ANCHORS", "TEMPORAL", _cs(c), [("fact", c)])
        if t["row_codes_printed"]:
            add("ANCHORS", "ROW_CODE", _cs(c), [("fact", c)])

    def note(code, end, ent):
        return [x for x in cells if (x[1]["statement"], x[2]["row_code"]) == ("NOTE_SHARES", code)
                and x[1]["period"]["end"] == end and x[0]["entity"] == ent]
    for d, t, r in cells:
        if (t["statement"], r["row_code"]) == ("B01", "411a"):
            iss = note("SHARES_ISSUED", t["period"]["end"], d["entity"])
            par = [x for x in note("PAR_VALUE", t["period"]["end"], d["entity"])
                   if _cell_unit(x[1], x[2])[1] == _cell_unit(t, r)[1]]
            if len(iss) == 1 and len(par) == 1:
                add("ANCHORS", "PAR", _cs(cell(d, t, r)), [("capital", cell(d, t, r)), ("shares_issued", cell(*iss[0])),
                                                           ("par_value", cell(*par[0]))])
    for d, t in tables:
        if t["statement"] == "B02":
            add("ANCHORS", "SCOPE_SIGNATURE", f"{d['id']}|{t['table_id']}", [("member", cell(d, t, r)) for r in t["rows"]])
    for d, t, r in cells:                                                            # HEADERS
        c = cell(d, t, r)
        if t["period_header"] is not None:
            add("HEADERS", "PERIOD_HEADER", _cs(c), [("fact", c)])
        if t["scope_header"] is not None:
            add("HEADERS", "SCOPE_HEADER", _cs(c), [("fact", c)])
    for d, t, r in cells:                                                            # FILING
        c = cell(d, t, r)
        if d["filing"]["independent"] is True:
            add("FILING", "FILING_PERIOD", _cs(c), [("fact", c)])
            add("FILING", "FILING_SCOPE", _cs(c), [("fact", c)])
    for d, t, r in cells:                                                            # DOMAIN
        c = cell(d, t, r)
        if _cell_unit(t, r)[0] == "shares" or (t["statement"] == "B01" and r["row_code"] in ("110", "270", "440")):
            add("DOMAIN", "DOMAIN_NONNEG", _cs(c), [("fact", c)])
        if (t["statement"], r["row_code"]) == ("NOTE_SHARES", "PAR_VALUE"):
            add("DOMAIN", "DOMAIN_PAR_POSITIVE", _cs(c), [("fact", c)])
    for d, t, r in cells:
        if (t["statement"], r["row_code"]) == ("NOTE_SHARES", "SHARES_OUT"):
            iss = note("SHARES_ISSUED", t["period"]["end"], d["entity"])
            if len(iss) == 1:
                add("DOMAIN", "DOMAIN_OUT_LE_ISSUED", _cs(cell(d, t, r)), [("shares_out", cell(d, t, r)),
                                                                            ("shares_issued", cell(*iss[0]))])
    scope = sorted(cell(d, t, r) for d, t, r in cells)
    basis = h(cj(scope))
    fams = {f: ({"status": "APPLICABLE"} if any(o["family"] == f for o in obls.values())
                else {"status": "NOT_APPLICABLE", "basis": f"NO_EXPECTED_OBLIGATION:{f}:{basis}"}) for f in FAMILIES}

    def candidates(a):
        """Expected read candidates (V1R1 S4): unit cells matching the call selector."""
        st_, code, bas = a["key"]
        start, end_ = a["period"] if isinstance(a["period"], tuple) else (None, a["period"])
        ccy = None if a["currency"] == "NONE" else a["currency"]
        return sorted(cell(d, t, r) for d, t, r in ucells
                      if (t["statement"], r["row_code"], t["period"]["basis"], t["period"]["end"], d["entity"], t["scope"],
                          _cell_unit(t, r)[0], _cell_unit(t, r)[1]) == (st_, code, bas, end_, a["entity"], a["scope"],
                                                                        a["dim"], ccy)
                      and (start is None or t["period"]["start"] == start))
    return {"scope": scope, "obligations": obls, "ambiguous": sorted(amb), "families": fams, "candidates": candidates}


_READ_ARGS = ("key", "period", "decision_at", "entity", "scope", "currency", "dim")


def _observe(fn):
    """Run a native reader; observe its paper.resolve_key calls with sys.setprofile (no native object modified)."""
    calls, code = [], _PP.resolve_key.__code__

    def prof(frame, event, arg):
        if frame.f_code is code:
            if event == "call":
                calls.append({"args": {k: frame.f_locals[k] for k in _READ_ARGS}, "ret": None})
            elif event == "return" and calls:
                calls[-1]["ret"] = arg
    prev = sys.getprofile()
    sys.setprofile(prof)
    try:
        return fn(), calls, None
    except Exception as e:                                   # noqa: BLE001 - reader failure is a reason, not a crash
        return None, calls, type(e).__name__
    finally:
        sys.setprofile(prev)


_FAMILY_OF = {"CASH_LINK": "CROSS_STATEMENT", "CASH_LINK_XREPORT": "CROSS_STATEMENT", "PERIOD_AGG": "PERIOD_AGG",
              "COMPARATIVE": "COMPARATIVE", "TEMPORAL": "ANCHORS", "ROW_CODE": "ANCHORS", "PAR": "ANCHORS",
              "SCOPE_SIGNATURE": "ANCHORS", "PERIOD_HEADER": "HEADERS", "SCOPE_HEADER": "HEADERS",
              "FILING_PERIOD": "FILING", "FILING_SCOPE": "FILING", "DOMAIN_NONNEG": "DOMAIN",
              "DOMAIN_PAR_POSITIVE": "DOMAIN", "DOMAIN_OUT_LE_ISSUED": "DOMAIN"}


def _family_of(nid):
    k = nid.split("@", 1)[0]
    return "IDENTITY" if k.startswith("B0") else _FAMILY_OF.get(k, "UNKNOWN_FAMILY")


def _native_id(kind, fam, f, frame):
    i0 = frame[f[0]]
    if fam == "IDENTITY":
        return f"{kind}@{_C._group(i0)}"
    if kind in ("CASH_LINK", "CASH_LINK_XREPORT", "COMPARATIVE"):
        return f"{kind}@{f[0]}|{f[1]}"
    if kind == "SCOPE_SIGNATURE":
        return f"SCOPE_SIGNATURE@{(i0.entity, i0.doc, i0.table_id, i0.p_start, i0.p_end, i0.basis)}"
    return f"{kind}@{f[0]}"


def _closure(frame, base, lin, links, seeds):
    clo, ctx_l = set(seeds) & set(frame), lin.context(frame)
    while True:
        n = len(clo)
        groups = {(frame[f].doc, frame[f].statement, frame[f].p_end) for f in clo}
        clo |= {f for f, i in frame.items() if (i.doc, i.statement, i.p_end) in groups}
        for _cid, (_ok, ids) in base.items():
            if set(ids) & clo:
                clo |= set(ids)
        for f in list(clo):
            i = frame[f]
            if i.relates_to is not None:
                tg = ctx_l.target_of(i.relates_to)
                if tg is not None:
                    clo.add(tg.fid)
        clo |= {f for f, i in frame.items() if i.relates_to is not None and i.relation in ("REPEAT", "RESTATEMENT")
                and (ctx_l.target_of(i.relates_to) or i).fid in clo}
        for a, b in links:
            if a in clo or b in clo:
                clo |= {a, b}
        if len(clo) == n:
            return clo


def _alt_count(frame):
    """Closed-form count of constraints.confusers(frame) (q06-confusers-v1, equal swaps included), before calling it."""
    by_group = {}
    for i in frame.values():
        by_group.setdefault(_C._group(i), []).append(i)
    n = 0
    for items in by_group.values():
        n0 = sum(1 for i in items if i.page_row_code is None)
        n += comb(len(items), 2) + comb(len(items), 2) - comb(n0, 2)
    money = [i for i in frame.values() if i.dim == "money"]
    docs = sorted({i.doc for i in frame.values()})
    tables = sorted({(i.doc, i.table_id) for i in frame.values()})

    def ok(ids, k):
        return bool(ids) and all(0 <= i.scale_exp + k <= 9 for i in ids)
    for k in (-9, -6, -3, 3, 6, 9):
        n += ok(money, k)
        n += sum(ok([i for i in money if i.doc == d], k) for d in docs)
        n += sum(ok([i for i in money if (i.doc, i.table_id) == t], k) for t in tables)
    any_ph = any(i.period_header is not None for i in frame.values())
    any_sh = any(i.scope_header is not None for i in frame.values())
    tph = sum(any(i.period_header is not None for i in frame.values() if (i.doc, i.table_id) == t) for t in tables)
    tsh = sum(any(i.scope_header is not None for i in frame.values() if (i.doc, i.table_id) == t) for t in tables)
    n += 2 * (1 + any_ph + len(tables) + tph)
    n += 1 + any_sh + len(tables) + tsh
    n += sum(ok(money, k) for k in (-3, 3))
    n += sum(1 for i in frame.values() if i.value_written != 0)
    return n


def _source_readback(src, t, row):
    """Source-derived value of a located cell per content dimension (§4)."""
    u = row["unit"] or t["unit"]
    return {"ENTITY": src["entity"],
            "LINE_ITEM": {"statement": t["statement"], "regime": t["regime"], "row_code": row["row_code"]},
            "PERIOD": dict(t["period"]), "SCALE_UNIT": dict(u), "SCOPE": t["scope"],
            "SIGN": _sign_of(parse_token(row["token"])), "VALUE_TOKEN": row["token"]}


def _agrees(v, d, val):
    """Readback value of dimension d agrees with the fact (§4 readback agreement)."""
    if d == "VALUE_TOKEN":
        return parse_token(val) == v.quantity.value
    if d == "SIGN":
        return val == _sign_of(v.quantity.value)
    if d == "ENTITY":
        return val == v.entity
    if d == "LINE_ITEM":
        return val == {"statement": v.line.statement, "regime": v.line.form_version, "row_code": v.line.row_code}
    if d == "PERIOD":
        return val == {"start": v.period.start, "end": v.period.end, "basis": v.period.basis}
    if d == "SCALE_UNIT":
        u = v.quantity.unit
        return val == {"dim": u.dim, "currency": u.currency, "scale_exp": u.scale_exp}
    if d == "SCOPE":
        return val == v.scope
    return False


# ----------------------------------------------------------------------------------------------- admission run
TOP_KEYS =("schema", "contract", "unit", "namespace", "purpose", "cutoff", "consumer", "prefix", "blobs")
ROW_KEYS = ("seq", "kind", "id", "recorded_at", "prev", "chain", "payload")
BLOB_KEYS = ("role", "media_type", "sha256", "size", "data_hex")
V3_CONSUMER_KEYS = ("name", "entity", "scope", "fy", "decision_at", "market", "policy")
Q08_CONSUMER_KEYS = ("name", "entity", "scope", "period", "market", "policy")


class _Stop(Exception):
    pass


class _Run:
    """One admission of one kind ("P" or "S"). Every step runs on this run's own decode and scratch replay."""

    def __init__(self, kind, wire, pin):
        self.kind, self.wire, self.pin = kind, wire, pin
        self.reasons, self.trace, self.stage = [], {}, "C1"
        self.expected_identity, self.pin_obj = self._pin_identity(pin)

    # -------------------------------------------------------------------------------- helpers
    def add(self, *reasons):
        self.reasons.extend(reasons)

    def stop_if(self, reasons):
        if reasons:
            self.add(*reasons)
            raise _Stop()

    @staticmethod
    def _pin_identity(pin):
        """External expected pin (§5): None, malformed {decoded: false}, or {decoded: true, PIN_FIELDS}."""
        if pin is None:
            return None, None
        if isinstance(pin, bytearray):
            pin = bytes(pin)
        if not isinstance(pin, bytes):
            return {"decoded": False, "pin_sha256": None, "pin_size": None}, None
        ident = {"decoded": False, "pin_sha256": h(pin), "pin_size": len(pin)}
        try:
            obj = _strict_load(pin)
        except WireError:
            return ident, None
        if type(obj) is not dict or set(obj) != {"schema", *PIN_FIELDS} or obj["schema"] != PIN_SCHEMA:
            return ident, None
        strs = ("envelope_schema", "contract", "unit", "namespace", "purpose", "cutoff")
        shas = ("consumer_sha256", "prefix_head", "blob_set_sha256", "authority_sha256", "declaration_sha256",
                "policy_sha256", "market_sha256")
        ok = all(obj[k] is None or type(obj[k]) is str for k in strs) \
            and all(obj[k] is None or _is_hex64(obj[k]) for k in shas) \
            and (obj["prefix_count"] is None or (_is_int(obj["prefix_count"]) and obj["prefix_count"] >= 0)) \
            and _is_hex64(obj["envelope_sha256"]) and _is_int(obj["envelope_size"]) and obj["envelope_size"] >= 0
        if not ok:
            return ident, None
        return {"decoded": True, "pin_sha256": h(pin), "pin_size": len(pin), **{k: obj[k] for k in PIN_FIELDS}}, obj

    # -------------------------------------------------------------------------------- C1-C10 (T0)
    def common(self):
        wire = self.wire
        self.stage = "C1_SIZE"
        if isinstance(wire, bytearray):
            wire = self.wire = bytes(wire)
        if not isinstance(wire, bytes):
            self.stop_if(["WIRE_JSON_INVALID"])
        if len(wire) > LIMITS["wire_bytes"]:
            self.stop_if(["WIRE_LIMIT_BYTES"])
        self.stage = "C2_DECODE"
        try:
            obj = _strict_load(wire)
        except WireError as e:
            self.stop_if([e.code])
        self.obj = obj
        self.stage = "C3_COUNT_LIMITS"
        self.stop_if(self._c3_limits(obj))
        self.stage = "C4_SCHEMA"
        self.stop_if(sorted({f"WIRE_SCHEMA:{p}" for p in self._c4_schema(obj)}))
        self.stage = "C5_CONFIGURATION"
        self.stop_if(self._c5_config(obj))
        self.stage = "C6_PIN"
        self.add(*self._c6_pin())
        self.stage = "C7_BLOBS"
        self.stop_if(self._c7_blobs(obj))
        self.stage = "C8_PREFIX_TYPES"
        self.stop_if(self._c8_types(obj))
        self.stage = "C9_BIJECTION"
        self.stop_if(self._c9_bijection(obj))
        self.stage = "C9_REPLAY"
        self.stop_if(self._c9_replay(obj))
        self.trace["prefix"] = {"count": len(obj["prefix"]["rows"]), "head": obj["prefix"]["head"]}
        self.stage = "C10_COMMON"
        self.add(*self._c10_common(obj))

    @staticmethod
    def _c3_limits(obj):
        out = []
        if type(obj) is not dict:
            return out
        blobs = obj.get("blobs")
        if type(blobs) is list:
            if len(blobs) > LIMITS["blob_records"]:
                out.append("BLOB_LIMIT_COUNT")
            sizes = [len(b["data_hex"]) // 2 for b in blobs if type(b) is dict and type(b.get("data_hex")) is str]
            if any(s > LIMITS["blob_bytes"] for s in sizes):
                out.append("BLOB_LIMIT_BYTES")
            if sum(sizes) > LIMITS["blobs_total_bytes"]:
                out.append("BLOB_LIMIT_TOTAL")
        prefix = obj.get("prefix")
        if type(prefix) is dict and type(prefix.get("rows")) is list and len(prefix["rows"]) > LIMITS["log_rows"]:
            out.append("PREFIX_LIMIT_ROWS")
        return out

    @staticmethod
    def _c4_schema(obj):
        errs = []

        def bound(o, path, skip_hex=False):
            if type(o) is str:
                if len(o.encode("utf-8")) > STRING_MAX_BYTES:
                    errs.append(path)
            elif type(o) is dict:
                for k, v in o.items():
                    if len(k.encode("utf-8")) > STRING_MAX_BYTES:
                        errs.append(f"{path}.{k}")
                    if skip_hex and k == "data_hex":
                        continue
                    bound(v, f"{path}.{k}")
            elif type(o) is list:
                for i, v in enumerate(o):
                    bound(v, f"{path}[{i}]")
        if type(obj) is not dict:
            return ["$"]
        for k, v in obj.items():
            if k == "blobs" and type(v) is list:
                for i, b in enumerate(v):
                    if type(b) is dict:
                        for bk, bv in b.items():
                            if bk != "data_hex":
                                bound(bv, f"$.blobs[{i}].{bk}")
                            if len(bk.encode("utf-8")) > STRING_MAX_BYTES:
                                errs.append(f"$.blobs[{i}].{bk}")
                    else:
                        bound(b, f"$.blobs[{i}]")
            else:
                bound(v, f"$.{k}")
        for k in sorted(set(obj) ^ set(TOP_KEYS)):
            errs.append(f"$.{k}")
        for k, want in (("schema", ENVELOPE_SCHEMA), ("contract", CONTRACT_ID), ("unit", UNIT_ID)):
            if k in obj and obj[k] != want:
                errs.append(f"$.{k}")
        for k in ("namespace", "purpose"):
            if k in obj and type(obj[k]) is not str:
                errs.append(f"$.{k}")
        if "cutoff" in obj and not _is_ts(obj["cutoff"]):
            errs.append("$.cutoff")
        if "consumer" in obj and type(obj["consumer"]) is not dict:
            errs.append("$.consumer")
        prefix = obj.get("prefix")
        if "prefix" in obj:
            if type(prefix) is not dict:
                errs.append("$.prefix")
            else:
                for k in sorted(set(prefix) ^ {"count", "head", "rows"}):
                    errs.append(f"$.prefix.{k}")
                if "count" in prefix and not (_is_int(prefix["count"]) and prefix["count"] >= 0):
                    errs.append("$.prefix.count")
                if "head" in prefix and not _is_hex64(prefix["head"]):
                    errs.append("$.prefix.head")
                rows = prefix.get("rows")
                if "rows" in prefix and type(rows) is not list:
                    errs.append("$.prefix.rows")
                for i, r in enumerate(rows if type(rows) is list else []):
                    p = f"$.prefix.rows[{i}]"
                    if type(r) is not dict:
                        errs.append(p)
                        continue
                    for k in sorted(set(r) ^ set(ROW_KEYS)):
                        errs.append(f"{p}.{k}")
                    if "seq" in r and not (_is_int(r["seq"]) and r["seq"] >= 0):
                        errs.append(f"{p}.seq")
                    if "kind" in r and r["kind"] not in KIND_TYPES:
                        errs.append(f"{p}.kind")
                    if "id" in r and type(r["id"]) is not str:
                        errs.append(f"{p}.id")
                    if "recorded_at" in r and r["recorded_at"] is not None and not _is_ts(r["recorded_at"]):
                        errs.append(f"{p}.recorded_at")
                    for k in ("prev", "chain"):
                        if k in r and not _is_hex64(r[k]):
                            errs.append(f"{p}.{k}")
                    if "payload" in r and type(r["payload"]) is not dict:
                        errs.append(f"{p}.payload")
        blobs = obj.get("blobs")
        if "blobs" in obj:
            if type(blobs) is not list:
                errs.append("$.blobs")
            else:
                keys, all_ok = [], True
                for i, b in enumerate(blobs):
                    p = f"$.blobs[{i}]"
                    if type(b) is not dict:
                        errs.append(p)
                        all_ok = False
                        continue
                    for k in sorted(set(b) ^ set(BLOB_KEYS)):
                        errs.append(f"{p}.{k}")
                    role = b.get("role")
                    if role not in ROLE_MEDIA:
                        errs.append(f"{p}.role")
                    elif b.get("media_type") != ROLE_MEDIA[role]:
                        errs.append(f"{p}.media_type")
                    if not _is_hex64(b.get("sha256")):
                        errs.append(f"{p}.sha256")
                    if not (_is_int(b.get("size")) and b["size"] >= 0):
                        errs.append(f"{p}.size")
                    if not _is_hex_bytes(b.get("data_hex")):
                        errs.append(f"{p}.data_hex")
                    if type(role) is str and type(b.get("sha256")) is str:
                        keys.append((role, b["sha256"]))
                    else:
                        all_ok = False
                if all_ok and keys != sorted(keys):
                    errs.append("$.blobs")
        return errs

    @staticmethod
    def _c5_config(obj):
        out = []
        if obj["namespace"] != NAMESPACE:
            out.append("NAMESPACE_NOT_SUPPORTED")
        purpose = obj["purpose"]
        if purpose not in ("ENTRY", "ANALYSIS"):
            out.append("PURPOSE_NOT_SUPPORTED")
        c = obj["consumer"]
        name = c.get("name")
        if type(name) is not str or name not in CONSUMER_PURPOSE:
            out.append("CONSUMER_NOT_SUPPORTED")
            return out
        bad = set()
        if purpose in ("ENTRY", "ANALYSIS") and CONSUMER_PURPOSE[name] != purpose:
            bad.add("purpose")
        keys = V3_CONSUMER_KEYS if name == "V3_DERIVE_INPUTS" else Q08_CONSUMER_KEYS
        bad |= set(c) ^ set(keys)
        g = c.get
        if type(g("entity")) is not str or not g("entity"):
            bad.add("entity")
        if g("scope") not in ("CONSOLIDATED", "SEPARATE"):
            bad.add("scope")
        if name == "V3_DERIVE_INPUTS":
            fy = g("fy")
            okfy = type(fy) is list and len(fy) == 2 and all(type(x) is str for x in fy)
            if okfy:
                try:
                    okfy = date.fromisoformat(fy[0]).isoformat() == fy[0] and date.fromisoformat(fy[1]).isoformat() == fy[1] \
                        and fy[0] < fy[1]
                except ValueError:
                    okfy = False
            if not okfy:
                bad.add("fy")
            if g("decision_at") != obj["cutoff"]:
                bad.add("decision_at")
            m = g("market")
            if not (type(m) is dict and set(m) == {"kind", "entity", "expected_context_sha256"}
                    and m["kind"] == "K5_ENTRY_WINDOW" and m["entity"] == g("entity")
                    and _is_hex64(m["expected_context_sha256"])):
                bad.add("market")
            if g("policy") != "POLICY_TEMPLATE_RULES":
                bad.add("policy")
        else:
            if g("entity") != _Q8.ENTITY:
                bad.add("entity")
            if g("scope") != _Q8.SCOPE:
                bad.add("scope")
            if g("period") != [_Q8.BASE_START, _Q8.BASE_END]:
                bad.add("period")
            if "market" not in c or g("market") is not None:
                bad.add("market")
            if "policy" not in c or g("policy") is not None:
                bad.add("policy")
        out += [f"CONSUMER_CONFIG_MISMATCH:{f}" for f in sorted(bad)]
        return out

    def _c6_pin(self):
        if self.pin is None:
            return ["PIN_MISSING"]
        if self.pin_obj is None:
            return ["PIN_MALFORMED"]
        obs = observed_identity(self.wire)
        return [f"PIN_MISMATCH:{k}" for k in PIN_FIELDS if self.pin_obj[k] != obs.get(k)]

    def _c7_blobs(self, obj):
        out, seen, valid = [], {}, []
        for b in obj["blobs"]:
            data = bytes.fromhex(b["data_hex"])
            bad = False
            if h(data) != b["sha256"]:
                out.append(f"BLOB_SHA256_MISMATCH:{b['sha256']}")
                bad = True
            if len(data) != b["size"]:
                out.append(f"BLOB_SIZE_MISMATCH:{b['sha256']}")
                bad = True
            key = (b["role"], b["sha256"])
            if key in seen:
                out.append(f"BLOB_DUPLICATE:{b['sha256']}")
            seen[key] = True
            if not bad:
                valid.append((b["role"], b["sha256"], data))
        name = obj["consumer"]["name"]
        count = {}
        for b in obj["blobs"]:
            count[b["role"]] = count.get(b["role"], 0) + 1
        for role in ROLE_MEDIA:
            n = count.get(role, 0)
            if role == "AUTHORITY":
                ok = n == 1
            elif role == "DECLARATION":
                ok = n <= 1
            elif role in ("SOURCE", "ARTIFACT", "MAPPING_TEXT"):
                ok = True
            elif name == "V3_DERIVE_INPUTS":
                ok = n >= 1 if role == "K5_CATALOG" else n == 1
            else:
                ok = n == 0
            if not ok:
                out.append(f"BLOB_ROLE_CARDINALITY:{role}")
        docs = {}
        for role, s, data in valid:
            if role not in JSON_ROLES:
                continue
            try:
                d = _strict_load(data)
                DOC_VALIDATORS[role](d)
            except (WireError, _Malformed):
                out.append(f"BLOB_MALFORMED:{role}:{s}")
                continue
            docs[(role, s)] = d
        self.blob_bytes = {(r, s): d for r, s, d in valid}
        self.docs = docs
        return sorted(set(out))

    def _role(self, role):
        """[(sha, bytes)] of a role, sha order."""
        return sorted((s, d) for (r, s), d in self.blob_bytes.items() if r == role)

    def _doc(self, role):
        hits = [d for (r, s), d in sorted(self.docs.items()) if r == role]
        return hits[0] if hits else None

    def _c8_types(self, obj):
        out, payloads = [], []
        arts = {s for s, _d in self._role("ARTIFACT")}
        for i, r in enumerate(obj["prefix"]["rows"]):
            try:
                x = dec(r["payload"], KIND_TYPES[r["kind"]])
            except Exception:                                   # noqa: BLE001 - native constructor validation
                out.append(f"PREFIX_PAYLOAD_INVALID:{i}")
                payloads.append(None)
                continue
            payloads.append(x)
            if r["kind"] == "ARTIFACT" and x["sha256"] not in arts:
                out.append(f"ARTIFACT_BYTES_MISSING:{x['sha256']}")
        self.payloads = payloads
        return sorted(set(out))

    def _c9_bijection(self, obj):
        prefix, out = obj["prefix"], []
        rows = prefix["rows"]
        if prefix["count"] != len(rows):
            out.append("PREFIX_COUNT_MISMATCH")
        bad_seq = next((i for i, r in enumerate(rows) if r["seq"] != i), None)
        if bad_seq is not None:
            out.append(f"PREFIX_SEQ_INVALID:{bad_seq}")
        for i, (r, x) in enumerate(zip(rows, self.payloads)):
            if _row_ident(r["kind"], x) != r["id"]:
                out.append(f"PREFIX_IDENT_MISMATCH:{i}")
        prev = ZERO
        for i, r in enumerate(rows):
            if r["prev"] != prev or r["chain"] != h((r["prev"] + r["kind"] + r["id"]).encode()):
                out.append(f"PREFIX_CHAIN_MISMATCH:{i}")
                break
            prev = r["chain"]
        if prefix["head"] != (rows[-1]["chain"] if rows else ZERO):
            out.append("PREFIX_HEAD_MISMATCH")
        cut = ts(obj["cutoff"])
        out += [f"PREFIX_ROW_AFTER_CUTOFF:{i}" for i, r in enumerate(rows)
                if r["recorded_at"] is not None and ts(r["recorded_at"]) > cut]
        return out

    def _c9_replay(self, obj):
        """Replay into an empty scratch FactStore through the native public writers only (§6)."""
        st = FactStore(obj["namespace"])
        for i, (r, x) in enumerate(zip(obj["prefix"]["rows"], self.payloads)):
            k, at = r["kind"], r["recorded_at"]
            try:
                if k == "FACT":
                    st.append(x)
                elif k == "EVENT":
                    st.add_event(x)
                elif k == "NL09":
                    st.add_nl09(x)
                elif k == "MAPPING":
                    st.mapping.add(x, known_at=at)
                elif k == "TRUST":
                    if isinstance(x, Revocation):
                        st.trust.revoke(x.verifier_id, x.reason, known_at=at)
                    else:
                        st.trust.add(x, known_at=at)
                elif k == "ACCEPTANCE":
                    st.acceptance.add(x, known_at=at)
                elif k == "DOCMETA":
                    st.docmeta.add(x, known_at=at)
                elif k == "ARTIFACT":
                    st.add_artifact(self.blob_bytes[("ARTIFACT", x["sha256"])], recorded_at=at, binding=x["binding"])
            except Exception:                                   # noqa: BLE001 - a native writer refused the row
                return [f"PREFIX_REPLAY_REJECTED:{i}:{k}"]
            same = len(st.log) == i + 1 and all(st.log[-1][q] == r[q] for q in ("kind", "id", "recorded_at", "prev", "chain"))
            if same and k == "ARTIFACT":
                same = _payload_enc("ARTIFACT", st.artifact_registry._rows[-1]["entry"]) == r["payload"]
            if not same:
                return [f"PREFIX_REPLAY_DIVERGED:{i}"]
        self.store = st
        return []

    # -------------------------------------------------------------------------------- C10 (common, non-stopping)
    def _locate(self, v):
        """[(table, row)] of the SOURCE cell a fact locates (§4 locator rule), or None if the bytes are absent."""
        src = self._sources.get(v.locator.doc_sha256)
        if src is None:
            return None
        loc = v.locator
        return [(t, r) for t in src["tables"] if t["table_id"] == loc.table_id and t["page"] == loc.page
                for r in t["rows"] if r["row_label"] == loc.row_label]

    def _c10_common(self, obj):
        out = []
        rows = obj["prefix"]["rows"]
        self._sources = {s: d for (r, s), d in self.docs.items() if r == "SOURCE"}
        self.authority = self._doc("AUTHORITY")
        auth = self.authority
        src_shas = set(self._sources)
        fact_docs = {x.locator.doc_sha256 for r, x in zip(rows, self.payloads) if r["kind"] == "FACT"}
        meta_docs = {x.doc_sha256 for r, x in zip(rows, self.payloads) if r["kind"] == "DOCMETA"}
        filing_docs = {f["entry"]["doc_sha256"] for f in auth["filings"]}
        named = fact_docs | meta_docs | filing_docs
        out += [f"BLOB_UNREFERENCED:SOURCE:{s}" for s in sorted(src_shas - named)]
        art_rows = {x["sha256"] for r, x in zip(rows, self.payloads) if r["kind"] == "ARTIFACT"}
        out += [f"BLOB_UNREFERENCED:ARTIFACT:{s}" for s, _d in self._role("ARTIFACT") if s not in art_rows]
        texts = set(auth["mapping_texts"])
        out += [f"BLOB_UNREFERENCED:MAPPING_TEXT:{s}" for s, _d in self._role("MAPPING_TEXT") if s not in texts]
        out += [f"SOURCE_BYTES_MISSING:{s}" for s in sorted(named - src_shas)]
        have_texts = {s for s, _d in self._role("MAPPING_TEXT")}
        want_texts = texts | {x.source_text_sha256 for r, x in zip(rows, self.payloads) if r["kind"] == "MAPPING"}
        out += [f"MAPPING_TEXT_MISSING:{s}" for s in sorted(want_texts - have_texts)]
        # authority content (V1R1): TRUST/ACCEPTANCE declared; MAPPING/DOCMETA one to one (multiset, seq order)
        for i, r in enumerate(rows):
            if r["kind"] == "TRUST" and isinstance(self.payloads[i], TrustedVerifier) and r["payload"] not in auth["verifiers"]:
                out.append(f"AUTHORITY_ROW_UNDECLARED:{i}")
            if r["kind"] == "ACCEPTANCE" and r["payload"] not in auth["accepted_checkers"]:
                out.append(f"AUTHORITY_ROW_UNDECLARED:{i}")
        for kind, decl in (("MAPPING", auth["mappings"]), ("DOCMETA", auth["filings"])):
            used = [False] * len(decl)
            for i, r in enumerate(rows):
                if r["kind"] != kind:
                    continue
                j = next((j for j, x in enumerate(decl) if not used[j] and x["entry"] == r["payload"]
                          and x["recorded_at"] == r["recorded_at"]), None)
                if j is None:
                    out.append(f"AUTHORITY_ROW_UNDECLARED:{i}")
                else:
                    used[j] = True
            out += [f"AUTHORITY_DECLARATION_UNMATCHED:{kind}:{j}" for j, u in enumerate(used) if not u]
        # binding agreement: every ARTIFACT row with a binding; the reason is reported once per artifact sha
        arts = {s: d for (r, s), d in self.docs.items() if r == "ARTIFACT"}
        for r, x in zip(rows, self.payloads):
            if r["kind"] != "ARTIFACT" or x["binding"] is None:
                continue
            a, b = arts.get(x["sha256"]), x["binding"]
            if a is None or (a["fact_version_id"], a["locator_sha256"], a["method"], a["dimensions"], a["outcome"],
                             a["verifier_id"]) != (b.fact_version_id, b.locator_sha256, b.method, list(b.dimensions),
                                                   b.outcome, b.verifier_id):
                out.append(f"ARTIFACT_CONTENT_MISMATCH:{x['sha256']}:BINDING")
        # source readback of every retained FACT row
        for r, v in zip(rows, self.payloads):
            if r["kind"] != "FACT":
                continue
            hits = self._locate(v)
            if hits is None:
                continue
            fid = v.version_id
            if not hits:
                out.append(f"SOURCE_LOCATOR_NOT_FOUND:{fid}")
                continue
            if len(hits) > 1:
                out.append(f"SOURCE_LOCATOR_NOT_UNIQUE:{fid}")
                continue
            t, row = hits[0]
            src = self._sources[v.locator.doc_sha256]
            if parse_token(row["token"]) != v.quantity.value:
                out.append(f"SOURCE_TOKEN_MISMATCH:{fid}")
            u = row["unit"] or t["unit"]
            rnd = row["rounding"] or t["rounding"]
            fu, fr = v.quantity.unit, v.rounding
            cmp = {"entity": (src["entity"], v.entity), "source_doc_id": (src["source_doc_id"], v.source_doc_id),
                   "namespace": (src["namespace"], v.namespace), "statement": (t["statement"], v.line.statement),
                   "regime": (t["regime"], v.line.form_version), "row_code": (row["row_code"], v.line.row_code),
                   "row_code_on_page": (row["row_code"] if t["row_codes_printed"] else None, v.locator.row_code_on_page),
                   "period": (t["period"], {"start": v.period.start, "end": v.period.end, "basis": v.period.basis}),
                   "period_header": (t["period_header"], v.locator.period_header), "scope": (t["scope"], v.scope),
                   "scope_header": (t["scope_header"], v.locator.scope_header),
                   "col_label": (t["col_label"], v.locator.col_label),
                   "unit": (u, {"dim": fu.dim, "currency": fu.currency, "scale_exp": fu.scale_exp}),
                   "rounding": (rnd, None if fr is None else {"policy": fr.policy, "step_exp": fr.step_exp}),
                   "relation": (t["relation"], v.relation)}
            out += [f"SOURCE_FIELD_MISMATCH:{fid}:{f}" for f, (a, b) in sorted(cmp.items()) if a != b]
        return out

    # -------------------------------------------------------------------------------- P (T1): policy + K5 + market gate
    def structure(self):
        obj = self.obj
        cons = obj["consumer"]
        if not isinstance(cons.get("market"), dict):
            self.stage = "P_DONE"
            return
        self.stage = "P_POLICY"
        pol = self._doc("POLICY_TEMPLATE")
        tmpl = _read_root(POLICY_TEMPLATE_PATH)
        rules = json.loads(tmpl)["rules"]
        want = {"max_quote_age_hours": rules["max_quote_age_hours"], "max_market_age_days": rules["max_market_age_days"]}
        if pol["source_template"] != POLICY_TEMPLATE_PATH or pol["source_template_sha256"] != h(tmpl) \
                or pol["rules"] != want:
            self.add("POLICY_TEMPLATE_MISMATCH")
        self.stage = "P_MARKET"
        one = {r: self._role(r)[0][1] for r in ("K5_RAW", "K5_CALENDAR", "K5_CHECKPOINT_JOURNAL", "K5_CONTEXT")}
        bundle = {"raw": one["K5_RAW"], "calendar_bytes": one["K5_CALENDAR"],
                  "checkpoint_journal_bytes": one["K5_CHECKPOINT_JOURNAL"], "context_bytes": one["K5_CONTEXT"],
                  "expected_context_sha256": cons["market"]["expected_context_sha256"],
                  "catalog_versions": {s: d for s, d in self._role("K5_CATALOG")}}
        report, err = _K5.run_k5(bundle)
        gate, _market = _K5.market_gate(report, bundle, self._doc("MARKET_DECLARATION"), self._doc("MARKET_MAPPING"),
                                        entity=cons["market"]["entity"], at=obj["cutoff"], purpose=obj["purpose"],
                                        rules=pol["rules"], k5_error=err)
        err_class = None if err is None else err.split(":", 1)[0]
        if err is not None:
            self.add(f"MARKET_K5_ERROR:{err_class}")
        if gate["status"] != _K5.GATE_OK:
            self.add(*[f"MARKET_GATE:{r}" for r in gate["reasons"]])
        self.trace["k5"] = {"error": err_class, "gate": gate["status"]}
        self.stage = "P_DONE"

    # -------------------------------------------------------------------------------- S (T2): semantics S1-S11
    def semantics(self):
        obj, st = self.obj, self.store
        cut, cons = obj["cutoff"], obj["consumer"]
        name = cons["name"]
        counts = {"reads": None, "derived": None, "closure": None, "obligations": None, "alternatives": None,
                  "required_pairs": None}
        self.trace["counts"] = counts
        # S1 declaration
        self.stage = "S1_DECLARATION"
        decl = self._doc("DECLARATION")
        if decl is None:
            self.stop_if(["DECLARATION_MISSING"])
        if decl["consumer"] != name:
            self.stop_if(["DECLARATION_CONSUMER_MISMATCH"])
        if _distinct_keys(decl) > LIMITS["distinct_keys"]:
            self.stop_if(["LIMIT_KEYS"])
        # S2a expected inventory: raw SOURCE blobs + AUTHORITY filings + consumer template only
        self.stage = "S2A_EXPECTED_INVENTORY"
        inv = _expected_inventory(self._sources, self.authority, cons)
        X = inv["obligations"]
        counts["obligations"] = len(X)
        S = []
        # S2 shape
        self.stage = "S2_SHAPE"
        if decl["coverage"] != "COMPLETE":
            S.append("SCOPE_COVERAGE_NOT_COMPLETE")
        fams, fam_flag = decl["families"], {}
        for F in FAMILIES:
            got, comp = fams.get(F), inv["families"][F]
            if got is None:
                S.append(f"FAMILY_UNDECLARED:{F}")
                fam_flag[F] = "UNDECLARED"
            elif got["status"] == "UNKNOWN":
                S.append(f"APPLICABILITY_UNKNOWN:{F}")
                fam_flag[F] = "UNKNOWN"
            elif got["status"] != comp["status"]:
                S.append(f"APPLICABILITY_CONTRADICTED:{F}")
                fam_flag[F] = "CONTRADICTED"
            elif got["status"] == "NOT_APPLICABLE" and got["basis"] != comp["basis"]:
                S.append(f"NOT_APPLICABLE_WITHOUT_BASIS:{F}")
        S += [f"APPLICABILITY_AMBIGUOUS:{a}" for a in inv["ambiguous"]]
        risk_ids = {r["id"] for r in decl["risks"]}
        S += [f"RISK_UNDECLARED:{r}" for r in REQUIRED_RISKS[name] if r not in risk_ids]
        S += [f"RISK_CERTIFICATION_NOT_SUPPORTED:{r['id']}" for r in decl["risks"] if r["certified"]]
        S += [f"REQUIRED_RELATION_OUTSIDE_NATIVE_CATALOGUE:{x['id']}" for x in decl["not_checked"] if x["required"]]
        # S3 frame and scope (expected <-> declared, both directions)
        self.stage = "S3_FRAME_SCOPE"
        frame = {v.version_id: interp_from(v.version_id, v) for v in st.known_observations(cut)}
        cell = {f: [st.versions[f].source_doc_id, st.versions[f].locator.table_id, st.versions[f].locator.row_label]
                for f in frame}
        fid_of = {_cs(c): f for f, c in cell.items()}
        E = {_cs(c) for c in inv["scope"]}
        D = {_cs([s["doc"], s["table_id"], r]) for s in decl["scope"] for r in s["rows"]}
        for c in sorted(E - D):
            S.append(f"{'SCOPE_FACT_UNDECLARED' if c in fid_of else 'SCOPE_CELL_UNDECLARED'}:{c}")
        S += [f"SCOPE_CELL_NOT_EXPECTED:{c}" for c in sorted(D - E)]
        S += [f"SCOPE_CELL_WITHOUT_FACT:{c}" for c in sorted(E | D) if c not in fid_of]
        scope_fids = {fid_of[c] for c in E if c in fid_of}
        # S4 reads: the actual native reader on the replayed store, calls observed on paper.resolve_key
        self.stage = "S4_READS"
        if name == "V3_DERIVE_INPUTS":
            res, calls, exc = _observe(lambda: _PP.derive_inputs(frame, st, cut, tuple(cons["fy"]), cons["entity"],
                                                                 cons["scope"]))
            blocked = []
        else:
            res, calls, exc = _observe(lambda: _Q8.read_q06(st, cut))
            blocked = [] if res is None else list(res[1])
        counts["reads"] = len(calls)
        if exc:
            S.append(f"READER_FAILED:{exc}")
        S += [f"READER_BLOCKED:{b}" for b in blocked]
        roster = decl["roster"]
        heads, cands, reads_trace = set(), set(), []
        for i, c in enumerate(calls):
            ret = c["ret"] if isinstance(c["ret"], dict) else {"status": None, "head": None, "candidates": []}
            c["ret"] = ret
            if ret.get("head") is not None:
                heads.add(ret["head"].fid)
            cands |= set(ret.get("candidates") or [])
            reads_trace.append({"call": i, "status": ret.get("status"),
                                "head": None if ret.get("head") is None else cell.get(ret["head"].fid)})
        self.trace["reads"] = reads_trace
        if len(calls) != len(roster):
            S.append("ROSTER_READ_COUNT")
        else:
            for c, r in zip(calls, roster):
                a, ret, n = c["args"], c["ret"], r["read"]
                sel = {"key": list(a["key"]), "period": list(a["period"]), "entity": a["entity"], "scope": a["scope"],
                       "currency": a["currency"], "dim": a["dim"]}
                if sel != r["selector"]:
                    S.append(f"ROSTER_SELECTOR_MISMATCH:{n}")
                if ret["status"] != "RESOLVED" or ret.get("head") is None:
                    S.append(f"READ_NOT_RESOLVED:{n}")
                    continue
                hf = ret["head"].fid
                if cell.get(hf) != r["head"]:
                    S.append(f"READ_HEAD_MISMATCH:{n}")
                nat = sorted(cell[f] for f in ret["candidates"] if f in cell)
                if nat != r["candidates"] or inv["candidates"](a) != nat:
                    S.append(f"CANDIDATE_SET_MISMATCH:{n}")
                v = st.versions[hf]
                if list(v.key) != r["economic_key"]:
                    S.append(f"ECONOMIC_KEY_MISMATCH:{n}")
                m = r["metric"]
                if m["kind"] == "CANONICAL":
                    mm = m["mapping"]
                    e = st.mapping.lookup(mm["regime"], mm["statement"], mm["row_code"], v.period.end, as_of=cut)
                    ok = e is not None and e.canonical_metric == mm["canonical_metric"] == v.canonical_metric == m["id"]
                else:
                    ok = v.canonical_metric is None and v.metric_id == m["id"]
                if not ok:
                    S.append(f"MAPPING_CROSSWALK_MISMATCH:{n}")
            # S5 derived leaves
            self.stage = "S5_DERIVED"
            if not exc and not blocked:
                if name == "V3_DERIVE_INPUTS":
                    derived = {k: [_cs(cell[f]) if f in cell else None for f in v["inputs"]] for k, v in res.items()}
                    read_head = {r["read"]: _cs(r["head"]) for r in roster}
                    want = {d["name"]: [read_head.get(i) for i in d["inputs"]] for d in decl["derived"]}
                else:
                    derived = {k: v["inputs"] for k, v in _Q8._derive(res[0]).items()}
                    want = {d["name"]: d["inputs"] for d in decl["derived"]}
                counts["derived"] = len(derived)
                S += [f"DERIVED_LEAVES_MISMATCH:{k}" for k in sorted(set(derived) | set(want))
                      if derived.get(k) != want.get(k)]
        # S6 obligations: declared <-> expected, native evaluation read for every expected obligation
        self.stage = "S6_OBLIGATIONS"
        docmeta = st.docmeta.as_of(cut)
        lin = _PP.lineage_index(st, cut)
        links, xtrace = _PP.cross_report_links(frame, st, cut)
        base = _C.evaluate(frame, ENABLED, docmeta, lineage=lin, links=links)
        Dd = {o["id"]: o for o in decl["obligations"]}
        S += [f"OBLIGATION_NOT_EXPECTED:{i}" for i in sorted(set(Dd) - set(X))]
        S += [f"OPERAND_ROLE_MISMATCH:{i}" for i in sorted(set(Dd) & set(X)) if Dd[i] != X[i]]
        exp_nid = {}
        for i, ob in sorted(X.items()):
            fids = [fid_of.get(_cs(o["cell"])) for o in ob["operands"]]
            missing = [o["role"] for o, f in zip(ob["operands"], fids) if f is None]
            if missing:
                S += [f"REQUIRED_OPERAND_ABSENT:{i}:{r}" for r in missing]
                continue
            nid = _native_id(ob["kind"], ob["family"], fids, frame)
            exp_nid[i] = nid
            if nid not in base:
                unknown = ob["kind"] == "CASH_LINK_XREPORT" and any("XREPORT_UNKNOWN" in str(t) for t in (xtrace or []))
                S.append(f"{'INSTANCE_UNKNOWN' if unknown else 'REQUIRED_INSTANCE_ABSENT'}:{i}")
                continue
            res_, ids = base[nid]
            same = set(ids) == set(fids) if ob["kind"] == "SCOPE_SIGNATURE" else list(ids) == fids
            if not same:
                S.append(f"OPERAND_ROLE_MISMATCH:{i}")
            elif res_ is None:
                S.append(f"INSTANCE_UNKNOWN:{i}")
            elif res_ is False:
                S.append(f"INSTANCE_CONTRADICTED:{i}")
        # S7 native instances over the expected scope facts that no declared obligation maps to
        self.stage = "S7_UNDECLARED"
        declared_nids = set()
        for ob in decl["obligations"]:
            fids = [fid_of.get(_cs(o["cell"])) for o in ob["operands"]]
            if fids and None not in fids:
                declared_nids.add(_native_id(ob["kind"], ob["family"], fids, frame))
        s7 = set()
        for nid, (_r, ids) in base.items():
            if set(ids) & scope_fids and nid not in declared_nids:
                F = _family_of(nid)
                if fams.get(F, {}).get("status") == "NOT_APPLICABLE":
                    S.append(f"APPLICABILITY_CONTRADICTED:{F}")
                else:
                    S.append(f"UNDECLARED_NATIVE_INSTANCE:{nid}")
                    s7.add(nid)
        for i in sorted(set(X) - set(Dd)):
            if fam_flag.get(X[i]["family"]) in ("UNDECLARED", "UNKNOWN", "CONTRADICTED") or exp_nid.get(i) in s7:
                continue
            S.append(f"OBLIGATION_UNDECLARED:{i}")
        # S8 closure (finite fixpoint over the frame)
        self.stage = "S8_CLOSURE"
        clo = _closure(frame, base, lin, links, heads | cands)
        counts["closure"] = len(clo)
        sup = {_cs(c) for c in decl["support"]}
        clo_cells = {_cs(cell[f]) for f in clo}
        S += [f"CLOSURE_UNDECLARED_DEPENDENCY:{c}" for c in sorted(clo_cells - sup)]
        S += [f"DECLARED_SUPPORT_OUTSIDE_CLOSURE:{c}" for c in sorted(sup - clo_cells)]
        self.trace["closure"] = sorted(cell[f] for f in clo)
        # S9 alternatives (closed form before confusers)
        self.stage = "S9_ALTERNATIVES"
        n_alt = _alt_count(frame)
        counts["alternatives"] = n_alt
        self.add(*S)
        if n_alt > LIMITS["alternatives"]:
            self.add("LIMIT_ALTERNATIVES")
            return
        lib = _C.confusers(frame)
        if len(lib) != n_alt:                       # fail closed: the closed form must be the native count
            self.trace["alternatives_native"] = len(lib)
            self.add("LIMIT_ALTERNATIVES")
            return
        # S10 required pairs (EVIDENCE_ONLY)
        self.stage = "S10_REQUIRED_PAIRS"
        by = {}
        for f in clo:
            for d in DIMS7:
                by.setdefault((f, d), set()).add("CLOSURE")
        for cid, dim, ids, _ch, _t in lib:
            for f in ids:
                for d in dim.split("+"):
                    by.setdefault((f, d), set()).add(cid)
        counts["required_pairs"] = len(by)
        # S11 claims (§9) then per required pair
        self.stage = "S11_CLAIMS"
        self._claims_and_pairs(by, cut)

    def _claims_and_pairs(self, by, cut):
        st, rows = self.store, self.obj["prefix"]["rows"]
        payloads, auth_vs = self.payloads, self.authority["verifiers"]
        trust = [(i, x) for i, (r, x) in enumerate(zip(rows, payloads)) if r["kind"] == "TRUST" and isinstance(x, TrustedVerifier)]
        revs = [(i, x) for i, (r, x) in enumerate(zip(rows, payloads)) if r["kind"] == "TRUST" and isinstance(x, Revocation)]
        dated = [i for i, r in enumerate(rows) if r["recorded_at"] is not None]
        last_dated = dated[-1] if dated else -1
        arts = {}
        for i, (r, x) in enumerate(zip(rows, payloads)):
            if r["kind"] == "ARTIFACT":
                arts.setdefault(x["sha256"], []).append((i, x))
        not_counted, adverse_trace, S = [], [], []
        counted_pass, counted_fail, adverse = set(), set(), set()
        for j, (r, e) in enumerate(zip(rows, payloads)):
            if r["kind"] != "EVENT":
                continue
            v = st.versions[e.fact_version_id]
            fid = v.version_id
            check, why, s_extra = self._adjudicate(j, e, v, trust, revs, last_dated, arts, auth_vs)
            cover = {(fid, d) for d in e.dimensions if d in METHOD_CAPABILITY.get(e.method, frozenset())}
            if check is None:
                (counted_pass if e.result == "PASS" else counted_fail).update(cover)
            elif e.result == "PASS":
                not_counted.append(f"{j}:{fid}:{why}")
                S += s_extra
            elif check in (1, 2, 4) or why == "VERIFIER_REVOKED":
                not_counted.append(f"{j}:{fid}:{why}")
            else:
                adverse_trace.append(f"{j}:{fid}:{why}")
                adverse.update(cover)
        self.trace["claims_not_counted"] = sorted(not_counted)
        self.trace["claims_adverse_unresolved"] = sorted(adverse_trace)
        self.trace["nl09_not_counted"] = sorted(f"{i}:{x.fact_version_id}" for i, (r, x) in enumerate(zip(rows, payloads))
                                                if r["kind"] == "NL09")
        status, required_by = {}, {}
        for (f, d) in sorted(by):
            p, q = (f, d) in counted_pass, (f, d) in counted_fail
            if p and q:
                code = "EVIDENCE_CONFLICTED"
            elif q:
                code = "EVIDENCE_CONTRADICTED"
            elif (f, d) in adverse:
                code = "EVIDENCE_ADVERSE_UNRESOLVED"
            elif not p:
                code = "EVIDENCE_NOT_ESTABLISHED"
            else:
                if f not in status:
                    status[f] = st.status(f, at=cut)
                code = None if status[f][d].startswith("VERIFIED") else "NATIVE_STATUS_INCONSISTENT"
            if code is not None:
                S.append(f"{code}:{f}:{d}")
                if code.startswith("EVIDENCE_"):
                    required_by[f"{f}:{d}"] = sorted(by[(f, d)])
        self.trace["required_by"] = required_by
        self.add(*S)

    def _adjudicate(self, j, e, v, trust, revs, last_dated, arts, auth_vs):
        """§9 checks 1-13 in order; returns (None, None, []) when counted, else (check, REASON, S reasons)."""
        fid = v.version_id
        T = [(i, x) for i, x in trust if e.verifier_id is not None and x.verifier_id == e.verifier_id]
        if not T:
            return 1, "VERIFIER_NOT_TRUSTED", []
        Td = [(i, x) for i, x in T if enc(x) in auth_vs]
        if not Td:
            return 2, "AUTHORITY_ROOT_UNDECLARED", []
        before = [x for i, x in Td if i < j]
        if not before:
            return 3, "TRUST_NOT_BEFORE_EVENT", []
        tv = before[-1]
        if tv.provider != e.verifier_provider or e.method not in tv.methods:
            return 4, "METHOD_NOT_TRUSTED", []
        R = [i for i, x in revs if x.verifier_id == e.verifier_id]
        if any(self.obj["prefix"]["rows"][i]["recorded_at"] is not None or i < last_dated for i in R):
            return 5, "VERIFIER_REVOKED", []
        if R:
            return 5, "REVOCATION_UNBOUND", []
        A = arts.get(e.artifact_sha256, [])
        if not A:
            return 6, "ARTIFACT_NOT_REGISTERED", []
        if len(A) > 1:
            return 6, "AMBIGUOUS_REBIND", []
        ai, ap = A[0]
        if ai > j:
            return 7, "ARTIFACT_NOT_BEFORE_EVENT", []
        b = ap["binding"]
        if b is None:
            return 8, "ARTIFACT_NOT_BOUND", []
        if (b.fact_version_id != fid or b.locator_sha256 != _nsha(asdict(v.locator)) or b.method != e.method
                or not set(e.dimensions) <= set(b.dimensions) or b.outcome != e.result or b.verifier_id != e.verifier_id):
            return 9, "ARTIFACT_BINDING_MISMATCH", []
        if e.verifier_provider == v.extractor_provider and e.verifier_provider != "deterministic_tool":
            return 10, "SELF_VERIFICATION", []
        hits = self._locate(v)
        if hits is None or len(hits) != 1:
            return 11, "SOURCE_CELL_UNAVAILABLE", []
        art = self.docs[("ARTIFACT", e.artifact_sha256)]
        loc = v.locator
        if art["source"] != {"doc_sha256": loc.doc_sha256, "page": loc.page, "table_id": loc.table_id,
                             "row_label": loc.row_label, "col_label": loc.col_label}:
            return 12, "ARTIFACT_LOCATOR_MISMATCH", [f"ARTIFACT_LOCATOR_MISMATCH:{fid}"]
        t, row = hits[0]
        src_rb = _source_readback(self._sources[loc.doc_sha256], t, row)
        rb = art["readback"]
        if e.result == "PASS":
            bad = [d for d in e.dimensions if d in DIMS7
                   and not (d in rb and rb[d] == src_rb[d] and _agrees(v, d, rb[d]))]
            if bad:
                return 13, "ARTIFACT_CONTENT_MISMATCH", [f"ARTIFACT_CONTENT_MISMATCH:{fid}:{d}" for d in bad]
            return None, None, []
        covered = [d for d in e.dimensions if d in DIMS7 and d in METHOD_CAPABILITY.get(e.method, frozenset())]
        if not all(d in rb and rb[d] == src_rb[d] and not _agrees(v, d, rb[d]) for d in covered):
            return 13, "ADVERSE_CONTENT_NOT_PROVEN", []
        return None, None, []

    # -------------------------------------------------------------------------------- receipt
    def receipt(self):
        reasons = sorted(set(self.reasons))
        cls = {REASON_CLASS[r.split(":", 1)[0]] for r in reasons}
        verdict = f"{self.kind}_{'REFUSED' if 'R' in cls else 'UNKNOWN_BLOCKED' if 'B' in cls else 'ADMITTED'}"
        return {"schema": RECEIPT_SCHEMA, "contract": CONTRACT_ID, "kind": self.kind, "stage": self.stage,
                "verdict": verdict, "reasons": reasons, "expected_identity": self.expected_identity,
                "observed_identity": observed_identity(self.wire), "trace": self.trace, "limits": dict(RECEIPT_LIMITS),
                "code": CODE}


# ----------------------------------------------------------------------------------------------- API (§12)
def admit_structure(wire: bytes, expected_pin: bytes | None) -> dict:
    """Kind P: C1-C10, then the policy template and the native K5 + market gate (§8 P)."""
    run = _Run("P", wire, expected_pin)
    try:
        run.common()
        run.structure()
    except _Stop:
        pass
    return run.receipt()


RECEIPT_KEYS = ("schema", "contract", "kind", "stage", "verdict", "reasons", "expected_identity", "observed_identity",
                "trace", "limits", "code")


def _receipt_obj(receipt):
    """The receipt as a JSON object, or None when it is malformed (shape of §11 only; content is replayed)."""
    try:
        rc = _strict_load(receipt) if isinstance(receipt, (bytes, bytearray)) else json.loads(cj(receipt))
    except (WireError, TypeError, ValueError):
        return None
    if type(rc) is not dict or set(rc) != set(RECEIPT_KEYS) or rc["schema"] != RECEIPT_SCHEMA \
            or rc["contract"] != CONTRACT_ID or rc["kind"] not in ("P", "S"):
        return None
    obs, exp = rc["observed_identity"], rc["expected_identity"]
    if type(obs) is not dict or "envelope_sha256" not in obs or "envelope_size" not in obs:
        return None
    if exp is not None and (type(exp) is not dict or "pin_sha256" not in exp):
        return None
    return rc


def replay(wire: bytes | None, expected_pin: bytes | None, receipt) -> dict:
    """Replay a receipt from the retained bytes (§11). Nothing is repaired, resealed or re-pinned."""
    rc = _receipt_obj(receipt)
    kind = rc["kind"] if rc is not None else None

    def out(status, reasons):
        return {"schema": REPLAY_SCHEMA, "contract": CONTRACT_ID, "kind": kind, "status": status, "reasons": reasons}
    if rc is None:
        return out("REPLAY_MISMATCH", ["RECEIPT_MALFORMED"])
    if wire is None:
        return out("REPLAY_UNAVAILABLE", ["INPUT_NOT_RETAINED"])
    if isinstance(wire, bytearray):
        wire = bytes(wire)
    if not isinstance(wire, bytes) or h(wire) != rc["observed_identity"]["envelope_sha256"] \
            or len(wire) != rc["observed_identity"]["envelope_size"]:
        return out("REPLAY_INPUT_MISMATCH", ["ENVELOPE_IDENTITY_DIFFERS"])
    exp = rc["expected_identity"]
    if isinstance(expected_pin, bytearray):
        expected_pin = bytes(expected_pin)
    if (expected_pin is None) != (exp is None) or (
            expected_pin is not None and (not isinstance(expected_pin, bytes) or h(expected_pin) != exp["pin_sha256"])):
        return out("REPLAY_INPUT_MISMATCH", ["PIN_IDENTITY_DIFFERS"])
    again = (admit_structure if kind == "P" else admit_semantics)(wire, expected_pin)
    if receipt_bytes(again) == cj(rc):
        return out("REPLAY_MATCH", [])
    return out("REPLAY_MISMATCH", ["RECEIPT_DIFFERS"])


def admit_semantics(wire: bytes, expected_pin: bytes | None) -> dict:
    """Kind S: C1-C10 (its own run), then S1-S11 (§8 S). Never consults a P receipt."""
    run = _Run("S", wire, expected_pin)
    try:
        run.common()
        run.semantics()
    except _Stop:
        pass
    return run.receipt()
