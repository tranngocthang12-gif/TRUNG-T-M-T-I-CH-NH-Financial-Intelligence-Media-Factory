"""Q07 v3 post-mortem (R3): a self-computed hash is CONTENT INTEGRITY only.
A gradable conclusion (`consistent_with_predictions`, alias `confirmation_eligible`) requires ALL of:
  * content hash of the record matches its lock;
  * hypothesis binding: record.hypothesis_id == hypothesis.id AND record.hypothesis_payload_sha256
    == sha(canonical payload of the hypothesis passed in);
  * retained lock: the lock is in an independently RETAINED DecisionLog (optionally inside an
    independently held pin). An attacker who rewrites the whole payload and re-hashes it is caught
    only here; this is retention, not a trust root or a trusted clock;
  * replay VERIFIED: the post-mortem itself replays the decision from the context LOCKED IN THE
    RECORD with the pinned running code and evaluator (`replay_desk.replay_from_record`).
A caller-declared boolean (`historical_replay`) can only VETO (False/error); True is recorded as
caller-declared and never counts as replay verification. Mismatch/error/inconclusive replay and any
binding or retention mismatch VETO the gradable conclusion. Missing replay or retention is
NOT_PERFORMED / NOT_PROVIDED: the conclusion is then reported only as `diagnostic_consistency`
(conditional, not gradable). Positive P&L never overrides any of this. Causal attribution stays
NOT_IDENTIFIED. Records of schema v2 (no locked context) are not re-graded (replay INCONCLUSIVE).
Q07 v2 post-mortem (round 2, G3):
* VALIDITY is a live condition of the thesis: a refuted VALIDITY prediction -> THESIS_VALIDITY_REFUTED
  and never "consistent"; an undetermined VALIDITY keeps the review UNDETERMINED.
* Outcome TERMS (horizon end, entry price, cost, quantity) come only from record["outcome_spec"],
  locked at decision. Without locked terms the outcome is UNKNOWN (OUTCOME_TERMS_NOT_LOCKED).
  Terms supplied by the caller are ignored and the difference is reported.
* The exit OBSERVATION must state the market time it refers to (exit_observed_for >= horizon end),
  when it became known (price_known_at <= review_at) and its evidence: only SYNTHETIC_FIXTURE in a
  synthetic record is accepted; anything else (no market-evidence verifier, K3 not wired) -> UNKNOWN.

Q07 v1 post-mortem: prediction status, outcome status and data review are SEPARATE from
causal attribution, which stays NOT_IDENTIFIED (D-Q07-3).

Fixes A11/A12: a breached OUTCOME prediction, an open horizon, or an exit price observed before
the horizon closed can never yield consistency/confirmation. The outcome is CENSORED until the
horizon has closed and the exit observation (at or after the horizon end) is known by review.
Counterfactual replays with corrected data are labeled as hindsight and never grade the decision;
the historical replay must reproduce the locked record.
"""
from dataclasses import asdict
import decimal
from decimal import Decimal
from fractions import Fraction
from functools import wraps
import hashlib

from .facts_v2 import AmbiguousFact, FactStore, sha, ts
from .hypothesis import assess_prediction, evidence_issue

SUPPORTED = {"SUPPORTED"}
REFUTED = {"REFUTED", "LATE_REFUTED"}
UNDETERMINED = {"NOT_YET_KNOWN", "CENSORED", "UNTYPED", "UNIT_MISMATCH", "UNDETERMINED_AMBIGUOUS"}


def _same_number(a, b):
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:
        return False


# G2 (ADR-0069): bản ghi của đường lịch phải thu mang hậu tố này; mọi nhánh mới dưới đây chỉ chạy khi thấy nó.
RS1 = "_RS1"
CUT_KEYS = {"at", "count", "chain", "view_sha256"}
REGISTRIES = {"MAPPING": "mapping", "TRUST": "trust", "ACCEPTANCE": "acceptance", "DOCMETA": "docmeta",
              "ARTIFACT": "artifact_registry"}


def is_schedule_record(record) -> bool:
    return isinstance(record, dict) and isinstance(record.get("schema"), str) and record["schema"].endswith(RS1)


