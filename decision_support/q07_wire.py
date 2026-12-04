"""Hợp đồng wire của bản ghi quyết định Q07 (`Q07_PAPER_DECISION_v3`) — Q07_RECORD_WIRE_v2 (B1, ADR-0032 B-02).

Vấn đề gốc: bản ghi là đối tượng Python (vd. `q06_gate.robustness_spec.fields` là tuple); JSON không có tuple, nên
serialize → deserialize đổi tuple thành list và phép so `replayed == record` của V3 báo MISMATCH dù nội dung y hệt.

Hợp đồng (một dạng duy nhất, đúng dạng mà `lock_sha256` đã băm từ trước):
  * Byte wire = `facts_v2.canonical(record)`: JSON UTF-8, khóa sắp xếp, phân cách (",", ":"), ensure_ascii=False,
    Decimal hữu hạn → chuỗi thập phân cố định, tuple → mảng. Bằng nhau = bằng nhau của byte wire.
  * `lock_sha256 = sha256(canonical(record − {"lock_sha256"}))` (không đổi so với V3, KHÔNG tái niêm phong hồ sơ cũ).
  * Miền JSON có kiểu, kiểm ĐỆ QUY TRƯỚC mọi truy cập: khóa là chuỗi; số hữu hạn (NaN/±Inf bị từ chối, kể cả Decimal
    và sau parse như 1e400); set/Fraction/bytes ngoài hợp đồng bị từ chối. Tập trường đúng 25 trường của V3; hình dạng
    lồng (decision_context, market, pin, card, q06_gate, authority, …) đúng kiểu. Lỗi ⇒ `WireError` có mã:
    WIRE_NONFINITE, WIRE_DUPLICATE_KEY, WIRE_NOT_CANONICAL, WIRE_CONTRACT_SHAPE, WIRE_CONTRACT_VALUE, WIRE_CONTRACT.
  * Writer/reader đồng nhất: `dump_record` kiểm hợp đồng, rồi CHẠY READER trên chính byte sẽ ghi; chỉ ghi (nguyên tử)
    khi reader nhận. Không bao giờ ghi bản ghi mà reader từ chối. `load_record` từ chối khóa trùng, số không hữu hạn,
    byte không canonical, sai hình dạng hoặc sai khóa.
  * Replay giữ nguyên thứ tự và ngữ nghĩa của V3: pin mã chạy, pin evaluator (và pin chuỗi/policy ở ChainDesk) khác ⇒
    INCONCLUSIVE; tính lại từ ngữ cảnh khóa trong bản ghi; chỉ bước SO SÁNH CUỐI dùng dạng wire thay cho đối tượng.
    Bản ghi sai hợp đồng ⇒ ("ERROR", mã) — không bao giờ AttributeError hay VERIFIED.
Di trú: v1 (ứng viên PARKED, chưa phát hành) có cùng byte wire cho mọi bản ghi hợp lệ; v2 chỉ từ chối thêm các dạng v1
đã ghi/nhận sai (NaN/Inf, khóa trùng, hình dạng lồng sai). Không sửa `q0607` (V3 giữ nguyên byte).
"""
import dataclasses
import json
import math
import os
import pathlib
import re
from decimal import Decimal

from .q0607.facts_v2 import canonical, sha
from .q0607.paper import Market

WIRE_CONTRACT = "Q07_RECORD_WIRE_v2"
RECORD_SCHEMA = "Q07_PAPER_DECISION_v3"
RECORD_FIELDS = frozenset({
    "schema", "decided_at", "entity", "decision_context", "running_code_pins", "evaluator_pin", "hypothesis_id",
    "hypothesis_payload_sha256", "fact_version_ids", "store_chain_head_at_lock", "registry_snapshot_at_lock",
    "policy_pin", "code_pins", "code_identity", "case_sha256", "card", "q06_gate", "outcome_spec", "display", "intent",
    "qualified", "vetoes", "authority", "eligible_quantity", "lock_sha256"})
