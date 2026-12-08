"""Claude independent read-only verification of outer lock packet and nested original B packet.
Reads extracted directories only; executes no packet code. Usage:
  python3 -I verify_packets.py <outer_dir> <inner_dir> <repo_dir>
"""
import hashlib, json, pathlib, subprocess, sys

outer = pathlib.Path(sys.argv[1]); inner = pathlib.Path(sys.argv[2]); repo = pathlib.Path(sys.argv[3])
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(b): return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
out = {}

def files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())

def check_manifest(root, tag):
    m = json.loads((root / "MANIFEST.json").read_bytes())
    ok = 0; bad = []
    for e in m["entries"]:
        p = root / e["path"]
        if p.is_file() and p.stat().st_size == e["size"] and sha(p) == e["sha256"]: ok += 1
        else: bad.append(e["path"])
    listed = {e["path"] for e in m["entries"]}
    actual = set(files(root))
    uncovered = sorted(actual - listed - {"MANIFEST.json", "SHA256SUMS"})
    sums = (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    sok = 0; sbad = []
    for l in sums:
        x, n = l.split("  ", 1)
        if (root / n).is_file() and sha(root / n) == x: sok += 1
        else: sbad.append(n)
    sum_names = {l.split("  ", 1)[1] for l in sums}
    out[tag] = {"files_on_disk": len(actual), "manifest_entries": len(m["entries"]), "manifest_ok": ok, "manifest_bad": bad,
                "uncovered_by_manifest": uncovered, "sha256sums_lines": len(sums), "sha256sums_ok": sok, "sha256sums_bad": sbad,
                "sha256sums_missing": sorted(actual - sum_names - {"SHA256SUMS"}),
                "manifest_sha256": sha(root / "MANIFEST.json"), "sha256sums_sha256": sha(root / "SHA256SUMS")}

check_manifest(outer, "outer")
check_manifest(inner, "inner")

# Inner public lock (5 files + orchestrator)
il = json.loads((inner / "public/LOCK.json").read_bytes())
loc = {"EXPECTED.json": inner / "public/EXPECTED.json", "INPUTS.json": inner / "public/INPUTS.json",
       "RECIPE.json": inner / "public/RECIPE.json", "SOURCE_PINS.json": inner / "public/SOURCE_PINS.json",
       "run_native_review.py": inner / "run_native_review.py"}
out["inner_lock"] = {"sha256": sha(inner / "public/LOCK.json"),
                     "files_ok": sum(sha(loc[k]) == v for k, v in il["files"].items()), "files_total": len(il["files"]),
                     "orchestrator_ok": sha(inner / "run_package.py") == il["orchestrator_sha256"], "status": il["status"],
                     "source_base": il["source_base"]}

# Inner source pins: size + git blob and exact file set
sp = json.loads((inner / "public/SOURCE_PINS.json").read_bytes())
src = inner / "source"
actual = set(files(src)); listed = {e["path"] for e in sp["entries"]}
pin_ok = []; pin_bad = []
for e in sp["entries"]:
    b = (src / e["path"]).read_bytes()
    (pin_ok if (len(b), blob(b)) == (e["size"], e["git_blob"]) else pin_bad).append(e["path"])
out["inner_source_pins"] = {"entries": len(sp["entries"]), "ok": len(pin_ok), "bad": pin_bad, "set_equal": actual == listed,
                            "commit": sp["commit"], "tree": sp["tree"]}

# Outer lock 9 files + 6 protected
ol = json.loads((outer / "LOCK.json").read_bytes())
allf = {**ol["files"], **ol["protected_source"]}
out["outer_lock"] = {"sha256": sha(outer / "LOCK.json"), "ok": sum(sha(outer / k) == v for k, v in allf.items()), "total": len(allf),
                     "candidate_exists": ol["candidate_exists"], "schema": ol["schema"]}

# Nested original archive identical to the one in outer
out["nested_zip_sha256"] = sha(outer / "GPT2_Q14_NATIVE_REVIEW_PUBLIC_PRECODE_20261208.zip")

# Compare against actual git objects in this clone (base bf63c6b and current HEAD), no network
def git(*a): return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout
def git_blob(commit, path):
    try: return git("rev-parse", f"{commit}:{path}").strip()
    except subprocess.CalledProcessError: return None
head = git("rev-parse", "HEAD").strip(); main = git("rev-parse", "origin/main").strip()
base = sp["commit"]
try: git("cat-file", "-e", base + "^{commit}"); base_present = True
except subprocess.CalledProcessError: base_present = False
rows = []
for e in sp["entries"]:
    rows.append({"path": e["path"], "pinned": e["git_blob"], "base": git_blob(base, e["path"]) if base_present else None,
                 "origin_main": git_blob(main, e["path"])})
ap = json.loads((outer / "ACTUAL_SOURCE_PINS.json").read_bytes())
prot = []
for k in ol["protected_source"]:
    rel = k[len("protected_source/"):]
    b = (outer / k).read_bytes()
    prot.append({"path": rel, "packet_blob": blob(b), "origin_main": git_blob(main, rel)})
out["git"] = {"local_head": head, "origin_main": main, "base_commit_present": base_present,
              "base_tree": git("rev-parse", base + "^{tree}").strip() if base_present else None,
              "origin_main_tree": git("rev-parse", main + "^{tree}").strip(),
              "inner_28_match_base": sum(r["pinned"] == r["base"] for r in rows),
              "inner_28_match_origin_main": sum(r["pinned"] == r["origin_main"] for r in rows),
              "inner_mismatch_rows": [r for r in rows if r["pinned"] != r["origin_main"] or (base_present and r["pinned"] != r["base"])],
              "protected_6_match_origin_main": sum(p["packet_blob"] == p["origin_main"] for p in prot),
              "protected_mismatch": [p for p in prot if p["packet_blob"] != p["origin_main"]],
              "prospective_paths_on_origin_main": {p: git_blob(main, p) for p in ("decision_support/q14_native_review.py", "tests/test_q14_native_review.py", "docs/Q14_NATIVE_REVIEW_CONTRACT.md")}}
out["actual_source_pins_keys"] = sorted(ap.keys()) if isinstance(ap, dict) else type(ap).__name__
print(json.dumps(out, indent=2, sort_keys=True))