def prefix(store, count):
    """Kho dựng mới chỉ từ `count` dòng đầu, qua đúng API ghi. Bản vật hóa lệch nhật ký một dòng ⇒ ValueError."""
    rebuilt = FactStore(store.namespace)
    placed = {row["seq"]: (name, row) for name in REGISTRIES.values() for row in getattr(store, name)._rows}
    events, nl09 = iter(store.events), iter(store.nl09)
    for seq, row in enumerate(store.log[:count]):
        kind = row["kind"]
        if kind == "FACT":
            rebuilt.append(store.versions[row["id"]])
        elif kind == "EVENT":
            rebuilt.add_event(next(events))
        elif kind == "NL09":
            rebuilt.add_nl09(next(nl09))
        else:
            name, source = placed[seq]
            if REGISTRIES[kind] != name:
                raise ValueError("history registry mismatch")
            getattr(rebuilt, name)._add(source["entry"], source["known_at"])
        if rebuilt.log[seq] != row:
            raise ValueError("history row mismatch")
    return rebuilt


def cut_at(store, at):
    """Mốc Q06 {at, count, chain, view_sha256} của những gì ĐÃ GHI tới `at`, và kho dựng lại đúng tại mốc ấy."""
    moment = ts(at)
    count = max((i for i, row in enumerate(store.log, 1)
                 if row["recorded_at"] is not None and ts(row["recorded_at"]) <= moment), default=0)
    snapshot = prefix(store, count)
    return {"at": at, "count": count, "chain": snapshot.chain_head(), "view_sha256": sha(_cut(snapshot, at))}, snapshot


def read_cut(store, cut):
    """Đọc lại một mốc đã khóa. Trả (kho tại mốc, None) hoặc (None, "PREFIX" | "SNAPSHOT").
    PREFIX: vị trí hay dấu chuỗi sai. SNAPSHOT: chuỗi còn nguyên nhưng nội dung (ví dụ liên kết chứng từ) đã khác."""
    try:
        if not isinstance(cut, dict) or set(cut) != CUT_KEYS or type(cut["count"]) is not int:
            return None, "PREFIX"
        count, chain = cut["count"], "0" * 64
        if not 0 <= count <= len(store.log):
            return None, "PREFIX"
        for row in store.log[:count]:
            if row["prev"] != chain:
                return None, "PREFIX"
            chain = hashlib.sha256((chain + row["kind"] + row["id"]).encode()).hexdigest()
            if row["chain"] != chain:
                return None, "PREFIX"
        last = store.log[count - 1]["recorded_at"] if count else cut["at"]
        if chain != cut["chain"] or last is None or ts(last) > ts(cut["at"]):
            return None, "PREFIX"
    except (KeyError, ValueError, AttributeError, TypeError):
        return None, "PREFIX"
    try:
        snapshot = prefix(store, count)
        return (snapshot, None) if sha(_cut(snapshot, cut["at"])) == cut["view_sha256"] else (None, "SNAPSHOT")
    except (KeyError, ValueError, AttributeError, TypeError, StopIteration):
        return None, "SNAPSHOT"


def decision_snapshot(record, store):
    """Kho tại đúng vị trí đã khóa của quyết định, hoặc mã từ chối. Không tự tính lại mốc từ đuôi sổ."""
    cut = record.get("decision_cut")
    snapshot, why = read_cut(store, cut)
    if why == "PREFIX" or (why is None and (cut["at"] != record.get("decided_at")
                                            or cut["chain"] != record.get("store_chain_head_at_lock"))):
        return None, "DECISION_PREFIX_MISMATCH"
    if why or snapshot.registry_snapshot(cut["at"]) != record.get("registry_snapshot_at_lock"):
        return None, "DECISION_SNAPSHOT_MISMATCH"
    return snapshot, None


def _locked_history(record, ids, store, desk, at, review_cut):
    """R83–R84: cả hai kho được giao phải tái dựng đúng mốc quyết định và mốc xem lại do bên giữ mốc đưa vào."""
    if ts(at) < ts(record["decided_at"]):
        return "REVIEW_BEFORE_DECISION", None
    stores = [store] if desk is None else [store, desk.store]
    decisions = [decision_snapshot(record, s) for s in stores]
    for code in ("DECISION_PREFIX_MISMATCH", "DECISION_SNAPSHOT_MISMATCH"):
        if any(why == code for _, why in decisions):
            return code, None
    decision = decisions[0][0]
    if not set(ids) <= {row["id"] for row in decision.log if row["kind"] == "FACT"}:
        return "DECISION_PREFIX_MISMATCH", None
    reviews = [read_cut(s, review_cut) for s in stores]
    if any(why for _, why in reviews) or review_cut["at"] != at or review_cut["count"] < record["decision_cut"]["count"]:
        return "REVIEW_HISTORY_MISMATCH", None
    return "MATCH" if desk is not None else "NO_REPLAY_DESK", (decision, reviews[0][0])


