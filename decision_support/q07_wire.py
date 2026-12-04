"""Hợp đồng wire của bản ghi quyết định Q07 (`Q07_PAPER_DECISION_v3`) — Q07_RECORD_WIRE_v1.

Vấn đề: bản ghi gốc là đối tượng Python (vd. `q06_gate.robustness_spec.fields` là tuple); JSON không có tuple, nên
serialize → deserialize đổi tuple thành list và phép so `replayed == record` của V3 báo MISMATCH dù nội dung y hệt.

Hợp đồng (một dạng duy nhất, đúng dạng mà `lock_sha256` đã băm từ trước):
  * Byte wire = `facts_v2.canonical(record)`: JSON UTF-8, khóa sắp xếp, phân cách (",", ":"), ensure_ascii=False,
    Decimal → chuỗi thập phân cố định, set → danh sách sắp xếp, NaN/Infinity bị từ chối khi đọc.
  * `lock_sha256 = sha256(canonical(record − {"lock_sha256"}))` (không đổi so với V3, KHÔNG tái niêm phong hồ sơ cũ).
  * Bằng nhau = bằng nhau của byte wire. Không bỏ trường: tập trường phải đúng 25 trường của V3, thiếu/thừa ⇒ ERROR.
  * Replay giữ nguyên thứ tự và ngữ nghĩa của V3: pin mã chạy, pin evaluator (và pin chuỗi ở ChainDesk) khác ⇒
    INCONCLUSIVE; tính lại từ ngữ cảnh khóa trong bản ghi; chỉ bước SO SÁNH CUỐI dùng dạng wire thay cho đối tượng.
  * Tệp trên đĩa phải đúng byte wire (`dump_record`); `load_record` từ chối tệp không canonical, sai khóa hoặc thiếu trường.
Không sửa `q0607` (V3 giữ nguyên byte): ChainDesk dùng trực tiếp; bàn V3 thuần dùng `replay_wire(desk, …)`.
"""
import json
import pathlib

from .q0607.facts_v2 import canonical, sha
from .q0607.paper import Market

WIRE_CONTRACT = "Q07_RECORD_WIRE_v1"
RECORD_SCHEMA = "Q07_PAPER_DECISION_v3"
RECORD_FIELDS = frozenset({
    "schema", "decided_at", "entity", "decision_context", "running_code_pins", "evaluator_pin", "hypothesis_id",
    "hypothesis_payload_sha256", "fact_version_ids", "store_chain_head_at_lock", "registry_snapshot_at_lock",
    "policy_pin", "code_pins", "code_identity", "case_sha256", "card", "q06_gate", "outcome_spec", "display", "intent",
    "qualified", "vetoes", "authority", "eligible_quantity", "lock_sha256"})


def to_wire_bytes(record) -> bytes:
    return canonical(record)


def to_wire(record):
    return json.loads(canonical(record))


def wire_equal(a, b) -> bool:
    return canonical(a) == canonical(b)


def wire_violations(record):
    """None nếu bản ghi đúng hợp đồng; ngược lại (status, detail) theo bảng trạng thái của V3."""
    if not isinstance(record, dict):
        return "ERROR", "WIRE_CONTRACT_NOT_AN_OBJECT"
    missing = sorted(RECORD_FIELDS - set(record))
    if missing:
        return "ERROR", "WIRE_CONTRACT_MISSING_FIELDS:" + ",".join(missing)
    unknown = sorted(set(record) - RECORD_FIELDS)
    if unknown:
        return "ERROR", "WIRE_CONTRACT_UNKNOWN_FIELDS:" + ",".join(unknown)
    if record["schema"] != RECORD_SCHEMA:
        return "ERROR", f"WIRE_CONTRACT_SCHEMA:{record['schema']!r}"
    try:
        body = sha({k: v for k, v in record.items() if k != "lock_sha256"})
    except (TypeError, ValueError) as exc:
        return "ERROR", f"WIRE_CONTRACT_NOT_JSON:{exc}"
    if body != record["lock_sha256"]:
        return "MISMATCH", ["lock_sha256"]
    return None


def _reject_constant(name):
    raise ValueError(f"WIRE_NOT_CANONICAL: non-standard JSON constant {name}")


def dump_record(path, record) -> str:
    bad = wire_violations(record)
    if bad:
        raise ValueError(f"WIRE_CONTRACT:{bad[0]}:{bad[1]}")
    data = to_wire_bytes(record)
    pathlib.Path(path).write_bytes(data)
    return sha(json.loads(data))


def load_record(path):
    raw = pathlib.Path(path).read_bytes()
    try:
        obj = json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"WIRE_NOT_CANONICAL: {exc}") from None
    if canonical(obj) != raw:
        raise ValueError("WIRE_NOT_CANONICAL: file bytes are not the canonical wire form of their content")
    bad = wire_violations(obj)
    if bad:
        raise ValueError(f"WIRE_CONTRACT:{bad[0]}:{bad[1]}")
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
