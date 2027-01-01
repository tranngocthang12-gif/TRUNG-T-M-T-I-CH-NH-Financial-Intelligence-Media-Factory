"""Q07 v3 decision step (round 3: R1-R4 on top of v2 G1-G3).

R1: every lookup (base inputs, alternatives, `resolve_key`) reads through view.LineageIndex, the
    as-of context shared with FactStore.resolve, falsifiers and constraints; targets are read in
    the frame being evaluated (transformed or not).
R2: (a) a cross-report CASH_LINK is built only from AS-OF filing-index evidence of the report
    cohort (`DocMeta.amends`) and the kernel-resolved effective B01.110 of that cohort; missing,
    conflicting or outside-cohort evidence is recorded as UNKNOWN (no link).
    (b) an alternative reading (tainted OR untainted) is set aside only when trusted, bound,
    as-of evidence VERIFIES every dimension it changes on every affected fact of the closure;
    the hypothesis inputs use the adjudicated state; everything else keeps v2's vetoes.
R3: the record locks `decision_context`, `running_code_pins` and `evaluator_pin` so that the
    post-mortem can REPLAY from the record itself (`replay_from_record`), not from caller kwargs.
v2 docstring follows.
Q07 v2 decision step (round 2: G1-G3).

G2: the desk lookup resolves through kernel.resolve_observations, exactly like FactStore and
    falsifiers; the key carries an explicit dimension and a real period window.
G3: the hypothesis dependencies are checked BEFORE anything else (support/assumption/falsifier
    ids, namespace/entity, as-of, created<=decision<expiry, typed, deadlines, already-known
    falsifiers, live VALIDITY). Missing ids are reported, never dropped. Confuser coverage must
    be complete: skipped/unknown/missing coverage is never "robust"; "no applicable confuser"
    is reported separately. Base and alternatives pass through the same qualification test.
    Outcome terms (horizon, entry, cost, quantity) are LOCKED into the record.
G1: the record carries the as-of snapshot of every registry; replay reads registries as of the
    decision time, so later registrations cannot change a locked decision.
"""
from dataclasses import asdict, dataclass
from datetime import date, timedelta, timezone
from contextlib import nullcontext
from decimal import Decimal
from fractions import Fraction
import copy
import hashlib
import inspect
import pathlib

from .constraints import CONFUSER_LIBRARY_VERSION, _xreport_compatible, analyze, apply, confusers, interp_from
from .facts_v2 import AmbiguousFact, FactStore, canonical, sha, ts
from .hypothesis import validate_for_decision
from .kernel import resolve_observations
from .postmortem import RS1, _schedule_arithmetic, cut_at, decision_snapshot, is_schedule_record
from .view import LineageIndex
from ..valuation import anniversary, exact, exact_order, horizons

def lineage_index(store, at):
    """One LineageIndex per (store, cut, log state): the context is the same object for every path.
    The cache lives ON the store (never keyed by id(), which Python may reuse after collection) and
    is keyed by the cut and the log's chain head, so any append yields a fresh index."""
    cache = store.__dict__.setdefault("_lineage_index_cache", {})
    k = (at, len(store.log), store.chain_head())
    if k not in cache:
        if len(cache) > 64:
            cache.clear()
        cache[k] = LineageIndex(store, at)
    return cache[k]


def running_code_pins():
    """SHA-256 of every module of THIS package as loaded (what a replay would actually run)."""
    here = pathlib.Path(__file__).resolve().parent
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(here.glob("*.py"))}


# G2 R82: mọi tệp mà một quyết định có lịch nạp trực tiếp hay bắc cầu, ngoài gói này. Danh sách cố định, không theo thứ tự nạp.
DECISION_MODULES = ("__init__.py", "decision.py", "facts.py", "macro_bridge.py", "market_custody.py", "market_evidence.py",
                    "market_snapshot.py", "market_temporal.py", "market_window.py", "policy.py", "q05q07_slice.py",
                    "scenarios.py", "valuation.py", "valuation_constrained.py")


def module_pins():
    """Đường dẫn từ gốc kho -> SHA-256 byte tệp nguồn của cả 12 tệp q0607 và các tệp decision_support ở trên."""
    here = pathlib.Path(__file__).resolve().parent
    files = [*here.glob("*.py"), *(here.parent / name for name in DECISION_MODULES)]
    return {f.relative_to(here.parents[1]).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)}


def evaluator_pin(fn):
    try:
        path = inspect.getsourcefile(fn)
        return None if path is None else hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    except (TypeError, OSError):
        return None

SCOPE_MAP = {"CONSOLIDATED": "consolidated", "SEPARATE": "separate"}
MONEY_DIMS = {"money", "money_per_share"}


@dataclass(frozen=True)
class Market:
    period: str
    available_at: str
    price: float
    adv: float
    nav: float
    cash: float
    quantity: int
    sector_value: float
    tradable: int


@dataclass(frozen=True)
class RobustnessSpec:
    value_rel_tol: str = "0"
    quantity_abs_tol: int = 0
    fields: tuple = ("action", "risk_gate", "eligible_quantity", "valid_until", "value_range", "gap_after_cost")


def _key_filter(key, period, entity, scope, currency, dim):
    if entity is None or scope is None or currency is None:
        raise ValueError("FULL_ECONOMIC_KEY_REQUIRED: entity, scope and currency ('NONE' for non-money)")
    if dim is None:
        if currency == "NONE":
            raise ValueError("DIMENSION_REQUIRED: shares/ratio/flag must be named explicitly")
        dim = "money"
    if (dim in MONEY_DIMS) == (currency == "NONE"):
        raise ValueError("currency must be given exactly for money dimensions")
    start, end = (period if isinstance(period, tuple) else (None, period))
    st, code, basis = key
    ccy = None if currency == "NONE" else currency

    def select(i):
        return ((i.statement, i.row_code, i.basis, i.p_end, i.entity, i.scope, i.dim, i.currency) ==
                (st, code, basis, end, entity, scope, dim, ccy) and (start is None or i.p_start == start))
    return select, dim, (st, code, basis, end, entity, scope)


def resolve_key(frame, key, period, decision_at, store, entity=None, scope=None, currency=None, *, dim=None):
    """R1: the full kernel result for one economic key, read in `frame` under the shared as-of
    context (same observations/targets as FactStore.resolve when the frame is the store's view)."""
    select, _, _ = _key_filter(key, period, entity, scope, currency, dim)
    ctx = lineage_index(store, decision_at).context(frame)
    return resolve_observations(ctx.observations(select), backed=lambda o: store.backed(o.doc, o.authority, decision_at),
                                target_of=ctx.target_of)


def _lookup(frame, key, period, decision_at, store, entity=None, scope=None, currency=None, *, dim=None):
    """Resolve (statement,row,basis) for an explicit entity/scope/currency/dimension and window.

    period: 'YYYY-MM-DD' end date (the interpretation's own window must then be valid for its
    basis, which Period guarantees) or (start, end) to pin the full window.
    """
    select, dim, (st, code, basis, end, entity, scope) = _key_filter(key, period, entity, scope, currency, dim)
    r = resolve_key(frame, key, period, decision_at, store, entity, scope, currency, dim=dim)
    if r["status"] == "NONE":
        ctx = lineage_index(store, decision_at).context(frame)
        other = sorted({(i.dim, i.currency) for i in ctx.observations() if (i.statement, i.row_code, i.basis, i.p_end, i.entity, i.scope)
                        == (st, code, basis, end, entity, scope)} - {(dim, None if currency == "NONE" else currency)})
        if other:
            raise LookupError(f"DIMENSION_OR_CURRENCY_MISMATCH:{st}:{code}:{end}:wanted={dim}/{currency}:found={other}")
        raise LookupError(f"NOT_AVAILABLE_AT_DECISION:{st}:{code}:{end}:{dim}")
    if r["status"] == "AMBIGUOUS":
        raise AmbiguousFact(f"AMBIGUOUS_INPUT:{st}:{code}:{end}:" + ",".join(r["reasons"]))
    return r["head"].base(), r["head"].fid


