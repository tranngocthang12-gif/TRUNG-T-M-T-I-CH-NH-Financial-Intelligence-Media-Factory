"""UNIT_V1 public builder (ADR-0036 phase A, PRE-CODE LOCK, revision A-R1). SYNTHETIC ONLY: a test fixture, not
production code.

Builds the public UNIT_V1 retained input envelopes (wire bytes), the external expected pins and the case catalogue
from native data shapes, through the native public writers only (FactStore.append/add_artifact/add_event/add_nl09 and
the mapping/trust/acceptance/docmeta registries of decision_support.q0607) and the native fixtures (synth.issuer,
q08q10_slice.FACT_SPECS/UNIT_DEFS/constants, tests/_q05q07_fixtures K5 window/declaration/mapping).

It never imports decision_support.input_envelope (the module C may write), and never calls evaluate_case, valuation,
PaperDesk.decide/_card, Slice.decide or the Q08-Q10 analysis. Contract: docs/PUBLIC_INPUT_ENVELOPE_CONTRACT.md
(ADR0036_INPUT_ENVELOPE_CONTRACT_V1R1). Every number below is a declared synthetic fixture value, not market evidence.
economic_edge=NOT_VALIDATED, real_case_authorized=false, decision_authorized=false, execution_available=false.
"""
from dataclasses import asdict, fields, is_dataclass, replace
from decimal import Decimal
import copy
import hashlib
import json
import pathlib
import re
import sys
import types
import typing

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
for _p in (str(HERE), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from decision_support import q08q10_slice as Q8                          # noqa: E402
from decision_support.q0607 import constraints as C                       # noqa: E402
from decision_support.q0607 import synth as SY                            # noqa: E402
from decision_support.q0607.facts_v2 import (FactStore, FactVersion, LineItem, Locator, Nl09Evidence,  # noqa: E402
                                             Period, Times, VerificationEvent, sha, ts)
from decision_support.q0607.registry import (AcceptedChecker, ArtifactBinding, DocMeta, MappingEntry,  # noqa: E402
                                             Revocation, TrustedVerifier)
from decision_support.q0607.units import Quantity, Rounding, Unit         # noqa: E402
import _q05q07_fixtures as F                                              # noqa: E402

# ----------------------------------------------------------------------------------------------- identifiers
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
D3 = {"wire_bytes": 16 * 2 ** 20, "blob_bytes": 2 * 2 ** 20, "blobs_total_bytes": 6 * 2 ** 20, "blob_records": 4096,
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
CONSUMER_PURPOSE = {"V3_DERIVE_INPUTS": "ENTRY", "Q08_READ_Q06": "ANALYSIS"}
REQUIRED_RISKS = {"V3_DERIVE_INPUTS": ("V3_FCFF_PROXY", "V3_NET_DEBT_PROXY"),
                  "Q08_READ_Q06": ("Q08_DILUTION_DECLARED", "Q08_DOMESTIC_ALLOCATION_ASSUMED", "Q08_NWC_RATIO_ASSUMED")}
RECEIPT_LIMITS = {"admission_scope": "SYNTHETIC_UNIT_V1_ONLY", "economic_edge": "NOT_VALIDATED", "real_case_authorized": False,
                  "decision_authorized": False, "execution_available": False, "causal_attribution": "NOT_IDENTIFIED",
                  "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY", "source_authentic": "NOT_ESTABLISHED",
                  "availability": "TIMESTAMPED_UNANCHORED"}
EVIDENCE_AT = "2026-04-01T00:00:00+00:00"
V1 = {"id": F.VERIFIER, "provider": "openai", "methods": ["INDEPENDENT_REEXTRACT"], "credential": "synthetic-credential",
      "known_at": F.TRUST_KNOWN_AT}
V2 = {"id": "SYNTH_VERIFIER_GOOGLE", "provider": "google", "methods": ["INDEPENDENT_REEXTRACT"],
      "credential": "synthetic-credential-google", "known_at": F.TRUST_KNOWN_AT}
FILING_SOURCE = "SYNTHETIC_FILING_INDEX"
MAPPING_TEXT = b"SYNTHETIC mapping fixture; not an official form text"     # sha256 == synth.FIXTURE_TEXT_SHA
POLICY_TEMPLATE_PATH = "examples/decision_case.synthetic.json"


# Reason code -> class (contract §10): "R" refuses, "B" blocks (unknown); verdict = R if any R, else B if any B.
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
    # A-R1 (contract V1R1): authority content one-to-one, adverse claims, independent obligation coverage
    "AUTHORITY_DECLARATION_UNMATCHED": "R", "EVIDENCE_ADVERSE_UNRESOLVED": "B", "SCOPE_CELL_UNDECLARED": "B",
    "SCOPE_CELL_NOT_EXPECTED": "R", "OBLIGATION_UNDECLARED": "B", "OBLIGATION_NOT_EXPECTED": "R",
    "APPLICABILITY_AMBIGUOUS": "B"}
CLAIM_REASONS = ("VERIFIER_NOT_TRUSTED", "AUTHORITY_ROOT_UNDECLARED", "TRUST_NOT_BEFORE_EVENT", "METHOD_NOT_TRUSTED",
                 "VERIFIER_REVOKED", "ARTIFACT_NOT_REGISTERED", "AMBIGUOUS_REBIND", "ARTIFACT_NOT_BEFORE_EVENT",
                 "ARTIFACT_NOT_BOUND", "ARTIFACT_BINDING_MISMATCH", "SELF_VERIFICATION", "SOURCE_CELL_UNAVAILABLE",
                 "ARTIFACT_LOCATOR_MISMATCH", "ARTIFACT_CONTENT_MISMATCH",
                 "REVOCATION_UNBOUND", "ADVERSE_CONTENT_NOT_PROVEN")      # last two: A-R1 (V1R1 §9)
RELATIONS_PRINTED = ("ORIGINAL", "REPEAT", "RESTATEMENT", "UNCLASSIFIED")
STRING_MAX_BYTES = 4096


def verdict_of(kind, reasons):
    cls = {REASON_CLASS[r.split(":", 1)[0]] for r in reasons}
    return f"{kind}_{'REFUSED' if 'R' in cls else 'UNKNOWN_BLOCKED' if 'B' in cls else 'ADMITTED'}"


# ----------------------------------------------------------------------------------------------- canonical JSON
def cj(obj) -> bytes:
    """UNIT_V1 canonical JSON: UTF-8, no BOM, sorted keys, compact, no NaN/float (floats are refused by the decoder)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class WireError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def depth_scan(text: str) -> int:
    """Maximum nesting of [ and { outside JSON strings (pre-parse, before any allocation of the tree)."""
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
            top = max(top, depth)
        elif ch in "]}":
            depth -= 1
    return top


def strict_load(data: bytes, *, depth_limit=D3["depth"]):
    """Contract §D1 decoder order: BOM, UTF-8, depth (pre-scan), JSON (duplicate key, float/NaN), canonical round trip."""
    if not isinstance(data, (bytes, bytearray)):
        raise WireError("WIRE_JSON_INVALID")
    data = bytes(data)
    if data[:3] == b"\xef\xbb\xbf":
        raise WireError("WIRE_BOM")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise WireError("WIRE_NOT_UTF8") from None
    if depth_scan(text) > depth_limit:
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


# ----------------------------------------------------------------------------------------------- typed codec
TYPED = {c.__name__: c for c in (FactVersion, LineItem, Period, Quantity, Unit, Rounding, Locator, Times,
                                 VerificationEvent, Nl09Evidence, MappingEntry, TrustedVerifier, Revocation,
                                 AcceptedChecker, DocMeta, ArtifactBinding)}
KIND_TYPES = {"FACT": ("FactVersion",), "EVENT": ("VerificationEvent",), "NL09": ("Nl09Evidence",),
              "MAPPING": ("MappingEntry",), "TRUST": ("TrustedVerifier", "Revocation"),
              "ACCEPTANCE": ("AcceptedChecker",), "DOCMETA": ("DocMeta",), "ARTIFACT": ("ArtifactEntry",)}
DECIMAL_RE = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")


def enc(o):
    """Typed encoding of a native dataclass: {"@type": ClassName, field: value...}; Decimal -> 'f' string,
    frozenset -> sorted list, tuple -> list (order kept), nested dataclasses typed."""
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
    """Strict typed decode: exact field set, exact scalar types, native constructor validation, and the
    re-encoding must equal the input (typed round trip)."""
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


def payload_enc(kind, p):
    if kind == "ARTIFACT":
        return {"@type": "ArtifactEntry", "sha256": p["sha256"], "size": p["size"],
                "binding": None if p["binding"] is None else enc(p["binding"])}
    return enc(p)


# ----------------------------------------------------------------------------------------------- tokens
_TOKEN = re.compile(r"\((0|[1-9][0-9]*)(\.[0-9]+)?\)|(-)?(0|[1-9][0-9]*)(\.[0-9]+)?")


def parse_token(tok):
    """Printed token grammar: NUM | '(' NUM ')' | '-' NUM; NUM = (0|[1-9][0-9]*)(.[0-9]+)?; negative zero refused."""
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


def token_of(d: Decimal) -> str:
    s = format(abs(d), "f")
    return f"({s})" if d < 0 else s


def sign_of(d: Decimal) -> str:
    return "+" if d > 0 else "-" if d < 0 else "0"


# ----------------------------------------------------------------------------------------------- unit specs
def _u(unit):
    return [unit.dim, unit.currency, unit.scale_exp]


def _doc_times(t):
    return [t.published_at, t.available_at, t.received_at, t.recorded_at]


def v3_spec():
    """POS_V3: synth.issuer(3) values and shapes, remapped so that every document hash is the SHA-256 of a real
    UNIT_V1 source document; V3 consumer `paper.derive_inputs`; K5 entry window of tests/_q05q07_fixtures."""
    versions, meta = SY.issuer(F.SEED)
    inv = {v: k for k, v in meta["docs"].items()}
    name_of = {v.version_id: n for n, v in versions.items()}
    filing = {m.doc_sha256: m for m in meta["docmeta"]}
    docs = {}
    for name, v in versions.items():
        key = inv[v.locator.doc_sha256]
        m = filing[v.locator.doc_sha256]
        d = docs.setdefault(key, {"key": key, "source_doc_id": v.source_doc_id, "entity": v.entity,
                                  "authority": v.authority, "times": _doc_times(v.times),
                                  "filing": {"period_end": m.period_end, "scope": m.scope, "source": m.source,
                                             "independent": m.independent, "role": m.role, "amends": None,
                                             "known_at": meta["docmeta_known_at"][v.locator.doc_sha256]},
                                  "tables": []})
        t = next((x for x in d["tables"] if x["table_id"] == v.locator.table_id), None)
        if t is None:
            t = {"table_id": v.locator.table_id, "page": v.locator.page, "statement": v.line.statement,
                 "regime": v.line.form_version, "scope": v.scope, "period": [v.period.start, v.period.end, v.period.basis],
                 "period_header": v.locator.period_header, "scope_header": v.locator.scope_header,
                 "col_label": v.locator.col_label, "row_codes_printed": v.locator.row_code_on_page is not None,
                 "unit": _u(v.quantity.unit), "rounding": [v.rounding.policy, v.rounding.step_exp],
                 "relation": v.relation, "rows": []}          # printed column classification (SOURCE V1R1)
            d["tables"].append(t)
        assert t["relation"] == v.relation, (t["table_id"], v.relation)
        row = {"name": name, "label": v.locator.row_label, "code": v.line.row_code, "token": token_of(v.quantity.value),
               "unit": None if _u(v.quantity.unit) == t["unit"] else _u(v.quantity.unit),
               "rounding": None if [v.rounding.policy, v.rounding.step_exp] == t["rounding"]
               else [v.rounding.policy, v.rounding.step_exp], "fact": {}}
        if v.relation != "ORIGINAL":
            row["fact"] = {"relation": v.relation, "relates_to": name_of[v.relates_to]}
        t["rows"].append(row)
    order = ["FY2024", "Q3_2025", "Q4_2025", "FY2025", "NOTES"]
    spec = {"unit": "V3", "mapped": True, "purpose": "ENTRY", "cutoff": F.DECISION_AT,
            "docs": [docs[k] for k in order], "verifiers": [copy.deepcopy(V1)], "acceptances": [],
            "consumer": {"name": "V3_DERIVE_INPUTS", "entity": F.ENTITY, "scope": "CONSOLIDATED", "fy": list(F.FY),
                         "decision_at": F.DECISION_AT, "market": "K5_ENTRY_WINDOW", "policy": "POLICY_TEMPLATE_RULES"},
            "scope_tables": [["FY2025", "B03_CUR"], ["FY2025", "B01_CUR"], ["NOTES", "SHARES"]],
            "market": {"price": 25000}}
    return _finish(spec)


Q8_TABLES = (  # statement, period basis, table unit, rows (code, value, unit override or None)
    ("B02", "FY", "VND_BN", [("01", "61000"), ("02", "1000"), ("10", "60000"), ("11", "45000"), ("20", "15000"),
                             ("21", "500"), ("22", "2000"), ("23", "1750"), ("25", "3000"), ("26", "2500"),
                             ("30", "8000"), ("31", "300"), ("32", "100"), ("40", "200"), ("50", "8200"),
                             ("51", "1640"), ("52", "0"), ("60", "6560"), ("61", "6000"), ("62", "560")]),
    ("B03", "FY", "VND_BN", [("02", "5000"), ("09", "-1000"), ("10", "-1500"), ("11", "1000"), ("20", "12000"),
                             ("21", "-9000"), ("30", "-9000"), ("40", "-1000"), ("50", "2000"), ("60", "3000"),
                             ("70", "5000")]),
    ("B01", "INSTANT", "VND_BN", [("110", "5000"), ("130", "7000"), ("140", "8000"), ("311", "5000"), ("270", "100000"),
                                  ("440", "100000"), ("411a", "62000")]),
    ("NOTE_SEGMENT", "FY", "VND_BN", [("REV_DOM", "42000"), ("REV_EXP", "18000"), ("REV_EXP_USD", "720", "USD_MN")]),
    ("NOTE_COST", "FY", "VND_BN", [("IMPORT_MATERIALS", "30000"), ("IMPORT_MATERIALS_USD", "1200", "USD_MN"),
                                   ("OTHER_CASH_OPEX", "15000")]),
    ("NOTE_TAX", "FY", "RATIO", [("CIT_RATE", "0.2")]),
    ("NOTE_DEBT", "INSTANT", "VND_BN", [("FIXED_PRINCIPAL", "15000"), ("FLOATING_PRINCIPAL", "10000"),
                                        ("FIXED_RATE", "0.07", "RATIO"), ("FLOATING_SPREAD", "0.02", "RATIO")]),
    ("NOTE_SHARES", "INSTANT", "MN_SHARES", [("SHARES_OUT", "6000"), ("DILUTIVE_POTENTIAL", "150"),
                                             ("SHARES_ISSUED", "6200"), ("PAR_VALUE", "10000", "VND_PER_SHARE")]),
)
Q8_UNITS = {**{k: list(v) for k, v in Q8.UNIT_DEFS.items()}, "VND_PER_SHARE": ["money_per_share", "VND", 0]}
Q8_PRESS_TIMES = ["2026-03-20T09:00:00+07:00", "2026-03-20T10:00:00+07:00", "2026-03-20T10:30:00+07:00",
                  "2026-03-20T10:35:00+07:00"]


def q08_spec():
    """POS_Q08: SYNTH_STEEL FY2025 annual report holding every FACT_SPECS value of q08q10_slice (unchanged) inside
    full statement/note tables, plus one VENDOR press release with a competitor for shares_out (same value, lower
    authority) and an order-backlog line that no reader consumes (outside the closure, a natural native survivor)."""
    spec_name = {(st, row): n for n, (st, row, *_rest) in Q8.FACT_SPECS.items()}
    for n, (st, row, basis, unit, value) in Q8.FACT_SPECS.items():           # the fixture values are inherited, not edited
        tbl = next(t for t in Q8_TABLES if t[0] == st)
        cell = next(r for r in tbl[3] if r[0] == row)
        assert cell[1] == value and (cell[2] if len(cell) > 2 else tbl[2]) == unit and tbl[1] == basis, n
    steel_times = ["2026-03-28T09:00:00+07:00", "2026-03-30T08:00:00+07:00", "2026-03-30T10:00:00+07:00",
                   "2026-03-30T10:05:00+07:00"]
    tables = []
    for st, basis, unit, rows in Q8_TABLES:
        start = Q8.BASE_START if basis == "FY" else Q8.BASE_END
        tables.append({"table_id": st, "page": 1, "statement": st, "regime": "TT200", "scope": Q8.SCOPE,
                       "period": [start, Q8.BASE_END, basis], "period_header": f"{start}..{Q8.BASE_END}|{basis}",
                       "scope_header": Q8.SCOPE, "col_label": "FY2025", "row_codes_printed": True,
                       "unit": Q8_UNITS[unit], "rounding": ["EXACT", 0], "relation": "ORIGINAL",
                       "rows": [{"name": spec_name.get((st, r[0]), f"{st}_{r[0]}"), "label": f"row {r[0]}", "code": r[0],
                                 "token": token_of(Decimal(r[1])), "unit": Q8_UNITS[r[2]] if len(r) > 2 else None,
                                 "rounding": None, "fact": {}} for r in rows]})
    annual = {"key": "ANNUAL", "source_doc_id": "SYNTHETIC_STEEL_FY2025", "entity": Q8.ENTITY, "authority": "ISSUER",
              "times": steel_times, "filing": {"period_end": Q8.BASE_END, "scope": Q8.SCOPE, "source": FILING_SOURCE,
                                               "independent": True, "role": "ISSUER", "amends": None,
                                               "known_at": steel_times[3]}, "tables": tables}
    press = {"key": "PRESS", "source_doc_id": "SYNTHETIC_STEEL_FY2025_PRESS", "entity": Q8.ENTITY, "authority": "VENDOR",
             "times": list(Q8_PRESS_TIMES),
             "filing": {"period_end": Q8.BASE_END, "scope": Q8.SCOPE, "source": FILING_SOURCE, "independent": True,
                        "role": "VENDOR", "amends": None, "known_at": Q8_PRESS_TIMES[3]},
             "tables": [{"table_id": "PR_SHARES", "page": 1, "statement": "NOTE_SHARES", "regime": "TT200",
                         "scope": Q8.SCOPE, "period": [Q8.BASE_END, Q8.BASE_END, "INSTANT"],
                         "period_header": f"{Q8.BASE_END}..{Q8.BASE_END}|INSTANT", "scope_header": Q8.SCOPE,
                         "col_label": "FY2025", "row_codes_printed": True, "unit": Q8_UNITS["MN_SHARES"],
                         "rounding": ["EXACT", 0], "relation": "UNCLASSIFIED",
                         "rows": [{"name": "press_shares_out", "label": "row SHARES_OUT", "code": "SHARES_OUT",
                                   "token": "6000", "unit": None, "rounding": None, "fact": {}}]},
                        {"table_id": "PR_BACKLOG", "page": 2, "statement": "NOTE_BACKLOG", "regime": "TT200",
                         "scope": Q8.SCOPE, "period": [Q8.BASE_END, Q8.BASE_END, "INSTANT"],
                         "period_header": f"{Q8.BASE_END}..{Q8.BASE_END}|INSTANT", "scope_header": Q8.SCOPE,
                         "col_label": "FY2025", "row_codes_printed": True, "unit": Q8_UNITS["VND_BN"],
                         "rounding": ["EXACT", 0], "relation": "UNCLASSIFIED",
                         "rows": [{"name": "press_order_backlog", "label": "row ORDER_BACKLOG", "code": "ORDER_BACKLOG",
                                   "token": "12000", "unit": None, "rounding": None, "fact": {}}]}]}
    spec = {"unit": "Q08", "mapped": False, "purpose": "ANALYSIS", "cutoff": Q8.DEMO_CUTOFF, "docs": [press, annual],
            "verifiers": [copy.deepcopy(V1)], "acceptances": [],
            "consumer": {"name": "Q08_READ_Q06", "entity": Q8.ENTITY, "scope": Q8.SCOPE,
                         "period": [Q8.BASE_START, Q8.BASE_END], "market": None, "policy": None},
            "scope_tables": [["PRESS", "PR_SHARES"], ["PRESS", "PR_BACKLOG"]] + [["ANNUAL", t[0]] for t in Q8_TABLES],
            "competitors": {"shares_out": [["PRESS", "PR_SHARES", "row SHARES_OUT"]]}, "market": None,
            "support_exclude": [["PRESS", "PR_BACKLOG"]]}
    return _finish(spec)


def _finish(spec):
    """Default claims (one 7-dimension INDEPENDENT_REEXTRACT PASS per fact by V1 at EVIDENCE_AT), the declaration
    template (independent copy of the documents taken now, before any mutation) and empty mutation hooks."""
    spec.setdefault("competitors", {})
    spec.setdefault("support_exclude", [])
    spec["claims"] = [{"id": f"C:{r['name']}", "fact": r["name"], "dims": list(DIMS7), "method": "INDEPENDENT_REEXTRACT",
                       "verifier": V1["id"], "provider": V1["provider"], "outcome": "PASS", "at": EVIDENCE_AT}
                      for d in spec["docs"] for t in d["tables"] for r in t["rows"] if r.get("fact") is not None]
    spec["template"] = copy.deepcopy(spec["docs"])
    spec["authority_verifiers"] = None          # None -> the verifiers of the unit
    for k in ("script_mut", "tail", "decl_mut", "blob_mut", "wire_mut", "auth_mut"):
        spec[k] = []
    spec["support_extra"] = []                   # [doc key, table_id] outside the scope whose cells are support (V1R1)
    spec["support"] = None                       # None -> every scope cell of the template
    spec["no_declaration"] = False
    return spec


# ----------------------------------------------------------------------------------------------- documents
def _unit_obj(u):
    return {"dim": u[0], "currency": u[1], "scale_exp": u[2]}


def _round_obj(r):
    return None if r is None else {"policy": r[0], "step_exp": r[1]}


def source_obj(doc):
    return {"schema": SOURCE_SCHEMA, "namespace": NAMESPACE, "source_doc_id": doc["source_doc_id"], "entity": doc["entity"],
            "tables": [{"table_id": t["table_id"], "page": t["page"], "statement": t["statement"], "regime": t["regime"],
                        "scope": t["scope"], "period": {"start": t["period"][0], "end": t["period"][1], "basis": t["period"][2]},
                        "period_header": t["period_header"], "scope_header": t["scope_header"], "col_label": t["col_label"],
                        "row_codes_printed": t["row_codes_printed"], "unit": _unit_obj(t["unit"]),
                        "rounding": _round_obj(t["rounding"]), "relation": t["relation"],
                        "rows": [{"row_label": r["label"], "row_code": r["code"], "token": r["token"],
                                  "unit": None if r.get("unit") is None else _unit_obj(r["unit"]),
                                  "rounding": None if r.get("rounding") is None else _round_obj(r["rounding"])}
                                 for r in t["rows"]]} for t in doc["tables"]]}


def cell_unit(table, row):
    return row.get("unit") or table["unit"]


def cell_rounding(table, row):
    return row.get("rounding") or table["rounding"]


def source_readback(doc, table, row):
    """What an independent re-extraction reads at a source cell, per content dimension (contract §S3)."""
    return {"ENTITY": doc["entity"],
            "LINE_ITEM": {"statement": table["statement"], "regime": table["regime"], "row_code": row["code"]},
            "PERIOD": {"start": table["period"][0], "end": table["period"][1], "basis": table["period"][2]},
            "SCALE_UNIT": _unit_obj(cell_unit(table, row)), "SCOPE": table["scope"],
            "SIGN": sign_of(parse_token(row["token"])), "VALUE_TOKEN": row["token"]}


class Ctx:
    """Everything realized for one unit: source bytes/hashes, FactVersions, claims, docmeta, cell maps."""

    def __init__(self, spec):
        self.spec = spec
        self.src, self.doc_sha, self.versions, self.cell = {}, {}, {}, {}
        self.where, self.claims, self.docmeta, self.ops = {}, {}, {}, []
        self.store = self.live = None
        self.prefix_count = None


def _make_fact(ctx, doc, table, row):
    o = row["fact"]
    unit = o.get("unit") or cell_unit(table, row)
    rnd = o["rounding"] if "rounding" in o else cell_rounding(table, row)
    value = Decimal(o["value"]) if "value" in o else parse_token(row["token"])
    line = LineItem(o.get("statement", table["statement"]), table["regime"], o.get("row_code", row["code"]))
    loc = Locator(ctx.doc_sha[doc["key"]], table["page"], table["table_id"], row["label"],
                  row["code"] if table["row_codes_printed"] else None, table["col_label"], table["period_header"],
                  table["scope_header"])
    if o.get("locator"):
        loc = replace(loc, **o["locator"])
    if "canonical_metric" in o:
        metric = o["canonical_metric"]
    else:
        metric = f"SYN.{line.statement}.{line.row_code}" if ctx.spec["mapped"] else None
    relation = o.get("relation", table.get("relation", "ORIGINAL"))
    rel_to = ctx.versions[o["relates_to"]].version_id if o.get("relates_to") else None
    return FactVersion(NAMESPACE, o.get("entity", doc["entity"]), line, Period(*o.get("period", table["period"])),
                       o.get("scope", table["scope"]), Quantity(value, Unit(*unit)), loc, Times(*doc["times"]),
                       doc["source_doc_id"], o.get("extractor", "deterministic_tool"), canonical_metric=metric,
                       relation=relation, relates_to=rel_to, authority=o.get("authority", doc["authority"]),
                       rounding=None if rnd is None else Rounding(*rnd))


def _artifact(ctx, c):
    v = ctx.versions[c["fact"]]
    doc, table, row = ctx.where[c["fact"]]
    rb = source_readback(doc, table, row)
    readback = {d: rb[d] for d in c["dims"] if d in DIMS7}
    readback.update(c.get("readback", {}))
    obj = {"schema": ARTIFACT_SCHEMA, "fact_version_id": v.version_id, "locator_sha256": sha(asdict(v.locator)),
           "method": c["method"], "verifier_id": c["verifier"], "outcome": c["outcome"], "dimensions": list(c["dims"]),
           "source": {"doc_sha256": v.locator.doc_sha256, "page": v.locator.page, "table_id": v.locator.table_id,
                      "row_label": v.locator.row_label, "col_label": v.locator.col_label},
           "readback": readback}
    for k, val in c.get("header", {}).items():
        obj[k] = val
    for k, val in c.get("source", {}).items():
        obj["source"][k] = val
    data = cj(obj)
    if c.get("binding", "AUTO") is None:
        binding = None
    else:
        binding = ArtifactBinding(v.version_id, sha(asdict(v.locator)), c["method"], tuple(c["dims"]), c["outcome"],
                                  c["verifier"])
        if isinstance(c.get("binding"), dict):
            binding = replace(binding, **c["binding"])
    event = VerificationEvent(v.version_id, tuple(c["dims"]), c["method"], c["provider"],
                              c.get("event_artifact", h(data)), c["outcome"], c["at"], verifier_id=c["verifier"])
    return {"bytes": data, "binding": binding, "event": event, "at": c.get("artifact_at", c["at"])}


def _verifier(v):
    return TrustedVerifier(v["id"], v["provider"], frozenset(v["methods"]), NAMESPACE, v["credential"])


def default_ops(ctx):
    spec, ops = ctx.spec, []
    if spec["mapped"]:
        for e in SY.fixture_mapping().entries:
            ops.append(("MAPPING", e, SY.MAPPING_KNOWN_AT))
    for v in spec["verifiers"]:
        ops.append(("TRUST", _verifier(v), v["known_at"]))
    for a in spec["acceptances"]:
        ops.append(("ACCEPT", AcceptedChecker(a["checker"], a["adr_ref"], a["accepted_at"], NAMESPACE), a["known_at"]))
    seen = set()
    for name in ctx.fact_order:
        key = ctx.where[name][0]["key"]
        if key not in seen and key in ctx.docmeta:
            ops.append(("DOCMETA", key, ctx.where[name][0]["filing"]["known_at"]))
        seen.add(key)
        ops.append(("FACT", name))
    for c in spec["claims"]:
        ops += [("ARTIFACT", c["id"]), ("EVENT", c["id"])]
    return ops


def execute(store, ctx, op):
    k = op[0]
    if k == "MAPPING":
        store.mapping.add(op[1], known_at=op[2])
    elif k == "TRUST":
        store.trust.add(op[1], known_at=op[2])
    elif k == "REVOKE":
        store.trust.revoke(op[1], op[2], known_at=op[3])
    elif k == "ACCEPT":
        store.acceptance.add(op[1], known_at=op[2])
    elif k == "DOCMETA":
        store.docmeta.add(ctx.docmeta[op[1]], known_at=op[2])
    elif k == "DOCMETA_RAW":
        store.docmeta.add(op[1], known_at=op[2])
    elif k == "FACT":
        store.append(ctx.versions[op[1]])
    elif k == "ARTIFACT":
        c = ctx.claims[op[1]]
        store.add_artifact(c["bytes"], recorded_at=c["at"], binding=c["binding"])
    elif k == "EVENT":
        store.add_event(ctx.claims[op[1]]["event"])
    elif k == "NL09":
        store.add_nl09(op[1])
    elif k == "RAW_EVENT":
        store.add_event(op[1])
    elif k == "ARTIFACT_RAW":
        store.add_artifact(op[1], recorded_at=op[2], binding=op[3])
    else:
        raise ValueError(f"unknown op {k}")


def realize(spec):
    """Produce the unit with the native writers; return (wire bytes, ctx). The live store may hold a tail of rows
    appended after the retained prefix (never packed)."""
    spec = copy.deepcopy(spec)
    ctx = Ctx(spec)
    for doc in spec["docs"]:
        ctx.src[doc["key"]] = cj(source_obj(doc))
        ctx.doc_sha[doc["key"]] = h(ctx.src[doc["key"]])
    rows = []
    for doc in spec["docs"]:
        for t in doc["tables"]:
            for r in t["rows"]:
                if r.get("fact") is not None:
                    rows.append(r["name"])
                    ctx.where[r["name"]] = (doc, t, r)
                    ctx.cell[r["name"]] = [doc["source_doc_id"], t["table_id"], r["label"]]
    ctx.fact_order = sorted(rows, key=lambda n: (ts(ctx.where[n][0]["times"][3]), rows.index(n)))
    for name in ctx.fact_order:
        doc, t, r = ctx.where[name]
        ctx.versions[name] = _make_fact(ctx, doc, t, r)
    for doc in spec["docs"]:
        f = doc.get("filing")
        if f is not None:
            ctx.docmeta[doc["key"]] = DocMeta(ctx.doc_sha[doc["key"]], f["period_end"], f["scope"], f["source"],
                                              f["independent"], f["role"],
                                              None if f["amends"] is None else ctx.doc_sha[f["amends"]])
    for c in spec["claims"]:
        ctx.claims[c["id"]] = _artifact(ctx, c)
    ops = default_ops(ctx)
    for m in spec["script_mut"]:
        ops = m(ops, ctx)
    ctx.ops = ops
    store = FactStore(NAMESPACE)
    for op in ops:
        execute(store, ctx, op)
    ctx.prefix_count = len(store.log)
    for op in spec["tail"]:
        execute(store, ctx, op(ctx) if callable(op) else op)
    ctx.live = store
    blobs = unit_blobs(ctx, store)
    for m in spec["blob_mut"]:
        blobs = m(blobs, ctx)
    ctx.blobs, ctx.consumer = blobs, consumer_config(ctx)
    wire = pack(store, cutoff=spec["cutoff"], purpose=spec["purpose"], consumer=ctx.consumer, blobs=blobs,
                prefix_count=ctx.prefix_count)
    for m in spec["wire_mut"]:
        wire = m(wire, ctx)
    return wire, ctx


# ----------------------------------------------------------------------------------------------- market / policy
def market_parts(price):
    bundle, meta = F.entry_window(price)
    rev = meta["latest_known"][F.ENTRY_SESSIONS[-1]]
    return bundle, F.declaration(rev), F.mapping()


def policy_obj():
    data = (ROOT / POLICY_TEMPLATE_PATH).read_bytes()
    rules = json.loads(data)["rules"]
    return {"schema": POLICY_SCHEMA, "source_template": POLICY_TEMPLATE_PATH, "source_template_sha256": h(data),
            "rules": {"max_quote_age_hours": rules["max_quote_age_hours"], "max_market_age_days": rules["max_market_age_days"]}}


def consumer_config(ctx):
    c = copy.deepcopy(ctx.spec["consumer"])
    if c.get("market") == "K5_ENTRY_WINDOW":
        c["market"] = {"kind": "K5_ENTRY_WINDOW", "entity": c["entity"],
                       "expected_context_sha256": ctx.market["bundle"]["expected_context_sha256"]}
    for k, v in ctx.spec.get("consumer_override", {}).items():
        c[k] = v
    return c


def unit_blobs(ctx, store):
    spec = ctx.spec
    out = [("SOURCE", ctx.src[d["key"]]) for d in spec["docs"]]
    arts = set()
    for name, c in ctx.claims.items():
        if any(op[0] == "ARTIFACT" and op[1] == name for op in ctx.ops):
            if c["bytes"] not in arts:
                arts.add(c["bytes"])
                out.append(("ARTIFACT", c["bytes"]))
    out.append(("AUTHORITY", cj(authority_obj(ctx))))
    if not spec["no_declaration"]:
        out.append(("DECLARATION", cj(declaration_obj(ctx))))
    if spec["mapped"]:
        out.append(("MAPPING_TEXT", MAPPING_TEXT))
    if spec["market"] is not None:
        bundle, decl, mapping = market_parts(spec["market"]["price"])
        for k, v in spec["market"].get("declaration", {}).items():
            decl[k] = v
        for k, v in spec["market"].get("price_fields", {}).items():
            decl["price"][k] = v
        for k, v in spec["market"].get("mapping", {}).items():
            mapping[k] = v
        ctx.market = {"bundle": bundle, "declaration": decl, "mapping": mapping}
        out += [("K5_RAW", bundle["raw"]), ("K5_CALENDAR", bundle["calendar_bytes"]),
                ("K5_CHECKPOINT_JOURNAL", bundle["checkpoint_journal_bytes"]),
                ("K5_CONTEXT", spec["market"].get("context_bytes", bundle["context_bytes"]))]
        out += [("K5_CATALOG", v) for _, v in sorted(bundle["catalog_versions"].items())]
        out += [("MARKET_DECLARATION", cj(decl)), ("MARKET_MAPPING", cj(mapping)), ("POLICY_TEMPLATE", cj(policy_obj()))]
    else:
        ctx.market = None
    return out


# ----------------------------------------------------------------------------------------------- packing
def log_payloads(store):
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


def log_rows(store, n=None):
    rows = []
    for i, (e, p) in enumerate(zip(store.log, log_payloads(store))):
        rows.append({"seq": i, "kind": e["kind"], "id": e["id"], "recorded_at": e["recorded_at"], "prev": e["prev"],
                     "chain": e["chain"], "payload": payload_enc(e["kind"], p)})
    return rows if n is None else rows[:n]


def blob_record(role, data):
    return {"role": role, "media_type": ROLE_MEDIA[role], "sha256": h(data), "size": len(data), "data_hex": data.hex()}


def pack(store, *, cutoff, purpose, consumer, blobs, prefix_count=None):
    """Reference packing (the C API `pack` must produce the same bytes for the same arguments). Refuses unknown roles,
    duplicate (role, bytes) records, a prefix count outside the log, and any ARTIFACT row of the prefix whose bytes
    are not supplied: it never reconstructs bytes from a hash."""
    n = len(store.log) if prefix_count is None else prefix_count
    if type(n) is not int or not 0 <= n <= len(store.log):
        raise ValueError("PACK_PREFIX_COUNT")
    rows = log_rows(store, n)
    recs, seen = [], set()
    for role, data in blobs:
        if role not in ROLE_MEDIA or not isinstance(data, bytes):
            raise ValueError("PACK_BLOB_ROLE")
        if (role, h(data)) in seen:
            raise ValueError("PACK_BLOB_DUPLICATE")
        seen.add((role, h(data)))
        recs.append(blob_record(role, data))
    have = {r["sha256"] for r in recs if r["role"] == "ARTIFACT"}
    for r in rows:
        if r["kind"] == "ARTIFACT" and r["id"] not in have:
            raise ValueError("PACK_ARTIFACT_BYTES_MISSING")
    recs.sort(key=lambda b: (b["role"], b["sha256"]))
    return cj({"schema": ENVELOPE_SCHEMA, "contract": CONTRACT_ID, "unit": UNIT_ID, "namespace": store.namespace,
               "purpose": purpose, "cutoff": cutoff, "consumer": consumer,
               "prefix": {"count": n, "head": rows[-1]["chain"] if rows else ZERO, "rows": rows}, "blobs": recs})


# ----------------------------------------------------------------------------------------------- identity / pin
PIN_FIELDS = ("envelope_schema", "contract", "unit", "namespace", "purpose", "cutoff", "consumer_sha256", "prefix_count",
              "prefix_head", "envelope_sha256", "envelope_size", "blob_set_sha256", "authority_sha256",
              "declaration_sha256", "policy_sha256", "market_sha256")


def _str_or_none(x):
    return x if type(x) is str else None


def observed_identity(wire: bytes) -> dict:
    base = {"envelope_sha256": h(wire), "envelope_size": len(wire)}
    try:
        if len(wire) > D3["wire_bytes"]:
            raise WireError("WIRE_LIMIT_BYTES")
        obj = strict_load(wire)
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


def make_pin(wire: bytes, **override) -> bytes:
    obs = observed_identity(wire)
    if not obs["decoded"]:
        raise ValueError("a pin is only made for a decodable envelope")
    pin = {"schema": PIN_SCHEMA, **{k: obs[k] for k in PIN_FIELDS}}
    pin.update(override)
    return cj(pin)


# ----------------------------------------------------------------------------------------------- authority / declaration
def authority_mappings():
    """V1R1 §4: the only authorized SYNTHETIC mapping content is the exact output of the pinned native generator
    synth.fixture_mapping(), in generator order, each recorded at synth.MAPPING_KNOWN_AT."""
    return [{"entry": enc(e), "recorded_at": SY.MAPPING_KNOWN_AT} for e in SY.fixture_mapping().entries]


def authority_filings(ctx):
    """V1R1 §4: the synthetic filing index of the unit, built from the unit's documents (raw SOURCE bytes hash and the
    filing template of each document), never from the retained DOCMETA rows. Sorted by (doc_sha256, cj(entry))."""
    out = []
    for d in ctx.spec["docs"]:
        f = d.get("filing")
        if f is None:
            continue
        m = DocMeta(ctx.doc_sha[d["key"]], f["period_end"], f["scope"], f["source"], f["independent"], f["role"],
                    None if f["amends"] is None else ctx.doc_sha[f["amends"]])
        out.append({"entry": enc(m), "recorded_at": f["known_at"]})
    return sorted(out, key=lambda x: (x["entry"]["doc_sha256"], cj(x["entry"])))


def authority_obj(ctx):
    spec = ctx.spec
    vs = spec["authority_verifiers"] if spec["authority_verifiers"] is not None else spec["verifiers"]
    obj = {"schema": AUTHORITY_SCHEMA, "namespace": NAMESPACE,
           "verifiers": sorted((enc(_verifier(v)) for v in vs), key=lambda x: x["verifier_id"]),
           "accepted_checkers": sorted((enc(AcceptedChecker(a["checker"], a["adr_ref"], a["accepted_at"], NAMESPACE))
                                        for a in spec["acceptances"]), key=lambda x: x["checker_sha256"]),
           "mapping_status": "SYNTHETIC_FIXTURE", "mapping_texts": [h(MAPPING_TEXT)] if spec["mapped"] else [],
           "filing_index_sources": [FILING_SOURCE],
           "mappings": authority_mappings() if spec["mapped"] else [],
           "filings": authority_filings(ctx)}
    ctx.authority = obj
    for m in spec["auth_mut"]:
        m(obj, ctx)
    return obj


def cell_str(cell):
    return "|".join(cell)


def _tables(spec):
    tmpl = {d["key"]: d for d in spec["template"]}
    return [(tmpl[dk], next(t for t in tmpl[dk]["tables"] if t["table_id"] == tid)) for dk, tid in spec["scope_tables"]]


def _cell(d, t, r):
    return [d["source_doc_id"], t["table_id"], r["label"]]


IDENTITY_LIB = {"B02": C.B02_IDENTITIES, "B01": C.B01_IDENTITIES, "B03": C.B03_IDENTITIES}


def _next_day(d):
    from datetime import date, timedelta
    return (date.fromisoformat(d) + timedelta(days=1)).isoformat()


def obligations(spec):
    return template_inventory(spec)[0]


def ambiguous_anchors(spec):
    return template_inventory(spec)[1]


def template_inventory(spec):
    """Template rules (contract V1R1 §4/§8 S2a), applied to the scope tables of the TEMPLATE (the form and filing
    structure of the unit), never to the rows actually present in the envelope. Cross-document operands (PERIOD_AGG
    ytd/q4, COMPARATIVE target) are searched in the unit documents, i.e. the documents carrying a filing entry.
    -> (obligations, ambiguous anchors ["<FAMILY>:<anchor cell>"])."""
    tables = _tables(spec)
    cells = [(d, t, r) for d, t in tables for r in t["rows"]]
    unit_docs = [d for d in spec["template"] if d.get("filing") is not None]
    unit_cells = [(d, t, r) for d in unit_docs for t in d["tables"] for r in t["rows"]]
    out, ambiguous = [], []

    def ob(family, kind, anchor, operands):
        out.append({"id": f"{family}:{kind}:{anchor}", "family": family, "kind": kind,
                    "operands": [{"role": role, "cell": c} for role, c in operands]})
    for d, t in tables:
        by = {r["code"]: r for r in t["rows"]}
        for cid, (lhs, terms) in IDENTITY_LIB.get(t["statement"], {}).items():
            if lhs in by and all(c in by for _, c in terms):
                ob("IDENTITY", cid, f"{d['source_doc_id']}|{t['table_id']}",
                   [("lhs", _cell(d, t, by[lhs]))] + [(f"t{i}", _cell(d, t, by[c])) for i, (_, c) in enumerate(terms, 1)])
    for d7, t7 in tables:
        r70 = next((r for r in t7["rows"] if r["code"] == "70"), None)
        if t7["statement"] != "B03" or t7["period"][2] != "FY" or r70 is None:
            continue
        for d1, t1 in tables:
            r110 = next((r for r in t1["rows"] if r["code"] == "110"), None)
            if (t1["statement"], t1["period"][2]) != ("B01", "INSTANT") or r110 is None:
                continue
            if (t1["period"][1], d1["entity"], t1["scope"], cell_unit(t1, r110)) != \
                    (t7["period"][1], d7["entity"], t7["scope"], cell_unit(t7, r70)):
                continue
            kind = "CASH_LINK" if d1 is d7 else "CASH_LINK_XREPORT"
            ob("CROSS_STATEMENT", kind, f"{d7['source_doc_id']}|{t7['table_id']}",
               [("b03_70", _cell(d7, t7, r70)), ("b01_110", _cell(d1, t1, r110))])
    for d, t, r in cells:                                   # PERIOD_AGG (V1R1): FY = YTD + Q4, exact windows
        if r["code"] not in C.FLOW_ROWS or t["period"][2] != "FY":
            continue
        k = (d["entity"], t["regime"], t["statement"], r["code"], t["scope"], cell_unit(t, r)[1])
        same = [x for x in unit_cells if (x[0]["entity"], x[1]["regime"], x[1]["statement"], x[2]["code"], x[1]["scope"],
                                          cell_unit(x[1], x[2])[1]) == k]
        ytd = [x for x in same if x[1]["period"][2] == "YTD" and x[1]["period"][0] == t["period"][0]
               and x[1]["period"][1] < t["period"][1]]
        q4 = [x for x in same if x[1]["period"][2] == "Q" and x[1]["period"][1] == t["period"][1]]
        if not ytd and not q4:
            continue
        c = _cell(d, t, r)
        if len(ytd) == 1 and len(q4) == 1 and _next_day(ytd[0][1]["period"][1]) == q4[0][1]["period"][0]:
            ob("PERIOD_AGG", "PERIOD_AGG", cell_str(c), [("fy", c), ("ytd", _cell(*ytd[0])), ("q4", _cell(*q4[0]))])
        else:
            ambiguous.append(f"PERIOD_AGG:{cell_str(c)}")
    amended = {d["filing"]["amends"] for d in unit_docs if d["filing"]["amends"] is not None}
    for d, t, r in cells:                                   # COMPARATIVE (V1R1): printed REPEAT -> current target
        if t["relation"] != "REPEAT":
            continue
        tdocs = [x for x in unit_docs if x is not d and x["key"] not in amended and x["entity"] == d["entity"]
                 and (x["filing"]["period_end"], x["filing"]["scope"], x["filing"]["role"], x["filing"]["independent"])
                 == (t["period"][1], t["scope"], "ISSUER", True)]
        tg = [(x, tt, rr) for x in tdocs for tt in x["tables"]
              if (tt["statement"], tt["regime"], tt["period"], tt["scope"]) == (t["statement"], t["regime"], t["period"], t["scope"])
              and tt["relation"] in ("ORIGINAL", "RESTATEMENT")
              for rr in tt["rows"] if rr["code"] == r["code"] and cell_unit(tt, rr) == cell_unit(t, r)]
        c = _cell(d, t, r)
        if len(tg) == 1:
            ob("COMPARATIVE", "COMPARATIVE", cell_str(c), [("target", _cell(*tg[0])), ("repeat", c)])
        else:
            ambiguous.append(f"COMPARATIVE:{cell_str(c)}")
    for d, t, r in cells:
        c = _cell(d, t, r)
        ob("ANCHORS", "TEMPORAL", cell_str(c), [("fact", c)])
        if t["row_codes_printed"]:
            ob("ANCHORS", "ROW_CODE", cell_str(c), [("fact", c)])
    for d, t, r in cells:
        if (t["statement"], r["code"]) != ("B01", "411a"):
            continue
        iss = [x for x in cells if (x[1]["statement"], x[2]["code"]) == ("NOTE_SHARES", "SHARES_ISSUED")
               and x[1]["period"][1] == t["period"][1] and x[0]["entity"] == d["entity"]]
        par = [x for x in cells if (x[1]["statement"], x[2]["code"]) == ("NOTE_SHARES", "PAR_VALUE")
               and x[1]["period"][1] == t["period"][1] and x[0]["entity"] == d["entity"]
               and cell_unit(x[1], x[2])[1] == cell_unit(t, r)[1]]
        if len(iss) == 1 and len(par) == 1:
            ob("ANCHORS", "PAR", cell_str(_cell(d, t, r)),
               [("capital", _cell(d, t, r)), ("shares_issued", _cell(*iss[0])), ("par_value", _cell(*par[0]))])
    for d, t in tables:
        if t["statement"] == "B02":
            ob("ANCHORS", "SCOPE_SIGNATURE", f"{d['source_doc_id']}|{t['table_id']}",
               [("member", _cell(d, t, r)) for r in t["rows"]])
    for d, t, r in cells:
        c = _cell(d, t, r)
        if t["period_header"] is not None:
            ob("HEADERS", "PERIOD_HEADER", cell_str(c), [("fact", c)])
        if t["scope_header"] is not None:
            ob("HEADERS", "SCOPE_HEADER", cell_str(c), [("fact", c)])
    for d, t, r in cells:
        c = _cell(d, t, r)
        if d.get("filing") is not None and d["filing"]["independent"]:
            ob("FILING", "FILING_PERIOD", cell_str(c), [("fact", c)])
            ob("FILING", "FILING_SCOPE", cell_str(c), [("fact", c)])
    for d, t, r in cells:
        c = _cell(d, t, r)
        if cell_unit(t, r)[0] == "shares" or (t["statement"] == "B01" and r["code"] in ("110", "270", "440")):
            ob("DOMAIN", "DOMAIN_NONNEG", cell_str(c), [("fact", c)])
        if (t["statement"], r["code"]) == ("NOTE_SHARES", "PAR_VALUE"):
            ob("DOMAIN", "DOMAIN_PAR_POSITIVE", cell_str(c), [("fact", c)])
    for d, t, r in cells:
        if (t["statement"], r["code"]) != ("NOTE_SHARES", "SHARES_OUT"):
            continue
        iss = [x for x in cells if (x[1]["statement"], x[2]["code"]) == ("NOTE_SHARES", "SHARES_ISSUED")
               and x[1]["period"][1] == t["period"][1] and x[0]["entity"] == d["entity"]]
        if len(iss) == 1:
            ob("DOMAIN", "DOMAIN_OUT_LE_ISSUED", cell_str(_cell(d, t, r)),
               [("shares_out", _cell(d, t, r)), ("shares_issued", _cell(*iss[0]))])
    return out, ambiguous


def scope_cells(spec):
    return [_cell(d, t, r) for d, t in _tables(spec) for r in t["rows"]]


def na_basis(spec, fam):
    """V1R1: the only accepted NOT_APPLICABLE basis is the computed one: no expected obligation of the family over the
    exact expected scope (sha256 of the canonical sorted scope cells)."""
    return f"NO_EXPECTED_OBLIGATION:{fam}:{h(cj(sorted(scope_cells(spec))))}"


V3_READS = (("cfo", ("B03", "20", "FY"), "FY", "VND", "money"), ("cfi", ("B03", "30", "FY"), "FY", "VND", "money"),
            ("cash", ("B01", "110", "INSTANT"), "END", "VND", "money"),
            ("shares", ("NOTE_SHARES", "SHARES_OUT", "INSTANT"), "END", "NONE", "shares"))
V3_DERIVED = (("fcff_proxy", ("cfo", "cfi")), ("net_debt", ("cash",)), ("shares", ("shares",)))
Q08_DERIVED = (("ebit", ("revenue", "import_cost", "other_cash_opex", "da")), ("capex", ("capex_cash",)),
               ("delta_nwc", ("chg_receivables", "chg_inventory", "chg_payables")),
               ("gross_debt", ("debt_fixed", "debt_floating")), ("net_debt", ("gross_debt", "cash")),
               ("diluted_shares", ("shares_out", "dilutive_shares")),
               ("nwc_ratio", ("receivables", "inventory", "payables", "revenue")),
               ("domestic_allocation", ("revenue_domestic", "revenue")))
RISKS = {"V3_DERIVE_INPUTS": (("V3_FCFF_PROXY", "fcff_proxy = B03.20 + B03.30 (CFO + CFI): a proxy, not normalized FCFF"),
                              ("V3_NET_DEBT_PROXY", "net_debt = -B01.110 assumes no interest-bearing debt: a proxy; it is "
                                                    "not a no-debt, no-other-claims, no-dilution or funding certificate")),
         "Q08_READ_Q06": (("Q08_DILUTION_DECLARED", "diluted_shares = shares_out + dilutive_shares as declared; no treasury method"),
                          ("Q08_DOMESTIC_ALLOCATION_ASSUMED", "import cost allocated by revenue share (assumption)"),
                          ("Q08_NWC_RATIO_ASSUMED", "NWC/revenue held constant (assumption)"))}
NOT_CHECKED = {"V3_DERIVE_INPUTS": (("NC:V3_DEBT_COMPLETENESS", "completeness of interest-bearing debt (net_debt proxy assumes none)"),),
               "Q08_READ_Q06": (("NC:Q08_REV_SEGMENT_SUM", "NOTE_SEGMENT REV_DOM + REV_EXP = B02.10"),
                                ("NC:Q08_B03_OPERATING_COMPONENTS", "B03.20 = sum of the B03 operating component rows"),
                                ("NC:Q08_FX_IMPLIED", "REV_EXP / REV_EXP_USD implied exchange rate"))}
NA_BASIS_A_PROSE = {"V3_DERIVE_INPUTS": {"PERIOD_AGG": "declared scope (FY2025 B03_CUR, B01_CUR, NOTES SHARES) has no FY+YTD+Q4 flow triple",
                                 "COMPARATIVE": "declared scope has no REPEAT comparative column"},
            "Q08_READ_Q06": {"PERIOD_AGG": "declared unit holds one annual report and one press release, no YTD/Q4 report",
                             "COMPARATIVE": "declared unit has no REPEAT comparative column"}}


def _metric(spec, st, code):
    if spec["mapped"]:
        m = f"SYN.{st}.{code}"
        return m, {"kind": "CANONICAL", "id": m,
                   "mapping": {"regime": "TT200", "statement": st, "row_code": code, "canonical_metric": m}}
    m = f"UNMAPPED:TT200:{st}:{code}"
    return m, {"kind": "UNMAPPED", "id": m}


def roster(spec):
    tables = _tables(spec)
    cons = spec["consumer"]
    if cons["name"] == "V3_DERIVE_INPUTS":
        fy = cons["fy"]
        reads = [(n, list(k), list(fy) if p == "FY" else [fy[1], fy[1]], ccy, dim) for n, k, p, ccy, dim in V3_READS]
    else:
        reads = []
        for n, (st, row, basis, unit, _) in Q8.FACT_SPECS.items():
            dim, ccy, _scale = Q8.UNIT_DEFS[unit]
            start = Q8.BASE_START if basis == "FY" else Q8.BASE_END
            reads.append((n, [st, row, basis], [start, Q8.BASE_END], ccy or "NONE", dim))
    out = []
    for n, key, period, ccy, dim in reads:
        hits = [(d, t, r) for d, t in tables for r in t["rows"]
                if (t["statement"], r["code"], t["period"][2]) == tuple(key) and t["period"][:2] == period
                and t["scope"] == cons["scope"] and d["entity"] == cons["entity"]
                and d["key"] not in [c[0] for c in spec["competitors"].get(n, [])]]
        assert len(hits) == 1, (n, len(hits))
        d, t, r = hits[0]
        metric, mobj = _metric(spec, key[0], key[1])
        head = _cell(d, t, r)
        comps = []
        for dk, tid, label in spec["competitors"].get(n, []):
            dd = next(x for x in spec["template"] if x["key"] == dk)
            comps.append([dd["source_doc_id"], tid, label])
        out.append({"read": n, "selector": {"key": key, "period": period, "entity": cons["entity"], "scope": cons["scope"],
                                            "currency": ccy, "dim": dim},
                    "head": head, "candidates": sorted([head] + comps),
                    "economic_key": [NAMESPACE, cons["entity"], metric, period[0], period[1], key[2], cons["scope"], dim,
                                     None if ccy == "NONE" else ccy],
                    "metric": mobj})
    return out


def declaration_obj(ctx):
    spec = ctx.spec
    cons = spec["consumer"]["name"]
    obls = obligations(spec)
    present = {o["family"] for o in obls}
    fam = {f: ({"status": "APPLICABLE", "basis": "native family applies to the declared scope (template rules)"}
               if f in present else {"status": "NOT_APPLICABLE", "basis": na_basis(spec, f)}) for f in FAMILIES}
    tables = _tables(spec)
    scope = [{"doc": d["source_doc_id"], "table_id": t["table_id"], "rows": [r["label"] for r in t["rows"]]} for d, t in tables]
    excl = [[next(d for d in spec["template"] if d["key"] == k)["source_doc_id"], tid] for k, tid in spec["support_exclude"]]
    tmpl = {d["key"]: d for d in spec["template"]}
    extra = [_cell(tmpl[k], t, r) for k, tid in spec["support_extra"] for t in tmpl[k]["tables"] if t["table_id"] == tid
             for r in t["rows"]]
    support = spec["support"] if spec["support"] is not None else \
        [_cell(d, t, r) for d, t in tables for r in t["rows"] if [d["source_doc_id"], t["table_id"]] not in excl] + extra
    decl = {"schema": DECLARATION_SCHEMA, "consumer": cons, "coverage": "COMPLETE", "families": fam, "scope": scope,
            "roster": roster(spec),
            "derived": [{"name": n, "inputs": list(i)} for n, i in (V3_DERIVED if cons == "V3_DERIVE_INPUTS" else Q08_DERIVED)],
            "support": sorted(support), "obligations": obls,
            "not_checked": [{"id": i, "relation": r, "required": False, "reason": "OUTSIDE_NATIVE_CATALOGUE"}
                            for i, r in NOT_CHECKED[cons]],
            "risks": [{"id": i, "certified": False, "basis": b} for i, b in RISKS[cons]]}
    for m in spec["decl_mut"]:
        m(decl, ctx)
    ctx.declaration = decl
    return decl


# ----------------------------------------------------------------------------------------------- case helpers
PA, PR, PB = "P_ADMITTED", "P_REFUSED", "P_UNKNOWN_BLOCKED"
SA, SR, SB = "S_ADMITTED", "S_REFUSED", "S_UNKNOWN_BLOCKED"
F_V3 = "B03_FY25_20"            # cfo head (closure)
OUT_V3 = "B02_FY25_01"          # outside the V3 closure
CASES = {}


def case(cid, family, unit, about):
    def reg(fn):
        CASES[cid] = {"id": cid, "family": family, "unit": unit, "about": about, "fn": fn}
        return fn
    return reg


def fid(ctx, name):
    return ctx.versions[name].version_id


def cref(ctx, name):
    return cell_str(ctx.cell[name])


def claim(spec, name):
    return next(c for c in spec["claims"] if c["fact"] == name)


def row_of(doc_spec, table_id, label):
    t = next(t for t in doc_spec["tables"] if t["table_id"] == table_id)
    return next(r for r in t["rows"] if r["label"] == label)


def doc(spec, key, template=False):
    return next(d for d in spec["template" if template else "docs"] if d["key"] == key)


def seq_of(ctx, pred, nth=0):
    hits = [i for i, (e, p) in enumerate(zip(ctx.live.log[:ctx.prefix_count], log_payloads(ctx.live)))
            if pred(e, p)]
    return hits[nth]


def fact_seq(ctx, name):
    return seq_of(ctx, lambda e, p: e["kind"] == "FACT" and e["id"] == fid(ctx, name))


def art_sha(ctx, cid):
    return h(ctx.claims[cid]["bytes"])


def frame_of(ctx):
    cut = ctx.spec["cutoff"]
    return {v.version_id: C.interp_from(v.version_id, v) for v in ctx.live.known_observations(cut)}


def required_dims(ctx, name):
    """Contract §S2: closure facts need the 7 content dimensions; any other fact needs the native dimension tags of
    every alternative of the full retained frame that affects it (q06-confusers-v1, pre-focus)."""
    if ctx.cell[name] in ctx.declaration["support"]:
        return list(DIMS7)
    f, tags = fid(ctx, name), set()
    for _cid, dim, ids, _ch, _t in C.confusers(frame_of(ctx)):
        if f in ids:
            tags |= set(dim.split("+"))
    return [d for d in DIMS7 if d in tags]


def not_established(ctx, name, dims=None):
    return [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, name)}:{d}" for d in (dims or required_dims(ctx, name))]


def I(P, S, p=(), s=(), *, pex=True, sex=True, px=(), sx=(), trace=None):
    return {"P": P, "S": S, "P_reasons": sorted(set(p)), "S_reasons": sorted(set(s)), "P_exact": pex, "S_exact": sex,
            "P_exclude": sorted(px), "S_exclude": sorted(sx), "trace": trace or {}}


def wobj(fn):
    def m(wire, ctx):
        obj = json.loads(wire)
        fn(obj, ctx)
        return cj(obj)
    return m


def rechain(obj, start=0):
    rows = obj["prefix"]["rows"]
    for i in range(start, len(rows)):
        prev = rows[i - 1]["chain"] if i else ZERO
        rows[i]["prev"] = prev
        rows[i]["chain"] = hashlib.sha256((prev + rows[i]["kind"] + rows[i]["id"]).encode()).hexdigest()
    obj["prefix"]["count"] = len(rows)
    obj["prefix"]["head"] = rows[-1]["chain"] if rows else ZERO


def ok_both():
    return lambda ctx, wire: I(PA, SA)


def base_spec(unit):
    return v3_spec() if unit == "V3" else q08_spec()


# ----------------------------------------------------------------------------------------------- POS
@case("POS_V3", "POS", "V3", "full-information V3 unit: 4 native reads, K5 entry window, every pair established")
def _():
    return v3_spec(), "own", lambda ctx, wire: I(PA, SA, trace={"counts": {"reads": 4, "derived": 3, "closure": 13, "obligations": 90,
                                                                          "alternatives": 1954, "required_pairs": 566}})


@case("POS_Q08", "POS", "Q08", "full-information Q08 unit: 24 native reads, VENDOR competitor, unread backlog line")
def _():
    return q08_spec(), "own", lambda ctx, wire: I(PA, SA, trace={"counts": {"reads": 24, "derived": 8, "closure": 54, "obligations": 353,
                                                                           "alternatives": 693, "required_pairs": 382}})


# ----------------------------------------------------------------------------------------------- P1: wire/structure
def _sub(a, b):
    def f(w):
        assert w.count(a) >= 1, a
        return w.replace(a, b, 1)
    return f


def _raw(fn):
    def build():
        sp = v3_spec()

        def m(wire, ctx):
            out = fn(wire)
            assert out != wire
            return out
        sp["wire_mut"].append(m)
        return sp
    return build


def _p1_raw(cid, about, fn, code, cls_p=PR, cls_s=SR):
    @case(cid, "P1", "V3", about)
    def _():
        return _raw(fn)(), "base", lambda ctx, wire: I(cls_p, cls_s, [code], [code])


_p1_raw("P1_WIRE_BOM", "UTF-8 BOM before the canonical envelope", lambda w: b"\xef\xbb\xbf" + w, "WIRE_BOM")
_p1_raw("P1_WIRE_NOT_UTF8", "one byte of a string replaced by 0xff", _sub(b"SYNTH_ISS3", b"SYNTH_ISS\xff"),
        "WIRE_NOT_UTF8")
_p1_raw("P1_WIRE_JSON_INVALID", "last byte truncated", lambda w: w[:-1], "WIRE_JSON_INVALID")
_p1_raw("P1_WIRE_DUPLICATE_KEY", "duplicate top-level key", lambda w: b'{"unit":"UNIT_V1",' + w[1:], "WIRE_DUPLICATE_KEY")
_p1_raw("P1_WIRE_FLOAT", "a typed integer written as a float", _sub(b'"page":1,', b'"page":1.0,'),
        "WIRE_FLOAT_OR_CONSTANT")
_p1_raw("P1_WIRE_NOT_CANONICAL", "same JSON value, non-canonical separators",
        lambda w: json.dumps(json.loads(w), sort_keys=True, ensure_ascii=False).encode(), "WIRE_NOT_CANONICAL")
_p1_raw("P1_LIMIT_WIRE", "envelope over 16 MiB (size checked before decoding)",
        lambda w: w + b" " * (D3["wire_bytes"] + 1 - len(w)), "WIRE_LIMIT_BYTES", PB, SB)


def _deep(n):
    x = []
    for _ in range(n - 1):
        x = [x]
    return x


def _limit_case(cid, about, fn, code, unit="V3", pin="own"):
    @case(cid, "P1", unit, about)
    def _():
        sp = base_spec(unit)
        sp["wire_mut"].append(wobj(fn))
        return sp, pin, lambda ctx, wire: I(PB, SB, [code], [code])


_limit_case("P1_LIMIT_DEPTH", "nesting depth 70 inside the consumer config",
            lambda o, c: o["consumer"].__setitem__("x", _deep(69)), "WIRE_DEPTH_LIMIT", pin="base")


def _filler(o, n, size=None):
    for i in range(n):
        data = (b"filler-%06d" % i) if size is None else (b"%06d" % i) + b"x" * (size - 6)
        o["blobs"].append(blob_record("MAPPING_TEXT", data))
    o["blobs"].sort(key=lambda b: (b["role"], b["sha256"]))


_limit_case("P1_LIMIT_BLOB_COUNT", "4097 blob records", lambda o, c: _filler(o, 4097 - len(o["blobs"])), "BLOB_LIMIT_COUNT")
_limit_case("P1_LIMIT_BLOB_BYTES", "one blob of 2 MiB + 1 byte", lambda o, c: _filler(o, 1, D3["blob_bytes"] + 1),
            "BLOB_LIMIT_BYTES")
_limit_case("P1_LIMIT_BLOB_TOTAL", "three 2 MiB blobs on top of the unit (> 6 MiB decoded)",
            lambda o, c: _filler(o, 3, D3["blob_bytes"]), "BLOB_LIMIT_TOTAL")
def _more_rows(o, c):
    rows = o["prefix"]["rows"]
    small = min(rows, key=lambda r: len(cj(r)))
    rows.extend(copy.deepcopy(small) for _ in range(D3["log_rows"] + 1 - len(rows)))


_limit_case("P1_LIMIT_LOG_ROWS", "8193 log rows (the smallest retained row repeated)", _more_rows, "PREFIX_LIMIT_ROWS", "Q08")


def _struct_case(cid, about, fn, reasons, unit="V3", pin="own", P=PR, S=SR):
    @case(cid, "P1", unit, about)
    def _():
        sp = base_spec(unit)
        sp["wire_mut"].append(wobj(fn))
        return sp, pin, lambda ctx, wire: I(P, S, reasons(ctx), reasons(ctx))


_struct_case("P1_WIRE_UNKNOWN_FIELD", "unknown top-level field", lambda o, c: o.__setitem__("extra", 1),
             lambda c: ["WIRE_SCHEMA:$.extra"])
_struct_case("P1_STRING_BOUND", "a consumer string of 4097 bytes (field bound checked before the consumer config)",
             lambda o, c: o["consumer"].__setitem__("scope", "C" * (STRING_MAX_BYTES + 1)),
             lambda c: ["WIRE_SCHEMA:$.consumer.scope"])
_struct_case("P1_NAMESPACE_REAL", "namespace REAL", lambda o, c: o.__setitem__("namespace", "REAL"),
             lambda c: ["NAMESPACE_NOT_SUPPORTED"])
_struct_case("P1_PURPOSE_EXIT", "purpose EXIT", lambda o, c: o.__setitem__("purpose", "EXIT"), lambda c: ["PURPOSE_NOT_SUPPORTED"])
_struct_case("P1_CONSUMER_UNKNOWN", "consumer name not in the contract",
             lambda o, c: o["consumer"].__setitem__("name", "V3_DECIDE"), lambda c: ["CONSUMER_NOT_SUPPORTED"])
_struct_case("P1_CONSUMER_DECISION_AT", "V3 decision_at differs from the cutoff",
             lambda o, c: o["consumer"].__setitem__("decision_at", "2026-04-15T04:00:00+00:00"),
             lambda c: ["CONSUMER_CONFIG_MISMATCH:decision_at"])
_struct_case("P1_Q08_CONSUMER_ENTITY", "Q08 entity differs from the module constant",
             lambda o, c: o["consumer"].__setitem__("entity", "SYNTH_STEEL_X"), lambda c: ["CONSUMER_CONFIG_MISMATCH:entity"],
             unit="Q08")
_struct_case("P1_Q08_MARKET_BLOB", "a K5 blob in a consumer without market",
             lambda o, c: (o["blobs"].append(blob_record("K5_RAW", b"{}\n")), o["blobs"].sort(key=lambda b: (b["role"], b["sha256"]))),
             lambda c: ["BLOB_ROLE_CARDINALITY:K5_RAW"], unit="Q08")


def _src_blob(o, ctx, key):
    sha_ = ctx.doc_sha[key]
    return next(b for b in o["blobs"] if b["role"] == "SOURCE" and b["sha256"] == sha_)


def _flip_digit(o, ctx):
    b = _src_blob(o, ctx, "Q3_2025")
    data = bytearray(bytes.fromhex(b["data_hex"]))
    i = data.index(b'"token":"') + 9
    data[i] = ord("1") if data[i] != ord("1") else ord("2")
    b["data_hex"] = bytes(data).hex()


_struct_case("P1_BLOB_SHA256_MISMATCH", "source bytes changed, declared hash kept", _flip_digit,
             lambda c: [f"BLOB_SHA256_MISMATCH:{c.doc_sha['Q3_2025']}"])
_struct_case("P1_BLOB_SIZE_MISMATCH", "declared size + 1",
             lambda o, c: _src_blob(o, c, "Q3_2025").__setitem__("size", _src_blob(o, c, "Q3_2025")["size"] + 1),
             lambda c: [f"BLOB_SIZE_MISMATCH:{c.doc_sha['Q3_2025']}"])


def _dup_art(o, ctx):
    sha_ = art_sha(ctx, f"C:{OUT_V3}")
    o["blobs"].append(copy.deepcopy(next(b for b in o["blobs"] if b["sha256"] == sha_)))
    o["blobs"].sort(key=lambda b: (b["role"], b["sha256"]))


_struct_case("P1_BLOB_DUPLICATE", "an artifact blob record repeated", _dup_art,
             lambda c: [f"BLOB_DUPLICATE:{art_sha(c, f'C:{OUT_V3}')}"])


def _bad_decl(o, ctx):
    b = next(b for b in o["blobs"] if b["role"] == "DECLARATION")
    data = json.dumps(json.loads(bytes.fromhex(b["data_hex"])), sort_keys=True, indent=1).encode()
    b.update(sha256=h(data), size=len(data), data_hex=data.hex())
    o["blobs"].sort(key=lambda b: (b["role"], b["sha256"]))


@case("P1_BLOB_MALFORMED", "P1", "V3", "declaration blob is valid JSON but not UNIT_V1 canonical")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_bad_decl))

    def intent(ctx, wire):
        sha_ = next(b["sha256"] for b in json.loads(wire)["blobs"] if b["role"] == "DECLARATION")
        return I(PR, SR, [f"BLOB_MALFORMED:DECLARATION:{sha_}"], [f"BLOB_MALFORMED:DECLARATION:{sha_}"])
    return sp, "own", intent


@case("P1_BLOB_UNREFERENCED", "P1", "V3", "an extra source document referenced by no fact or filing entry")
def _():
    sp = v3_spec()
    extra = copy.deepcopy(doc(sp, "FY2024"))
    extra["source_doc_id"] = "SYNTHETIC_UNUSED_3"
    data = cj(source_obj(extra))
    sp["blob_mut"].append(lambda blobs, ctx: blobs + [("SOURCE", data)])
    return sp, "own", lambda ctx, wire: I(PR, SR, [f"BLOB_UNREFERENCED:SOURCE:{h(data)}"], [f"BLOB_UNREFERENCED:SOURCE:{h(data)}"])


@case("P1_PIN_MALFORMED", "P1", "V3", "external expected pin is not a pin")
def _():
    return v3_spec(), (lambda wire, ctx, base: cj({})), lambda ctx, wire: I(PR, SR, ["PIN_MALFORMED"], ["PIN_MALFORMED"])


@case("P1_PIN_CUTOFF", "P1", "V3", "caller expects another cutoff than the envelope carries")
def _():
    return v3_spec(), (lambda wire, ctx, base: make_pin(wire, cutoff="2026-04-16T03:00:00+00:00")), \
        lambda ctx, wire: I(PR, SR, ["PIN_MISMATCH:cutoff"], ["PIN_MISMATCH:cutoff"])


@case("P1_PIN_PREFIX_COUNT", "P1", "V3", "caller expects one row less than the envelope retains")
def _():
    return v3_spec(), (lambda wire, ctx, base: make_pin(wire, prefix_count=ctx.prefix_count - 1)), \
        lambda ctx, wire: I(PR, SR, ["PIN_MISMATCH:prefix_count"], ["PIN_MISMATCH:prefix_count"])


@case("P1_SOURCE_TOKEN_MISMATCH", "P1", "V3", "printed token differs from the extracted value (fact outside closure)")
def _():
    sp = v3_spec()
    r = row_of(doc(sp, "FY2025"), "B02_CUR", "row 01")
    r["fact"]["value"] = format(parse_token(r["token"]), "f")
    r["token"] = token_of(parse_token(r["token"]) + 1)

    def intent(ctx, wire):
        f = fid(ctx, OUT_V3)
        return I(PR, SR, [f"SOURCE_TOKEN_MISMATCH:{f}"],
                 [f"SOURCE_TOKEN_MISMATCH:{f}", f"ARTIFACT_CONTENT_MISMATCH:{f}:VALUE_TOKEN"] + not_established(ctx, OUT_V3))
    return sp, "own", intent


@case("P1_SOURCE_LOCATOR_NOT_FOUND", "P1", "V3", "fact locator names a row the source does not print")
def _():
    sp = v3_spec()
    row_of(doc(sp, "FY2025"), "B02_CUR", "row 02")["fact"]["locator"] = {"row_label": "row 999"}

    def intent(ctx, wire):
        f = fid(ctx, "B02_FY25_02")
        return I(PR, SR, [f"SOURCE_LOCATOR_NOT_FOUND:{f}"], [f"SOURCE_LOCATOR_NOT_FOUND:{f}"] + not_established(ctx, "B02_FY25_02"))
    return sp, "own", intent


@case("P1_SOURCE_LOCATOR_NOT_UNIQUE", "P1", "V3", "source prints the located row label twice")
def _():
    sp = v3_spec()
    t = next(t for t in doc(sp, "FY2024")["tables"] if t["table_id"] == "B02_CUR")
    dup = copy.deepcopy(next(r for r in t["rows"] if r["label"] == "row 02"))
    dup.update(name="B02_FY24_02_dup", fact=None, token="1")
    t["rows"].append(dup)

    def intent(ctx, wire):
        f = fid(ctx, "B02_FY24_02")
        return I(PR, SR, [f"SOURCE_LOCATOR_NOT_UNIQUE:{f}"], [f"SOURCE_LOCATOR_NOT_UNIQUE:{f}"] + not_established(ctx, "B02_FY24_02"))
    return sp, "own", intent


@case("P1_SOURCE_BYTES_MISSING", "P1", "V3", "source bytes of one document absent")
def _():
    sp = v3_spec()
    sp["blob_mut"].append(lambda blobs, ctx: [(r, d) for r, d in blobs if not (r == "SOURCE" and h(d) == ctx.doc_sha["Q3_2025"])])

    def intent(ctx, wire):
        names = [n for n in ctx.fact_order if ctx.where[n][0]["key"] == "Q3_2025"]
        miss = f"SOURCE_BYTES_MISSING:{ctx.doc_sha['Q3_2025']}"
        return I(PB, SB, [miss], [miss] + [x for n in names for x in not_established(ctx, n)])
    return sp, "own", intent


@case("P1_ARTIFACT_BYTES_MISSING", "P1", "V3", "artifact bytes of one ARTIFACT row absent (replay impossible)")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(lambda o, c: o.__setitem__("blobs", [b for b in o["blobs"]
                                                                     if b["sha256"] != art_sha(c, f"C:{OUT_V3}")])))
    return sp, "own", lambda ctx, wire: I(PB, SB, [f"ARTIFACT_BYTES_MISSING:{art_sha(ctx, f'C:{OUT_V3}')}"],
                                          [f"ARTIFACT_BYTES_MISSING:{art_sha(ctx, f'C:{OUT_V3}')}"])


@case("P1_MAPPING_TEXT_MISSING", "P1", "V3", "mapping source text bytes absent")
def _():
    sp = v3_spec()
    sp["blob_mut"].append(lambda blobs, ctx: [(r, d) for r, d in blobs if r != "MAPPING_TEXT"])
    return sp, "own", lambda ctx, wire: I(PB, SB, [f"MAPPING_TEXT_MISSING:{h(MAPPING_TEXT)}"], [f"MAPPING_TEXT_MISSING:{h(MAPPING_TEXT)}"])


# ----------------------------------------------------------------------------------------------- P2: actual K5 / market
def _ctx_tamper(blobs, ctx):
    out = []
    for r, d in blobs:
        out.append((r, d.replace(b"fixture-custodian", b"fixture-custodiaN", 1) if r == "K5_CONTEXT" else d))
    return out


@case("P2_K5_CONTEXT_TAMPER", "P2", "V3", "K5 context bytes differ from the pinned context hash (actual K5 refusal)")
def _():
    sp = v3_spec()
    sp["blob_mut"].append(_ctx_tamper)
    return sp, "own", lambda ctx, wire: I(PR, SA, ["MARKET_GATE:K5_REPLAY_ERROR", "MARKET_K5_ERROR:ValueError"], [])


@case("P2_MARKET_MAPPING_STATUS", "P2", "V3", "symbol mapping status not DECLARED_SYNTHETIC_MAPPING")
def _():
    sp = v3_spec()
    sp["market"]["mapping"] = {"status": "UNDECLARED"}
    return sp, "own", lambda ctx, wire: I(PR, SA, ["MARKET_GATE:MAPPING_STATUS_INVALID"], [])


@case("P2_POLICY_RULES_ALTERED", "P2", "V3", "policy blob rules differ from the pinned repository template")
def _():
    sp = v3_spec()

    def m(blobs, ctx):
        out = []
        for r, d in blobs:
            if r == "POLICY_TEMPLATE":
                o = json.loads(d)
                o["rules"]["max_quote_age_hours"] = 71
                d = cj(o)
            out.append((r, d))
        return out
    sp["blob_mut"].append(m)
    return sp, "own", lambda ctx, wire: I(PR, SA, ["POLICY_TEMPLATE_MISMATCH"], [])


@case("P2_PRICE_NOT_CLOSE", "P2", "V3", "declared price differs from the K5-selected revision close")
def _():
    sp = v3_spec()
    sp["market"]["price_fields"] = {"value": "24990"}
    return sp, "own", lambda ctx, wire: I(PR, SA, ["MARKET_GATE:PRICE_NOT_EQUAL_REVISION_CLOSE"], [])


@case("P1_PIN_MISSING", "P1", "V3", "no external expected pin supplied")
def _():
    return v3_spec(), None, lambda ctx, wire: I(PR, SR, ["PIN_MISSING"], ["PIN_MISSING"])


# ----------------------------------------------------------------------------------------------- R: prefix / replay
XAI = "SYNTH_VERIFIER_XAI"


def event_seq(ctx, cid, nth=0):
    ev = ctx.claims[cid]["event"]
    return seq_of(ctx, lambda e, p: e["kind"] == "EVENT" and p == ev, nth)


def art_seq(ctx, cid, nth=0):
    s = art_sha(ctx, cid)
    return seq_of(ctx, lambda e, p: e["kind"] == "ARTIFACT" and e["id"] == s, nth)


def trust_seq(ctx, vid):
    return seq_of(ctx, lambda e, p: e["kind"] == "TRUST" and isinstance(p, TrustedVerifier) and p.verifier_id == vid)


def _xai_event(ctx, name, at, result="PASS", dims=DIMS7):
    return VerificationEvent(fid(ctx, name), tuple(dims), "INDEPENDENT_REEXTRACT", "xai", art_sha(ctx, f"C:{name}"),
                             result, at, verifier_id=XAI)


def _tamper_value(o, ctx):
    q = o["prefix"]["rows"][fact_seq(ctx, OUT_V3)]["payload"]["quantity"]
    q["value"] = str(Decimal(q["value"]) + 1)


@case("R_PAYLOAD_TAMPER", "R", "V3", "a FACT payload value changed, row id/chain kept (own pin)")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_tamper_value))
    return sp, "own", lambda ctx, wire: I(PR, SR, [f"PREFIX_IDENT_MISMATCH:{fact_seq(ctx, OUT_V3)}"],
                                          [f"PREFIX_IDENT_MISMATCH:{fact_seq(ctx, OUT_V3)}"])


@case("R_PAYLOAD_TAMPER_POS_PIN", "R", "V3", "the same tamper checked against the positive's external pin")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_tamper_value))
    r = lambda ctx: ["PIN_MISMATCH:envelope_sha256", f"PREFIX_IDENT_MISMATCH:{fact_seq(ctx, OUT_V3)}"]
    return sp, "base", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


def _del_row(o, ctx):
    rows = o["prefix"]["rows"]
    del rows[event_seq(ctx, f"C:{OUT_V3}")]
    o["prefix"]["count"] = len(rows)


@case("R_ROW_DELETED", "R", "V3", "one EVENT row removed from the prefix, count adjusted, chains kept")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_del_row))
    r = lambda c: [f"PREFIX_CHAIN_MISMATCH:{event_seq(c, f'C:{OUT_V3}')}", f"PREFIX_SEQ_INVALID:{event_seq(c, f'C:{OUT_V3}')}"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


def _swap_rows(o, ctx):
    rows, k = o["prefix"]["rows"], art_seq(ctx, f"C:{OUT_V3}")
    rows[k], rows[k + 1] = rows[k + 1], rows[k]
    rows[k]["seq"], rows[k + 1]["seq"] = k, k + 1


@case("R_ROW_REORDERED", "R", "V3", "ARTIFACT and EVENT rows swapped, seq renumbered, chains kept")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_swap_rows))
    r = lambda c: [f"PREFIX_CHAIN_MISMATCH:{art_seq(c, f'C:{OUT_V3}')}"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


def _extra_event(ops, ctx):
    return ops + [("RAW_EVENT", _xai_event(ctx, OUT_V3, EVIDENCE_AT))]


@case("R_ROW_EXTRA_POS_PIN", "R", "V3", "a validly chained untrusted EVENT appended to the prefix (positive pin)")
def _():
    sp = v3_spec()
    sp["script_mut"].append(_extra_event)
    r = ["PIN_MISMATCH:envelope_sha256", "PIN_MISMATCH:envelope_size", "PIN_MISMATCH:prefix_count", "PIN_MISMATCH:prefix_head"]
    return sp, "base", lambda ctx, wire: I(PR, SR, r, r)


@case("R_ROW_EXTRA_OWN_PIN", "R", "V3", "the same extended prefix under its own pin: an untrusted claim counts for nothing")
def _():
    sp = v3_spec()
    sp["script_mut"].append(_extra_event)
    return sp, "own", lambda ctx, wire: I(PA, SA, trace={"claims_not_counted": [
        f"{ctx.prefix_count - 1}:{fid(ctx, OUT_V3)}:VERIFIER_NOT_TRUSTED"]})


def _other_authority():
    sp = v3_spec()
    v = copy.deepcopy(V1)
    v["credential"] = "synthetic-credentiaX"          # same length: the envelope size does not move
    sp["authority_verifiers"] = [v]
    return sp


@case("R_SAME_HEAD_OTHER_AUTHORITY", "R", "V3", "same prefix and head, AUTHORITY blob declares another credential (positive pin)")
def _():
    def intent(ctx, wire):
        p = ["PIN_MISMATCH:authority_sha256", "PIN_MISMATCH:blob_set_sha256", "PIN_MISMATCH:envelope_sha256",
             f"AUTHORITY_ROW_UNDECLARED:{trust_seq(ctx, V1['id'])}"]
        return I(PR, SR, p, p + not_established(ctx, F_V3), sex=False,
                 sx=["PIN_MISMATCH:prefix_head", "PIN_MISMATCH:prefix_count", "PIN_MISMATCH:envelope_size"])
    return _other_authority(), "base", intent


@case("R_SAME_HEAD_OTHER_AUTHORITY_OWN_PIN", "R", "V3", "the same envelope under its own pin: the undeclared root still refuses")
def _():
    def intent(ctx, wire):
        p = [f"AUTHORITY_ROW_UNDECLARED:{trust_seq(ctx, V1['id'])}"]
        return I(PR, SR, p, p + not_established(ctx, F_V3), sex=False, sx=["PIN_MISMATCH:authority_sha256"])
    return _other_authority(), "own", intent


@case("R_APPEND_SAME_TS_RETAINED", "R", "V3", "a revocation appended to the LIVE log at the cutoff instant, after the retained prefix")
def _():
    sp = v3_spec()
    sp["tail"].append(("REVOKE", V1["id"], "fixture revocation at the decision instant", F.DECISION_AT))
    return sp, "own", lambda ctx, wire: I(PA, SA, trace={"wire_equals_case": "POS_V3"})


def v2_spec():
    """V3 unit where the closure fact F is attested by a second declared verifier V2 (google) instead of V1."""
    sp = v3_spec()
    sp["verifiers"].append(copy.deepcopy(V2))
    c = claim(sp, F_V3)
    c.update(verifier=V2["id"], provider=V2["provider"])
    return sp


@case("S3_V2_CONTROL", "S3", "V3", "control: F attested by a second declared trusted verifier")
def _():
    return v2_spec(), "own", lambda ctx, wire: I(PA, SA)


def _revoke_v2(at):
    return lambda ops, ctx: ops + [("REVOKE", V2["id"], "fixture revocation", at)]


@case("R_APPEND_SAME_TS_INCLUDED_POS_PIN", "R", "V3", "revocation at the cutoff instant retained in the prefix (pin of the unit before it)")
def _():
    sp = v2_spec()
    sp["script_mut"].append(_revoke_v2(F.DECISION_AT))
    r = ["PIN_MISMATCH:envelope_sha256", "PIN_MISMATCH:envelope_size", "PIN_MISMATCH:prefix_count", "PIN_MISMATCH:prefix_head"]
    return sp, (lambda wire, ctx, base: make_pin(realize(v2_spec())[0])), \
        lambda ctx, wire: I(PR, SR, r, r + not_established(ctx, F_V3))


@case("R_APPEND_SAME_TS_INCLUDED_OWN_PIN", "R", "V3", "the retained same-instant revocation under its own pin revokes")
def _():
    sp = v2_spec()
    sp["script_mut"].append(_revoke_v2(F.DECISION_AT))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], not_established(ctx, F_V3))


def _undated_annual_docmeta(ops, ctx):
    out = [op for op in ops if not (op[0] == "DOCMETA" and op[1] == "ANNUAL")]
    return out + [("DOCMETA", "ANNUAL", None)]


@case("R_UNDATED_NO_BORROW", "R", "Q08", "annual filing entry undated and last in the prefix; a dated row exists only in the live tail")
def _():
    sp = q08_spec()
    doc(sp, "ANNUAL")["filing"]["known_at"] = None        # A-R1: the authority filing entry is undated as well
    sp["script_mut"].append(_undated_annual_docmeta)
    sp["tail"].append(lambda ctx: ("RAW_EVENT", _xai_event(ctx, "press_order_backlog", Q8.DEMO_CUTOFF)))
    return sp, "own", None          # intent completed from the A3 native observation (see UNDATED_NO_BORROW below)


def _unmapped_metric(o, ctx):
    rows, i = o["prefix"]["rows"], fact_seq(ctx, OUT_V3)
    rows[i]["payload"]["canonical_metric"] = "SYN.B02.99"
    rows[i]["id"] = dec(rows[i]["payload"], ("FactVersion",)).version_id
    rechain(o, i)


@case("R_REPLAY_REJECTED", "R", "V3", "a FACT row with an unbacked canonical metric, ids and chains recomputed by the forger")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_unmapped_metric))
    r = lambda c: [f"PREFIX_REPLAY_REJECTED:{fact_seq(c, OUT_V3)}:FACT"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


def _artifact_size(o, ctx):
    o["prefix"]["rows"][art_seq(ctx, f"C:{OUT_V3}")]["payload"]["size"] += 1


@case("R_REPLAY_DIVERGED", "R", "V3", "an ARTIFACT row whose recorded size differs from the supplied bytes")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_artifact_size))
    r = lambda c: [f"PREFIX_REPLAY_DIVERGED:{art_seq(c, f'C:{OUT_V3}')}"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


@case("R_ROW_AFTER_CUTOFF", "R", "Q08", "a dated row after the envelope cutoff inside the retained prefix")
def _():
    sp = q08_spec()
    sp["script_mut"].append(lambda ops, ctx: ops + [("RAW_EVENT", _xai_event(ctx, "press_order_backlog",
                                                                           "2026-04-16T00:00:00+00:00"))])
    r = lambda c: [f"PREFIX_ROW_AFTER_CUTOFF:{c.prefix_count - 1}"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


def _count_plus_one(o, ctx):
    o["prefix"]["count"] = len(o["prefix"]["rows"]) + 1


@case("R_PREFIX_COUNT_MISMATCH", "R", "V3", "declared prefix count one above the retained rows (own pin)")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_count_plus_one))
    return sp, "own", lambda ctx, wire: I(PR, SR, ["PREFIX_COUNT_MISMATCH"], ["PREFIX_COUNT_MISMATCH"])


def _head_previous(o, ctx):
    o["prefix"]["head"] = o["prefix"]["rows"][-2]["chain"]


@case("R_PREFIX_HEAD_MISMATCH", "R", "V3", "declared prefix head is the chain of the second-to-last row (own pin)")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_head_previous))
    return sp, "own", lambda ctx, wire: I(PR, SR, ["PREFIX_HEAD_MISMATCH"], ["PREFIX_HEAD_MISMATCH"])


def _dup_method(o, ctx):
    p = o["prefix"]["rows"][trust_seq(ctx, V1["id"])]["payload"]
    assert p["@type"] == "TrustedVerifier"
    p["methods"] = p["methods"] + p["methods"][:1]


@case("R_PREFIX_PAYLOAD_INVALID", "R", "V3", "TRUST payload methods list repeats a method (not a canonical frozenset)")
def _():
    sp = v3_spec()
    sp["wire_mut"].append(wobj(_dup_method))
    r = lambda c: [f"PREFIX_PAYLOAD_INVALID:{trust_seq(c, V1['id'])}"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx))


# ----------------------------------------------------------------------------------------------- R (A-R1): authority content
WRONG_CFO_METRIC = "SYN.B03.CFO_ALT"


def _mapping_b0320(e):
    return isinstance(e, MappingEntry) and (e.statement, e.row_code) == ("B03", "20")


def _wrong_mapping_rows(ops, ctx):
    return [("MAPPING", replace(op[1], canonical_metric=WRONG_CFO_METRIC), op[2]) if op[0] == "MAPPING" and _mapping_b0320(op[1])
            else op for op in ops]


def _coherent_wrong_mapping_spec():
    """MAPPING row of (TT200, B03, 20) carries another canonical metric under the SAME mapping-text digest; the cfo
    fact, the roster crosswalk and the economic key all follow it (natively coherent: append and lookup accept it)."""
    sp = v3_spec()
    sp["script_mut"].append(_wrong_mapping_rows)
    row_of(doc(sp, "FY2025"), "B03_CUR", "row 20")["fact"]["canonical_metric"] = WRONG_CFO_METRIC

    def m(d, c):
        r = roster_entry(d, "cfo")
        r["metric"]["id"] = r["metric"]["mapping"]["canonical_metric"] = r["economic_key"][2] = WRONG_CFO_METRIC
    return dmut(sp, m)


def _mapping_row_seq(ctx):
    return seq_of(ctx, lambda e, p: e["kind"] == "MAPPING" and _mapping_b0320(p))


def _mapping_decl_index(ctx):
    return next(i for i, x in enumerate(ctx.authority["mappings"]) if (x["entry"]["statement"], x["entry"]["row_code"]) == ("B03", "20"))


@case("R_AUTHORITY_MAPPING_COHERENT_WRONG", "R", "V3", "a coherent wrong MAPPING row (same mapping-text digest) under its own "
                                                       "pin; the AUTHORITY typed mapping declarations are unchanged")
def _():
    def intent(ctx, wire):
        r = [f"AUTHORITY_ROW_UNDECLARED:{_mapping_row_seq(ctx)}", f"AUTHORITY_DECLARATION_UNMATCHED:MAPPING:{_mapping_decl_index(ctx)}"]
        return I(PR, SR, r, r)
    return _coherent_wrong_mapping_spec(), "own", intent


@case("R_AUTHORITY_MAPPING_RESEALED", "R", "V3", "the same coherent wrong mapping also written into the AUTHORITY mappings and "
                                                 "resealed under its own pin: not the pinned native generator")
def _():
    sp = _coherent_wrong_mapping_spec()

    def m(a, ctx):
        x = a["mappings"][_mapping_decl_index(ctx)]
        x["entry"]["canonical_metric"] = WRONG_CFO_METRIC
    sp["auth_mut"].append(m)

    def intent(ctx, wire):
        r = [f"BLOB_MALFORMED:AUTHORITY:{h(cj(ctx.authority))}"]
        return I(PR, SR, r, r)
    return sp, "own", intent


Q3_WRONG_END = "2025-06-30"


def _wrong_q3_docmeta(ops, ctx):
    return [("DOCMETA_RAW", replace(ctx.docmeta["Q3_2025"], period_end=Q3_WRONG_END), op[2])
            if op[0] == "DOCMETA" and op[1] == "Q3_2025" else op for op in ops]


def _docmeta_row_seq(ctx, key):
    return seq_of(ctx, lambda e, p: e["kind"] == "DOCMETA" and p.doc_sha256 == ctx.doc_sha[key])


def _filing_index(ctx, key):
    return next(i for i, x in enumerate(ctx.authority["filings"]) if x["entry"]["doc_sha256"] == ctx.doc_sha[key])


@case("R_AUTHORITY_DOCMETA_WRONG_PERIOD", "R", "V3", "the Q3 filing entry row says period end 2025-06-30 with the correct source "
                                                     "name; the AUTHORITY typed filing says 2025-09-30 (own pin)")
def _():
    sp = v3_spec()
    sp["script_mut"].append(_wrong_q3_docmeta)

    def intent(ctx, wire):
        r = [f"AUTHORITY_ROW_UNDECLARED:{_docmeta_row_seq(ctx, 'Q3_2025')}",
             f"AUTHORITY_DECLARATION_UNMATCHED:DOCMETA:{_filing_index(ctx, 'Q3_2025')}"]
        return I(PR, SR, r, r)
    return sp, "own", intent


def pin_diff(wire, base):
    o, b = observed_identity(wire), observed_identity(base)
    return [f"PIN_MISMATCH:{k}" for k in PIN_FIELDS if o[k] != b[k]]


@case("R_AUTHORITY_FILING_RESEALED_POS_PIN", "R", "V3", "the wrong Q3 filing written into both the row and the AUTHORITY, checked "
                                                        "against the external pin of the true unit")
def _():
    sp = v3_spec()
    sp["script_mut"].append(_wrong_q3_docmeta)

    def m(a, ctx):
        a["filings"][_filing_index(ctx, "Q3_2025")]["entry"]["period_end"] = Q3_WRONG_END
    sp["auth_mut"].append(m)

    def intent(ctx, wire):
        r = pin_diff(wire, base_wire("V3"))
        assert "PIN_MISMATCH:authority_sha256" in r
        return I(PR, SR, r, r)
    return sp, "base", intent


# ----------------------------------------------------------------------------------------------- S1: declaration / reads
def obl(ctx, oid):
    return next(o for o in ctx.declaration["obligations"] if o["id"] == oid)


def absent_reasons(ctx, cells):
    cs = [list(c) for c in cells]
    return [f"REQUIRED_OPERAND_ABSENT:{o['id']}:{op['role']}" for o in ctx.declaration["obligations"]
            for op in o["operands"] if op["cell"] in cs]


def drop_fact(spec, key, table_id, label):
    r = row_of(doc(spec, key), table_id, label)
    spec["claims"] = [c for c in spec["claims"] if c["fact"] != r["name"]]
    r["fact"] = None
    return r["name"]


def dmut(spec, fn):
    spec["decl_mut"].append(fn)
    return spec


def roster_entry(decl, read):
    return next(r for r in decl["roster"] if r["read"] == read)


B0340 = "SYNTHETIC_FY2025_3|B03_CUR|row 40"
OID_B03_50 = "IDENTITY:B03_50:SYNTHETIC_FY2025_3|B03_CUR"


@case("S1_MISSING_B0340", "S1", "V3", "B03 row 40 printed in the declared scope but never extracted (native skips B03_50 silently)")
def _():
    sp = v3_spec()
    drop_fact(sp, "FY2025", "B03_CUR", "row 40")
    cell = B0340.split("|")
    return sp, "own", lambda ctx, wire: I(PA, SR, [], [f"SCOPE_CELL_WITHOUT_FACT:{B0340}", f"DECLARED_SUPPORT_OUTSIDE_CLOSURE:{B0340}"]
                                          + absent_reasons(ctx, [cell]))


def _wrong_operand(decl, ctx):
    op = next(x for o in decl["obligations"] if o["id"] == OID_B03_50 for x in o["operands"] if x["role"] == "t3")
    op["cell"] = ["SYNTHETIC_FY2025_3", "B03_CUR", "row 60"]


@case("S1_WRONG_OPERAND", "S1", "V3", "B03_50 declared with row 60 as its third term")
def _():
    return dmut(v3_spec(), _wrong_operand), "own", lambda ctx, wire: I(PA, SR, [], [f"OPERAND_ROLE_MISMATCH:{OID_B03_50}"])


@case("S1_WRONG_REPORT", "S1", "Q08", "shares_out head declared on the VENDOR press release")
def _():
    sp = dmut(q08_spec(), lambda d, c: roster_entry(d, "shares_out").__setitem__(
        "head", ["SYNTHETIC_STEEL_FY2025_PRESS", "PR_SHARES", "row SHARES_OUT"]))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["READ_HEAD_MISMATCH:shares_out"])


@case("S1_WRONG_COLUMN", "S1", "V3", "cash read declared on the prior-year column")
def _():
    sp = dmut(v3_spec(), lambda d, c: roster_entry(d, "cash")["selector"].__setitem__("period", ["2024-12-31", "2024-12-31"]))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["ROSTER_SELECTOR_MISMATCH:cash"])


@case("S1_WRONG_MAPPING", "S1", "V3", "cfo crosswalk declared through row 30")
def _():
    sp = dmut(v3_spec(), lambda d, c: roster_entry(d, "cfo")["metric"]["mapping"].__setitem__("row_code", "30"))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["MAPPING_CROSSWALK_MISMATCH:cfo"])


@case("S1_WRONG_ECONOMIC_KEY", "S1", "V3", "cfo economic key declared with scope SEPARATE")
def _():
    sp = dmut(v3_spec(), lambda d, c: roster_entry(d, "cfo")["economic_key"].__setitem__(6, "SEPARATE"))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["ECONOMIC_KEY_MISMATCH:cfo"])


def _metric_id(d, c):
    r = roster_entry(d, "cfo")
    r["metric"]["id"] = r["metric"]["mapping"]["canonical_metric"] = r["economic_key"][2] = "SYN.CFO"


@case("S1_WRONG_METRIC_ID", "S1", "V3", "cfo declared under an invented canonical metric")
def _():
    return dmut(v3_spec(), _metric_id), "own", lambda ctx, wire: I(PA, SR, [], ["ECONOMIC_KEY_MISMATCH:cfo",
                                                                               "MAPPING_CROSSWALK_MISMATCH:cfo"])


def _unmapped_as_canonical(d, c):
    roster_entry(d, "revenue")["metric"] = {"kind": "CANONICAL", "id": "SYN.B02.10",
                                            "mapping": {"regime": "TT200", "statement": "B02", "row_code": "10",
                                                        "canonical_metric": "SYN.B02.10"}}


@case("S1_UNMAPPED_AS_CANONICAL", "S1", "Q08", "an unmapped Q08 line declared as a canonical metric")
def _():
    return dmut(q08_spec(), _unmapped_as_canonical), "own", \
        lambda ctx, wire: I(PA, SR, [], ["MAPPING_CROSSWALK_MISMATCH:revenue"])


@case("S1_MISSING_COMPETITOR", "S1", "Q08", "shares_out declared without its VENDOR competitor")
def _():
    sp = dmut(q08_spec(), lambda d, c: roster_entry(d, "shares_out").__setitem__(
        "candidates", [roster_entry(d, "shares_out")["head"]]))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["CANDIDATE_SET_MISMATCH:shares_out"])


@case("S1_APPLICABILITY_UNKNOWN", "S1", "V3", "IDENTITY applicability declared UNKNOWN")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["families"].__setitem__("IDENTITY", {"status": "UNKNOWN", "basis": "not assessed"}))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["APPLICABILITY_UNKNOWN:IDENTITY"])


for _fam in FAMILIES:
    def _mk(fam):
        @case(f"S1_FAMILY_UNDECLARED_{fam}", "S1", "V3", f"family {fam} missing from the declaration")
        def _():
            sp = dmut(v3_spec(), lambda d, c: d["families"].pop(fam))
            return sp, "own", lambda ctx, wire: I(PA, SB, [], [f"FAMILY_UNDECLARED:{fam}"])
    _mk(_fam)

for _fam in ("IDENTITY", "CROSS_STATEMENT", "ANCHORS", "HEADERS", "FILING", "DOMAIN"):
    def _mk(fam):
        def m(d, c):
            d["families"][fam] = {"status": "NOT_APPLICABLE", "basis": "declared not applicable"}
            d["obligations"] = [o for o in d["obligations"] if o["family"] != fam]

        @case(f"S1_NOT_APPLICABLE_CONTRADICTED_{fam}", "S1", "Q08", f"{fam} declared not applicable while native instances exist in scope")
        def _():
            return dmut(q08_spec(), m), "own", lambda ctx, wire: I(PA, SR, [], [f"APPLICABILITY_CONTRADICTED:{fam}"])
    _mk(_fam)


@case("S1_NOT_APPLICABLE_WITHOUT_BASIS", "S1", "V3", "PERIOD_AGG declared not applicable with an empty basis")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["families"]["PERIOD_AGG"].__setitem__("basis", ""))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["NOT_APPLICABLE_WITHOUT_BASIS:PERIOD_AGG"])


@case("S1_UNDECLARED_INSTANCE", "S1", "V3", "the PAR anchor obligation omitted while its native instance exists")
def _():
    sp = dmut(v3_spec(), lambda d, c: d.__setitem__("obligations", [o for o in d["obligations"] if o["kind"] != "PAR"]))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], [f"UNDECLARED_NATIVE_INSTANCE:PAR@{fid(ctx, 'B01_25_411a')}"])


@case("S1_COVERAGE_PARTIAL", "S1", "V3", "declaration coverage PARTIAL")
def _():
    return dmut(v3_spec(), lambda d, c: d.__setitem__("coverage", "PARTIAL")), "own", \
        lambda ctx, wire: I(PA, SB, [], ["SCOPE_COVERAGE_NOT_COMPLETE"])


def xreport_spec():
    """B03 published in a separate cash-flow document (no amends link): the cash link becomes cross-report."""
    sp = v3_spec()
    fy = doc(sp, "FY2025")
    b03 = next(t for t in fy["tables"] if t["table_id"] == "B03_CUR")
    fy["tables"].remove(b03)
    cf = copy.deepcopy({k: v for k, v in fy.items() if k != "tables"})
    cf.update(key="CF2025", source_doc_id="SYNTHETIC_CF2025_3", tables=[b03])
    sp["docs"].insert(sp["docs"].index(fy) + 1, cf)
    sp["template"] = copy.deepcopy(sp["docs"])
    sp["scope_tables"] = [["CF2025", "B03_CUR"], ["FY2025", "B01_CUR"], ["NOTES", "SHARES"]]
    return sp


@case("S1_XREPORT_LINK_UNKNOWN", "S1", "V3", "declared cross-report cash link whose native cohort status is unknown")
def _():
    return xreport_spec(), "own", lambda ctx, wire: I(PA, SB, [], ["INSTANCE_UNKNOWN:CROSS_STATEMENT:CASH_LINK_XREPORT:"
                                                                   "SYNTHETIC_CF2025_3|B03_CUR"])


@case("S1_REQUIRED_OUTSIDE_CATALOGUE", "S1", "V3", "a relation outside the native catalogue declared as required")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["not_checked"][0].__setitem__("required", True))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["REQUIRED_RELATION_OUTSIDE_NATIVE_CATALOGUE:NC:V3_DEBT_COMPLETENESS"])


@case("S1_ROSTER_COUNT", "S1", "V3", "roster declares three reads; the consumer makes four")
def _():
    return dmut(v3_spec(), lambda d, c: d["roster"].pop()), "own", lambda ctx, wire: I(PA, SR, [], ["ROSTER_READ_COUNT"])


@case("S1_DERIVED_LEAVES", "S1", "V3", "fcff_proxy declared with one leaf")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["derived"][0].__setitem__("inputs", ["cfo"]))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["DERIVED_LEAVES_MISMATCH:fcff_proxy"])


@case("S1_RISK_CERTIFIED", "S1", "V3", "the FCFF proxy risk declared as certified")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["risks"][0].__setitem__("certified", True))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["RISK_CERTIFICATION_NOT_SUPPORTED:V3_FCFF_PROXY"])


@case("S1_RISK_UNDECLARED", "S1", "V3", "the net-debt proxy risk omitted")
def _():
    sp = dmut(v3_spec(), lambda d, c: d.__setitem__("risks", d["risks"][:1]))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["RISK_UNDECLARED:V3_NET_DEBT_PROXY"])


@case("S1_DECLARATION_MISSING", "S1", "V3", "no DECLARATION blob (P is independent of it)")
def _():
    sp = v3_spec()
    sp["no_declaration"] = True
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["DECLARATION_MISSING"])


@case("S1_DECLARATION_CONSUMER_MISMATCH", "S1", "V3", "declaration names the Q08 consumer inside a V3 envelope")
def _():
    sp = dmut(v3_spec(), lambda d, c: d.__setitem__("consumer", "Q08_READ_Q06"))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], ["DECLARATION_CONSUMER_MISMATCH"])


B0360 = "SYNTHETIC_FY2025_3|B03_CUR|row 60"


def _scope_drop_row(d, c):
    e = next(x for x in d["scope"] if [x["doc"], x["table_id"]] == B0360.split("|")[:2])
    e["rows"] = [r for r in e["rows"] if r != "row 60"]


@case("S1_SCOPE_FACT_UNDECLARED", "S1", "V3", "B03 row 60 extracted in a declared scope table but left out of its declared rows")
def _():
    return dmut(v3_spec(), _scope_drop_row), "own", lambda ctx, wire: I(PA, SB, [], [f"SCOPE_FACT_UNDECLARED:{B0360}"])


@case("S1_INSTANCE_CONTRADICTED", "S1", "V3", "source prints and extracts B03 row 40 as 31882: native B03_50 evaluates False")
def _():
    sp = v3_spec()
    r = row_of(doc(sp, "FY2025"), "B03_CUR", "row 40")
    assert r["token"] == "21882"
    r["token"] = "31882"
    return sp, "own", lambda ctx, wire: I(PA, SR, [], [f"INSTANCE_CONTRADICTED:{OID_B03_50}"])


PAR_CELL = ["SYNTHETIC_NOTES_3", "SHARES", "row PAR_VALUE"]


@case("S1_SUPPORT_UNDECLARED", "S1", "V3", "a closure cell (par value) left out of the declared support")
def _():
    sp = dmut(v3_spec(), lambda d, c: d.__setitem__("support", [x for x in d["support"] if x != PAR_CELL]))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], [f"CLOSURE_UNDECLARED_DEPENDENCY:{cell_str(PAR_CELL)}"])


@case("S1_SUPPORT_EXTRA", "S1", "V3", "a cell outside the native closure declared as support")
def _():
    extra = ["SYNTHETIC_FY2025_3", "B02_CUR", "row 01"]
    sp = dmut(v3_spec(), lambda d, c: d.__setitem__("support", sorted(d["support"] + [extra])))
    return sp, "own", lambda ctx, wire: I(PA, SR, [], [f"DECLARED_SUPPORT_OUTSIDE_CLOSURE:{cell_str(extra)}"])


@case("S1_LIMIT_KEYS", "S1", "V3", "8192 additional not-checked keys (distinct declaration keys > 8192)")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["not_checked"].extend(
        {"id": f"NC:FILL:{i:05d}", "relation": "filler", "required": False, "reason": "OUTSIDE_NATIVE_CATALOGUE"}
        for i in range(8192)))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["LIMIT_KEYS"])


# ----------------------------------------------------------------------------------------------- S1 (A-R1): independent coverage
def absent_expected(ctx, cells):
    """REQUIRED_OPERAND_ABSENT of the EXPECTED obligations (template rules over the raw SOURCE), never the declared."""
    cs = [list(c) for c in cells]
    return [f"REQUIRED_OPERAND_ABSENT:{o['id']}:{op['role']}" for o in obligations(ctx.spec)
            for op in o["operands"] if op["cell"] in cs]


def _combined_b0340(d, c):
    cell = B0340.split("|")
    e = next(x for x in d["scope"] if [x["doc"], x["table_id"]] == cell[:2])
    e["rows"] = [r for r in e["rows"] if r != cell[2]]
    d["support"] = [x for x in d["support"] if x != cell]
    d["obligations"] = [o for o in d["obligations"] if not any(op["cell"] == cell for op in o["operands"])]


@case("S1_COMBINED_DELETION_B0340", "S1", "V3", "B03 row 40 printed in the source; its FACT, declared scope row, support and "
                                                "every related obligation all removed (own pin)")
def _():
    sp = dmut(v3_spec(), _combined_b0340)
    drop_fact(sp, "FY2025", "B03_CUR", "row 40")
    cell = B0340.split("|")

    def intent(ctx, wire):
        absent = absent_expected(ctx, [cell])
        undeclared = sorted({f"OBLIGATION_UNDECLARED:{r.split(':', 1)[1].rsplit(':', 1)[0]}" for r in absent})
        assert len(absent) == 7 and len(undeclared) == 7
        return I(PA, SR, [], [f"SCOPE_CELL_WITHOUT_FACT:{B0340}", f"SCOPE_CELL_UNDECLARED:{B0340}"] + absent + undeclared)
    return sp, "own", intent


def _drop_backlog_table(d, c):
    e = next(x for x in d["scope"] if x["table_id"] == "PR_BACKLOG")
    d["scope"].remove(e)
    d["obligations"] = [o for o in d["obligations"] if not any(op["cell"][1] == "PR_BACKLOG" for op in o["operands"])]


@case("S1_SCOPE_TABLE_DROPPED", "S1", "Q08", "the whole VENDOR backlog table (outside the closure) left out of the declared "
                                             "scope with its obligations; the source and the fact keep it")
def _():
    def intent(ctx, wire):
        f = fid(ctx, "press_order_backlog")
        kinds = sorted({o["kind"] for o in obligations(ctx.spec) if any(op["cell"][1] == "PR_BACKLOG" for op in o["operands"])})
        return I(PA, SB, [], [f"SCOPE_FACT_UNDECLARED:{cref(ctx, 'press_order_backlog')}"]
                 + [f"UNDECLARED_NATIVE_INSTANCE:{k}@{f}" for k in kinds])
    return dmut(q08_spec(), _drop_backlog_table), "own", intent


B02_01 = ["SYNTHETIC_FY2025_3", "B02_CUR", "row 01"]


def _declare_unexpected(d, c):
    d["scope"].append({"doc": B02_01[0], "table_id": B02_01[1], "rows": [B02_01[2]]})
    d["obligations"].append({"id": f"ANCHORS:TEMPORAL:{cell_str(B02_01)}", "family": "ANCHORS", "kind": "TEMPORAL",
                             "operands": [{"role": "fact", "cell": list(B02_01)}]})


@case("S1_DECLARATION_NOT_EXPECTED", "S1", "V3", "a B02 row and its temporal anchor declared although the V3 template does "
                                                 "not cover B02")
def _():
    return dmut(v3_spec(), _declare_unexpected), "own", lambda ctx, wire: I(PA, SR, [], [
        f"SCOPE_CELL_NOT_EXPECTED:{cell_str(B02_01)}", f"OBLIGATION_NOT_EXPECTED:ANCHORS:TEMPORAL:{cell_str(B02_01)}"])


@case("S1_NOT_APPLICABLE_PROSE_BASIS", "S1", "V3", "PERIOD_AGG declared not applicable with the phase-A prose basis instead of "
                                                   "the computed basis")
def _():
    sp = dmut(v3_spec(), lambda d, c: d["families"]["PERIOD_AGG"].__setitem__(
        "basis", NA_BASIS_A_PROSE["V3_DERIVE_INPUTS"]["PERIOD_AGG"]))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["NOT_APPLICABLE_WITHOUT_BASIS:PERIOD_AGG"])


# ---- PERIOD_AGG / COMPARATIVE natively applicable (V3 variant: B03 interim reports and a prior-year comparative)
B03_FY24 = {"20": "250000", "30": "-60000", "40": "10000", "50": "200000", "60": "-100000", "70": "100000"}
B03_YTD25 = {"20": "200000", "30": "-50000", "40": "15000", "50": "165000"}
B03_Q425 = {"20": "90749", "30": "-17274", "40": "6882", "50": "80357"}


def _b03_table(proto, table_id, period, relation, values, tag, relates=None):
    t = copy.deepcopy({k: v for k, v in proto.items() if k != "rows"})
    t.update(table_id=table_id, col_label=table_id, period=list(period), relation=relation,
             period_header=f"{period[0]}..{period[1]}|{period[2]}")
    t["rows"] = []
    for code, val in values.items():
        r = {"name": f"B03_{tag}_{code}", "label": f"row {code}", "code": code, "token": token_of(Decimal(val)),
             "unit": None, "rounding": None, "fact": {}}
        if relates is not None:
            r["fact"] = {"relation": relation, "relates_to": f"B03_{relates}_{code}"}
        t["rows"].append(r)
    return t


def pa_cmp_spec(q4_period=("2025-10-01", "2025-12-31", "Q")):
    """POS_V3 plus B03 tables natively closing PERIOD_AGG (FY2025 = Q3 YTD + Q4) and COMPARATIVE (FY2025 report's
    prior-year column REPEAT -> FY2024 report). The values satisfy the native B03 identities and FY = YTD + Q4."""
    sp = v3_spec()
    proto = next(t for t in doc(sp, "FY2025")["tables"] if t["table_id"] == "B03_CUR")
    assert {r["code"]: r["token"] for r in proto["rows"]} == {"20": "290749", "30": "(67274)", "40": "21882", "50": "245357",
                                                             "60": "(150167)", "70": "95190"}
    for c in ("20", "30", "40", "50"):
        assert Decimal(B03_YTD25[c]) + Decimal(B03_Q425[c]) == parse_token(row_of(doc(sp, "FY2025"), "B03_CUR", f"row {c}")["token"])
    new = [("FY2024", _b03_table(proto, "B03_CUR", ("2024-01-01", "2024-12-31", "FY"), "ORIGINAL", B03_FY24, "FY24")),
           ("FY2025", _b03_table(proto, "B03_PRIOR", ("2024-01-01", "2024-12-31", "FY"), "REPEAT", B03_FY24, "PR24", "FY24")),
           ("Q3_2025", _b03_table(proto, "B03_YTD", ("2025-01-01", "2025-09-30", "YTD"), "ORIGINAL", B03_YTD25, "YTD25")),
           ("Q4_2025", _b03_table(proto, "B03_Q", q4_period, "ORIGINAL", B03_Q425, "Q425"))]
    for key, t in new:
        doc(sp, key)["tables"].append(t)
        sp["claims"] += [{"id": f"C:{r['name']}", "fact": r["name"], "dims": list(DIMS7), "method": "INDEPENDENT_REEXTRACT",
                          "verifier": V1["id"], "provider": V1["provider"], "outcome": "PASS", "at": EVIDENCE_AT}
                         for r in t["rows"]]
    sp["template"] = copy.deepcopy(sp["docs"])
    sp["scope_tables"] = [["FY2025", "B03_CUR"], ["FY2025", "B03_PRIOR"], ["FY2025", "B01_CUR"], ["NOTES", "SHARES"]]
    sp["support_exclude"] = [["FY2025", "B03_PRIOR"]]
    sp["support_extra"] = [["Q3_2025", "B03_YTD"], ["Q4_2025", "B03_Q"]]
    return sp


PA_CMP_COUNTS = {"reads": 4, "derived": 3, "closure": 21, "obligations": 138, "alternatives": 2094,
                 "required_pairs": 682}        # locked from the A-R1 native observation of the unit (a3r1_selfcheck)
B03_20 = ["SYNTHETIC_FY2025_3", "B03_CUR", "row 20"]
PRIOR_20 = ["SYNTHETIC_FY2025_3", "B03_PRIOR", "row 20"]
Q4_20 = ["SYNTHETIC_Q4_2025_3", "B03_Q", "row 20"]
OID_PA_20 = f"PERIOD_AGG:PERIOD_AGG:{cell_str(B03_20)}"
OID_CMP_20 = f"COMPARATIVE:COMPARATIVE:{cell_str(PRIOR_20)}"


@case("POS_V3_PERIOD_AGG_COMPARATIVE", "POS", "V3", "V3 unit whose template scope holds natively applicable PERIOD_AGG (FY = "
                                                    "YTD + Q4) and COMPARATIVE (REPEAT -> FY2024) obligations")
def _():
    def intent(ctx, wire):
        kinds = [o["kind"] for o in ctx.declaration["obligations"]]
        assert kinds.count("PERIOD_AGG") == 4 and kinds.count("COMPARATIVE") == 6, (kinds.count("PERIOD_AGG"), kinds.count("COMPARATIVE"))
        return I(PA, SA, trace={"counts": PA_CMP_COUNTS})
    return pa_cmp_spec(), "own", intent


def _swap_roles(oid, a, b):
    def m(d, c):
        o = next(x for x in d["obligations"] if x["id"] == oid)
        ra = next(x for x in o["operands"] if x["role"] == a)
        rb = next(x for x in o["operands"] if x["role"] == b)
        ra["cell"], rb["cell"] = rb["cell"], ra["cell"]
    return m


@case("S1_PERIOD_AGG_Q4_MISSING", "S1", "V3", "the Q4 B03 row 20 printed but not extracted: native PERIOD_AGG skips the FY "
                                              "row 20 instance silently")
def _():
    sp = pa_cmp_spec()
    drop_fact(sp, "Q4_2025", "B03_Q", "row 20")
    return sp, "own", lambda ctx, wire: I(PA, SR, [], [f"REQUIRED_OPERAND_ABSENT:{OID_PA_20}:q4",
                                                       f"DECLARED_SUPPORT_OUTSIDE_CLOSURE:{cell_str(Q4_20)}"])


@case("S1_PERIOD_AGG_ROLE_SWAP", "S1", "V3", "PERIOD_AGG of B03 row 20 declared with its YTD and Q4 operands swapped")
def _():
    return dmut(pa_cmp_spec(), _swap_roles(OID_PA_20, "ytd", "q4")), "own", \
        lambda ctx, wire: I(PA, SR, [], [f"OPERAND_ROLE_MISMATCH:{OID_PA_20}"])


@case("S1_PERIOD_AGG_WINDOW_GAP", "S1", "V3", "the Q4 report prints 2025-10-02..2025-12-31: YTD and Q4 do not tile the FY "
                                              "window, applicability ambiguous (native skips)")
def _():
    sp = pa_cmp_spec(q4_period=("2025-10-02", "2025-12-31", "Q"))
    sp["support_extra"] = []                 # the producer's template yields no PERIOD_AGG: YTD/Q4 are not support
    return sp, "own", lambda ctx, wire: I(PA, SB, [], [f"APPLICABILITY_AMBIGUOUS:PERIOD_AGG:SYNTHETIC_FY2025_3|B03_CUR|row {c}"
                                                       for c in ("20", "30", "40", "50")])


@case("S1_COMPARATIVE_ROLE_SWAP", "S1", "V3", "COMPARATIVE of the prior-year row 20 declared with target and repeat swapped")
def _():
    # the swapped declaration names COMPARATIVE@<repeat>|<target>: the native instance in its actual direction is
    # named by no declared obligation (S7), on top of the content mismatch with the expected obligation (S6)
    return dmut(pa_cmp_spec(), _swap_roles(OID_CMP_20, "target", "repeat")), "own", \
        lambda ctx, wire: I(PA, SR, [], [f"OPERAND_ROLE_MISMATCH:{OID_CMP_20}",
                                         f"UNDECLARED_NATIVE_INSTANCE:COMPARATIVE@{fid(ctx, 'B03_FY24_20')}|{fid(ctx, 'B03_PR24_20')}"])


@case("S1_COMPARATIVE_RELATION_MISLABELED", "S1", "V3", "the printed REPEAT column row 20 extracted as RESTATEMENT (not read as "
                                                        "REPEAT; native exempts it from COMPARATIVE)")
def _():
    sp = pa_cmp_spec()
    row_of(doc(sp, "FY2025"), "B03_PRIOR", "row 20")["fact"]["relation"] = "RESTATEMENT"

    def intent(ctx, wire):
        f = fid(ctx, "B03_PR24_20")
        return I(PR, SR, [f"SOURCE_FIELD_MISMATCH:{f}:relation"],
                 [f"SOURCE_FIELD_MISMATCH:{f}:relation", f"REQUIRED_INSTANCE_ABSENT:{OID_CMP_20}"])
    return sp, "own", intent


@case("S1_COMPARATIVE_TARGET_NOT_EXTRACTED", "S1", "V3", "the FY2024 report's B03 row 20 printed but not extracted; the "
                                                         "comparative row 20 is extracted unclassified (no target to name)")
def _():
    sp = pa_cmp_spec()
    drop_fact(sp, "FY2024", "B03_CUR", "row 20")
    row_of(doc(sp, "FY2025"), "B03_PRIOR", "row 20")["fact"] = {"relation": "UNCLASSIFIED"}

    def intent(ctx, wire):
        f = fid(ctx, "B03_PR24_20")
        return I(PR, SR, [f"SOURCE_FIELD_MISMATCH:{f}:relation"],
                 [f"SOURCE_FIELD_MISMATCH:{f}:relation", f"REQUIRED_OPERAND_ABSENT:{OID_CMP_20}:target",
                  f"INSTANCE_CONTRADICTED:FILING:FILING_PERIOD:{cell_str(PRIOR_20)}"])
    return sp, "own", intent


# ----------------------------------------------------------------------------------------------- S2: alternatives / evidence
def set_dims(spec, name, drop):
    c = claim(spec, name)
    c["dims"] = [d for d in c["dims"] if d not in drop]
    return spec


@case("S2_NATURAL_SURVIVOR_OUTSIDE_CLOSURE", "S2", "Q08", "unread VENDOR backlog line: SIGN is a native survivor, its evidence removed")
def _():
    return set_dims(q08_spec(), "press_order_backlog", ["SIGN"]), "own", \
        lambda ctx, wire: I(PA, SB, [], [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, 'press_order_backlog')}:SIGN"],
                            trace={"required_by": {f"{fid(ctx, 'press_order_backlog')}:SIGN": [f"SIGN:{fid(ctx, 'press_order_backlog')}"]}})


def first_alt(ctx, name, dim, prefix):
    f = fid(ctx, name)
    return sorted(c for c, d, ids, _ch, _t in C.confusers(frame_of(ctx)) if f in ids and dim in d.split("+")
                  and c.startswith(prefix))[0]


@case("S2_ELIMINATED_STILL_REQUIRED", "S2", "V3", "SIGN of an outside-closure fact: natively eliminated, still required (EVIDENCE_ONLY)")
def _():
    return set_dims(v3_spec(), OUT_V3, ["SIGN"]), "own", \
        lambda ctx, wire: I(PA, SB, [], [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, OUT_V3)}:SIGN"],
                            trace={"required_by": {f"{fid(ctx, OUT_V3)}:SIGN": [f"SIGN:{fid(ctx, OUT_V3)}"]}})


@case("S2_TAINTED", "S2", "V3", "LINE_ITEM of an outside-closure fact, required by native SWAP and SWAP_TAINTED alternatives")
def _():
    n = "B02_FY25_02"
    return set_dims(v3_spec(), n, ["LINE_ITEM"]), "own", \
        lambda ctx, wire: I(PA, SB, [], [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, n)}:LINE_ITEM"],
                            trace={"required_by": {f"{fid(ctx, n)}:LINE_ITEM": [first_alt(ctx, n, "LINE_ITEM", "SWAP_TAINTED")]}})


@case("S2_JOINT", "S2", "V3", "SCALE_UNIT of an outside-closure fact that is a member of the joint scale/shift alternative")
def _():
    n = "B02_FY25_10"
    return set_dims(v3_spec(), n, ["SCALE_UNIT"]), "own", \
        lambda ctx, wire: I(PA, SB, [], [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, n)}:SCALE_UNIT"],
                            trace={"required_by": {f"{fid(ctx, n)}:SCALE_UNIT": [first_alt(ctx, n, "SCALE_UNIT", "JOINT")]}})


@case("S2_IN_CLOSURE_ENTITY", "S2", "V3", "ENTITY of a closure fact (required by the closure, not by any alternative)")
def _():
    return set_dims(v3_spec(), F_V3, ["ENTITY"]), "own", \
        lambda ctx, wire: I(PA, SB, [], [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, F_V3)}:ENTITY"],
                            trace={"required_by": {f"{fid(ctx, F_V3)}:ENTITY": ["CLOSURE"]}})


@case("S2_OUTSIDE_CLOSURE_ENTITY_NOT_REQUIRED", "S2", "V3", "control: ENTITY of an outside-closure fact is not required")
def _():
    return set_dims(v3_spec(), OUT_V3, ["ENTITY"]), "own", lambda ctx, wire: I(PA, SA)


@case("S2_SIGN_REGRESSION", "S2", "Q08", "capex extracted as +9000 while the source prints (9000)")
def _():
    sp = q08_spec()
    row_of(doc(sp, "ANNUAL"), "B03", "row 21")["fact"]["value"] = "9000"

    def intent(ctx, wire):
        f = fid(ctx, "capex_cash")
        return I(PR, SR, [f"SOURCE_TOKEN_MISMATCH:{f}"],
                 [f"SOURCE_TOKEN_MISMATCH:{f}", f"ARTIFACT_CONTENT_MISMATCH:{f}:SIGN",
                  f"ARTIFACT_CONTENT_MISMATCH:{f}:VALUE_TOKEN"] + not_established(ctx, "capex_cash"))
    return sp, "own", intent


@case("S2_SCALE_REGRESSION", "S2", "Q08", "USD import cost extracted at scale 9 while the source prints USD millions")
def _():
    sp = q08_spec()
    row_of(doc(sp, "ANNUAL"), "NOTE_COST", "row IMPORT_MATERIALS_USD")["fact"]["unit"] = ["money", "USD", 9]

    def intent(ctx, wire):
        f = fid(ctx, "import_cost_usd")
        return I(PR, SR, [f"SOURCE_FIELD_MISMATCH:{f}:unit"],
                 [f"SOURCE_FIELD_MISMATCH:{f}:unit", f"ARTIFACT_CONTENT_MISMATCH:{f}:SCALE_UNIT"]
                 + not_established(ctx, "import_cost_usd"))
    return sp, "own", intent


@case("S2_LIMIT_ALTERNATIVES", "S2", "Q08", "a 150-row note table outside the scope pushes pre-focus alternatives over 20000")
def _():
    sp = q08_spec()
    ann = doc(sp, "ANNUAL")
    rows = [{"name": f"detail_{i:03d}", "label": f"row D{i:03d}", "code": f"D{i:03d}", "token": str(i), "unit": None,
             "rounding": None, "fact": {}} for i in range(1, 151)]
    ann["tables"].append({"table_id": "NOTE_DETAIL", "page": 3, "statement": "NOTE_DETAIL", "regime": "TT200",
                          "scope": Q8.SCOPE, "period": [Q8.BASE_START, Q8.BASE_END, "FY"],
                          "period_header": f"{Q8.BASE_START}..{Q8.BASE_END}|FY", "scope_header": Q8.SCOPE,
                          "col_label": "FY2025", "row_codes_printed": True, "unit": Q8_UNITS["VND_BN"],
                          "rounding": ["EXACT", 0], "relation": "ORIGINAL", "rows": rows})
    sp["claims"] += [{"id": f"C:{r['name']}", "fact": r["name"], "dims": list(DIMS7), "method": "INDEPENDENT_REEXTRACT",
                      "verifier": V1["id"], "provider": V1["provider"], "outcome": "PASS", "at": EVIDENCE_AT} for r in rows]
    # A-R1: a table printed in the annual report is in the Q08 expected scope (every table of the consumer
    # documents); the producer declares it, outside the closure (support excluded). Expected reasons unchanged.
    sp["template"] = copy.deepcopy(sp["docs"])
    sp["scope_tables"].append(["ANNUAL", "NOTE_DETAIL"])
    sp["support_exclude"].append(["ANNUAL", "NOTE_DETAIL"])
    return sp, "own", lambda ctx, wire: I(PA, SB, [], ["LIMIT_ALTERNATIVES"])


# ----------------------------------------------------------------------------------------------- S3: claims / authority
def _nf(ctx):
    return not_established(ctx, F_V3)


def _readback(field, value):
    def build():
        sp = v3_spec()
        claim(sp, F_V3)["readback"] = {field: value}
        return sp
    return build


for _cid, _field, _val in (("S3_ARTIFACT_VALUE_WRONG", "VALUE_TOKEN", "290750"), ("S3_ARTIFACT_SIGN_WRONG", "SIGN", "-"),
                           ("S3_ARTIFACT_SCALE_WRONG", "SCALE_UNIT", {"dim": "money", "currency": "VND", "scale_exp": 3})):
    def _mk(cid, field, val):
        @case(cid, "S3", "V3", f"bound PASS artifact whose {field} readback differs from the source and the fact")
        def _():
            return _readback(field, val)(), "own", \
                lambda ctx, wire: I(PA, SR, [], [f"ARTIFACT_CONTENT_MISMATCH:{fid(ctx, F_V3)}:{field}"] + _nf(ctx))
    _mk(_cid, _field, _val)


@case("S3_ARTIFACT_LOCATOR_WRONG", "S3", "V3", "bound PASS artifact naming another source row")
def _():
    sp = v3_spec()
    claim(sp, F_V3)["source"] = {"row_label": "row 30"}
    return sp, "own", lambda ctx, wire: I(PA, SR, [], [f"ARTIFACT_LOCATOR_MISMATCH:{fid(ctx, F_V3)}"] + _nf(ctx))


def _move_after(ops, what, anchor):
    ops = [op for op in ops if op != what]
    i = ops.index(anchor)
    return ops[:i + 1] + [what] + ops[i + 1:]


@case("S3_TRUST_SAME_TIME_AFTER_EVENT", "S3", "V3", "V2 trust logged at the claim instant, after the claim row")
def _():
    sp = v2_spec()

    def m(ops, ctx):
        ops = [op for op in ops if not (op[0] == "TRUST" and op[1].verifier_id == V2["id"])]
        return _move_after(ops + [("TRUST", _verifier(V2), EVIDENCE_AT)], ("TRUST", _verifier(V2), EVIDENCE_AT),
                           ("EVENT", f"C:{F_V3}"))
    sp["script_mut"].append(m)
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx))


@case("S3_ARTIFACT_SAME_TIME_AFTER_EVENT", "S3", "V3", "artifact logged at the claim instant, after the claim row")
def _():
    sp = v3_spec()
    sp["script_mut"].append(lambda ops, ctx: _move_after(ops, ("ARTIFACT", f"C:{F_V3}"), ("EVENT", f"C:{F_V3}")))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx))


@case("S3_ARTIFACT_UNBOUND", "S3", "V3", "artifact bytes registered without a binding")
def _():
    sp = v3_spec()
    claim(sp, F_V3)["binding"] = None
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx))


@case("S3_REBIND_SAME", "S3", "V3", "the same artifact bytes registered twice with the same binding")
def _():
    sp = v3_spec()

    def m(ops, ctx):
        c = ctx.claims[f"C:{F_V3}"]
        raw = ("ARTIFACT_RAW", c["bytes"], c["at"], c["binding"])
        return _move_after(ops + [raw], raw, ("ARTIFACT", f"C:{F_V3}"))
    sp["script_mut"].append(m)
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx))


@case("S3_REBIND_DIFFERENT", "S3", "V3", "the same artifact bytes re-registered with a FAIL binding")
def _():
    sp = v3_spec()

    def m(ops, ctx):
        c = ctx.claims[f"C:{F_V3}"]
        raw = ("ARTIFACT_RAW", c["bytes"], EVIDENCE_AT, replace(c["binding"], outcome="FAIL"))
        return _move_after(ops + [raw], raw, ("ARTIFACT", f"C:{F_V3}"))
    sp["script_mut"].append(m)
    r = lambda c: [f"ARTIFACT_CONTENT_MISMATCH:{art_sha(c, f'C:{F_V3}')}:BINDING"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx) + _nf(ctx))


@case("S3_REVOKED", "S3", "V3", "V2 revoked (dated, before the cutoff)")
def _():
    sp = v2_spec()
    sp["script_mut"].append(_revoke_v2("2026-04-10T00:00:00+00:00"))
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx))


@case("S3_REVOKED_UNDATED_LAST", "S3", "V3", "V2 revocation undated and last in the prefix (natively not yet known)")
def _():
    sp = v2_spec()
    sp["script_mut"].append(_revoke_v2(None))
    # A-R1: the trailing undated revocation is unbound (no dated row after it in the prefix): the PASS is not counted
    # (fail closed) and the trace says REVOCATION_UNBOUND, never VERIFIER_REVOKED (no as-of revocation is claimed).
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx), trace={"claims_not_counted": [
        f"{event_seq(ctx, f'C:{F_V3}')}:{fid(ctx, F_V3)}:REVOCATION_UNBOUND"]})


def _extra_claim(spec, name, cid, **kw):
    c = {"id": cid, "fact": name, "dims": ["VALUE_TOKEN"], "method": "INDEPENDENT_REEXTRACT", "verifier": V1["id"],
         "provider": V1["provider"], "outcome": "FAIL", "at": EVIDENCE_AT}
    c.update(kw)
    spec["claims"].append(c)
    return spec


def _adverse(cid, why, dims=("VALUE_TOKEN",), name=F_V3):
    """A-R1 (V1R1 §9): a trusted FAIL whose locator or content does not prove the contradiction is an unresolved
    adverse claim: never counted as a FAIL, never dropped, it blocks every required pair it covers."""
    def intent(ctx, wire):
        f = fid(ctx, name)
        return I(PA, SB, [], [f"EVIDENCE_ADVERSE_UNRESOLVED:{f}:{d}" for d in dims],
                 trace={"claims_adverse_unresolved": [f"{event_seq(ctx, cid)}:{f}:{why}"]})
    return intent


@case("S3_TRUSTED_FAIL", "S3", "V3", "a trusted FAIL on F's value token next to the PASS; its readback agrees with the "
                                     "source and the fact (A-R1: unresolved adverse, not a proven conflict)")
def _():
    return _extra_claim(v3_spec(), F_V3, f"C:{F_V3}:FAIL"), "own", _adverse(f"C:{F_V3}:FAIL", "ADVERSE_CONTENT_NOT_PROVEN")


@case("S3_EVIDENCE_CONTRADICTED", "S3", "V3", "F's value token carries only a trusted FAIL (the PASS omits VALUE_TOKEN) whose "
                                              "readback agrees with the source and the fact (A-R1: unresolved adverse)")
def _():
    sp = v3_spec()
    set_dims(sp, F_V3, {"VALUE_TOKEN"})
    _extra_claim(sp, F_V3, f"C:{F_V3}:FAIL")
    return sp, "own", _adverse(f"C:{F_V3}:FAIL", "ADVERSE_CONTENT_NOT_PROVEN")


@case("S3_TRUSTED_FAIL_LOCATOR_WRONG", "S3", "V3", "a trusted bound FAIL next to the PASS naming another source row (row 30)")
def _():
    sp = _extra_claim(v3_spec(), F_V3, f"C:{F_V3}:FAIL", source={"row_label": "row 30"},
                      readback={"VALUE_TOKEN": "(67274)"})
    assert row_of(doc(sp, "FY2025"), "B03_CUR", "row 30")["token"] == "(67274)"
    return sp, "own", _adverse(f"C:{F_V3}:FAIL", "ARTIFACT_LOCATOR_MISMATCH")


@case("S3_TRUSTED_FAIL_READBACK_NOT_SOURCE", "S3", "V3", "a trusted bound FAIL next to the PASS whose readback 290750 is not "
                                                          "the located source token 290749")
def _():
    sp = _extra_claim(v3_spec(), F_V3, f"C:{F_V3}:FAIL", readback={"VALUE_TOKEN": "290750"})
    assert row_of(doc(sp, "FY2025"), "B03_CUR", "row 20")["token"] == "290749"
    return sp, "own", _adverse(f"C:{F_V3}:FAIL", "ADVERSE_CONTENT_NOT_PROVEN")


@case("S3_TRUSTED_FAIL_CONTENT_PROVEN", "S3", "Q08", "control: capex extracted as +9000 while the source prints (9000); a "
                                                     "trusted FAIL re-reads (9000) at the located cell: counted contradiction")
def _():
    sp = q08_spec()
    row_of(doc(sp, "ANNUAL"), "B03", "row 21")["fact"]["value"] = "9000"
    set_dims(sp, "capex_cash", ["SIGN", "VALUE_TOKEN"])
    _extra_claim(sp, "capex_cash", "C:capex_cash:FAIL", dims=["SIGN", "VALUE_TOKEN"])

    def intent(ctx, wire):
        f = fid(ctx, "capex_cash")
        return I(PR, SR, [f"SOURCE_TOKEN_MISMATCH:{f}"],
                 [f"SOURCE_TOKEN_MISMATCH:{f}", f"EVIDENCE_CONTRADICTED:{f}:SIGN", f"EVIDENCE_CONTRADICTED:{f}:VALUE_TOKEN",
                  "READER_BLOCKED:EVIDENCE_CONTRADICTED:capex_cash"])
    return sp, "own", intent


@case("S3_UNTRUSTED_ADVERSE", "S3", "V3", "an untrusted FAIL on F is recorded and not counted")
def _():
    sp = _extra_claim(v3_spec(), F_V3, f"C:{F_V3}:XAI", verifier=XAI, provider="xai")
    return sp, "own", lambda ctx, wire: I(PA, SA, trace={"claims_not_counted": [
        f"{event_seq(ctx, f'C:{F_V3}:XAI')}:{fid(ctx, F_V3)}:VERIFIER_NOT_TRUSTED"]})


@case("S3_SELF_VERIFICATION", "S3", "V3", "F extracted by the verifier's own provider")
def _():
    sp = v3_spec()
    row_of(doc(sp, "FY2025"), "B03_CUR", "row 20")["fact"]["extractor"] = "openai"
    return sp, "own", lambda ctx, wire: I(PA, SB, [], _nf(ctx))


NL09_CHECKER = h(b"UNIT_V1 synthetic NL-09 token checker (fixture)")


@case("S3_NL09_NOT_SUBSTITUTE", "S3", "V3", "accepted NL-09 token PASS without an independent VALUE_TOKEN re-extraction")
def _():
    sp = set_dims(v3_spec(), F_V3, ["VALUE_TOKEN"])
    sp["acceptances"].append({"checker": NL09_CHECKER, "adr_ref": "ADR-0036-FIXTURE", "accepted_at": F.TRUST_KNOWN_AT,
                              "known_at": F.TRUST_KNOWN_AT})
    sp["script_mut"].append(lambda ops, ctx: ops + [("NL09", Nl09Evidence(fid(ctx, F_V3), NL09_CHECKER, True,
                                                                          "ADR-0036-FIXTURE", "PASS", EVIDENCE_AT))])
    return sp, "own", lambda ctx, wire: I(PA, SB, [], [f"EVIDENCE_NOT_ESTABLISHED:{fid(ctx, F_V3)}:VALUE_TOKEN"])


@case("S3_AUTHORITY_ROOT_UNDECLARED", "S3", "V3", "V2 trusted in the prefix but absent from the AUTHORITY declaration")
def _():
    sp = v2_spec()
    sp["authority_verifiers"] = [copy.deepcopy(V1)]
    r = lambda c: [f"AUTHORITY_ROW_UNDECLARED:{trust_seq(c, V2['id'])}"]
    return sp, "own", lambda ctx, wire: I(PR, SR, r(ctx), r(ctx) + _nf(ctx))


@case("S3_Q08_TRUSTED_FAIL_READER_BLOCKED", "S3", "Q08", "a trusted FAIL on revenue whose readback agrees with the source: "
                                                        "the native reader blocks; A-R1: unresolved adverse")
def _():
    def intent(ctx, wire):
        f = fid(ctx, "revenue")
        return I(PA, SB, [], [f"EVIDENCE_ADVERSE_UNRESOLVED:{f}:VALUE_TOKEN", "READER_BLOCKED:EVIDENCE_CONTRADICTED:revenue"],
                 trace={"claims_adverse_unresolved": [f"{event_seq(ctx, 'C:revenue:FAIL')}:{f}:ADVERSE_CONTENT_NOT_PROVEN"]})
    return _extra_claim(q08_spec(), "revenue", "C:revenue:FAIL"), "own", intent


# ----------------------------------------------------------------------------------------------- build
_BASE_WIRE = {}


def base_wire(unit):
    if unit not in _BASE_WIRE:
        _BASE_WIRE[unit] = realize(base_spec(unit))[0]
    return _BASE_WIRE[unit]


def build_case(cid):
    """-> (wire bytes, expected pin bytes or None, expected record). Deterministic."""
    c = CASES[cid]
    spec, pin_mode, intent = c["fn"]()
    wire, ctx = realize(spec)
    if pin_mode == "own":
        pin = make_pin(wire)
    elif pin_mode == "base":
        pin = make_pin(base_wire(c["unit"]))
    elif pin_mode is None:
        pin = None
    else:
        pin = pin_mode(wire, ctx, base_wire(c["unit"]))
    exp = (intent or INTENTS[cid])(ctx, wire)
    for k in ("P", "S"):
        if exp[f"{k}_exact"]:
            assert exp[k] == verdict_of(k, exp[f"{k}_reasons"]), (cid, k, exp[k])
    rec = {"case": cid, "family": c["family"], "unit": c["unit"], "about": c["about"], "wire_sha256": h(wire),
           "wire_size": len(wire), "pin_sha256": None if pin is None else h(pin), **exp}
    return wire, pin, rec, ctx


INTENTS = {}


def _undated_intent(ctx, wire):
    """Without the borrowed bound the annual filing entry is unknown at the cutoff: every annual FILING instance is
    absent and the VENDOR press competitor becomes the shares_out head (observed natively in A3)."""
    ann = doc(ctx.spec, "ANNUAL")["source_doc_id"] + "|"
    filing = [f"REQUIRED_INSTANCE_ABSENT:{o['id']}" for o in ctx.declaration["obligations"]
              if o["family"] == "FILING" and o["id"].split(":", 2)[2].startswith(ann)]
    return I(PA, SR, [], ["READ_HEAD_MISMATCH:shares_out"] + filing)


INTENTS["R_UNDATED_NO_BORROW"] = _undated_intent