CONTEXT_FIELDS = frozenset({"entity", "market", "decision_at", "valid_until", "fy", "scope", "code_identity"})
MARKET_FIELDS = frozenset(f.name for f in dataclasses.fields(Market))
REGISTRY_FIELDS = frozenset({"mapping", "trust", "acceptance", "docmeta", "artifacts"})
CHAIN_PIN_FIELDS = frozenset({"version", "modules", "assumptions_sha256"})
INTENTS = frozenset({"BUY", "WAIT", "HOLD", "REDUCE", "EXIT", "NEEDS_REVIEW"})
AUTHORITY = {"mode": "paper", "execution_available": False, "live_order_authorized": False}
_HEX64 = re.compile(r"[0-9a-f]{64}")


class WireError(ValueError):
    """Lỗi đầu vào wire có mã cấu trúc (`code`) và vị trí (`detail`)."""

    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail
        super().__init__(f"{code}:{detail}" if detail else code)


def to_wire_bytes(record) -> bytes:
    return canonical(record)


def to_wire(record):
    return json.loads(canonical(record))


def wire_equal(a, b) -> bool:
    return canonical(a) == canonical(b)


# ----------------------------------------------------------------------------- miền JSON có kiểu (đệ quy, không đệ quy Python)
def validate_json_domain(obj, path="$"):
    """B-02: khóa chuỗi; None/bool/str/int; float và Decimal HỮU HẠN; list/tuple (tuple là mảng); dict. Ngoài ra ⇒ lỗi."""
    stack = [(obj, path)]
    while stack:
        x, p = stack.pop()
        if x is None or isinstance(x, (bool, str, int)):
            continue
        if isinstance(x, float):
            if not math.isfinite(x):
                raise WireError("WIRE_NONFINITE", p)
            continue
        if isinstance(x, Decimal):
            if not x.is_finite():
                raise WireError("WIRE_NONFINITE", p)
            continue
        if isinstance(x, dict):
            for k, v in x.items():
                if not isinstance(k, str):
                    raise WireError("WIRE_CONTRACT_SHAPE", f"{p}:non-string key {type(k).__name__}")
                stack.append((v, f"{p}.{k}"))
            continue
        if isinstance(x, (list, tuple)):
            stack.extend((v, f"{p}[{i}]") for i, v in enumerate(x))
            continue
        raise WireError("WIRE_CONTRACT_SHAPE", f"{p}:type {type(x).__name__} is outside the JSON contract")


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def _int(x, minimum=0):
    return type(x) is int and x >= minimum


def _hex(x):
    return isinstance(x, str) and _HEX64.fullmatch(x) is not None


def _strs(x):
    return isinstance(x, (list, tuple)) and all(isinstance(v, str) for v in x)


def _pins(x):
    return isinstance(x, dict) and all(isinstance(k, str) and _hex(v) for k, v in x.items())


