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
from decimal import Decimal

from .facts_v2 import AmbiguousFact, sha, ts
from .hypothesis import evaluate_falsifier

SUPPORTED = {"SUPPORTED"}
REFUTED = {"REFUTED", "LATE_REFUTED"}
UNDETERMINED = {"NOT_YET_KNOWN", "CENSORED", "UNTYPED", "UNIT_MISMATCH", "UNDETERMINED_AMBIGUOUS"}


def _same_number(a, b):
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:
        return False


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


def postmortem(*, record, hypothesis, store, review_at, outcome, replay=None, historical_replay=None,
               replay_desk=None, retained_log=None, retained_pin=None):
    labels, evidence = [], {}
    decided = record["decided_at"]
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
    for vid in record.get("q06_gate", {}).get("fact_version_ids", []) or record.get("fact_version_ids", []):
        if vid not in store.versions:
            continue
        v = store.versions[vid]
        try:
            head = store.as_known_at(v.key, review_at)
        except AmbiguousFact:
            ambiguous.append(vid)
            continue
        if head is not None and head.version_id != vid and head.quantity.base() != v.quantity.base():
            (knowable if ts(head.times.available_at) <= ts(decided) else restated).append((vid, head.version_id))
    if knowable:
        labels.append("FACT_ERROR_KNOWABLE_AT_DECISION")
        evidence["FACT_ERROR_KNOWABLE_AT_DECISION"] = knowable
    if restated:
        labels.append("RESTATED_AFTER_DECISION")
        evidence["RESTATED_AFTER_DECISION"] = restated
    if ambiguous:
        labels.append("DATA_AMBIGUOUS_AT_REVIEW")
        evidence["DATA_AMBIGUOUS_AT_REVIEW"] = ambiguous
    if (knowable or restated) and replay is not None:
        alt = replay(review_at)
        evidence["COUNTERFACTUAL_CORRECTED_DATA_HINDSIGHT"] = {"action": alt, "grades_decision": False}
        if alt != record["intent"]:
            labels.append("DATA_CHANGE_WOULD_CHANGE_ACTION_HINDSIGHT")

    # 2. predictions, as known at review
    preds = {f.id: (f.kind,) + evaluate_falsifier(f, store, review_at) for f in hypothesis.falsifiers}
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
        if a.realized_key is None:
            continue
        try:
            v = store.as_known_at(a.realized_key, review_at)
        except AmbiguousFact:
            v = None
        if v is None:
            evidence.setdefault("ASSUMPTION_NOT_YET_OBSERVABLE", []).append(a.name)
            undetermined = True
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
                net = Decimal(str(outcome["exit_price"])) / Decimal(spec["entry_price"]) - 1 - Decimal(spec["round_trip_cost"])
                evidence["NET_PAPER_RETURN_AFTER_COST"] = str(net)
                evidence["OUTCOME_TERMS_FROM_LOCKED_RECORD"] = {k: spec[k] for k in ("horizon_end", "entry_price", "round_trip_cost", "quantity")}
        if outcome_status != "OBSERVED":
            labels.append("OUTCOME_UNKNOWN:" + outcome_status)
            if outcome_status == "HORIZON_OPEN" or outcome_status.startswith("EXIT_"):
                labels.append("OUTCOME_CENSORED_HORIZON_OPEN_OR_EXIT_UNKNOWN")
            undetermined = True
    evidence["OUTCOME_STATUS"] = outcome_status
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
    eligible = auth["grading_eligible"]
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
                                         [f"{k}:{auth[k]}" for k, e in auth["effects"].items() if e != "OK"]},
              "causal_attribution": "NOT_IDENTIFIED"}
    result["postmortem_sha256"] = sha(result)
    return result