def cross_report_links(frame, store, at):
    """R2(a): cross-report CASH_LINK pairs established from AS-OF evidence only.
    Returns (links [(b03_70_fid, b01_110_fid)], trace [str]). No evidence -> UNKNOWN in trace, no link."""
    ctx = lineage_index(store, at).context(frame)
    heads = ctx.observations()
    links, trace = [], []
    for i in sorted((x for x in heads if (x.statement, x.row_code, x.basis) == ("B03", "70", "FY")), key=lambda x: x.fid):
        same_doc = [j for j in heads if (j.statement, j.row_code) == ("B01", "110") and j.doc == i.doc
                    and (j.entity, j.regime, j.p_end, j.scope, j.currency) == (i.entity, i.regime, i.p_end, i.scope, i.currency)]
        if same_doc:
            continue                                     # the v2 same-document link applies
        cohort, why = store.docmeta.cohort(i.doc, at)
        if cohort is None:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:{why}")
            continue
        cands = [j for j in heads if (j.statement, j.row_code, j.basis) == ("B01", "110", "INSTANT") and j.doc in cohort
                 and j.doc != i.doc and j.p_start == j.p_end and (j.entity, j.regime, j.p_end, j.scope, j.currency, j.dim)
                 == (i.entity, i.regime, i.p_end, i.scope, i.currency, i.dim)]
        if not cands:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:NO_B01_110_IN_COHORT")
            continue
        keys = {j.econ_key() for j in cands}
        if len(keys) != 1:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:MULTIPLE_B01_110_KEYS")
            continue
        k = keys.pop()
        r = resolve_observations(ctx.observations(lambda o: o.econ_key() == k),
                                 backed=lambda o: store.backed(o.doc, o.authority, at), target_of=ctx.target_of)
        if r["status"] != "RESOLVED":
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:EFFECTIVE_B01_110_{r['status']}")
            continue
        if r["head"].doc not in cohort:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:EFFECTIVE_B01_110_OUTSIDE_COHORT")
            continue
        links.append((i.fid, r["head"].fid))
        trace.append(f"XREPORT_LINKED:{i.fid[:12]}->{r['head'].fid[:12]}:{why}")
    return links, trace


def _xreport_identity(i):
    """ADR-0046 §2.2: the economic identity a B03 anchor and its closing row must share (not the
    metric id, value, scale, table or prefix)."""
    return (i.entity, i.regime, i.scope, i.basis, i.p_start, i.p_end, i.dim, i.currency)


def _xreport_obligations(frame, store, at, inputs, hyp_ids, closure):
    """ADR-0046 §§2.2-2.4: one entry per existing R2(a) cross-document obligation, i.e. per selected
    B01.110 input `f110` and per B03 document of the closure other than the document of `f110`
    (the same roster as before; nothing is added for documents outside it).

    The closing row of a document is found from the DIRECT B03 anchors in that document (selected
    inputs, then hypothesis.supporting_fact_ids), never from a row that is merely in the closure:
    exactly one B03.70 lineage head of the anchors' identity (FY, money, same window/entity/regime/
    scope/currency). The pair (that row, f110) is established only from as-of evidence: the report
    cohort of the document (DocMeta.cohort) and the kernel resolution of f110's own economic key over
    every observation of that key at the cut (same backing/target_of as FactStore.resolve), whose
    RESOLVED head must be f110 itself, in the cohort. A local B01.110 never exempts the document.
    Returns [{"f110", "doc", "anchors", "pair" | None, "why", "trace"}] in deterministic order."""
    ctx = lineage_index(store, at).context(frame)
    heads = ctx.observations()
    out = []
    for f110 in [f for f in inputs if (frame[f].statement, frame[f].row_code) == ("B01", "110")]:
        j = frame[f110]
        for d in sorted({frame[f].doc for f in closure if frame[f].statement == "B03"} - {j.doc}):
            anchors = sorted({f for f in list(inputs) + list(hyp_ids) if frame[f].statement == "B03" and frame[f].doc == d})
            pair, why, rows = None, None, []
            idents = {_xreport_identity(frame[f]) for f in anchors}
            ident = next(iter(idents)) if len(idents) == 1 else None
            if not anchors:
                why = "B03_ANCHOR_MISSING"
            elif ident is None:
                why = "B03_ANCHOR_IDENTITY_CONFLICT"
            else:
                ent, reg, scope, basis, p_start, p_end, dim, ccy = ident
                if basis != "FY" or dim != "money" or ccy is None:
                    why = "B03_ANCHOR_NOT_FY_MONEY"
                elif not ((j.basis, j.dim, j.p_start, j.p_end) == ("INSTANT", "money", p_end, p_end)
                          and (j.entity, j.regime, j.scope, j.currency) == (ent, reg, scope, ccy)):
                    why = "B03_ANCHOR_INCOMPATIBLE_WITH_SELECTED_CASH"
            if why is None:
                rows = sorted((h for h in heads if (h.statement, h.row_code) == ("B03", "70") and h.doc == d
                               and _xreport_identity(h) == ident), key=lambda h: h.fid)
                if not rows:
                    why = "NO_B03_70_IN_DOCUMENT"
                elif len(rows) > 1:
                    why = "MULTIPLE_B03_70_HEADS_FOR_ANCHOR_IDENTITY"
            if why is None:
                b70 = rows[0]
                cohort, cwhy = store.docmeta.cohort(d, at)
                if cohort is None:
                    why = cwhy
                else:
                    k = j.econ_key()
                    r = resolve_observations(ctx.observations(lambda o: o.econ_key() == k),
                                             backed=lambda o: store.backed(o.doc, o.authority, at), target_of=ctx.target_of)
                    if r["status"] != "RESOLVED":
                        why = f"EFFECTIVE_B01_110_{r['status']}"
                    elif r["head"].fid != f110:
                        why = "EFFECTIVE_B01_110_IS_NOT_SELECTED_CASH"
                    elif r["head"].doc not in cohort:
                        why = "EFFECTIVE_B01_110_OUTSIDE_COHORT"
                    elif not _xreport_compatible(b70, j):
                        why = "PAIR_NOT_XREPORT_COMPATIBLE"
                    else:
                        pair, why = (b70.fid, f110), cwhy
            if pair is not None:
                trace = f"XREPORT_OBLIGATION_LINKED:{d[:12]}:{pair[0][:12]}->{f110[:12]}:{why}"
            else:
                trace = f"XREPORT_OBLIGATION_UNKNOWN:{d[:12]}:{f110[:12]}:{why}"
            out.append({"f110": f110, "doc": d, "anchors": anchors, "pair": pair, "why": why, "trace": trace})
    return out


def _xreport_merge_links(links, trace, obligations):
    """ADR-0046 §2.1: the historical (no-roster) pairs and trace are kept as they are, in their order;
    the pairs established for obligations are appended once each (full ordered ids, sorted), then
    their trace entries in obligation order."""
    seen = set(links)
    added = sorted({o["pair"] for o in obligations if o["pair"] is not None} - seen)
    return list(links) + added, list(trace) + [o["trace"] for o in obligations]


def derive_inputs(frame, store, decision_at, fy, entity, scope):
    cfo, f1 = _lookup(frame, ("B03", "20", "FY"), fy, decision_at, store, entity, scope, "VND", dim="money")
    cfi, f2 = _lookup(frame, ("B03", "30", "FY"), fy, decision_at, store, entity, scope, "VND", dim="money")
    cash, f3 = _lookup(frame, ("B01", "110", "INSTANT"), (fy[1], fy[1]), decision_at, store, entity, scope, "VND", dim="money")
    shares, f4 = _lookup(frame, ("NOTE_SHARES", "SHARES_OUT", "INSTANT"), (fy[1], fy[1]), decision_at, store, entity, scope, "NONE", dim="shares")
    return {"fcff_proxy": {"formula": "B03.20 + B03.30 (CFO + CFI; proxy, not normalized FCFF)", "inputs": [f1, f2], "value": cfo + cfi},
            "net_debt": {"formula": "0 - B01.110 (no interest-bearing debt in synthetic issuer)", "inputs": [f3], "value": -cash},
            "shares": {"formula": "NOTE.SHARES_OUT", "inputs": [f4], "value": shares}}


# ------------------------------------------------------------------ G2 (ADR-0069): đọc bộ chứng từ của lịch phải thu
SCHEDULE_ROLE = "RECEIVABLE_SCHEDULE"
ONE_LINE_ITEM = (("LINE_ITEM",), ["LINE_ITEM"])
GROUPS = ("opening_ar", "borrowing", "free_cash", "dated_flows")
ENVELOPE_TEXTS = ("id", "entity", "scope", "currency", "history_id", "branch_id", "decision_id", "hypothesis_id", "known_at",
                  "anchor_id", "status")
PAYLOAD_KEYS = {"terms": {"amount", "old_due", "effective_due", "year1_count", "later_count"},
                "opening_ar": {"amount"},
                "borrowing": {"opening", "closing", "through", "complete", "events"},
                "free_cash": {"b01_id", "b03_id", "restricted", "available", "through", "complete", "events"},
                "dated_flows": {"through", "complete", "events"},
                "refutation": {"key", "value"}}
