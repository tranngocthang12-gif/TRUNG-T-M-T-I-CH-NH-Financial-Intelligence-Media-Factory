"""Bind every bot push to a run WITHOUT trusting the commit message: candidate runs whose job window
contains the push timestamp; accept if exactly one candidate and either run.head_sha == push.before or
push.before is a commit pushed earlier in the same run (multi-commit run). Read-only."""
import json, subprocess, sys, collections
S, R = sys.argv[1], sys.argv[2]
ev = sorted((json.loads(l) for l in open(f"{S}/activity.jsonl")), key=lambda e: e["timestamp"])
def api(path):
    return json.loads(subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True).stdout)
runs_by_day, jobs_cache = {}, {}
def runs_on(day):
    if day not in runs_by_day:
        acc, page = [], 1
        while True:
            b = api(f"repos/{R}/actions/runs?created={day}&per_page=100&page={page}")["workflow_runs"]
            acc += b
            if len(b) < 100: break
            page += 1
        runs_by_day[day] = acc
    return runs_by_day[day]
def window(run):
    k = (run["id"], run["run_attempt"])
    if k not in jobs_cache:
        jobs = api(f"repos/{R}/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs")["jobs"]
        st = [j["started_at"] for j in jobs if j.get("started_at")]; en = [j["completed_at"] for j in jobs if j.get("completed_at")]
        jobs_cache[k] = (min(st), max(en)) if st and en else None
    return jobs_cache[k]
from datetime import datetime, timedelta
res = collections.Counter(); pushed_by_run = collections.defaultdict(set); detail = []
for e in ev:
    if e["activity_type"] != "push" or e["actor"]["login"] != "github-actions[bot]": continue
    t = e["timestamp"]; d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    days = {(d - timedelta(hours=h)).date().isoformat() for h in (0, 6)}
    cands = []
    for day in days:
        for run in runs_on(day):
            if run["created_at"] > t: continue
            w = window(run)
            if w and w[0] <= t <= w[1]: cands.append((run, w))
    good = [(r, w) for r, w in cands if r["head_sha"] == e["before"] or e["before"] in pushed_by_run[r["id"]]]
    if len(good) == 1:
        r, w = good[0]; pushed_by_run[r["id"]].add(e["after"]); res["BOUND"] += 1
        detail.append((t, e["after"][:8], r["name"], w[0]))
    else:
        res[f"UNBOUND(cands={len(cands)},good={len(good)})"] += 1
        detail.append((t, e["after"][:8], "UNBOUND", [c[0]["name"] for c in cands]))
print(dict(res))
print([x for x in detail if x[2] == "UNBOUND"][:8])
print("TESTS-BOUND:", [x for x in detail if x[2] == "Tests"])
print("names:", collections.Counter(x[2] for x in detail))
