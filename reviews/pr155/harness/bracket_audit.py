"""Read-only audit: bind every github-actions[bot] push on main to the Actions run that produced it.
Binding rules (all must hold): run id parsed from commit message (hint only); run.head_sha == push.before;
push.timestamp within [job.started_at, job.completed_at]. Output: per-push verdict and fetch-time bracket."""
import json, re, subprocess, sys, collections
S, R = sys.argv[1], sys.argv[2]
ev = [json.loads(l) for l in open(f"{S}/activity.jsonl")]
def api(path):
    return json.loads(subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True).stdout)
def msg(sha):
    r = subprocess.run(["git", "log", "-1", "--format=%s", sha], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None
out = collections.Counter(); rows = []
for e in ev:
    if e["activity_type"] != "push" or e["actor"]["login"] != "github-actions[bot]":
        continue
    m = msg(e["after"]); rid = re.search(r"run (\d+)\.(\d+)", m or "")
    if not rid:
        out["NO_RUN_ID_IN_MESSAGE"] += 1; rows.append((e["timestamp"], e["after"][:8], "NO_RUN_ID", m)); continue
    run = api(f"repos/{R}/actions/runs/{rid.group(1)}")
    jobs = api(f"repos/{R}/actions/runs/{rid.group(1)}/attempts/{rid.group(2)}/jobs")["jobs"]
    lo = min(j["started_at"] for j in jobs); hi = max(j["completed_at"] for j in jobs if j["completed_at"])
    ok_head = run["head_sha"] == e["before"]; ok_win = lo <= e["timestamp"] <= hi
    v = "BOUND" if ok_head and ok_win else f"FAIL(head={ok_head},window={ok_win})"
    out[v] += 1; rows.append((e["timestamp"], e["after"][:8], v, f"{run['name']} fetch>={lo} push={e['timestamp']}"))
for r in sorted(rows)[:3] + sorted(rows)[-3:]: print(r)
print(dict(out))
fails = [r for r in rows if r[2] != "BOUND"]
print("non-bound:", fails[:10])