VETO = "VETO"
NOT_ELIGIBLE = "NOT_ELIGIBLE"


def authenticity(record, hypothesis, *, replay_desk=None, retained_log=None, retained_pin=None, historical_replay=None):
    """R3: every check separately, with its effect on gradability (OK / VETO / NOT_ELIGIBLE)."""
    body = {k: v for k, v in record.items() if k != "lock_sha256"}
    a = {"content_hash": "MATCH" if sha(body) == record.get("lock_sha256") else "MISMATCH"}
    if record.get("hypothesis_id") != hypothesis.id:
        a["hypothesis_binding"] = "HYPOTHESIS_ID_MISMATCH"
    elif record.get("hypothesis_payload_sha256") != sha(asdict(hypothesis)):
        a["hypothesis_binding"] = "HYPOTHESIS_PAYLOAD_MISMATCH"
    else:
        a["hypothesis_binding"] = "MATCH"
    a["retained_lock"] = "NOT_PROVIDED" if retained_log is None else \
        retained_log.retained_status(record.get("lock_sha256"), retained_pin)
    if replay_desk is None:
        a["replay"], a["replay_detail"] = "NOT_PERFORMED", "NO_REPLAY_DESK"
    else:
        a["replay"], a["replay_detail"] = replay_desk.replay_from_record(record, hypothesis)
    if historical_replay is None:
        a["caller_declared_replay"] = None
    else:
        try:
            a["caller_declared_replay"] = bool(historical_replay())
        except Exception as exc:                       # noqa: BLE001
            a["caller_declared_replay"] = f"ERROR:{type(exc).__name__}"
    effects = {
        "content_hash": "OK" if a["content_hash"] == "MATCH" else VETO,
        "hypothesis_binding": "OK" if a["hypothesis_binding"] == "MATCH" else VETO,
        "retained_lock": {"VERIFIED": "OK", "NOT_PROVIDED": NOT_ELIGIBLE}.get(a["retained_lock"], VETO),
        "replay": {"VERIFIED": "OK", "NOT_PERFORMED": NOT_ELIGIBLE}.get(a["replay"], VETO),
        "caller_declared_replay": "OK" if a["caller_declared_replay"] in (None, True) else VETO,
    }
    a["effects"] = effects
    a["grading_eligible"] = all(v == "OK" for v in effects.values())
    return a


def _cut(store, at):
    # An undated row has no as-of effect until a dated successor. Include raw row times:
    # the legacy chain alone does not bind them.
    cut = ts(at)
    end = max((i for i, row in enumerate(store.log, 1)
               if row["recorded_at"] is not None and ts(row["recorded_at"]) <= cut), default=0)
    rows = store.log[:end]
    facts = {r["id"] for r in rows if r["kind"] == "FACT"}
    if any(store.versions[k].version_id != k for k in facts):
        raise ValueError("history version mismatch")
    # Check materialized observations and evidence too, not just their journal.
    observations = sorted(v.version_id for v in store.known_observations(at))
    events = [sha(asdict(e)) for e in (*store.events, *store.nl09)
              if e.recorded_at is not None and ts(e.recorded_at) <= cut]
    # The locked snapshot identifies artifact bytes only. Equal bytes can attest
    # different claims. Compare all visible bindings in registration order here.
    artifacts = []
    for row in store.artifact_registry._known(at):
        entry = row["entry"]
        binding = entry["binding"]
        artifacts.append((row["seq"], row["known_at"], entry["sha256"], entry["size"],
                          asdict(binding) if binding is not None else None))
    return end, sha(rows), store.registry_snapshot(at), observations, events, sha(artifacts)


