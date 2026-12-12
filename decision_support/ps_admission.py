"""ADR-0035: cổng kiểm nhận P (cấu trúc) và S (ngữ nghĩa) cho Q05/Q06. READ-ONLY, SYNTHETIC ONLY.

Hợp đồng khóa trước code: docs/PUBLIC_PS_CONTRACT.md. Seam chỉ gọi native primitives (K5 `run_k5`/`market_gate`,
V3 `FactStore`/`resolve_key`/`derive_inputs`/`cross_report_links`/`PaperDesk._closure`/`constraints`, Q08
`read_q06`/`_derive`). Không gọi evaluator, valuation, `PaperDesk.decide`, `q08q10_slice.analyze`; không ghi store,
không tạo evidence, không sửa dữ liệu, không fallback. P và S độc lập; admission không phải quyền quyết định.
"""
from dataclasses import asdict, dataclass, is_dataclass
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import pathlib
import sys

from . import q05q07_slice as K
from . import q08q10_slice as Q
from .q0607 import paper
from .q0607.constraints import CONFUSER_LIBRARY_VERSION, analyze, evaluate, interp_from
from .q0607.facts_v2 import DIMENSIONS, SCOPES, AmbiguousFact, FactStore, canonical, iso_date, sha, ts
from .q0607.hypothesis import HypothesisVersion, validate_for_decision

SEAM_VERSION = "adr0035-ps-1"
P_SCHEMA = "ADR0035_P_STRUCTURAL_ADMISSION_v1"
S_SCHEMA = "ADR0035_S_SEMANTIC_ADMISSION_v1"
SEVEN = ("ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN")
ENABLED = frozenset({"IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE", "ANCHORS", "HEADERS", "FILING", "DOMAIN"})
PURPOSES = ("ENTRY",)
UNKNOWN_CLASS = ("S_CONSTRAINT_UNKNOWN", "S_CONFUSER_COVERAGE_INCOMPLETE", "S_CROSS_REPORT_LINK_MISSING",
                 "S_CROSS_REPORT_LINK_NOT_EVALUABLE")
CLOSURE_RULE = "NATIVE_GROUPS+XREPORT_FIXPOINT;EVIDENCE=CLOSURE+CONSTRAINT_ANCHORS;v1"
MAX_WIRE_BYTES = 8 * 1024 * 1024
V3, Q08, U = "V3_DERIVE_INPUTS", "Q08_READ_Q06", "U_DECLARED"
MARKET_KEYS = frozenset({"bundle", "declaration", "mapping", "entity", "rules"})
SIGN_DOMAINS = frozenset({"ANY", "NONNEG", "NONPOS"})
LIMITS = {
    "economic_edge": "NOT_VALIDATED", "real_case_authorized": False, "decision_authorized": False,
    "execution_available": False, "actual_executable_quantity": 0, "causal_attribution": "NOT_IDENTIFIED",
    "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY", "namespace": "SYNTHETIC_ONLY", "admission_is_not_authority": True,
    "p_admission_implies_s": False, "source_authentic": "NOT_CERTIFIED", "availability": "NOT_CERTIFIED",
    "nl09_acceptance": "NOT_CERTIFIED", "u_integration": "NOT_IMPLEMENTED", "u_reads": "NOT_OBSERVED_SCHEMA_ONLY",
    "v3_net_debt": "CASH_ONLY_NO_DEBT_READ", "b1": "NOT_OPENED", "money_or_api": "CLOSED",
}

# ------------------------------------------------------------------ roster đăng ký (literal tại pin 67fe89c5)
Q08_ENTITY, Q08_SCOPE, Q08_FY = "SYNTH_STEEL", "CONSOLIDATED", ("2025-01-01", "2025-12-31")
_Q08_UNITS = {"VND_BN": ("money", "VND", 9), "USD_MN": ("money", "USD", 6), "RATIO": ("ratio", "NONE", 0),
              "MN_SHARES": ("shares", "NONE", 6)}
_Q08_SPECS = (   # bản sao literal FACT_SPECS: name, statement, row, basis, unit
    ("revenue", "B02", "10", "FY", "VND_BN"), ("revenue_domestic", "NOTE_SEGMENT", "REV_DOM", "FY", "VND_BN"),
    ("revenue_export", "NOTE_SEGMENT", "REV_EXP", "FY", "VND_BN"),
    ("revenue_export_usd", "NOTE_SEGMENT", "REV_EXP_USD", "FY", "USD_MN"),
    ("import_cost", "NOTE_COST", "IMPORT_MATERIALS", "FY", "VND_BN"),
    ("import_cost_usd", "NOTE_COST", "IMPORT_MATERIALS_USD", "FY", "USD_MN"),
    ("other_cash_opex", "NOTE_COST", "OTHER_CASH_OPEX", "FY", "VND_BN"), ("da", "B03", "02", "FY", "VND_BN"),
    ("capex_cash", "B03", "21", "FY", "VND_BN"), ("chg_receivables", "B03", "09", "FY", "VND_BN"),
    ("chg_inventory", "B03", "10", "FY", "VND_BN"), ("chg_payables", "B03", "11", "FY", "VND_BN"),
    ("interest_expense", "B02", "23", "FY", "VND_BN"), ("cit_rate", "NOTE_TAX", "CIT_RATE", "FY", "RATIO"),
    ("cash", "B01", "110", "INSTANT", "VND_BN"), ("receivables", "B01", "130", "INSTANT", "VND_BN"),
    ("inventory", "B01", "140", "INSTANT", "VND_BN"), ("payables", "B01", "311", "INSTANT", "VND_BN"),
    ("debt_fixed", "NOTE_DEBT", "FIXED_PRINCIPAL", "INSTANT", "VND_BN"),
    ("debt_floating", "NOTE_DEBT", "FLOATING_PRINCIPAL", "INSTANT", "VND_BN"),
    ("debt_fixed_rate", "NOTE_DEBT", "FIXED_RATE", "INSTANT", "RATIO"),
    ("debt_floating_spread", "NOTE_DEBT", "FLOATING_SPREAD", "INSTANT", "RATIO"),
    ("shares_out", "NOTE_SHARES", "SHARES_OUT", "INSTANT", "MN_SHARES"),
    ("dilutive_shares", "NOTE_SHARES", "DILUTIVE_POTENTIAL", "INSTANT", "MN_SHARES"),
)
_Q08_SIGN = {"cash": "NONNEG", "shares_out": "NONNEG", "dilutive_shares": "NONNEG", "capex_cash": "NONPOS"}
Q08_DERIVED = {
    "ebit": ("revenue", "import_cost", "other_cash_opex", "da"), "capex": ("capex_cash",),
    "delta_nwc": ("chg_receivables", "chg_inventory", "chg_payables"), "gross_debt": ("debt_fixed", "debt_floating"),
    "net_debt": ("gross_debt", "cash"), "diluted_shares": ("shares_out", "dilutive_shares"),
    "nwc_ratio": ("receivables", "inventory", "payables", "revenue"), "domestic_allocation": ("revenue_domestic", "revenue"),
}
V3_DERIVED = {"fcff_proxy": ("cfo", "cfi"), "net_debt": ("cash",), "shares": ("shares",)}