EVENT_KEYS = {"borrowing": {"id", "at", "loan_id", "drawn", "repaid", "balance", "due_at"}, "free_cash": {"id", "at", "amount"},
              "dated_flows": {"id", "due", "amount", "kind"}}
# Mã chặn cổng dữ liệu Q06; các mã chứng từ còn lại là phủ quyết kinh tế trên số liệu đọc đúng (03_protocol §5).
Q06_BLOCKING = {"SCHEDULE_MISSING", "CERTIFICATE_MISSING", "EVIDENCE_INVALID", "EVIDENCE_LINK", "DEBT_MISMATCH", "CASH_LINK",
                "CASH_BRIDGE", "BRIDGE_WINDOW", "FLOW_COVERAGE", "FLOW_SOURCE", "FRAME_DIVERGENCE", "Q06_BLOCKED"}
LOCAL_TIME = timezone(timedelta(hours=7))       # Asia/Ho_Chi_Minh, không đổi giờ mùa


class ScheduleRefusal(Exception):
    """Một mã lý do của nhóm R04–R19; lỗi gặp trước thắng."""


def _refuse(bad, code):
    if bad:
        raise ScheduleRefusal(code)


def _sealed(envelope):
    """Thân của một phong bì đúng khuôn và đúng dấu; sai ⇒ None. Chưa đọc trường nghiệp vụ nào của payload."""
    body = envelope.get("body") if type(envelope) is dict and set(envelope) == {"body", "sha256"} else None
    if (type(body) is not dict or set(body) != {*ENVELOPE_TEXTS, "fy", "payload"} or type(body["payload"]) is not dict
            or not all(type(body[k]) is str and body[k] for k in ENVELOPE_TEXTS) or type(body["fy"]) is not list
            or len(body["fy"]) != 2 or not all(type(d) is str for d in body["fy"])):
        return None
    return body if sha(body) == envelope["sha256"] else None


def _instant_ok(value):
    try:
        return ts(value) is not None
    except ValueError:
        return False


def _not_after(moment, at):
    return _instant_ok(moment) and ts(moment) <= ts(at)


class Coverage:
    """P10: sổ Q06, không phải bản chuyển, quyết định bản nào hiện hành.

    Sổ chỉ giữ dấu, cỡ, ràng buộc, giờ ghi và vị trí của mỗi chứng từ. Thân đến từ bản chuyển, nên mọi dòng chứng từ trong tiền tố
    phải có đúng thân. Dòng không có thân có thể là bản rút, bản thay hay một cách đọc bị bỏ: thiếu phủ, không đoán. Bản hiện hành
    là bản đạt D9 ở vị trí sau cùng; bản hỏng không thay, không rút được bản đạt đứng trước, nhưng cũng không được bỏ qua."""

    def __init__(self, evidence, schedule, store, hypothesis, entity, scope, fy, at):
        self.store, self.hypothesis, self.at, self.profile = store, hypothesis, at, schedule["profile"]
        role, readings, others = (evidence.get(k) for k in (SCHEDULE_ROLE, "readings", "other_bodies"))
        role, key = role if type(role) is dict else {}, self.profile["refutation"]["key"]
        # P10.c–d: chỉ năm vai, khóa bác và các cách đọc. Đủ byte để kiểm sổ không đồng
        # nghĩa với được miễn lỗi của phong bì giao đúng vị trí (nhất là khóa bác).
        slots = [(name, role.get(name)) for name in ("terms", *GROUPS)]
        slots.append((key, evidence.get("refutation_fact")))
        if type(readings) is list:
            slots.extend((r.get("id"), r.get("terms")) for r in readings if type(r) is dict)
        given = [_sealed(e) for _, e in slots]
        spare = [_sealed(e) for e in ([] if "other_bodies" not in evidence else others if type(others) is list else [None])]
        bodies = {sha(b): b for b in (*given, *spare) if b}
        handed = {sha(b) for (name, _), b in zip(slots, given) if b and b["id"] == name}
        ids = [r["decision_id"] for r in self.profile["decisions"]]
        order = ids.index(schedule["decision_id"])
        mine = {"decision_id": ids[order], **{k: self.profile[k] for k in ("history_id", "branch_id")}}
        self.expected = {"entity": entity, "scope": scope, "currency": "VND", "fy": list(fy), **mine,
                         "hypothesis_id": self.profile["hypothesis_id"]}
        self.known = store.artifact_registry._known(at)
        rows = [(r["seq"], r["known_at"], r["entry"]["sha256"], r["entry"]["binding"], r["entry"]["size"])
                for r in self.known if r["entry"]["binding"] is not None
                and r["entry"]["binding"].method == "INDEPENDENT_REEXTRACT" and r["entry"]["binding"].dimensions in ONE_LINE_ITEM]
        seen = {digest for _, _, digest, _, _ in rows}
        self.gap = any(b is None or sha(b) not in seen for b in spare)
        self.current, self.unknown = {}, -1                      # id → (vị trí, dấu, thân); vị trí dòng thiếu thân sau cùng
        # P10.d: chỉ tạm miễn cho một G hỏng được giao trực tiếp. Một ứng viên
        # sau nó làm mất ngoại lệ, ngay cả khi ứng viên sau có liên kết tốt.
        single_bad_claim = False
        direct = _sealed(evidence.get("refutation_fact"))
        missing = []
        for seq, known_at, digest, bound, size in rows:
            body = bodies.get(digest)
            if body is None or len(canonical(body)) != size:
                missing.append((seq, known_at, digest, size))
            elif all(body[k] == v for k, v in mine.items()):
                name = body["id"]
                if name == key and single_bad_claim:
                    self.gap = True
                if self.linked(body, name, [bound]) and (name != key or body["status"] != "LIVE" or self._claim(body) is not None):
                    self.current[name] = (seq, digest, body)
                elif name in self.current or digest not in handed:
                    self.gap = True
                elif name == key:
                    if direct is None or digest != sha(direct):
                        self.gap = True
                    single_bad_claim = True
        # P10.b: xét sau cả tiền tố. Chỉ dùng terms giao đúng vai và trùng bản
        # LIVE hiện hành, đã kiểm cả cỡ, liên kết và giờ biết trên chính dòng sổ.
        terms = _sealed(role.get("terms"))
        if terms is None or "terms" not in self.current or self.replaced("terms", terms) or terms["status"] != "LIVE":
            terms = None
        for seq, known_at, digest, size in missing:
            if not (order and digest == self._earlier(terms, ids[order - 1], known_at, size)):       # có EVENT dẫn tới cũng không miễn
                self.gap, self.unknown = True, seq

    @staticmethod
    def _earlier(terms, decision_id, known_at, size):
        """03 §1.4: dấu của bản `terms` kỳ trước, tức chính bản đang giao với lịch chưa dời và mốc của quyết định trước."""
        if terms is None:
            return None
        try:
            _payload(terms["payload"], "terms")
        except ScheduleRefusal:
            return None
        previous = {**terms, "decision_id": decision_id, "known_at": known_at,
                    "payload": {**terms["payload"], "effective_due": terms["payload"]["old_due"]}}
        return sha(previous) if len(canonical(previous)) == size else None

    @staticmethod
    def _claim(body):
        """Số của phép bác; None khi phần nghiệp vụ không đọc được đúng khóa và đúng số."""
        try:
            claim = _payload(body["payload"], "refutation")
            return _amount(claim["value"], signed=True) if claim["key"] == body["id"] else None
        except ScheduleRefusal:
            return None

    def linked(self, body, name, bounds):
        """D9: liên kết và giờ biết của thân, cùng ràng buộc của chính các dòng mang thân ấy (`bounds`), không tra theo dấu."""
        store, at, anchor = self.store, self.at, self.store.versions.get(body["anchor_id"])
        if (not _not_after(body["known_at"], at) or body["id"] != name or any(body[k] != v for k, v in self.expected.items())
                or self.hypothesis.id != self.profile["hypothesis_id"] or anchor is None
                or (anchor.entity, anchor.scope, anchor.quantity.unit.currency, anchor.period.end)
                != (body["entity"], body["scope"], "VND", body["fy"][1])):
            return False
        try:
            current = store.as_known_at(anchor.key, at)
        except AmbiguousFact:
            return False
        if current is None or current.version_id != body["anchor_id"]:
            return False
        want = (body["anchor_id"], sha(asdict(anchor.locator)), "INDEPENDENT_REEXTRACT", "PASS")
        for b in bounds:
            if b is not None and (b.fact_version_id, b.locator_sha256, b.method, b.outcome) == want and b.dimensions in ONE_LINE_ITEM:
                verifier = store.trust.get(b.verifier_id, as_of=at)
                if verifier is not None and b.method in verifier.methods and not store.trust.revoked(b.verifier_id, as_of=at):
                    return True
        return False

    def replaced(self, name, body):
        """Sổ có bản hiện hành của id này mà không phải `body`."""
        return name in self.current and self.current[name][1] != sha(body)

    def refuted(self):
        """Phép bác từ bản hiện hành của khóa bác, dù thân nằm ở đâu; không dùng khi còn dòng thiếu thân đứng sau nó."""
        seq, _, body = self.current.get(self.profile["refutation"]["key"], (-1, None, None))
        return seq > self.unknown and body["status"] == "LIVE" and self._claim(body) < 0

    def unread(self, wanted):
        """Còn cách đọc LIVE nào của kỳ này nằm trong sổ mà không có trong danh sách phải xét."""
        return any(name not in {"terms", *GROUPS, self.profile["refutation"]["key"], *wanted} and body["status"] == "LIVE"
                   for name, (_, _, body) in self.current.items())