def validate_shape(record):
    """Hình dạng lồng của bản ghi Q07 v3 (đã qua kiểm miền JSON và tập trường)."""
    def need(ok, where, code="WIRE_CONTRACT_SHAPE"):
        if not ok:
            raise WireError(code, where)
    r = record
    need(r["schema"] == RECORD_SCHEMA, "schema", "WIRE_CONTRACT_VALUE")
    need(isinstance(r["decided_at"], str) and r["decided_at"] != "", "decided_at")
    need(isinstance(r["entity"], str), "entity")
    ctx = r["decision_context"]
    need(isinstance(ctx, dict) and set(ctx) == CONTEXT_FIELDS, "decision_context")
    for k in ("entity", "decision_at", "valid_until", "scope", "code_identity"):
        need(isinstance(ctx[k], str), f"decision_context.{k}")
    need(_strs(ctx["fy"]) and len(ctx["fy"]) == 2, "decision_context.fy")
    m = ctx["market"]
    need(isinstance(m, dict) and set(m) == MARKET_FIELDS, "decision_context.market")
    need(isinstance(m["period"], str) and isinstance(m["available_at"], str), "decision_context.market.period")
    for k in ("price", "adv", "nav", "cash", "sector_value"):
        need(_num(m[k]) and m[k] >= 0, f"decision_context.market.{k}")
    need(m["price"] > 0, "decision_context.market.price")
    need(_int(m["quantity"]), "decision_context.market.quantity")
    need(_int(m["tradable"]) and m["tradable"] in (0, 1), "decision_context.market.tradable")
    need(_pins(r["running_code_pins"]), "running_code_pins")
    need(_hex(r["evaluator_pin"]), "evaluator_pin")
    need(isinstance(r["hypothesis_id"], str), "hypothesis_id")
    need(_hex(r["hypothesis_payload_sha256"]), "hypothesis_payload_sha256")
    need(_strs(r["fact_version_ids"]) and not isinstance(r["fact_version_ids"], dict), "fact_version_ids")
    need(_hex(r["store_chain_head_at_lock"]), "store_chain_head_at_lock")
    reg = r["registry_snapshot_at_lock"]
    need(isinstance(reg, dict) and set(reg) == REGISTRY_FIELDS and all(_hex(v) for v in reg.values()),
         "registry_snapshot_at_lock")
    need(r["policy_pin"] is None or _hex(r["policy_pin"]), "policy_pin")
    pins = r["code_pins"]
    need(isinstance(pins, dict), "code_pins")
    chain = pins.get("q05q10_chain")
    if chain is not None:
        need(isinstance(chain, dict) and set(chain) == CHAIN_PIN_FIELDS and isinstance(chain["version"], str)
             and _pins(chain["modules"]) and _hex(chain["assumptions_sha256"]), "code_pins.q05q10_chain")
    need(isinstance(r["code_identity"], str), "code_identity")
    need(r["case_sha256"] is None or _hex(r["case_sha256"]), "case_sha256")
    card = r["card"]
    if card is not None:
        need(isinstance(card, dict), "card")
        need(card.get("action") in INTENTS, "card.action")
        need(card.get("risk_gate") in ("PASS", "BLOCKED"), "card.risk_gate")
        need(_strs(card.get("reasons")), "card.reasons")
        need(_int(card.get("proposed_quantity")) and _int(card.get("simulated_daily_eligible_quantity")),
             "card.quantities")
        need(card.get("daily_executable_quantity") == 0 and card.get("execution_available") is False
             and card.get("live_order_authorized") is False, "card.authority", "WIRE_CONTRACT_VALUE")
    q = r["q06_gate"]
    need(isinstance(q, dict) and q.get("status") in ("PASS", "BLOCKED"), "q06_gate")
    need(_strs(q.get("reasons")) and _strs(q.get("notes")) and _int(q.get("alternatives_considered")),
         "q06_gate.reasons")
    need(r["outcome_spec"] is None or isinstance(r["outcome_spec"], dict), "outcome_spec")
    need(isinstance(r["display"], dict), "display")
    need(r["intent"] in INTENTS, "intent")
    need(type(r["qualified"]) is bool, "qualified")
    need(_strs(r["vetoes"]), "vetoes")
    need(isinstance(r["authority"], dict) and set(r["authority"]) == set(AUTHORITY), "authority")
    need(all(r["authority"][k] == v and type(r["authority"][k]) is type(v) for k, v in AUTHORITY.items()),
         "authority", "WIRE_CONTRACT_VALUE")
    need(_int(r["eligible_quantity"]), "eligible_quantity")
    need(_hex(r["lock_sha256"]), "lock_sha256")


def wire_violations(record):
    """None nếu bản ghi đúng hợp đồng; ngược lại (status, detail) theo bảng trạng thái của V3: hợp đồng sai ⇒ ERROR
    với mã cấu trúc; khóa không khớp nội dung ⇒ MISMATCH ["lock_sha256"]. Kiểm TRƯỚC mọi truy cập lồng."""
    if not isinstance(record, dict):
        return "ERROR", "WIRE_CONTRACT_NOT_AN_OBJECT"
    missing = sorted(RECORD_FIELDS - set(record))
    if missing:
        return "ERROR", "WIRE_CONTRACT_MISSING_FIELDS:" + ",".join(missing)
    unknown = sorted(set(map(str, record)) - RECORD_FIELDS)
    if unknown:
        return "ERROR", "WIRE_CONTRACT_UNKNOWN_FIELDS:" + ",".join(unknown)
    if record["schema"] != RECORD_SCHEMA:
        return "ERROR", f"WIRE_CONTRACT_SCHEMA:{record['schema']!r}"
    try:
        validate_json_domain(record)
        validate_shape(record)
        body = sha({k: v for k, v in record.items() if k != "lock_sha256"})
    except WireError as exc:
        return "ERROR", str(exc)
    except (TypeError, ValueError) as exc:
        return "ERROR", f"WIRE_CONTRACT_NOT_JSON:{type(exc).__name__}"
    if body != record["lock_sha256"]:
        return "MISMATCH", ["lock_sha256"]
    return None