@dataclass(frozen=True)
class RosterEntry:
    consumer: str
    name: str
    statement: str
    row_code: str
    basis: str
    period_start: str
    period_end: str
    entity: str
    scope: str
    dim: str
    currency: str            # "NONE" cho đại lượng không phải tiền
    scale_exp: int | None    # scale hợp đồng; None = không có hợp đồng scale
    sign_domain: str         # ANY | NONNEG | NONPOS
    role: str
    observation: str

    def econ(self):
        return (self.statement, self.row_code, self.basis, self.period_start, self.period_end, self.entity, self.scope,
                self.dim, self.currency)


def _v3_entries(v3):
    (start, end), ent, sc = tuple(v3["fy"]), v3["entity"], v3["scope"]

    def r(name, st, row, basis, s, dim, ccy, sign):
        return RosterEntry(V3, name, st, row, basis, s, end, ent, sc, dim, ccy, None, sign, "CONSUMER_READ", "OBSERVED_NATIVE_READ")
    return (r("cfo", "B03", "20", "FY", start, "money", "VND", "ANY"), r("cfi", "B03", "30", "FY", start, "money", "VND", "ANY"),
            r("cash", "B01", "110", "INSTANT", end, "money", "VND", "NONNEG"),
            r("shares", "NOTE_SHARES", "SHARES_OUT", "INSTANT", end, "shares", "NONE", "NONNEG"))


def _q08_entries():
    out = []
    for name, st, row, basis, unit in _Q08_SPECS:
        dim, ccy, scale = _Q08_UNITS[unit]
        start = Q08_FY[0] if basis == "FY" else Q08_FY[1]
        out.append(RosterEntry(Q08, name, st, row, basis, start, Q08_FY[1], Q08_ENTITY, Q08_SCOPE, dim, ccy, scale,
                               _Q08_SIGN.get(name, "ANY"), "CONSUMER_READ", "OBSERVED_NATIVE_READ"))
    return tuple(out)


def u_risk_roster(*, entity, scope, balance_date):
    """Roster/schema U tương lai (ADR-0034/0035): chỉ khai, không phải read đã quan sát của U."""
    def r(name, st, row, dim, ccy):
        return RosterEntry(U, name, st, row, "INSTANT", balance_date, balance_date, entity, scope, dim, ccy, None, "NONNEG",
                           "U_RISK_REQUIRED", "SCHEMA_ONLY_NOT_OBSERVED")
    return (r("debt_like", "NOTE_RISK", "DEBT_LIKE", "money", "VND"), r("other_claims", "NOTE_RISK", "OTHER_CLAIMS", "money", "VND"),
            r("debt_fixed", "NOTE_DEBT", "FIXED_PRINCIPAL", "money", "VND"),
            r("debt_floating", "NOTE_DEBT", "FLOATING_PRINCIPAL", "money", "VND"),
            r("dilutive_potential", "NOTE_SHARES", "DILUTIVE_POTENTIAL", "shares", "NONE"), r("cash", "B01", "110", "money", "VND"))


def _v3_ok(v3):
    try:
        fy = v3["fy"]
        return (isinstance(v3, dict) and set(v3) == {"fy", "entity", "scope"} and isinstance(fy, (tuple, list)) and len(fy) == 2
                and all(iso_date(x) for x in fy) and fy[0] <= fy[1] and isinstance(v3["entity"], str) and v3["entity"] != ""
                and v3["scope"] in SCOPES)
    except (KeyError, TypeError, ValueError):
        return False


def _entry_ok(e):
    if not isinstance(e, RosterEntry) or e.consumer in (V3, Q08):
        return False
    try:
        strs = all(isinstance(x, str) and x for x in (e.consumer, e.name, e.statement, e.row_code, e.basis, e.entity,
                                                       e.scope, e.dim, e.currency, e.role, e.observation))
        return (strs and iso_date(e.period_start) <= iso_date(e.period_end) and e.scope in SCOPES
                and (e.scale_exp is None or type(e.scale_exp) is int) and e.sign_domain in SIGN_DOMAINS
                and (e.dim in paper.MONEY_DIMS) == (e.currency != "NONE"))
    except (TypeError, ValueError):
        return False