def _envelope(envelope, name, coverage):
    """D9: cấu trúc, byte, dấu, trạng thái và bản hiện hành trước; liên kết và giờ biết sau."""
    body = _sealed(envelope)
    _refuse(body is None or body["status"] != "LIVE" or coverage.replaced(name, body) or not _instant_ok(body["known_at"]), "EVIDENCE_INVALID")
    bounds = [r["entry"]["binding"] for r in coverage.known if r["entry"]["sha256"] == envelope["sha256"]]
    _refuse(not bounds and _not_after(body["known_at"], coverage.at), "EVIDENCE_INVALID")
    _refuse(not coverage.linked(body, name, bounds), "EVIDENCE_LINK")
    return body["payload"]


def _amount(value, *, signed=False):
    try:
        return exact(value, "amount", minimum=None if signed else 0)
    except ValueError:
        raise ScheduleRefusal("EVIDENCE_INVALID") from None


def _payload(payload, name):
    """Tập khóa và kiểu của phần nghiệp vụ; chỉ gọi sau khi mọi phong bì đã qua liên kết."""
    rows = payload.get("events", [])
    _refuse(set(payload) != PAYLOAD_KEYS[name] or type(rows) is not list, "EVIDENCE_INVALID")
    _refuse(any(type(e) is not dict or set(e) != EVENT_KEYS[name] or type(e["id"]) is not str or not e["id"] for e in rows),
            "EVIDENCE_INVALID")
    texts = {"terms": ("old_due", "effective_due"), "free_cash": ("b01_id", "b03_id", "through"), "refutation": ("key",),
             "borrowing": ("through",), "dated_flows": ("through",)}.get(name, ())
    counts = ("year1_count", "later_count") if name == "terms" else ()
    _refuse(not all(type(payload[k]) is str for k in texts) or not all(type(payload[k]) is int for k in counts)
            or type(payload.get("complete", True)) is not bool, "EVIDENCE_INVALID")
    return payload


def _moments(rows, fy_end, at):
    """Giờ các dòng đã xảy ra: có thật, sau ngày cuối kỳ báo cáo, không sau quyết định, không lùi, mỗi dòng một mã."""
    try:
        times = [ts(e["at"]) for e in rows]
    except ValueError:
        return False
    return (all(t <= ts(at) and t.astimezone(LOCAL_TIME).date().isoformat() > fy_end for t in times) and times == sorted(times)
            and len({e["id"] for e in rows}) == len(rows))


def _reaches(through, at):
    try:
        return ts(through) == ts(at)
    except ValueError:
        return False


def _due_day(origin, years, code):
    try:
        return anniversary(origin, years)
    except ValueError:                           # quá năm 9999
        raise ScheduleRefusal(code) from None


def _day(value):
    try:
        return date.fromisoformat(value) if date.fromisoformat(value).isoformat() == value else None
    except (TypeError, ValueError):
        return None


def _check_terms(terms, hypothesis):
    """R07: khoản A đúng một lần trong năm 1, đúng số tiền mà giả thuyết đã khóa nêu. Trả A."""
    amount = _amount(terms["amount"])
    steps = {"year1_count=1", "later_count=0", "amount=" + terms["amount"]}
    _refuse(amount <= 0 or terms["year1_count"] != 1 or terms["later_count"] != 0
            or not steps <= set(hypothesis.mechanism_steps), "A_BASIS_INVALID")
    return amount


def _check_debt(borrowing, fy_end, at):
    """R12–R14, P9. Sổ chưa đủ thì chưa kết luận được gì; dương mà đối soát được là ngoài miền; còn lại là dữ liệu hỏng."""
    opening, closing = _amount(borrowing["opening"]), _amount(borrowing["closing"])
    rows = [(e, *(_amount(e[k]) for k in ("drawn", "repaid", "balance"))) for e in borrowing["events"]]
    _refuse(not borrowing["complete"], "DEBT_MISMATCH")
    _refuse(opening != 0, "DEBT_OPEN")
    _refuse(any(moved or repaid or left for _, moved, repaid, left in rows), "DEBT_ACTIVITY")
    loans = {}
    for e, drawn, repaid, left in rows:
        _refuse(type(e["loan_id"]) is not str or not e["loan_id"], "DEBT_MISMATCH")
        loans[e["loan_id"]] = loans.get(e["loan_id"], 0) + drawn - repaid
        _refuse(loans[e["loan_id"]] != left or (e["due_at"] is not None and not _instant_ok(e["due_at"])), "DEBT_MISMATCH")
    _refuse(closing != opening + sum(drawn - repaid for _, drawn, repaid, _ in rows) or closing != 0
            or not _reaches(borrowing["through"], at) or not _moments(borrowing["events"], fy_end, at), "DEBT_MISMATCH")


def _check_cash(free_cash, frame, store, fy, entity, scope, at):
    """R15–R17: tiền cuối kỳ khớp giữa hai báo cáo, rồi cầu nối tới đúng giờ quyết định. Trả tiền tự do C₁."""
    try:
        b01, b01_id = _lookup(frame, ("B01", "110", "INSTANT"), (fy[1], fy[1]), at, store, entity, scope, "VND", dim="money")
        b03, b03_id = _lookup(frame, ("B03", "70", "FY"), fy, at, store, entity, scope, "VND", dim="money")
    except (LookupError, AmbiguousFact):
        raise ScheduleRefusal("CASH_LINK") from None
    _refuse(b01 != b03 or b01 < 0 or (free_cash["b01_id"], free_cash["b03_id"]) != (b01_id, b03_id), "CASH_LINK")
    restricted, available = _amount(free_cash["restricted"]), _amount(free_cash["available"], signed=True)
    moved = sum(_amount(e["amount"], signed=True) for e in free_cash["events"])
    _refuse(restricted > Fraction(b01) or available != Fraction(b01) - restricted + moved or not free_cash["complete"], "CASH_BRIDGE")
    _refuse(not _reaches(free_cash["through"], at) or not _moments(free_cash["events"], fy[1], at), "BRIDGE_WINDOW")


def _check_flows(flows, bridged, last_day):
    """R18–R19: danh sách khoản đã biết còn phải thu chi phủ tới hết kỳ xa nhất, có ngày, không lặp, không vay góp dự kiến."""
    through, ids = _day(flows["through"]), [e["id"] for e in flows["events"]]
    _refuse(through is None or through < last_day or not flows["complete"] or any(_day(e["due"]) is None for e in flows["events"])
            or len(set(ids)) != len(ids) or bool(set(ids) & bridged), "FLOW_COVERAGE")
    for e in flows["events"]:
        _amount(e["amount"], signed=True)
    _refuse(any(e["kind"] != "OPERATING" for e in flows["events"]), "FLOW_SOURCE")