def _history(record, ids, store, desk, at):
    """Compare the supplied histories, not an independent seal of the review branch."""
    decided = record["decided_at"]
    if ts(at) < ts(decided):
        return "REVIEW_BEFORE_DECISION", None
    try:
        if any(k not in store.versions for k in ids):
            return "LOCKED_VERSION_MISSING", None
        lock = record.get("store_chain_head_at_lock")
        # Locate the actual retained prefix, not the last row now sharing the lock time.
        pos = next((i for i, row in enumerate(store.log, 1) if row["chain"] == lock), None)
        if pos is None or not set(ids) <= {r["id"] for r in store.log[:pos] if r["kind"] == "FACT"}:
            return "DECISION_PREFIX_MISMATCH", None
        decision = _cut(store, decided)
        if pos > decision[0] or (pos == decision[0] and decision[2] != record.get("registry_snapshot_at_lock")):
            return "DECISION_SNAPSHOT_MISMATCH", None
        review = _cut(store, at)
        if desk is not None:
            if decision != _cut(desk.store, decided):
                return "DECISION_HISTORY_MISMATCH", None
            if review != _cut(desk.store, at):
                return "REVIEW_HISTORY_MISMATCH", None
        return "MATCH" if desk is not None else "NO_REPLAY_DESK", (decision, review)
    except (KeyError, ValueError, AttributeError, TypeError, IndexError):
        return "HISTORY_INCOMPLETE", None


def _schedule_arithmetic():
    return decimal.localcontext(decimal.Context(
        prec=decimal.MAX_PREC, Emin=decimal.MIN_EMIN, Emax=decimal.MAX_EMAX,
        rounding=decimal.ROUND_HALF_EVEN, clamp=0,
        traps=[decimal.Inexact, decimal.InvalidOperation, decimal.DivisionByZero, decimal.Overflow]))


def _review_precision(review):
    @wraps(review)
    def checked(*, record, **kwargs):
        if not is_schedule_record(record):
            return review(record=record, **kwargs)
        with _schedule_arithmetic():
            return review(record=record, **kwargs)
    return checked