def _roster(v3, q08, required_extra, prefix):
    entries, reasons = [], []
    if v3 is not None:
        if _v3_ok(v3):
            entries += _v3_entries(v3)
        else:
            reasons.append(f"{prefix}_ROSTER_INVALID:V3_CONFIG")
    if q08 is True:
        entries += _q08_entries()
    extra = tuple(required_extra) if isinstance(required_extra, (tuple, list)) else None
    if (extra is None or not all(_entry_ok(x) for x in extra)
            or len({(x.consumer, x.name) for x in extra}) != len(extra)):
        reasons.append(f"{prefix}_ROSTER_INVALID:REQUIRED_EXTRA")
    else:
        entries += extra
    if not reasons and len({e.entity for e in entries}) > 1:
        reasons.append(f"{prefix}_ROSTER_INVALID:ENTITY_INCONSISTENT")
    return entries, reasons


def registered_roster(*, v3=None, q08=False, required_extra=()):
    entries, reasons = _roster(v3, q08, required_extra, "ROSTER")
    if reasons:
        raise ValueError(",".join(reasons))
    return [asdict(e) for e in entries]


# ------------------------------------------------------------------ tiện ích chung
def _plain(o):
    """Bản ghi chỉ chứa str/int/bool/None/list/dict (không float, không tuple)."""
    if isinstance(o, dict):
        return {str(k): _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    if isinstance(o, (set, frozenset)):
        return sorted(_plain(v) for v in o)
    if o is None or isinstance(o, (bool, int, str)):
        return o
    if isinstance(o, Decimal):
        return format(o, "f")
    if isinstance(o, Fraction):
        return str(o)
    if is_dataclass(o) and not isinstance(o, type):
        return _plain(asdict(o))
    return repr(o)


def _safe_sha(o):
    try:
        return sha(o)
    except (TypeError, ValueError):
        return None


def _cut(cutoff):
    try:
        return ts(cutoff)
    except (TypeError, ValueError):
        return None


def _sha_file(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


_HERE = pathlib.Path(__file__).resolve().parent
_NATIVE = ("q05q07_slice.py", "market_window.py", "market_evidence.py", "market_custody.py", "q08q10_slice.py")


def code_pins():
    return {"seam": _sha_file(pathlib.Path(__file__).resolve()), "modules": {m: _sha_file(_HERE / m) for m in _NATIVE},
            "q0607": paper.running_code_pins()}


def _seal(rec):
    rec = _plain(rec)
    rec["admission_sha256"] = sha(rec)
    return rec


def _frame(store, cutoff):
    return {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(cutoff)}


def _snapshot(store, cutoff):
    if not isinstance(store, FactStore) or _cut(cutoff) is None:
        return None
    try:
        return {"namespace": store.namespace, "store_head_at_cutoff": store.head_at(cutoff),
                "registry_snapshot_sha256": sha(store.registry_snapshot(cutoff)),
                "frame_sha256": sha(sorted(v.version_id for v in store.known_observations(cutoff)))}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _integrity(store):
    """Thứ tự cố định, dừng ở lỗi đầu tiên."""
    if not isinstance(store, FactStore):
        return "NOT_A_FACT_STORE"
    prev = "0" * 64
    for i, e in enumerate(store.log):
        try:
            ok = e["prev"] == prev and e["chain"] == hashlib.sha256((prev + e["kind"] + e["id"]).encode()).hexdigest()
        except (KeyError, TypeError):
            ok = False
        if not ok:
            return f"CHAIN_BROKEN:{i}"
        prev = e["chain"]
    for vid, v in store.versions.items():
        try:
            ok = v.version_id == vid
        except (AttributeError, TypeError, ValueError):
            ok = False
        if not ok:
            return f"VERSION_ID_MISMATCH:{str(vid)[:12]}"
    if {e["id"] for e in store.log if e["kind"] == "FACT"} != set(store.versions):
        return "FACT_LOG_MISMATCH"
    for kind, items, code in (("EVENT", store.events, "EVENT_NOT_LOGGED"), ("NL09", store.nl09, "NL09_NOT_LOGGED")):
        logged = {e["id"] for e in store.log if e["kind"] == kind}
        for i, x in enumerate(items):
            if _safe_sha(asdict(x)) not in logged:
                return f"{code}:{i}"
    return None


def _unit(i):
    return {"dim": i.dim, "currency": "NONE" if i.currency is None else i.currency, "scale_exp": i.scale_exp}


def _head_fields(store, head):
    v = store.versions.get(head.fid)
    return {"version_id": head.fid, "unit": _unit(head), "value_written": format(head.value_written, "f"),
            "value_base": format(head.base(), "f"), "doc_sha256": head.doc,
            "locator_sha256": None if v is None else sha(asdict(v.locator)),
            "available_at": head.available_at, "recorded_at": head.recorded_at}


def _resolve_entry(frame, store, cutoff, e):
    """Đọc một dòng roster bằng `paper.resolve_key` (khóa kinh tế đầy đủ). Trả (resolution, head|None)."""
    try:
        r = paper.resolve_key(frame, (e.statement, e.row_code, e.basis), (e.period_start, e.period_end), cutoff, store,
                              e.entity, e.scope, e.currency, dim=e.dim)
    except (ValueError, LookupError):
        return "KEY_INVALID", None
    if r["status"] == "NONE":
        same = any((i.statement, i.row_code, i.basis, i.p_start, i.p_end, i.entity, i.scope)
                   == (e.statement, e.row_code, e.basis, e.period_start, e.period_end, e.entity, e.scope) for i in frame.values())
        return ("UNIT_MISMATCH" if same else "NONE"), None
    return r["status"], (r["head"] if r["status"] == "RESOLVED" else None)


def _type_problems(e, head):
    bad = []
    if e.scale_exp is not None and head.scale_exp != e.scale_exp:
        bad.append("scale_exp")
    b = head.base()
    if (e.sign_domain == "NONNEG" and b < 0) or (e.sign_domain == "NONPOS" and b > 0):
        bad.append("sign")
    return bad


def _key_dict(e):
    return {"statement": e.statement, "row_code": e.row_code, "basis": e.basis, "period_start": e.period_start,
            "period_end": e.period_end, "entity": e.entity, "scope": e.scope, "dim": e.dim, "currency": e.currency}


# ------------------------------------------------------------------ P: kiểm nhận cấu trúc
def admit_structure(*, cutoff, purpose="ENTRY", market=None, store=None, v3=None, q08=False, required_extra=()):
    reasons = []
    if purpose not in PURPOSES:
        reasons.append("P_PURPOSE_NOT_SUPPORTED")
    if _cut(cutoff) is None:
        reasons.append("P_CUTOFF_INVALID")
    if market is None and store is None:
        reasons.append("P_NO_COMPONENT")
    market_ok = isinstance(market, dict) and set(market) == MARKET_KEYS
    if market is not None and not market_ok:
        reasons.append("P_MARKET_INPUT_INVALID:keys")
    entries, rr = _roster(v3, q08, required_extra, "P")
    reasons += rr
    if not rr and store is not None and not entries:
        reasons.append("P_ROSTER_INVALID:EMPTY")
    if not rr and store is None and entries:
        reasons.append("P_ROSTER_INVALID:NO_STORE")
    m = market if market_ok else {}
    roster = [asdict(e) for e in entries]
    pins = {"code": code_pins(),
            "policy": {"rules_sha256": _safe_sha(m.get("rules")), "purposes_supported": list(PURPOSES)},
            "context": {"purpose": _plain(purpose), "cutoff": _plain(cutoff)},
            "snapshot": _snapshot(store, cutoff),
            "inputs": {"bundle_digest": K.bundle_digest(m.get("bundle")), "declaration_sha256": _safe_sha(m.get("declaration")),
                       "mapping_sha256": _safe_sha(m.get("mapping")), "market_entity": _plain(m.get("entity")),
                       "roster_sha256": sha(roster)}}
    rec = {"schema": P_SCHEMA, "seam_version": SEAM_VERSION, "context": pins["context"], "roster": roster,
           "market": None, "facts": None, "pins": pins, "limits": LIMITS}
    if not reasons and store is not None:
        if getattr(store, "namespace", None) == "REAL":
            reasons.append("P_REAL_NAMESPACE_NOT_SUPPORTED")
        else:
            bad = _integrity(store)
            if bad:
                reasons.append("P_STORE_INTEGRITY:" + bad)
    if reasons:
        return _seal({**rec, "status": "P_REFUSED", "reasons": sorted(set(reasons))})
    if market is not None:
        rec["market"], codes = _p_market(market, cutoff, purpose)
        reasons += codes
    if store is not None:
        rec["facts"], codes = _p_facts(store, cutoff, entries)
        reasons += codes
    if market is not None and entries and market["entity"] != entries[0].entity:
        reasons.append("P_ENTITY_INCONSISTENT")
    reasons = sorted(set(reasons))
    return _seal({**rec, "status": "P_REFUSED" if reasons else "P_ADMITTED", "reasons": reasons})


def _p_market(market, cutoff, purpose):
    """Gọi đúng K5 và market_gate native trên byte gốc; không sửa, không fallback."""
    bundle, decl = market["bundle"], market["declaration"]
    report, k5_error = K.run_k5(bundle)
    codes, gate = [], None
    try:
        gate, _ = K.market_gate(report, bundle, decl, market["mapping"], entity=market["entity"], at=cutoff,
                                purpose=purpose, rules=market["rules"], k5_error=k5_error)
    except Exception as exc:                      # noqa: BLE001 - fail closed có lý do
        codes.append(f"P_MARKET_GATE_ERROR:{type(exc).__name__}")
    if gate is not None:
        codes += ["P_MARKET_GATE_BLOCKED:" + c for c in gate["reasons"]]
        if gate["status"] != K.GATE_OK and not gate["reasons"]:
            codes.append("P_MARKET_GATE_BLOCKED:STATUS_NOT_OK")
    try:
        declared = decl["price"]["value"] if isinstance(decl["price"]["value"], str) else None
    except (KeyError, TypeError):
        declared = None
    win = (gate or {}).get("k5_window") or {}
    out = {"entity": market["entity"], "bundle_digest": K.bundle_digest(bundle), "k5_error": k5_error,
           "gate_status": None if gate is None else gate["status"], "gate_reasons": [] if gate is None else gate["reasons"],
           "binding": None if gate is None else gate["binding"], "declared_price": declared,
           "market_projection": None if gate is None else gate["market_projection"],
           "k5_window": {k: win.get(k) for k in ("venue", "ticker", "start", "end", "as_of", "selected_checkpoint_id")}}
    return out, codes


def _p_facts(store, cutoff, entries):
    frame = _frame(store, cutoff)
    rows, codes = [], []
    for e in entries:
        res, head = _resolve_entry(frame, store, cutoff, e)
        tag = f"{e.consumer}.{e.name}"
        row = {"consumer": e.consumer, "name": e.name, "key": _key_dict(e), "resolution": res, "version_id": None}
        if res in ("NONE", "KEY_INVALID"):
            codes.append("P_FACT_NOT_AVAILABLE:" + tag)
        elif res == "UNIT_MISMATCH":
            codes.append("P_FACT_UNIT_MISMATCH:" + tag)
        elif res == "AMBIGUOUS":
            codes.append("P_FACT_AMBIGUOUS:" + tag)
        else:
            row.update(_head_fields(store, head))
            for field in _type_problems(e, head):
                codes.append(("P_FACT_SCALE_NOT_CONTRACT:" if field == "scale_exp" else "P_FACT_SIGN_DOMAIN:") + tag)
        rows.append(row)
    return rows, codes


# ------------------------------------------------------------------ S: khép kín ngữ nghĩa
def _trace(fn, *args):
    """Gọi reader thật; quan sát mọi lời gọi `paper.resolve_key` (nối hook profile có sẵn, khôi phục sau)."""
    codes = {paper.resolve_key.__code__, getattr(getattr(Q, "resolve_key", None), "__code__", None)} - {None}
    calls, stack = [], []
    prev = sys.getprofile()

    def hook(frame, event, arg):
        if callable(prev):
            prev(frame, event, arg)
        if frame.f_code in codes:
            if event == "call":
                loc = frame.f_locals
                stack.append({k: loc.get(k) for k in ("frame", "key", "period", "decision_at", "entity", "scope", "currency", "dim")})
            elif event == "return" and stack:
                c = stack.pop()
                c["result"] = arg
                calls.append(c)
    sys.setprofile(hook)
    try:
        return fn(*args), None, calls
    except Exception as exc:                      # noqa: BLE001 - reader refusal/error được phân loại bởi caller
        return None, exc, calls
    finally:
        sys.setprofile(prev)


def _read_rows(consumer, calls, store, frame, cutoff, by_econ):
    rows, cache = [], {}
    for c in calls:
        key, period = c["key"], c["period"]
        try:
            st, code, basis = key
        except (TypeError, ValueError):
            st = code = basis = None
        start, end = period if isinstance(period, tuple) and len(period) == 2 else (None, period)
        dim, ccy = c["dim"], c["currency"]
        if dim is None and ccy not in (None, "NONE"):
            dim = "money"
        econ = (st, code, basis, start, end, c["entity"], c["scope"], dim, ccy)
        e = by_econ.get(econ)
        fr = c["frame"]
        if fr is frame:
            same = True
        else:
            hit = cache.get(id(fr))
            if hit is None:
                hit = cache[id(fr)] = (fr, fr == frame)     # giữ tham chiếu: id không bị tái dùng trong lượt
            same = hit[1]
        r = c["result"]
        res = r.get("status") if isinstance(r, dict) else "ERROR"
        row = {"consumer": consumer, "name": None if e is None else e.name,
               "key": {"statement": st, "row_code": code, "basis": basis, "period_start": start, "period_end": end,
                       "entity": c["entity"], "scope": c["scope"], "dim": dim, "currency": ccy},
               "decision_at": c["decision_at"], "frame": "CANONICAL" if same else "OTHER", "resolution": res,
               "candidates": r.get("candidates") if isinstance(r, dict) else None, "version_id": None}
        if res == "RESOLVED":
            row.update(_head_fields(store, r["head"]))
        rows.append((row, e, r["head"] if res == "RESOLVED" else None))
    return rows


def _check_reads(consumer, rows, roster_c, cutoff):
    codes = []
    named = {}
    for row, e, head in rows:
        if e is None:
            k = row["key"]
            codes.append(f"S_READ_NOT_REGISTERED:{consumer}:{k['statement']}.{k['row_code']}.{k['basis']}")
        else:
            named.setdefault(e.name, []).append((row, e, head))
        if row["decision_at"] != cutoff:
            codes.append(f"S_READ_OUTSIDE_FRAME:{consumer}:CUTOFF")
        if row["frame"] != "CANONICAL":
            codes.append(f"S_READ_OUTSIDE_FRAME:{consumer}:FRAME")
    for e in roster_c:
        hits = named.get(e.name)
        tag = f"{consumer}.{e.name}"
        if not hits:
            codes.append("S_ROSTER_ENTRY_NOT_READ:" + tag)
            continue
        for row, _, head in hits:
            if head is None:
                codes.append("S_READ_NOT_RESOLVED:" + tag)
            else:
                codes += [f"S_READ_TYPE_NOT_CONTRACT:{tag}:{f}" for f in _type_problems(e, head)]
    return codes


def _v3_consumer(store, frame, cutoff, v3, roster_c, by_econ):
    out, exc, calls = _trace(paper.derive_inputs, frame, store, cutoff, tuple(v3["fy"]), v3["entity"], v3["scope"])
    rows = _read_rows(V3, calls, store, frame, cutoff, by_econ)
    rec = {"status": "OK", "refusal": [], "outputs": {}, "derived": {}}
    if exc is not None:
        refused = isinstance(exc, (LookupError, AmbiguousFact))
        rec["status"], rec["refusal"] = ("REFUSED" if refused else "ERROR"), [str(exc) if refused else type(exc).__name__]
        return rows, rec, [(f"S_READ_REFUSED:{V3}:{exc}" if refused else f"S_READER_ERROR:{V3}:{type(exc).__name__}")]
    if not isinstance(out, dict):
        rec["status"] = "ERROR"
        return rows, rec, [f"S_READER_ERROR:{V3}:OUTPUT_NOT_A_DICT"]
    codes = _check_reads(V3, rows, roster_c, cutoff)
    heads = {head.fid for _, _, head in rows if head is not None}
    name_of = {head.fid: e.name for _, e, head in rows if head is not None and e is not None}
    for d in sorted(set(out) | set(V3_DERIVED)):
        item = out.get(d)
        inputs = item.get("inputs") if isinstance(item, dict) else None
        if d not in V3_DERIVED or not isinstance(inputs, list):
            codes.append(f"S_DERIVED_STRUCTURE_DRIFT:{V3}.{d}")
            continue
        leaves = [name_of.get(f) for f in inputs]
        rec["derived"][d] = {"inputs": inputs, "leaves": leaves, "value": item.get("value")}
        if not set(inputs) <= heads:
            codes.append(f"S_OUTPUT_NOT_FROM_READ:{V3}.{d}")
        elif None not in leaves and sorted(leaves) != sorted(V3_DERIVED[d]):
            codes.append(f"S_DERIVED_STRUCTURE_DRIFT:{V3}.{d}")
    return rows, rec, codes


def _q08_leaves(name, derived, seen=()):
    if name in derived and name not in seen and isinstance(derived[name], dict):
        out = []
        for n in derived[name].get("inputs") or []:
            out += _q08_leaves(n, derived, seen + (name,))
        return out
    return [name]


def _q08_consumer(store, frame, cutoff, roster_c, by_econ):
    res, exc, calls = _trace(Q.read_q06, store, cutoff)
    rows = _read_rows(Q08, calls, store, frame, cutoff, by_econ)
    rec = {"status": "OK", "refusal": [], "outputs": {}, "derived": {}}
    if exc is not None or not (isinstance(res, tuple) and len(res) == 2 and isinstance(res[0], dict)):
        rec["status"] = "ERROR"
        return rows, rec, [f"S_READER_ERROR:{Q08}:{type(exc).__name__ if exc is not None else 'OUTPUT_SHAPE'}"]
    facts, blocked = res
    rec["outputs"] = {n: {"version_id": f.get("version_id") if isinstance(f, dict) else None,
                          "value": str(f.get("value")) if isinstance(f, dict) else None} for n, f in facts.items()}
    if blocked:
        rec["status"], rec["refusal"] = "REFUSED", list(blocked)
        return rows, rec, [f"S_READ_REFUSED:{Q08}:{b}" for b in blocked]
    codes = _check_reads(Q08, rows, roster_c, cutoff)
    reg_heads, unreg_heads = {}, set()
    for _, e, head in rows:
        if head is not None:
            if e is None:
                unreg_heads.add(head.fid)
            else:
                reg_heads.setdefault(e.name, set()).add(head.fid)
    registered = {e.name for e in roster_c}
    for n, o in rec["outputs"].items():
        ok = o["version_id"] in reg_heads.get(n, set()) if n in registered else o["version_id"] in unreg_heads
        if not ok:
            codes.append(f"S_OUTPUT_NOT_FROM_READ:{Q08}.{n}")
    try:
        derived = Q._derive(facts)
    except Exception as exc:                      # noqa: BLE001
        return rows, rec, codes + [f"S_READER_ERROR:{Q08}:_derive:{type(exc).__name__}"]
    if not isinstance(derived, dict):
        return rows, rec, codes + [f"S_READER_ERROR:{Q08}:_derive:OUTPUT_NOT_A_DICT"]
    for d in sorted(set(derived) | set(Q08_DERIVED)):
        item = derived.get(d)
        inputs = item.get("inputs") if isinstance(item, dict) else None
        if isinstance(inputs, list):
            rec["derived"][d] = {"inputs": inputs, "leaves": sorted(set(_q08_leaves(d, derived))),
                                 "value": str(item.get("value"))}
        if d not in Q08_DERIVED or not isinstance(inputs, list) or sorted(inputs) != sorted(Q08_DERIVED[d]):
            codes.append(f"S_DERIVED_STRUCTURE_DRIFT:{Q08}.{d}")
    return rows, rec, codes


def _s_status(reasons):
    if not reasons:
        return "S_ADMITTED"
    return "S_UNKNOWN" if all(r.split(":")[0] in UNKNOWN_CLASS for r in reasons) else "S_BLOCKED"


def admit_semantics(store, *, cutoff, purpose="ENTRY", v3=None, q08=False, hypothesis=None, required_extra=(),
                    declared_reads=None, max_confusers=20000):
    reasons = []
    if purpose not in PURPOSES:
        reasons.append("S_PURPOSE_NOT_SUPPORTED")
    if _cut(cutoff) is None:
        reasons.append("S_CUTOFF_INVALID")
    entries, rr = _roster(v3, q08, required_extra, "S")
    reasons += rr
    if not rr and not entries:
        reasons.append("S_NO_CONSUMER")
    if not (type(max_confusers) is int and max_confusers >= 0):
        reasons.append("S_ROSTER_INVALID:MAX_CONFUSERS")
    if declared_reads is not None and not (isinstance(declared_reads, dict)
                                           and all(isinstance(k, str) and isinstance(v, str) for k, v in declared_reads.items())):
        reasons.append("S_ROSTER_INVALID:DECLARED_READS")
    if hypothesis is not None and not isinstance(hypothesis, HypothesisVersion):
        reasons.append("S_ROSTER_INVALID:HYPOTHESIS")
    roster = [asdict(e) for e in entries]
    pins = {"code": code_pins(),
            "policy": {"seven_dimensions": list(SEVEN), "enabled_constraints": sorted(ENABLED),
                       "max_confusers": _plain(max_confusers), "confuser_library": CONFUSER_LIBRARY_VERSION,
                       "unknown_class": list(UNKNOWN_CLASS), "closure_rule": CLOSURE_RULE, "purposes_supported": list(PURPOSES)},
            "context": {"purpose": _plain(purpose), "cutoff": _plain(cutoff)},
            "snapshot": _snapshot(store, cutoff),
            "inputs": {"roster_sha256": sha(roster),
                       "hypothesis_sha256": None if not isinstance(hypothesis, HypothesisVersion) else sha(asdict(hypothesis)),
                       "declared_reads_sha256": None if declared_reads is None else _safe_sha(declared_reads)}}
    rec = {"schema": S_SCHEMA, "seam_version": SEAM_VERSION, "context": pins["context"], "roster": roster, "reads": [],
           "consumer_outputs": {}, "required_extra": [], "support": None, "closure": None, "constraints": None,
           "coverage": None, "confusers": None, "evidence": {}, "pins": pins, "limits": LIMITS}
    if not reasons:
        if not isinstance(store, FactStore):
            reasons.append("S_STORE_INTEGRITY:NOT_A_FACT_STORE")
        elif store.namespace == "REAL":
            reasons.append("S_REAL_NAMESPACE_NOT_SUPPORTED")
        else:
            bad = _integrity(store)
            if bad:
                reasons.append("S_STORE_INTEGRITY:" + bad)
    if reasons:
        return _seal({**rec, "status": "S_BLOCKED", "reasons": sorted(set(reasons))})
    reasons += _semantics(rec, store, cutoff, v3, q08, hypothesis, entries, declared_reads, max_confusers)
    reasons = sorted(set(reasons))
    return _seal({**rec, "status": _s_status(reasons), "reasons": reasons})


def _semantics(rec, store, cutoff, v3, q08, hypothesis, entries, declared_reads, max_confusers):
    reasons = []
    frame = _frame(store, cutoff)
    lineage = paper.lineage_index(store, cutoff)
    roster_of = {c: [e for e in entries if e.consumer == c] for c in (V3, Q08)}
    all_rows, observed = [], {}
    # 1-3. consumer thật, read thực, đối chiếu roster
    for consumer, run in ((V3, v3 is not None), (Q08, q08 is True)):
        if not run:
            continue
        by_econ = {e.econ(): e for e in roster_of[consumer]}
        if consumer == V3:
            rows, out, codes = _v3_consumer(store, frame, cutoff, v3, roster_of[V3], by_econ)
        else:
            rows, out, codes = _q08_consumer(store, frame, cutoff, roster_of[Q08], by_econ)
        rec["consumer_outputs"][consumer] = out
        reasons += codes
        all_rows += rows
        if out["status"] == "OK":
            for row, e, head in rows:
                if e is not None and head is not None:
                    observed.setdefault(f"{consumer}.{e.name}", set()).add(head.fid)
    rec["reads"] = [row for row, _, _ in all_rows]
    leaves = {head.fid for _, _, head in all_rows if head is not None and head.fid in frame}
    # 4. required extras (đọc trực tiếp, không phải read của consumer), declared reads, support
    for e in (x for x in entries if x.consumer not in (V3, Q08)):
        res, head = _resolve_entry(frame, store, cutoff, e)
        tag = f"{e.consumer}.{e.name}"
        rec["required_extra"].append({"consumer": e.consumer, "name": e.name, "observation": "DIRECT_RESOLVE_NOT_CONSUMER_READ",
                                      "resolution": res, "version_id": None if head is None else head.fid})
        if res == "AMBIGUOUS":
            reasons.append("S_REQUIRED_FACT_AMBIGUOUS:" + tag)
        elif head is None:
            reasons.append("S_REQUIRED_FACT_MISSING:" + tag)
        else:
            reasons += [f"S_READ_TYPE_NOT_CONTRACT:{tag}:{f}" for f in _type_problems(e, head)]
            leaves.add(head.fid)
            observed.setdefault(tag, set()).add(head.fid)
    for k, vid in sorted((declared_reads or {}).items()):
        if k not in observed:
            reasons.append("S_DECLARED_READ_UNKNOWN:" + k)
        elif observed[k] != {vid}:
            reasons.append("S_DECLARED_VERSION_MISMATCH:" + k)
    if hypothesis is not None:
        issues = validate_for_decision(hypothesis, store, cutoff, entries[0].entity)
        reasons += ["S_SUPPORT_INVALID:" + i for i in issues]
        for f in hypothesis.supporting_fact_ids:
            if f in frame:
                leaves.add(f)
            else:
                reasons.append(f"S_SUPPORT_NOT_IN_FRAME:{str(f)[:12]}")
        rec["support"] = {"hypothesis_id": hypothesis.id, "payload_sha256": sha(asdict(hypothesis)), "issues": issues,
                          "fact_ids": sorted(hypothesis.supporting_fact_ids)}
    # 5. closure: nhóm native + đối tác cross-report (điểm bất động)
    links, xtrace = paper.cross_report_links(frame, store, cutoff)
    closure = set(paper.PaperDesk._closure(None, frame, sorted(leaves)))
    while True:
        partners = {b for a, b in links if a in closure} | {a for a, b in links if b in closure}
        if partners <= closure:
            break
        closure = set(paper.PaperDesk._closure(None, frame, sorted(closure | partners)))
    # 7. constraints liên quan, fact neo
    docmeta = store.docmeta.as_of(cutoff)
    ev = evaluate(frame, ENABLED, docmeta, lineage=lineage, links=links)
    relevant = {c: (ok, ids) for c, (ok, ids) in ev.items() if set(ids) & closure}
    contradicted = sorted(c for c, (ok, _) in relevant.items() if ok is False)
    unknown = sorted(c for c, (ok, _) in relevant.items() if ok is None)
    anchors = set().union(*(set(ids) for _, ids in relevant.values())) - closure if relevant else set()
    reasons += ["S_CONSTRAINT_CONTRADICTED:" + c for c in contradicted] + ["S_CONSTRAINT_UNKNOWN:" + c for c in unknown]
    # 6. R2(a) native: B03 của báo cáo khác phải còn kiểm được với B01.110 đã đọc
    unknown_all = {c for c, (ok, _) in ev.items() if ok is None}
    for f110 in sorted(f for f in leaves if (frame[f].statement, frame[f].row_code) == ("B01", "110")):
        for d in sorted({frame[f].doc for f in closure if frame[f].statement == "B03"} - {frame[f110].doc}):
            pairs = [(a, b) for a, b in links if frame[a].doc == d and b == f110]
            if not pairs:
                why = [t for t in xtrace if any(frame[x].doc == d and t.startswith(f"XREPORT_UNKNOWN:{x[:12]}")
                                                for x in frame if frame[x].statement == "B03")]
                reasons.append(f"S_CROSS_REPORT_LINK_MISSING:{d[:12]}:" + (why[0].split(":", 2)[2] if why else "NO_B03_70_IN_DOCUMENT"))
            elif any(f"CASH_LINK_XREPORT@{a}|{b}" in unknown_all for a, b in pairs):
                reasons.append(f"S_CROSS_REPORT_LINK_NOT_EVALUABLE:{d[:12]}")
    # 8. coverage confuser + phân xử bằng đúng vị từ native (không robustness waiver)
    report = analyze(frame, ENABLED, focus=sorted(closure), docmeta=docmeta, lineage=lineage, links=links,
                     max_confusers=max_confusers)
    fstat = report["status"]
    limited = sorted(f for f in closure if fstat.get(f, {}).get("UNKNOWN_RESOURCE_LIMIT"))
    if report["skipped_resource_limit"] or limited:
        reasons.append(f"S_CONFUSER_COVERAGE_INCOMPLETE:skipped={report['skipped_resource_limit']}:facts={len(limited)}")
    evidence_ids = sorted(closure | anchors)
    status_all = {f: store.status(f, at=cutoff) for f in evidence_ids}
    status_at = {f: status_all[f] for f in closure if f in store.versions}

    def refuted(ids, dims):
        affected = [f for f in ids if f in status_at]
        return bool(affected) and all(status_at[f].get(dd, "").startswith("VERIFIED") for f in affected for dd in dims.split("+"))
    relevant_alts = [(c, d, ids, False) for c, d, ids in report["survivors"] if set(ids) & closure] + \
                    [(c, d, ids, True) for c, d, ids in report["tainted_survivors"] if set(ids) & closure]
    done, open_ = [], []
    for c, d, ids, tainted in relevant_alts:
        if refuted(ids, d):
            done.append({"cid": c, "dims": d, "tainted": tainted})
            continue
        affected = sorted(f for f in ids if f in status_at)
        unver = sorted([f, dd] for f in affected for dd in d.split("+") if not status_at[f].get(dd, "").startswith("VERIFIED"))
        family = c.split(":")[0]
        open_.append({"cid": c, "family": family, "dims": d, "tainted": tainted, "affected": affected, "unverified": unver})
        reasons.append(f"S_CONFUSER_UNREFUTED:{family}:{d}")
    # 9. bảy chiều evidence as-of cho mọi fact tiêu thụ/support/xác nhận nghĩa
    for f in evidence_ids:
        st = status_all[f]
        bad = [d for d in SEVEN if not st.get(d, "").startswith("VERIFIED")]
        contra = [d for d in bad if st.get(d) in ("CONTRADICTED", "CONFLICTED")]
        other = [d for d in bad if d not in contra]
        if contra:
            reasons.append(f"S_EVIDENCE_CONTRADICTED:{f[:12]}:{'+'.join(contra)}")
        if other:
            reasons.append(f"S_EVIDENCE_NOT_VERIFIED:{f[:12]}:{'+'.join(other)}")
    rec["closure"] = {"leaves": sorted(leaves), "fact_ids": sorted(closure), "anchors": sorted(anchors),
                      "cross_report": {"links": [[a, b] for a, b in links], "trace": list(xtrace)}}
    rec["constraints"] = {"relevant": len(relevant), "contradicted": contradicted, "unknown": unknown}
    rec["coverage"] = {"considered": report["considered"], "skipped": report["skipped_resource_limit"],
                       "facts_with_unexamined_confusers": len(limited), "library": report["library"]}
    rec["confusers"] = {"relevant": len(relevant_alts), "refuted": sorted(done, key=lambda x: x["cid"]),
                        "unrefuted": sorted(open_, key=lambda x: x["cid"])}
    rec["evidence"] = {f: {d: status_all[f][d] for d in DIMENSIONS} for f in evidence_ids}
    return reasons


# ------------------------------------------------------------------ replay tại consumer, wire
def _rc(status, fields=()):
    return {"status": status, "fields": list(fields)}


def _recheck(record, schema, fresh_fn):
    if (not isinstance(record, dict) or record.get("schema") != schema or not isinstance(record.get("admission_sha256"), str)
            or not isinstance(record.get("pins"), dict)):
        return _rc("NOT_A_RECORD")
    if _safe_sha({k: v for k, v in record.items() if k != "admission_sha256"}) != record["admission_sha256"]:
        return _rc("RECORD_DIGEST_MISMATCH")
    if record["pins"].get("code") != code_pins():
        return _rc("RUNNING_CODE_DIFFERS")
    fresh = fresh_fn()
    fields = []
    for grp in ("context", "policy", "snapshot", "inputs"):
        a, b = record["pins"].get(grp), fresh["pins"].get(grp)
        if a == b:
            continue
        a, b = (a if isinstance(a, dict) else {}), (b if isinstance(b, dict) else {})
        fields += [f"{grp}.{k}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)] or [grp]
    if fields:
        return _rc("INPUT_PIN_MISMATCH", fields)
    if fresh["admission_sha256"] != record["admission_sha256"]:
        return _rc("RECOMPUTATION_DIFFERS")
    return _rc("REPLAY_MATCH")


def recheck_structure(record, **kw):
    return _recheck(record, P_SCHEMA, lambda: admit_structure(**kw))


def recheck_semantics(record, store, **kw):
    return _recheck(record, S_SCHEMA, lambda: admit_semantics(store, **kw))


def to_wire(record):
    return canonical(record)


class _WireError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _pairs(items):
    out = {}
    for k, v in items:
        if k in out:
            raise _WireError("WIRE_DUPLICATE_KEY")
        out[k] = v
    return out


def _not_integer(_):
    raise _WireError("WIRE_NUMBER_NOT_INTEGER")


def from_wire(data):
    if not isinstance(data, bytes):
        return None, "WIRE_NOT_BYTES"
    if len(data) > MAX_WIRE_BYTES:
        return None, "WIRE_TOO_LARGE"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None, "WIRE_NOT_UTF8"
    try:
        obj = json.loads(text, object_pairs_hook=_pairs, parse_float=_not_integer, parse_constant=_not_integer)
    except _WireError as exc:
        return None, exc.code
    except (ValueError, RecursionError):
        return None, "WIRE_JSON_INVALID"
    try:
        if canonical(obj) != data:
            return None, "WIRE_NOT_CANONICAL"
    except (TypeError, ValueError):
        return None, "WIRE_NOT_CANONICAL"
    if not isinstance(obj, dict) or obj.get("schema") not in (P_SCHEMA, S_SCHEMA):
        return None, "WIRE_SCHEMA_UNKNOWN"
    if obj.get("admission_sha256") != _safe_sha({k: v for k, v in obj.items() if k != "admission_sha256"}):
        return None, "WIRE_DIGEST_MISMATCH"
    return obj, None