# ----------------------------------------------------------------------------- reader / writer đồng nhất
def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise WireError("WIRE_DUPLICATE_KEY", k)
        out[k] = v
    return out


def _finite_float(text):
    x = float(text)
    if not math.isfinite(x):
        raise WireError("WIRE_NONFINITE", text)
    return x


def _reject_constant(name):
    raise WireError("WIRE_NONFINITE", f"non-standard JSON constant {name}")


def parse_wire(raw: bytes):
    """Đọc byte wire: khóa trùng, số không hữu hạn (kể cả 1e400), hằng NaN/Infinity, byte không canonical ⇒ WireError."""
    if not isinstance(raw, (bytes, bytearray)):
        raise WireError("WIRE_NOT_CANONICAL", "wire input must be bytes")
    try:
        obj = json.loads(bytes(raw).decode("utf-8"), object_pairs_hook=_pairs, parse_float=_finite_float,
                         parse_constant=_reject_constant)
    except WireError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise WireError("WIRE_NOT_CANONICAL", f"{type(exc).__name__}: {exc}") from None
    try:
        same = canonical(obj) == bytes(raw)
    except (TypeError, ValueError):
        same = False
    if not same:
        raise WireError("WIRE_NOT_CANONICAL", "file bytes are not the canonical wire form of their content")
    return obj


def _contract(record):
    bad = wire_violations(record)
    if bad:
        raise WireError("WIRE_CONTRACT", f"{bad[0]}:{bad[1]}")


def dump_record(path, record) -> str:
    """Ghi bản ghi đúng hợp đồng ở dạng wire. Kiểm hợp đồng, chạy reader trên chính byte sẽ ghi, rồi ghi nguyên tử;
    lỗi bất kỳ ⇒ WireError và KHÔNG có tệp."""
    _contract(record)
    data = canonical(record)
    _contract(parse_wire(data))
    path = pathlib.Path(path)
    tmp = path.with_name(path.name + ".tmp-wire")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return sha(json.loads(data))


def load_record(path):
    obj = parse_wire(pathlib.Path(path).read_bytes())
    _contract(obj)
    return obj


def replay_wire(desk, record, hypothesis, *, native=None):
    """Replay đúng hợp đồng wire. `native` = replay V3 của bàn (pin → tính lại → so đối tượng); chỉ khi V3 báo MISMATCH
    mới so lại ở dạng wire bằng một lần tính lại từ ngữ cảnh khóa. INCONCLUSIVE/ERROR của V3 giữ nguyên."""
    bad = wire_violations(record)
    if bad:
        return bad
    status, detail = (native or desk.replay_from_record)(record, hypothesis)
    if status != "MISMATCH":
        return status, detail
    ctx = record["decision_context"]
    try:
        replayed = desk.decide(entity=ctx["entity"], market=Market(**ctx["market"]), decision_at=ctx["decision_at"],
                               valid_until=ctx["valid_until"], fy=tuple(ctx["fy"]), scope=ctx["scope"],
                               code_identity=ctx["code_identity"], hypothesis=hypothesis, log=False)
    except Exception as exc:                          # noqa: BLE001 - reported, never passed
        return "ERROR", f"{type(exc).__name__}:{exc}"
    diff = sorted(k for k in set(record) | set(replayed) if not wire_equal(record.get(k), replayed.get(k)))
    if diff:
        return "MISMATCH", diff
    return "VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"
