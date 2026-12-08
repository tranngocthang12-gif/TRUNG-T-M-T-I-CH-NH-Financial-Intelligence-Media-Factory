"""Claude independent re-derivation from retained bytes in a score receipt. Imports NO packet/native code.
Reimplements from source reading: facts_v2.canonical / q05q07_slice.canon (sorted keys, compact, ensure_ascii=False),
lock_sha256 = sha256(canonical(record without lock_sha256)), DecisionLog chain_of(entries) = fold sha256(chain + lock).
Usage: python3 -I independent_recompute.py <score.stdout>
"""
import base64, hashlib, json, sys
doc = json.loads(open(sys.argv[1], "rb").read()); n = doc["native"]
def canon(x): return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
def chain_of(entries):
    c = "0" * 64
    for e in entries: c = hashlib.sha256((c + e).encode()).hexdigest()
    return c
out = {}
recs = {}
for d in ("d1", "d2"):
    for k in ("slice", "v3"):
        x = n["retained_record_bytes"][d][k]; b = base64.b64decode(x["$bytes_b64"], validate=True)
        assert hashlib.sha256(b).hexdigest() == x["sha256"]
        r = json.loads(b); body = {kk: vv for kk, vv in r.items() if kk != "lock_sha256"}
        recs[(d, k)] = r
        out[f"{d}_{k}"] = {"bytes": len(b), "bytes_sha256": x["sha256"], "canonical_roundtrip_identical": canon(r) == b,
                           "lock_sha256": r["lock_sha256"], "lock_recomputed_match": hashlib.sha256(canon(body)).hexdigest() == r["lock_sha256"]}
for d in ("d1", "d2"):
    out[f"{d}_slice_binds_v3"] = recs[(d, "slice")]["v3"]["lock_sha256"] == recs[(d, "v3")]["lock_sha256"]
v1, v2 = recs[("d1", "v3")]["lock_sha256"], recs[("d2", "v3")]["lock_sha256"]
s1, s2 = recs[("d1", "slice")]["lock_sha256"], recs[("d2", "slice")]["lock_sha256"]
P = n["pins"]
out["chains"] = {
    "d1_v3": [P["d1"]["v3"]["count"], chain_of([v1]) == P["d1"]["v3"]["chain"]],
    "d2_v3": [P["d2"]["v3"]["count"], chain_of([v1, v2]) == P["d2"]["v3"]["chain"]],
    "d1_slice": [P["d1"]["slice"]["count"], chain_of([s1]) == P["d1"]["slice"]["chain"]],
    "d2_slice": [P["d2"]["slice"]["count"], chain_of([s1, s2]) == P["d2"]["slice"]["chain"]],
    "d2_extends_d1_v3": chain_of([v1]) == P["d1"]["v3"]["chain"] and P["d2"]["v3"]["count"] == P["d1"]["v3"]["count"] + 1}
# Native objects reported in the receipt agree with retained bytes
out["receipt_objects_agree"] = {"v3_d1_lock": n["v3_d1"]["lock_sha256"] == v1, "v3_d2_lock": n["v3_d2"]["lock_sha256"] == v2,
                                "d1_lock": n["d1"]["lock_sha256"] == s1, "d2_lock": n["d2"]["lock_sha256"] == s2}
# A21 derivation inputs: native control a21 used retained_pin None with local log
a21 = n["controls"][4]
out["A21_native_control"] = {k: a21[k] for k in ("retained_lock", "replay", "grading_eligible", "content_hash", "hypothesis_binding")}
out["A21_native_control"]["effects"] = a21["effects"]
# A24: proposal refs equal native objects
pr = doc["proposal"]; pm2 = n["final_review_d2"]
out["A24"] = {"postmortem_ref_eq_native_d2_review": pr["evidence"]["postmortem_ref"] == pm2["postmortem_sha256"],
              "postmortem_ref": pr["evidence"]["postmortem_ref"], "d2_lock_eq": pr["evidence"]["d2_lock"] == v2,
              "d1_lock_eq": pr["evidence"]["d1_lock"] == v1, "status": pr["status"], "promoted": pr["promoted"],
              "probability_adjustment": pr["probability_adjustment"], "decision_effect": pr["decision_effect"],
              "old_method_code_identity_eq_v3_d2": pr["old_method_ref"]["code_identity"] == n["v3_d2"]["code_identity"],
              "rollback_eq_old_method": pr["rollback_target"]["method"] == pr["old_method_ref"]["code_identity"],
              "native_prediction_F_VALID_GP": pr["evidence"]["native_prediction"], "replay": pr["evidence"]["replay"],
              "d2_grading_eligible": pm2["grading_eligible"], "d2_labels": pm2["v3_postmortem"]["labels"],
              "negative_control": doc["no_change"]}
for d in ("d1", "d2"):
    pm = n["final_review_" + d]; e = pm["v3_postmortem"]["evidence"]
    out[f"final_review_{d}"] = {"postmortem_sha256": pm["postmortem_sha256"], "grading_eligible": pm["grading_eligible"],
        "consistent_with_predictions": pm["consistent_with_predictions"], "causal_attribution": pm["causal_attribution"],
        "net_paper_return_after_cost": e["NET_PAPER_RETURN_AFTER_COST"], "labels": pm["v3_postmortem"]["labels"],
        "fact_error_pairs": e.get("FACT_ERROR_KNOWABLE_AT_DECISION")}
er = n["early_review"]
out["early_review_d1"] = {"postmortem_sha256": er["postmortem_sha256"], "grading_eligible": er["grading_eligible"], "labels": er["labels"]}
print(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False))
