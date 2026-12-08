"""Compare Claude native25 score stdout with the original GPT2 saved score.stdout (read-only, no execution).
Usage: python3 -I compare_native25.py <original_score.stdout> <claude_score.stdout> <original EXPECTED.json>
"""
import hashlib, json, sys
o = json.loads(open(sys.argv[1], "rb").read()); c = json.loads(open(sys.argv[2], "rb").read())
E = json.loads(open(sys.argv[3], "rb").read())
def cj(x): return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
def hh(x): return hashlib.sha256(cj(x)).hexdigest()
res = {"top_keys_equal": sorted(o) == sorted(c), "schema": [o["schema"], c["schema"]],
       "passed_total": {"original": [o["passed"], o["total"]], "claude": [c["passed"], c["total"]]},
       "expected_ids": [x["id"] for x in E["checks"]] == [x["id"] for x in c["checks"]]}
rows = []
for a, b in zip(o["checks"], c["checks"]):
    rows.append({"id": b["id"], "id_match": a["id"] == b["id"], "passed_claude": b["passed"], "passed_original": a["passed"],
                 "actual_identical": cj(a["actual"]) == cj(b["actual"]), "actual_sha256": hh(b["actual"])})
res["checks"] = rows
res["checks_all_ids_match"] = all(r["id_match"] for r in rows) and len(o["checks"]) == len(c["checks"]) == 25
res["checks_all_passed_claude"] = all(r["passed_claude"] for r in rows)
res["checks_actual_identical_count"] = sum(r["actual_identical"] for r in rows)
for k in ("native", "proposal", "no_change", "limitations"):
    res[k + "_identical"] = cj(o[k]) == cj(c[k]); res[k + "_sha256"] = hh(c[k])
if not res["native_identical"]:
    res["native_diff_keys"] = sorted(k for k in set(o["native"]) | set(c["native"]) if cj(o["native"].get(k)) != cj(c["native"].get(k)))
ro, rc = o["runtime"], c["runtime"]
res["runtime"] = {
    "source_rows_identical": cj(ro["source"]) == cj(rc["source"]), "source_rows": len(rc["source"]),
    "python": [ro["python"], rc["python"]], "implementation": [ro["implementation"], rc["implementation"]],
    "platform": [ro["platform"], rc["platform"]], "executable_sha256": [ro["executable_sha256"], rc["executable_sha256"]],
    "distributions": [ro["distributions"], rc["distributions"]], "hash_probe": [ro["hash_probe"], rc["hash_probe"]],
    "decimal_context_identical": ro["decimal"] == rc["decimal"], "decimal": rc["decimal"],
    "loaded_files_count": [len(ro["loaded_files"]), len(rc["loaded_files"])]}
lo = {x["module"]: x for x in ro["loaded_files"]}; lc = {x["module"]: x for x in rc["loaded_files"]}
pkg = lambda m: m.split(".")[0] in ("decision_support", "test_q05q07_slice", "_q05q07_fixtures")
proj_o = {m: lo[m]["sha256"] for m in lo if pkg(m)}; proj_c = {m: lc[m]["sha256"] for m in lc if pkg(m)}
res["runtime"]["project_modules_loaded"] = [len(proj_o), len(proj_c)]
res["runtime"]["project_module_hashes_identical"] = proj_o == proj_c
res["runtime"]["only_in_original"] = sorted(set(lo) - set(lc)); res["runtime"]["only_in_claude"] = sorted(set(lc) - set(lo))
yo = {m: lo[m]["sha256"] for m in lo if m == "yaml" or m.startswith("yaml.")}; yc = {m: lc[m]["sha256"] for m in lc if m == "yaml" or m.startswith("yaml.")}
res["runtime"]["yaml_module_hashes_identical"] = yo == yc
# Whole-document identity apart from runtime block
oo = {k: v for k, v in o.items() if k != "runtime"}; cc = {k: v for k, v in c.items() if k != "runtime"}
res["all_non_runtime_content_identical"] = cj(oo) == cj(cc)
res["non_runtime_sha256"] = {"original": hh(oo), "claude": hh(cc)}
print(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False))