def read_schedule(schedule, frame, store, hypothesis, entity, scope, fy, at) -> dict:
    """R04–R20: {error, refuted, readings, missing_readings, terms, free_cash, flows}. Lỗi chứng từ không bao giờ che phép bác G
    và không che trần độc lập: nơi gọi vẫn đánh giá thẻ với `error`."""
    profile, evidence = schedule["profile"], schedule["evidence"] if type(schedule["evidence"]) is dict else {}
    coverage = Coverage(evidence, schedule, store, hypothesis, entity, scope, fy, at)
    # mất chứng cứ bác không tự thành bác, cũng không thành lỗi của bộ lịch
    out = {"error": None, "refuted": coverage.refuted(), "readings": [], "missing_readings": False, "terms": None, "free_cash": None,
           "flows": None, "origin": None}
    try:
        role = evidence.get(SCHEDULE_ROLE)
        _refuse(type(role) is not dict or not role, "SCHEDULE_MISSING")
        listed = evidence.get("group_ids")
        _refuse(type(listed) is not list or not all(type(g) is str for g in listed) or sorted(listed) != sorted(GROUPS),
                "CERTIFICATE_MISSING")
        names = ("terms", *GROUPS)
        opened = {name: _envelope(role.get(name), name, coverage) for name in names}
        terms, opening_ar, borrowing, free_cash, flows = (_payload(opened[name], name) for name in names)
        origin = ts(profile["decisions"][1]["at"]).astimezone(LOCAL_TIME).date()
        dues = [_due_day(origin, k, "DUE_INVALID").isoformat() for k in (1, 2)]
        amount = _check_terms(terms, hypothesis)
        _refuse(_amount(opening_ar["amount"]) < amount, "AR_INSUFFICIENT")
        _refuse(terms["old_due"] != dues[0] or terms["effective_due"] not in dues, "DUE_INVALID")
        years = horizons(profile["valuation_scenarios"])
        _refuse(years is None, "HORIZON_INVALID")
        _check_debt(borrowing, fy[1], at)
        _check_cash(free_cash, frame, store, fy, entity, scope, at)
        _check_flows(flows, {e["id"] for e in free_cash["events"]}, _due_day(origin, max(years), "HORIZON_INVALID"))
    except ScheduleRefusal as refusal:
        return {**out, "error": str(refusal)}
    out.update(terms=terms, free_cash=free_cash["available"], origin=origin.isoformat(),
               flows=[{"due": e["due"], "amount": e["amount"]} for e in flows["events"]])
    # R37: mọi cách đọc đã đăng ký phải có đúng một phong bì dùng được; thiếu một cách là thiếu phủ, không phải bỏ qua.
    wanted, given = evidence.get("reading_ids"), evidence.get("readings")
    try:
        _refuse(type(wanted) is not list or type(given) is not list or not all(type(i) is str for i in wanted)
                or not all(type(r) is dict and set(r) == {"id", "terms"} and type(r["id"]) is str for r in given)
                or sorted(r["id"] for r in given) != sorted(wanted) or len(set(wanted)) != len(wanted)
                or coverage.gap or coverage.unread(wanted), "Q06_BLOCKED")
        for reading in given:
            other = _payload(_envelope(reading["terms"], reading["id"], coverage), "terms")
            _check_terms(other, hypothesis)
            _refuse(other["amount"] != terms["amount"] or other["old_due"] != dues[0] or other["effective_due"] not in dues,
                    "DUE_INVALID")
            out["readings"].append((reading["id"], other))
    except ScheduleRefusal:
        out.update(readings=[], missing_readings=True)
    return out


def build_case(template, entity, derived, market, decision_at, valid_until, fy, scope, src_sha, avail_fin):
    case = copy.deepcopy(template)
    case.update(case_id=f"SYNTH_Q07_{entity[6:]}", ticker=entity, as_of=decision_at, valid_until=valid_until,
                market_period=market.period, scope=SCOPE_MAP[scope],
                financial_periods={"base_fcff": fy[1], "net_debt": fy[1], "shares": fy[1]})

    def fact(fid, ent, metric, start, end, basis, unit, ccy, value, avail, fscope=None):
        return {"fact_id": fid, "entity": ent, "metric": metric, "period_start": start, "period_end": end,
                "period_basis": basis, "scope": fscope or SCOPE_MAP[scope], "unit": unit, "currency": ccy,
                "value": value, "available_at": avail, "source_id": "SYNTHETIC_Q06_PROJECTION",
                "source_sha256": src_sha, "source_locator": f"synthetic:q06:{fid}", "review_status": "SYNTHETIC"}
    p = "SYNTH_PORTFOLIO"
    case["facts"] = [
        fact("fcff", entity, "normalized_fcff", fy[0], fy[1], "ANNUAL_NORMALIZED", "currency", "VND", float(derived["fcff_proxy"]["value"]), avail_fin),
        fact("debt", entity, "net_debt", fy[1], fy[1], "INSTANT", "currency", "VND", float(derived["net_debt"]["value"]), avail_fin),
        fact("shares", entity, "diluted_shares", fy[1], fy[1], "INSTANT", "shares", "NONE", float(derived["shares"]["value"]), avail_fin),
        fact("price", entity, "last_price", market.period, market.period, "INSTANT", "currency_per_share", "VND", market.price, market.available_at),
        fact("adv", entity, "average_daily_traded_value", market.period, market.period, "TRAILING_AVERAGE", "currency", "VND", market.adv, market.available_at),
        fact("nav", p, "portfolio_nav", market.period, market.period, "INSTANT", "currency", "VND", market.nav, market.available_at, p),
        fact("available_cash", p, "available_cash", market.period, market.period, "INSTANT", "currency", "VND", market.cash, market.available_at, p),
        fact("current_quantity", entity, "position_quantity", market.period, market.period, "INSTANT", "shares", "NONE", market.quantity, market.available_at, p),
        fact("sector_exposure_value", "SYNTH_SECTOR", "sector_exposure_value", market.period, market.period, "INSTANT", "currency", "VND", market.sector_value, market.available_at, p),
        fact("market_tradable", entity, "market_tradable", market.period, market.period, "INSTANT", "flag", "NONE", market.tradable, market.available_at),
    ]
    return case


def build_schedule_case(template, entity, derived, market, source, view, decision_at, valid_until, fy, scope, src_sha, avail_fin):
    """Cùng khung hồ sơ thẻ với đường cũ; mọi trị số thay bằng chữ số gốc (D11). Thiếu số liệu năm thì ba dữ kiện
    doanh nghiệp vắng mặt: thẻ mất cơ sở giá trị nhưng vẫn tính được trần độc lập."""
    blank = {k: {"value": 0} for k in ("fcff_proxy", "net_debt", "shares")}
    case = build_case(template, entity, derived or blank, market, decision_at, valid_until, fy, scope, src_sha, avail_fin)
    texts = {"price": source["price"], "adv": source["adv"], "nav": source["nav"], "available_cash": source["cash"],
             "current_quantity": source["quantity"], "sector_exposure_value": source["sector_value"],
             "market_tradable": source["tradable"]}
    if derived:
        texts.update({fact: format(Decimal(derived[name]["value"]), "f")
                      for fact, name in (("fcff", "fcff_proxy"), ("debt", "net_debt"), ("shares", "shares"))})
    case["facts"] = [{**row, "value": texts[row["fact_id"]]} for row in case["facts"] if row["fact_id"] in texts]
    case["receivable_schedule"] = view
    return case


def chain_of(entries):
    chain = "0" * 64
    for e in entries:
        chain = hashlib.sha256((chain + e).encode()).hexdigest()
    return chain


class DecisionLog:
    def __init__(self):
        self.entries, self.chain = [], "0" * 64

    def append(self, record):
        self.chain = hashlib.sha256((self.chain + record["lock_sha256"]).encode()).hexdigest()
        self.entries.append(record["lock_sha256"])

    def export_pin(self):
        return {"count": len(self.entries), "chain": self.chain, "note": "hash is not a timestamp"}

    def retained_status(self, lock_sha256, pin=None):
        """R3: is `lock_sha256` in this retained log, is the log internally consistent, and (if an
        independently held pin is given) is the log an extension of the pinned prefix with the lock
        inside that prefix? Not a trust root and not a clock: it only binds to retention."""
        if chain_of(self.entries) != self.chain:
            return "RETAINED_LOG_INCONSISTENT"
        entries = self.entries
        if pin is not None:
            n = pin.get("count")
            if not isinstance(n, int) or n > len(self.entries) or chain_of(self.entries[:n]) != pin.get("chain"):
                return "RETAINED_PIN_MISMATCH"
            entries = self.entries[:n]
        return "VERIFIED" if lock_sha256 in entries else "LOCK_NOT_IN_RETAINED_LOG"


def signature(card, spec: RobustnessSpec):
    if card is None:
        return None
    val = card.get("valuation") or {}
    vr, gap = val.get("value_range"), val.get("valuation_gap_after_cost")
    return {"action": card["action"], "risk_gate": card["risk_gate"],
            "eligible_quantity": card["simulated_daily_eligible_quantity"], "valid_until": card["valid_until"],
            "value_range": None if vr is None else [Decimal(str(x)) for x in vr],
            "gap_after_cost": None if gap is None else Decimal(str(gap))}


def qualifies(sig) -> bool:
    """The SAME qualification test for the base reading and every alternative (G3)."""
    return sig is not None and sig["risk_gate"] == "PASS"


