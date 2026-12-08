"""Claude single-execution recorder for documented examples (outside the checkout). Runs one command exactly once
with the documented environment (only PYTHONPATH removed), optional stdin file, captures raw stdout/stderr with
exclusive create, and SHA256 snapshots the checkout before/after.
Usage: python3 -I run_plain.py <label> <evidence_dir> <cwd> <stdin_file|-> -- <argv...>
"""
import datetime, hashlib, json, os, pathlib, subprocess, sys, time
label, evdir, cwd, stdin_file = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4]
assert sys.argv[5] == "--"; argv = sys.argv[6:]
evdir.mkdir(parents=True, exist_ok=True)
with (evdir / (label + ".started")).open("xb") as f: f.write(datetime.datetime.now(datetime.timezone.utc).isoformat().encode() + b"\n")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def snap(): return {str(p.relative_to(cwd)): sha(p) for p in sorted(cwd.rglob("*")) if p.is_file()}
env = dict(os.environ); env.pop("PYTHONPATH", None)
stdin = None if stdin_file == "-" else pathlib.Path(stdin_file).read_bytes()
before = snap(); t0 = datetime.datetime.now(datetime.timezone.utc); m0 = time.monotonic()
res = subprocess.run(argv, cwd=cwd, env=env, input=stdin, capture_output=True, timeout=1200)
dt = time.monotonic() - m0; after = snap()
for n, d in ((".stdout", res.stdout), (".stderr", res.stderr), (".exit", (str(res.returncode) + "\n").encode())):
    with (evdir / (label + n)).open("xb") as f: f.write(d)
exe = pathlib.Path(argv[0]).resolve()
meta = {"label": label, "argv": [pathlib.Path(argv[0]).name] + argv[1:], "executable": str(exe), "executable_sha256": sha(exe),
        "stdin_sha256": None if stdin is None else hashlib.sha256(stdin).hexdigest(), "stdin_bytes": None if stdin is None else len(stdin),
        "env": "inherited container env; PYTHONPATH removed; no PYTHONHASHSEED override",
        "PYTHON_env_names": sorted(k for k in env if k.startswith("PYTHON")), "started_utc": t0.isoformat(), "wall_seconds": round(dt, 3),
        "exit": res.returncode, "stdout_bytes": len(res.stdout), "stdout_sha256": hashlib.sha256(res.stdout).hexdigest(),
        "stderr_bytes": len(res.stderr), "stderr_sha256": hashlib.sha256(res.stderr).hexdigest(),
        "checkout_files": len(before), "checkout_unchanged": before == after,
        "changed": sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))}
with (evdir / (label + ".process.json")).open("xb") as f: f.write((json.dumps(meta, indent=2, sort_keys=True) + "\n").encode())
print(json.dumps(meta, indent=1, sort_keys=True))