@_review_precision
def postmortem(*, record, hypothesis, store, review_at, outcome, replay=None, historical_replay=None,
               replay_desk=None, retained_log=None, retained_pin=None, review_cut=None):
    labels, evidence = [], {}
    schedule = is_schedule_record(record)
    decided = record["decided_at"]
    ids = list(dict.fromkeys([*record.get("fact_version_ids", []),
                              *record.get("q06_gate", {}).get("fact_version_ids", []),
                              *hypothesis.supporting_fact_ids]))
    supplied = store

    def read_history():
        if schedule:
            return _locked_history(record, ids, supplied, replay_desk, review_at, review_cut)
        return _history(record, ids, supplied, replay_desk, review_at)

    review_issue = None
    if schedule:
        try:
            ts(review_at)
        except ValueError as exc:
            # R85: chỉ tràn dưới UTC mới chắc chắn sớm hơn mọi quyết định hợp lệ.
            early = getattr(exc, "code", None) == "UTC_RANGE" and review_at.startswith("0001-")
            review_issue = "REVIEW_BEFORE_DECISION" if early else "REVIEW_HISTORY_MISMATCH"
            outcome = {}  # không nhận giá thoát khi thiếu giờ xem lại hợp lệ, kể cả khi gọi thẳng V3
    history = (review_issue, None) if review_issue else read_history()
    at_decision = store
    if schedule and history[1] is not None:
        at_decision, store = history[1]          # từ đây chỉ đọc bản dựng lại tại hai mốc, không đọc đuôi sổ
    auth = authenticity(record, hypothesis, replay_desk=replay_desk, retained_log=retained_log,
                        retained_pin=retained_pin, historical_replay=historical_replay)
    evidence["RECORD_AUTHENTICITY"] = auth
    integrity = {"HYPOTHESIS_ID_MISMATCH": "HYPOTHESIS_MISMATCH",          # v2 label kept for this case
                 "HYPOTHESIS_PAYLOAD_MISMATCH": "HYPOTHESIS_PAYLOAD_MISMATCH"}.get(auth["hypothesis_binding"],
                 "PAYLOAD_VERIFIED" if auth["content_hash"] == "MATCH" else "PAYLOAD_UNVERIFIED")
    evidence["RECORD_INTEGRITY"] = integrity          # content-level only; see RECORD_AUTHENTICITY
    if auth["caller_declared_replay"] is not None:
        evidence["HISTORICAL_REPLAY_REPRODUCES_RECORD"] = auth["caller_declared_replay"]    # caller-declared
    for check, eff in auth["effects"].items():
        if eff == VETO:
            labels.append(f"RECORD_AUTHENTICITY_VETO:{check}")

    # 1. data review (as known at review), historical vs counterfactual kept apart
    restated, knowable, ambiguous = [], [], []
    has_ambiguity = False
    blocked = []

    def withhold(role, issue, vid=None):
        # An audit locator within the supplied journal, never a rejected ID or value.
        row = next((i for i, e in enumerate(store.log) if e["kind"] == "FACT" and e["id"] == vid), None)
        locator = "" if row is None else f":Q06_LOG_INDEX={row}"
        blocked.append(f"EVIDENCE_WITHHELD:{role}:{issue}{locator}")

    for i, vid in enumerate(ids if history[1] is not None else []):
        v = store.versions[vid]
        initial = evidence_issue(at_decision, vid, decided)
        issue = evidence_issue(store, vid, review_at, verified_at=decided)
        if initial:
            withhold(f"LOCKED_INPUT:{i}:AT_DECISION", initial, vid)
        if issue:
            withhold(f"LOCKED_INPUT:{i}:AT_REVIEW", issue, vid)
        try:
            head = store.as_known_at(v.key, review_at)
        except AmbiguousFact:
            has_ambiguity = True
            if not (initial or issue):
                ambiguous.append(vid)
            withhold(f"CURRENT_INPUT:{i}", "AMBIGUOUS")
            continue
        if head is None:
            withhold(f"CURRENT_INPUT:{i}", "MISSING")
            continue
        if head.version_id == vid:
            continue
        current_issue = evidence_issue(store, head.version_id, review_at)
        if current_issue:
            withhold(f"CURRENT_INPUT:{i}", current_issue, head.version_id)
        if initial or issue or current_issue:
            continue
        if head.quantity.base() != v.quantity.base():
            pair = (vid, head.version_id)
            if ts(head.times.available_at) <= ts(decided):
                # M23's legacy label means publicly available only, not usable at the lock.
                knowable.append(pair)
                # D7: trên đường lịch, «đã ghi tại quyết định» là VỊ TRÍ dòng FACT trong tiền tố đã khóa, không phải giờ ghi.
                late = head.version_id not in at_decision.versions if schedule else \
                    ts(head.times.recorded_at) > ts(decided)
                if late:
                    labels.append("PUBLIC_BUT_NOT_RECORDED_AT_DECISION")
                    restated.append(pair)
            else:
                restated.append(pair)
    if knowable:
        labels.append("FACT_ERROR_KNOWABLE_AT_DECISION")
        evidence["FACT_ERROR_KNOWABLE_AT_DECISION"] = knowable
    if restated:
        labels.append("RESTATED_AFTER_DECISION")
        evidence["RESTATED_AFTER_DECISION"] = restated
    if has_ambiguity:
        labels.append("DATA_AMBIGUOUS_AT_REVIEW")
    if ambiguous:
        evidence["DATA_AMBIGUOUS_AT_REVIEW"] = ambiguous
    if (knowable or restated) and not blocked and replay is not None:
        alt = replay(review_at)
        evidence["COUNTERFACTUAL_CORRECTED_DATA_HINDSIGHT"] = {"action": alt, "grades_decision": False}
        if alt != record["intent"]:
            labels.append("DATA_CHANGE_WOULD_CHANGE_ACTION_HINDSIGHT")

    # 2. predictions, as known at review
    preds = {}
    if history[1] is not None:
        for f in hypothesis.falsifiers:
            state, vid = assess_prediction(f, store, review_at)
            if state.startswith("UNDETERMINED_EVIDENCE:") or state == "UNDETERMINED_AMBIGUOUS":
                withhold("PREDICTION:" + f.id, state, vid)
                vid = None
            preds[f.id] = (f.kind, state, vid)
    evidence["PREDICTIONS"] = preds
    evidence["FALSIFIERS"] = preds     # alias kept for v0 callers; values are prediction statuses
    mech = [s for k, s, _ in preds.values() if k == "MECHANISM"]
    outc = [s for k, s, _ in preds.values() if k == "OUTCOME"]
    if any(s in REFUTED for s in mech):
        labels.append("MECHANISM_PREDICTION_REFUTED")
    if any(s in REFUTED for s in outc):
        labels.append("OUTCOME_PREDICTION_REFUTED")
    valid = [s for k, s, _ in preds.values() if k == "VALIDITY"]
    if any(s in REFUTED for s in valid):
        labels.append("THESIS_VALIDITY_REFUTED")
    if any(s == "LATE_SUPPORTED" for s in mech + outc + valid):
        labels.append("PREDICTION_SUPPORTED_LATE")
    undetermined = any(s in UNDETERMINED for s in mech + outc + valid)

    # 3. assumptions vs realized drivers
    for a in hypothesis.assumptions:
        if a.realized_key is None or history[1] is None:
            continue
        try:
            v = store.as_known_at(a.realized_key, review_at)
        except AmbiguousFact:
            withhold("ASSUMPTION:" + a.name, "AMBIGUOUS")
            continue
        if v is None:
            evidence.setdefault("ASSUMPTION_NOT_YET_OBSERVABLE", []).append(a.name)
            undetermined = True
            continue
        issue = evidence_issue(store, v.version_id, review_at)
        if issue:
            withhold("ASSUMPTION:" + a.name, issue, v.version_id)
            continue
        if not a.low <= v.quantity.base() <= a.high:
            if "ASSUMPTION_OUTSIDE_RANGE" not in labels:
                labels.append("ASSUMPTION_OUTSIDE_RANGE")
            evidence.setdefault("ASSUMPTION_OUTSIDE_RANGE", []).append((a.name, str(v.quantity.base()), str(a.low), str(a.high)))

    # 4. outcome: terms from the LOCKED record only; observation needs time + evidence
    spec = record.get("outcome_spec")
    took = bool(record.get("qualified")) and record.get("intent") in {"BUY", "HOLD"}
    net, outcome_status = None, "NOT_APPLICABLE_NO_POSITION"
    outcome = dict(outcome or {})
    if took:
        if not spec or not spec.get("quantity"):
            outcome_status = "OUTCOME_TERMS_NOT_LOCKED"
        else:
            ignored = sorted(k for k in ("horizon_end", "entry_price", "round_trip_cost", "quantity")
                             if k in outcome and str(outcome[k]) != str(spec.get(k)) and
                             not _same_number(outcome[k], spec.get(k)))
            if ignored:
                evidence["CALLER_OUTCOME_TERMS_IGNORED"] = ignored
            horizon_end = spec["horizon_end"]
            obs_for, known_at = outcome.get("exit_observed_for"), outcome.get("price_known_at")
            ev = outcome.get("price_evidence")
            if "exit_price" not in outcome or obs_for is None or known_at is None:
                outcome_status = "EXIT_OBSERVATION_INCOMPLETE"
            elif ts(review_at) < ts(horizon_end):
                outcome_status = "HORIZON_OPEN"
            elif not (ts(horizon_end) <= ts(obs_for) <= ts(known_at) <= ts(review_at)):
                outcome_status = "EXIT_NOT_OBSERVED_AFTER_HORIZON_OR_NOT_KNOWN_AT_REVIEW"
            elif not (ev == "SYNTHETIC_FIXTURE" and spec.get("namespace") == "SYNTHETIC"
                      and spec.get("entry_price_evidence") == "SYNTHETIC_FIXTURE"):
                outcome_status = f"PRICE_EVIDENCE_NOT_ACCEPTED:{ev}"
            else:
                outcome_status = "OBSERVED"
                if schedule:
                    # Phép chia lợi suất có thể vô hạn. Dùng phân số xét dấu,
                    # chỉ chuyển sang số thập phân ở trường hiển thị như trước.
                    net = (Fraction(Decimal(str(outcome["exit_price"]))) / Fraction(Decimal(spec["entry_price"]))
                           - 1 - Fraction(Decimal(spec["round_trip_cost"])))
                    with decimal.localcontext(decimal.Context(prec=28, rounding=decimal.ROUND_HALF_EVEN)):
                        shown = str(Decimal(net.numerator) / Decimal(net.denominator))
                else:
                    net = Decimal(str(outcome["exit_price"])) / Decimal(spec["entry_price"]) - 1 - Decimal(spec["round_trip_cost"])
                    shown = str(net)
                evidence["NET_PAPER_RETURN_AFTER_COST"] = shown
                evidence["OUTCOME_TERMS_FROM_LOCKED_RECORD"] = {k: spec[k] for k in ("horizon_end", "entry_price", "round_trip_cost", "quantity")}
        if outcome_status != "OBSERVED":
            labels.append("OUTCOME_UNKNOWN:" + outcome_status)
            if outcome_status == "HORIZON_OPEN" or outcome_status.startswith("EXIT_"):
                labels.append("OUTCOME_CENSORED_HORIZON_OPEN_OR_EXIT_UNKNOWN")
            undetermined = True
    evidence["OUTCOME_STATUS"] = outcome_status
    if history[1] is not None and (read_history()[0] != history[0] if schedule else read_history() != history):
        history = ("HISTORY_CHANGED_DURING_REVIEW", None)
    if history[1] is None:
        # No publication of dependent data from a mixed or unrelated history.
        for key in list(evidence):
            if key.startswith(("ASSUMPTION_", "FACT_ERROR_", "RESTATED_", "DATA_", "COUNTERFACTUAL_")):
                del evidence[key]
        labels = [x for x in labels if x.startswith(("RECORD_AUTHENTICITY_", "OUTCOME_UNKNOWN:",
                                                    "OUTCOME_CENSORED_", "CALLER_OUTCOME_"))]
        evidence["PREDICTIONS"] = evidence["FALSIFIERS"] = {}
        mech, outc, valid = [], [], []
        blocked = ["REVIEW_WITHHELD:" + history[0]]
        auth["effects"]["review_history"] = VETO
        auth["grading_eligible"] = False
        labels.append("RECORD_AUTHENTICITY_VETO:review_history")
    auth["review_history"] = history[0]
    # Legacy V3 grades threshold consistency only. Agreement of two inputs does not
    # establish independent custody or authorize reuse of this result for learning.
    auth["independent_review_custody"] = "NOT_ESTABLISHED"
    if blocked:
        labels.extend(blocked)
        undetermined = True
    all_supported = bool(mech) and all(s in SUPPORTED for s in mech + outc + valid)
    if net is not None:
        if net > 0 and any(s in REFUTED for s in mech + outc + valid):
            labels.append("PNL_POSITIVE_WITH_REFUTED_PREDICTION_NOT_CONFIRMATION")
        elif net > 0 and not all_supported:
            labels.append("PNL_NOT_ATTRIBUTABLE")
        if net <= 0 and all_supported:
            labels.append("PREDICTIONS_SUPPORTED_PNL_NONPOSITIVE")
    if undetermined:
        labels.append("UNDETERMINED")
    diagnostic = (all_supported and not undetermined and net is not None and net > 0 and not knowable
                  and "ASSUMPTION_OUTSIDE_RANGE" not in labels and "THESIS_VALIDITY_REFUTED" not in labels)
    # D6: hậu kiểm chạy cho cả quyết định chưa đủ điều kiện, nhưng thiếu tư cách thì không bao giờ được chấm.
    unqualified = schedule and record.get("qualified") is not True
    eligible = auth["grading_eligible"] and not blocked and not unqualified
    consistent = diagnostic and eligible
    not_eligible = sorted(k for k, e in auth["effects"].items() if e == NOT_ELIGIBLE)
    if consistent:
        labels.append("CONSISTENT_WITH_PREDECLARED_PREDICTIONS")
    elif diagnostic:
        labels.append("DIAGNOSTIC_CONSISTENT_NOT_GRADABLE")
    for k in not_eligible:
        labels.append(f"GRADING_NOT_ELIGIBLE:{k}:{auth[k]}")
    result = {"schema": "Q07_POSTMORTEM_v3", "decision_lock": record.get("lock_sha256"),
              "hypothesis_id": hypothesis.id, "review_at": review_at, "labels": labels, "evidence": evidence,
              "consistent_with_predictions": consistent,
              "confirmation_eligible": consistent,            # alias kept for v0 callers; NOT causal
              "grading_eligible": eligible,
              "diagnostic_consistency": {"value": diagnostic, "grading_eligible": eligible,
                                         "conditional_on": [] if eligible else
                                         blocked + [f"{k}:{auth[k]}" for k, e in auth["effects"].items() if e != "OK"]
                                         + (["V3_NOT_QUALIFIED"] if unqualified else [])},
              "causal_attribution": "NOT_IDENTIFIED"}
    if schedule:
        after_lock = None
        if history[1] is not None:
            after_lock = sum(row["recorded_at"] is not None and ts(row["recorded_at"]) == ts(decided)
                             for row in store.log[record["decision_cut"]["count"]:])
        result.update(schema=result["schema"] + RS1, decision_cut=record.get("decision_cut"), review_cut=review_cut,
                      audit={"history_status": history[0], "after_lock": after_lock})
    result["postmortem_sha256"] = sha(result)
    return result