def robust(base, alt, spec: RobustnessSpec) -> bool:
    if base is None or alt is None or qualifies(base) != qualifies(alt):
        return False
    for f in ("action", "risk_gate", "valid_until"):
        if base[f] != alt[f]:
            return False
    if abs(base["eligible_quantity"] - alt["eligible_quantity"]) > spec.quantity_abs_tol:
        return False
    tol, pairs = Decimal(spec.value_rel_tol), []
    for f in ("value_range", "gap_after_cost"):
        if (base[f] is None) != (alt[f] is None):
            return False
        if base[f] is not None:
            pairs += list(zip(base[f], alt[f])) if isinstance(base[f], list) else [(base[f], alt[f])]
    return all(abs(a - b) <= tol * abs(a) for a, b in pairs)


class ScheduleRun:
    """G2: một lần quyết định của đường lịch trên MỘT kho đã cắt. Giữ các khung đã tính để ghi kiểm toán."""

    def __init__(self, desk, frame, args, hypothesis, schedule):
        self.desk, self.frame, self.args, self.schedule = desk, frame, args, schedule
        self.row = next(r for r in schedule["profile"]["decisions"] if r["decision_id"] == schedule["decision_id"])
        self.read = read_schedule(schedule, frame, desk.store, hypothesis, args["entity"], args["scope"], args["fy"],
                                  args["decision_at"])
        self.readings = [("main", self.read["terms"]), *self.read["readings"]]
        self.error, self.uncovered, self.diverged = self.read["error"], self.read["missing_readings"], False
        self.frames, self.lookup_error = [], None
        try:
            self.inputs = self._inputs(frame)
        except (LookupError, AmbiguousFact) as exc:
            self.inputs, self.lookup_error = (None, [], args["market"].available_at), str(exc)

    def _inputs(self, frame):
        a, store = self.args, self.desk.store
        derived = derive_inputs(frame, store, a["decision_at"], a["fy"], a["entity"], a["scope"])
        ids = sorted(f for d in derived.values() for f in d["inputs"])
        return derived, ids, max(store.versions[f].times.available_at for f in ids)

    def _evaluate(self, inputs, name, terms, error):
        """Một thẻ trên một khung số liệu và một cách đọc ngày. Trả (thẻ, hồ sơ thẻ, phần đánh giá của đường lịch)."""
        desk, a, (derived, ids, available) = self.desk, self.args, inputs
        view = {"frame": name, "error": error or (None if derived else "Q06_BLOCKED"), "refuted": self.read["refuted"],
                "deadline": self.row["deadlines"][0], "intent_expires_at": self.row["intent_expires_at"], "terms": terms,
                "free_cash": self.read["free_cash"], "flows": self.read["flows"], "origin": self.read["origin"]}
        case = build_schedule_case(desk.template, a["entity"], derived, a["market"], self.schedule["source"], view,
                                   a["decision_at"], a["valid_until"], a["fy"], a["scope"], sha(ids), available)
        card = desk.evaluate_case(case, desk.policy, evaluated_at=a["decision_at"])
        return card, case, card.pop("receivable_schedule", None)

    @staticmethod
    def economics(card, result):
        """R37: chữ ký kinh tế đầy đủ, dung sai 0. Lưới ngược chỉ chẩn đoán nên đứng ngoài phép so."""
        frame = result["frame"]
        shown = None if frame is None else [frame["effective_due"], frame["liquidity"], {
            k: v for k, v in frame["valuation"].items() if k != "implied_expectations"}]
        return shown, result["reduction"], result["right"], [card[k] for k in (
            "action", "reasons", "risk_gate", "valid_until", "proposed_quantity", "simulated_daily_eligible_quantity")]

    def main(self):
        self.base = card, case, result = self._evaluate(self.inputs, *self.readings[0], self.error)
        if result is not None and result["frame"] is not None:
            self.frames.append(result["frame"])
            for name, terms in self.readings[1:]:
                self._compare(self.inputs, name, terms)
        return card, case, self.inputs[0]

    def _compare(self, inputs, name, terms):
        card, _, result = self._evaluate(inputs, name, terms, None)
        if result is None or result["frame"] is None:
            raise LookupError("FRAME_NOT_EVALUABLE")
        self.frames.append(result["frame"])
        same = self.economics(card, result) == self.economics(self.base[0], self.base[2])
        self.diverged |= not same
        return same

    def alternative(self, cid, frame):
        """Một cách đọc số liệu Q06 còn sống, nhân với mọi cách đọc ngày đã đăng ký."""
        if self.error is not None or self.lookup_error is not None:
            return True                          # lỗi chứng từ hoặc khung gốc đã chặn trước phép so
        inputs = self._inputs(frame)
        if not self.frames:
            # F₀ và cổ phần có thể đổi theo cách đọc. D12 của khung chính
            # không chứng minh mọi khung còn lại cũng mất cơ sở định giá.
            base = self.base[2]
            same = base is not None
            for name, terms in self.readings:
                label = cid if name == "main" else f"{cid}|{name}"
                card, _, result = self._evaluate(inputs, label, terms, None)
                if (result is None or result["frame"] is not None or base is None
                        or result["error"] != base["error"]
                        or self.economics(card, result) != self.economics(self.base[0], base)):
                    same = False
            self.uncovered |= not same
            return same
        return all([self._compare(inputs, cid if name == "main" else f"{cid}|{name}", terms) for name, terms in self.readings])

    def close(self, gate, ambiguous):
        """Chốt mã giá trị theo thứ tự cổng, ghi vào cổng Q06 nếu là mã chặn, rồi lấy thẻ cuối cùng."""
        reasons, (card, case, result) = gate["reasons"], self.base
        if self.error is None:
            if self.uncovered or len(reasons) > ambiguous:
                self.error, self.frames = "Q06_BLOCKED", []
            elif self.diverged:
                self.error = "FRAME_DIVERGENCE"
            if self.error is not None:
                card, case, result = self._evaluate(self.inputs, *self.readings[0], self.error)
        if self.error in Q06_BLOCKING:
            reasons.append(self.error)
        return card, case, result

    def finish(self, record, card, result):
        """Phép chiếu q07 mười khóa, khối kiểm toán và đường đi tiếp của MỘT quyết định."""
        row, state, result = self.row, self.schedule["state"], result or {}
        right, stop = result.get("right"), result.get("stop")
        reduction = result.get("reduction") or {"primary": None, "grounds": [], "N": None, "value_secondary": False, "V": None}
        q07 = None
        if card["action"] != "NEEDS_REVIEW":
            mandatory = right == "MANDATORY"
            q07 = {"decision_id": row["decision_id"], "price_ref": row["price_ref"], "intent_expires_at": row["intent_expires_at"],
                   "buy": card["proposed_quantity"] if right == "BUY" else None,
                   "cap": reduction["grounds"][0]["cap"] if mandatory else None, "by": row["deadlines"][0] if mandatory else None,
                   "authorized_reduce_qty": reduction["N"] if mandatory else None,
                   "limit_price": state["market"]["mark_price"] if right else None,
                   "voluntary_sell_qty": reduction["V"], "info": dict(row["info"])}
        route = "Q12" if stop is None and q07 is not None and (record["qualified"] or right == "MANDATORY") else "STOP"
        audit = {"reason": result.get("reason") or card["reasons"][0], "decision_id": row["decision_id"],
                 "balances": {**state["balances"], "sector_value": self.schedule["source"]["sector_value"]},
                 "buy_bounds": result.get("buy_bounds"), "daily_cap": result.get("daily_cap"), "frames": self.frames,
                 "reduction": reduction, "execution_available": card["execution_available"],
                 "actual_executable_quantity": card["daily_executable_quantity"],
                 "real_case_authorized": card["market_evidence"]["real_case_authorized"],
                 "live_order_authorized": card["live_order_authorized"],
                 "decision_cut": record["decision_cut"], "module_pins": record["module_pins"]}
        record.update(audit=audit, q07=q07, route=route)


