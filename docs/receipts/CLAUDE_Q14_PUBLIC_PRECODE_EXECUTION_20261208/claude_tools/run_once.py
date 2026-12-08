"""Claude single-execution recorder (outside any packet). Runs one child command exactly once,
captures raw stdout/stderr to a separate evidence directory with exclusive create, and records
before/after SHA256 snapshots of the named roots. Refuses to run twice for the same label.
Usage: python3 -I run_once.py <label> <evidence_dir> <cwd> <snapshot_root>[,<root>...] -- <argv...>
"""
import datetime, hashlib, json, os, pathlib, platform, subprocess, sys, time

label, evdir, cwd, roots = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4].split(",")
assert sys.argv[5] == "--"
argv = sys.argv[6:]
evdir.mkdir(parents=True, exist_ok=True)
marker = evdir / (label + ".started")
with marker.open("xb") as f:  # exactly-once guard
    f.write(datetime.datetime.now(datetime.timezone.utc).isoformat().encode() + b"\n")

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def snap():
    out = {}
    for r in roots:
        r = pathlib.Path(r)
        for p in sorted(r.rglob("*")):
            if p.is_file(): out[str(p.relative_to(r.parent))] = sha(p)
    return out

env = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1", "PYTHONIOENCODING": "utf-8"}
env.pop("PYTHONPATH", None)
before = snap()
t0 = datetime.datetime.now(datetime.timezone.utc); m0 = time.monotonic()
res = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=1200)
dt = time.monotonic() - m0
after = snap()
for name, data in ((label + ".stdout", res.stdout), (label + ".stderr", res.stderr), (label + ".exit", (str(res.returncode) + "\n").encode())):
    with (evdir / name).open("xb") as f: f.write(data)
exe = pathlib.Path(argv[0]).resolve()
meta = {"label": label, "argv": [pathlib.Path(argv[0]).name] + argv[1:], "executable_path": str(exe), "executable_sha256": sha(exe),
        "cwd_basename": cwd.name, "env_overrides": {"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONPATH": "<removed>"},
        "other_PYTHON_env_names": sorted(k for k in os.environ if k.startswith("PYTHON") and k not in ("PYTHONPATH",)),
        "host": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()},
        "started_utc": t0.isoformat(), "wall_seconds": round(dt, 3), "exit": res.returncode,
        "stdout_bytes": len(res.stdout), "stdout_sha256": hashlib.sha256(res.stdout).hexdigest(),
        "stderr_bytes": len(res.stderr), "stderr_sha256": hashlib.sha256(res.stderr).hexdigest(),
        "snapshot_files": len(before), "unchanged": before == after,
        "changed": sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)), "before": before, "after": after}
with (evdir / (label + ".process.json")).open("xb") as f:
    f.write((json.dumps(meta, indent=2, sort_keys=True) + "\n").encode())
print(json.dumps({k: v for k, v in meta.items() if k not in ("before", "after")}, indent=1, sort_keys=True))