class PaperDesk:
    def __init__(self, evaluate_case, policy, template, store: FactStore, enabled: frozenset, *,
                 docmeta=None, robustness: RobustnessSpec = RobustnessSpec(), policy_pin=None,
                 code_pins=None, record_log: DecisionLog | None = None):
        self.evaluate_case, self.policy, self.template = evaluate_case, policy, template
        self.store, self.enabled = store, enabled
        for m in docmeta or ():      # caller-supplied index: logged UNDATED (known only once bounded)
            store.docmeta.add(m)
        self.robustness, self.policy_pin, self.code_pins = robustness, policy_pin, code_pins or {}
        self.record_log = record_log if record_log is not None else DecisionLog()

    def _at_cut(self, snapshot, profile):
        """Cùng bàn, đọc trên kho đã cắt; quy tắc và kịch bản lấy từ hồ sơ đã khóa, không từ mẫu của người gọi."""
        template = {**self.template, "rules": profile["policy"], "valuation_scenarios": profile["valuation_scenarios"]}
        return PaperDesk(self.evaluate_case, self.policy, template, snapshot, self.enabled, robustness=self.robustness,
                         policy_pin=self.policy_pin, code_pins=self.code_pins)

    def frame(self, at: str):
        return {v.version_id: interp_from(v.version_id, v) for v in self.store.known_observations(at)}

    def _card(self, frame, entity, market, decision_at, valid_until, fy, scope):
        derived = derive_inputs(frame, self.store, decision_at, fy, entity, scope)
        ids = sorted(f for d in derived.values() for f in d["inputs"])
        avail = max(self.store.versions[f].times.available_at for f in ids)
        case = build_case(self.template, entity, derived, market, decision_at, valid_until, fy, scope, sha(ids), avail)
        return self.evaluate_case(case, self.policy, evaluated_at=decision_at), case, derived

    def _closure(self, frame, ids):
        groups = {(frame[f].doc, frame[f].statement, frame[f].p_end) for f in ids if f in frame}
        return sorted({i.fid for i in frame.values() if (i.doc, i.statement, i.p_end) in groups} | set(ids))

    def _outcome_terms(self, card, case, market, decision_at, qualified):
        """G3: the terms a post-mortem may use are fixed HERE, from the case that was evaluated."""
        try:
            horizon = int(card["horizon_days"])
            cost = Decimal(str(case["rules"]["round_trip_cost"]))
        except (KeyError, TypeError, ValueError) as exc:
            return None, f"OUTCOME_TERMS_NOT_LOCKABLE:{type(exc).__name__}:{exc}"
        if ts(market.available_at) > ts(decision_at):
            return None, "ENTRY_PRICE_NOT_KNOWN_AT_DECISION"
        return {"horizon_end": (ts(decision_at) + timedelta(days=horizon)).isoformat(),
                "entry_price": str(market.price), "entry_price_observed_for": market.period,
                "entry_price_known_at": market.available_at, "round_trip_cost": str(cost),
                "quantity": card["simulated_daily_eligible_quantity"] if qualified else 0,
                "namespace": self.store.namespace,
                "entry_price_evidence": "SYNTHETIC_FIXTURE" if self.store.namespace == "SYNTHETIC" else "UNVERIFIED"}, None

    def decide(self, *, entity, market: Market, decision_at, valid_until, fy, scope, hypothesis, code_identity, log=True,
               schedule=None):
        """One decision record; `log=False` never writes. `schedule` (G2) is the locked receivable-schedule context:
        the decision then reads only the store rebuilt at its own recorded cut."""
        desk, cut = self, None
        if schedule is not None:
            cut, snapshot = cut_at(self.store, decision_at)
            desk = self._at_cut(snapshot, schedule["profile"])
        # 02A §2: Q06 dịch dấu thập phân, cộng và nhân các số hữu hạn trước khi
        # G2 đổi sang Fraction. Không làm tròn theo context của bên gọi, kể cả khi
        # xét khung thay thế và phát lại. Đường cũ giữ nguyên context của nó.
        with _schedule_arithmetic() if schedule is not None else nullcontext():
            record = desk._record(entity=entity, market=market, decision_at=decision_at, valid_until=valid_until, fy=fy,
                                  scope=scope, hypothesis=hypothesis, code_identity=code_identity, schedule=schedule, cut=cut)
        if log:
            self.record_log.append(record)
        return record

    def _record(self, *, entity, market, decision_at, valid_until, fy, scope, hypothesis, code_identity, schedule, cut):
        """Every veto is collected (no short-circuit) so the trace shows all independent reasons."""
        frame = self.frame(decision_at)
        reasons, notes = [], []
        gate = {"status": "PASS", "reasons": reasons, "notes": notes, "alternatives_considered": 0,
                "confuser_library": CONFUSER_LIBRARY_VERSION, "robustness_spec": asdict(self.robustness),
                "coverage": None, "hypothesis_issues": [], "cross_report": None, "evidence_refuted_alternatives": []}
        card = case = derived = None
        issues = validate_for_decision(hypothesis, self.store, decision_at, entity)
        gate["hypothesis_issues"] = issues
        reasons += ["HYPOTHESIS_DEPENDENCY:" + i for i in issues]
        run = None if schedule is None else ScheduleRun(
            self, frame, dict(entity=entity, market=market, decision_at=decision_at, valid_until=valid_until, fy=fy, scope=scope),
            hypothesis, schedule)
        ambiguous = 0
        if self.store.namespace == "REAL":
            reasons.insert(0, "REAL_CASE_PIT_ADAPTER_NOT_READY")
        elif run is not None:
            card, case, derived = run.main()
            if run.lookup_error:
                reasons.append(run.lookup_error)
        else:
            try:
                card, case, derived = self._card(frame, entity, market, decision_at, valid_until, fy, scope)
            except (LookupError, AmbiguousFact) as exc:
                reasons.append(str(exc))
        values, closure = [], []
        if derived is not None:
            inputs = sorted({f for d in derived.values() for f in d["inputs"]})
            hyp_ids = [f for f in hypothesis.supporting_fact_ids if f in frame]
            closure = self._closure(frame, inputs + hyp_ids)
            links, xtrace = cross_report_links(frame, self.store, decision_at)
            # ADR-0046 §2.1: the no-roster pairs stay; only pairs proven for an existing obligation are added
            obligations = _xreport_obligations(frame, self.store, decision_at, inputs, hyp_ids, closure)
            links, xtrace = _xreport_merge_links(links, xtrace, obligations)
            gate["cross_report"] = {"links": [[a, b] for a, b in links], "trace": xtrace}
            report = analyze(frame, self.enabled, focus=closure, docmeta=self.store.docmeta.as_of(decision_at),
                             lineage=lineage_index(self.store, decision_at), links=links)
            considered, skipped = report.get("considered"), report.get("skipped_resource_limit")
            fstat = report.get("status") or {}
            limited = sorted(f for f in closure if fstat.get(f, {}).get("UNKNOWN_RESOURCE_LIMIT"))
            gate["coverage"] = {"considered": considered, "skipped": skipped, "facts_with_unexamined_confusers": len(limited),
                                "library": report.get("library")}
            coverage_ok = False
            if considered is None or skipped is None:
                reasons.append("CONFUSER_COVERAGE_UNKNOWN")
            elif skipped or limited:
                reasons.append(f"CONFUSER_COVERAGE_INCOMPLETE:skipped={skipped}:facts={len(limited)}")
            else:
                coverage_ok = True
            bad = sorted(c for c, ids in (report.get("contradicted") or {}).items() if set(ids) & set(closure))
            if bad:
                reasons.extend("DATA_CONTRADICTED:" + b for b in bad[:5])
            # R2(a): cash-flow rows of the closure that come from another document than the B01.110
            # input must stay checkable against it (cross-report link established AND evaluable).
            # ADR-0046 §2.6: an obligation is met only by ITS pair (exact identity-matched B03.70 head,
            # exact f110), and only when that pair was evaluated (CROSS_STATEMENT enabled, ids in the
            # frame) to TRUE or FALSE; a FALSE is already a DATA_CONTRADICTED veto above.
            unknown_c = set(report.get("unknown_constraints") or [])
            for ob in obligations:
                if ob["pair"] is None:
                    reasons.append(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{ob['doc'][:12]}:{ob['why']}")
                elif "CROSS_STATEMENT" not in self.enabled or not all(f in frame for f in ob["pair"]):
                    reasons.append(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{ob['doc'][:12]}:LINK_NOT_EVALUATED")
                elif "CASH_LINK_XREPORT@{}|{}".format(*ob["pair"]) in unknown_c:
                    reasons.append(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{ob['doc'][:12]}:LINK_NOT_EVALUABLE")
            # R2(b): evidence adjudication of surviving alternatives, tainted AND untainted
            status_at = {f: self.store.status(f, at=decision_at) for f in closure if f in self.store.versions}

            def refuted(ids, dims):
                affected = [f for f in ids if f in status_at]
                return bool(affected) and all(status_at[f].get(dd, "").startswith("VERIFIED")
                                              for f in affected for dd in dims.split("+"))
            relevant = [(c, d, ids, False) for c, d, ids in report.get("survivors", []) if set(ids) & set(closure)] + \
                       [(c, d, ids, True) for c, d, ids in report.get("tainted_survivors", []) if set(ids) & set(closure)]
            refuted_cids, alts = set(), []
            for c, d, ids, tainted in relevant:
                if refuted(ids, d):
                    refuted_cids.add(c)
                    gate["evidence_refuted_alternatives"].append(c)
                    tag = "SAME_PASS_ONLY_COVERED_BY_TRUSTED_VERIFICATION" if tainted else "ALTERNATIVE_REFUTED_BY_TRUSTED_EVIDENCE"
                    notes.append(f"{tag}:{c.split(':')[0]}:{d}:{len([f for f in ids if f in status_at])}facts")
                else:
                    alts.append((c, d, ids, tainted))
            hyp_bad = []
            for f in hyp_ids:
                st_f = fstat.get(f, {})
                open_amb = {dd: [c for c in cs if c not in refuted_cids] for dd, cs in st_f.get("AMBIGUOUS", {}).items()}
                if st_f.get("CONTRADICTED") or any(open_amb.values()):
                    hyp_bad.append(f)
            if hyp_bad:
                reasons.append("HYPOTHESIS_INPUT_NOT_IDENTIFIED")
            terms, why = self._outcome_terms(card, case, market, decision_at, True) if run is None else (None, None)
            if why:
                reasons.append(why)
            if coverage_ok and not bad:
                lib = {c[0]: c[3] for c in confusers(frame)}
                base_sig = signature(card, self.robustness) if run is None else None
                if run is None:
                    values.append(base_sig["value_range"])
                flips = []
                for c, d, ids, tainted in alts:
                    gate["alternatives_considered"] += 1
                    if run is not None:
                        try:
                            same = run.alternative(c, apply(frame, lib[c]))
                        except (LookupError, AmbiguousFact, KeyError):
                            same = False
                            run.uncovered = True
                        if not same:
                            flips.append(f"{d}:{c.split(':')[0]}{'(same-pass anchor only)' if tainted else ''}")
                        continue
                    try:
                        alt_sig = signature(self._card(apply(frame, lib[c]), entity, market, decision_at, valid_until, fy, scope)[0], self.robustness)
                    except (LookupError, AmbiguousFact, KeyError):
                        alt_sig = None
                    if robust(base_sig, alt_sig, self.robustness):
                        values.append(alt_sig["value_range"])
                    else:
                        flips.append(f"{d}:{c.split(':')[0]}{'(same-pass anchor only)' if tainted else ''}")
                if flips:
                    ambiguous = len(sorted(set(flips))[:6])
                    reasons.extend("SEMANTIC_AMBIGUITY_DECISION_RELEVANT:" + f for f in sorted(set(flips))[:6])
                elif considered == 0:
                    notes.append(f"NO_APPLICABLE_CONFUSER_IN_LIBRARY:{CONFUSER_LIBRARY_VERSION}")
                else:
                    notes.append(f"ROBUST_WITHIN_CONSIDERED_CONFUSERS:{CONFUSER_LIBRARY_VERSION}:{gate['alternatives_considered']}of{considered}")
                    notes.append("ROBUSTNESS_IS_NOT_VERIFICATION")
            tokens = [self.store.status(f, at=decision_at)["VALUE_TOKEN"] for f in inputs if f in self.store.versions]
            gate["value_token"] = "VERIFIED_ALL_INPUTS" if tokens and all(t.startswith("VERIFIED") for t in tokens) else "GAP_NL09_NOT_ACCEPTED"
        assessment = stop = None
        if run is not None:
            card, case, assessment = run.close(gate, ambiguous)
            stop = (assessment or {}).get("stop")
        if reasons:
            gate["status"] = "BLOCKED"
        intent = card["action"] if card is not None and gate["status"] == "PASS" else "NEEDS_REVIEW"
        qualified = gate["status"] == "PASS" and card is not None and card["risk_gate"] == "PASS" and stop is None
        outcome_spec = None
        if card is not None and (run is None or "horizon_days" in card):
            try:
                outcome_spec, _ = self._outcome_terms(card, case, market, decision_at, qualified)
            except ArithmeticError:
                if run is None:
                    raise
        if run is not None and outcome_spec is not None:
            outcome_spec["entry_price"] = schedule["source"]["price"]
        if run is not None and "valuation" in card:
            values = [card["valuation"]["value_range"]]
        flat = [x for vr in values if vr for x in vr]
        order = None if run is None else exact_order       # đường lịch ghi phân số dạng chữ
        record = {
            "schema": "Q07_PAPER_DECISION_v3", "decided_at": decision_at, "entity": entity,
            "decision_context": {"entity": entity, "market": asdict(market), "decision_at": decision_at,
                                 "valid_until": valid_until, "fy": list(fy), "scope": scope, "code_identity": code_identity},
            "running_code_pins": running_code_pins(), "evaluator_pin": evaluator_pin(self.evaluate_case),
            "hypothesis_id": hypothesis.id, "hypothesis_payload_sha256": sha(asdict(hypothesis)),
            "fact_version_ids": closure, "store_chain_head_at_lock": self.store.head_at(decision_at),
            "registry_snapshot_at_lock": self.store.registry_snapshot(decision_at),
            "policy_pin": self.policy_pin, "code_pins": self.code_pins, "code_identity": code_identity,
            "case_sha256": None if case is None else sha(case), "card": card, "q06_gate": gate,
            "outcome_spec": outcome_spec,
            "display": {"value_range_conditional": [str(min(flat, key=order)), str(max(flat, key=order))] if flat else None,
                        "point_estimate_certain": False,
                        "basis": "conditional on scenarios and on the considered readings only"},
            "intent": intent, "qualified": qualified,
            "vetoes": [v for v, hit in (("DATA_QUALITY", gate["status"] != "PASS"),
                                        ("RISK", card is not None and card["risk_gate"] != "PASS"),
                                        ("POLICY_PAPER_ONLY", True)) if hit],
            "authority": {"mode": "paper", "execution_available": False, "live_order_authorized": False},
            "eligible_quantity": card["simulated_daily_eligible_quantity"] if qualified else 0,
        }
        if run is not None:
            record.update(schema=record["schema"] + RS1, decision_cut=cut, module_pins=module_pins(), schedule_context=schedule)
            gate["robustness_spec"]["fields"] = list(gate["robustness_spec"]["fields"])     # đọc lại từ JSON vẫn đúng từng kiểu
            run.finish(record, card, assessment)
        record["lock_sha256"] = sha(record)
        return record

    def verify_lock(self, record, **kwargs) -> bool:
        """v2 API kept: content hash + replay with CALLER-supplied kwargs (see replay_from_record)."""
        body = {k: v for k, v in record.items() if k != "lock_sha256"}
        if sha(body) != record.get("lock_sha256"):
            return False
        return self.decide(**kwargs, log=False) == record

    def replay_from_record(self, record, hypothesis):
        """R3: replay from the context LOCKED IN THE RECORD (not from caller kwargs) with the
        running code and evaluator that the record pins. Returns (status, detail):
        VERIFIED | MISMATCH | ERROR | INCONCLUSIVE.
        G2: a schedule record is also bound to every decision module, to its own recorded cut and to the
        certified state it locked; the state source is never called again."""
        ctx = record.get("decision_context")
        if not isinstance(ctx, dict):
            return "INCONCLUSIVE", "NO_LOCKED_DECISION_CONTEXT"
        if record.get("running_code_pins") != running_code_pins():
            return "INCONCLUSIVE", "RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS"
        if record.get("evaluator_pin") != evaluator_pin(self.evaluate_case):
            return "INCONCLUSIVE", "EVALUATOR_DIFFERS_FROM_LOCKED_PIN"
        desk, extra = self, {}
        if is_schedule_record(record):
            if record.get("module_pins") != module_pins():
                return "INCONCLUSIVE", "MODULE_PINS_MISMATCH"
            if sha({k: v for k, v in record.items() if k != "lock_sha256"}) != record.get("lock_sha256"):
                return "MISMATCH", ["lock_sha256"]
            snapshot, why = decision_snapshot(record, self.store)
            if why:
                return "INCONCLUSIVE", why
            desk = PaperDesk(self.evaluate_case, self.policy, self.template, snapshot, self.enabled,
                             robustness=self.robustness, policy_pin=self.policy_pin, code_pins=self.code_pins)
            extra = {"schedule": record.get("schedule_context")}
        try:
            kw = dict(entity=ctx["entity"], market=Market(**ctx["market"]), decision_at=ctx["decision_at"],
                      valid_until=ctx["valid_until"], fy=tuple(ctx["fy"]), scope=ctx["scope"],
                      code_identity=ctx["code_identity"])
            replayed = desk.decide(**kw, hypothesis=hypothesis, log=False, **extra)
        except Exception as exc:                      # noqa: BLE001 - any failure is reported, never passed
            return "ERROR", f"{type(exc).__name__}:{exc}"
        if replayed == record:
            return "VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"
        return "MISMATCH", sorted(k for k in set(record) | set(replayed) if record.get(k) != replayed.get(k))
