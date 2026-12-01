"""Mutation testing of the PR #155 guards.

Usage: python -I mutate.py <mutant_worktree> <python> <cases.json> <pr_baseline_out.json>
For each mutant: apply textual change, run (a) the PR's two test files, (b) only the 3 PR-added/changed tests,
(c) oracle-free invariants over the adversarial battery, (d) regression diff vs PR baseline. Then restore.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

wt, py, cases_path, base_out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
HERE = Path(__file__).resolve().parent
D, F = "decision_support/decision.py", "decision_support/facts.py"
MUTANTS = [
    ("M01 drop case_id namespace", D, "synthetic_id(ticker) and synthetic_id(case_id)", "synthetic_id(ticker)"),
    ("M02 drop ticker namespace regex", D, "synthetic_id(ticker) and synthetic_id(case_id)", "synthetic_id(case_id)"),
    ("M03 drop portfolio/sector guard", D, "if not (synthetic_id(portfolio_id) and synthetic_id(sector_id)):", "if False:"),
    ("M04 drop fact entity namespace", F, "synthetic and not (synthetic_id(self.entity)\n", "synthetic and not (True\n"),
    ("M05 drop fact source_id namespace", F, 'and re.fullmatch(r"SYNTHETIC_[A-Za-z0-9][A-Za-z0-9_-]*", self.source_id)', "and True"),
    ("M06 drop fact locator namespace", F, 'and re.fullmatch(r"synthetic:[^\\s]+", self.source_locator)', "and True"),
    ("M07 weaken locator to synthetic:.*", F, 'r"synthetic:[^\\s]+"', 'r"synthetic:.*"'),
    ("M08 weaken source to SYNTHETIC.*", F, 'r"SYNTHETIC_[A-Za-z0-9][A-Za-z0-9_-]*"', 'r"SYNTHETIC.*"'),
    ("M09 weaken synthetic_id to SYNTH_.*", F, 'r"SYNTH_[A-Za-z0-9][A-Za-z0-9_-]*"', 'r"SYNTH_.*"'),
    ("M10 revert daily_executable_quantity=eligible", D,
     'card["simulated_daily_eligible_quantity"] = eligible\n',
     'card["simulated_daily_eligible_quantity"] = eligible\n        card["daily_executable_quantity"] = eligible\n'),
    ("M11 revert execution_available=eligible>0", D,
     'card["simulated_daily_eligible_quantity"] = eligible\n',
     'card["simulated_daily_eligible_quantity"] = eligible\n        card["execution_available"] = eligible > 0\n'),
    ("M12 revert market_tradable=tradable", D,
     'card["simulated_market_tradable"] = tradable\n',
     'card["simulated_market_tradable"] = tradable\n    card["market_tradable"] = tradable\n'),
    ("M13 real_case_authorized True at init", D,
     '"market_evidence": {"status": "UNVALIDATED", "real_case_authorized": False}',
     '"market_evidence": {"status": "UNVALIDATED", "real_case_authorized": True}'),
    ("M14 SYNTHETIC_ONLY status set before namespace checks", D,
     '    now, as_of, until = instant(evaluated_at)',
     '    card["market_evidence"]["status"] = "SYNTHETIC_ONLY" if synthetic else "UNVALIDATED"\n    now, as_of, until = instant(evaluated_at)'),
    ("M15 simulated eligible ignores daily cap", D,
     "eligible = math.floor(min(card[\"proposed_quantity\"], daily_cap) / lot) * lot",
     "eligible = math.floor(card[\"proposed_quantity\"] / lot) * lot"),
    ("M16 cap ignores non-tradable flag", D,
     "daily_cap = math.floor(adv * participation / price / lot) * lot if tradable else 0",
     "daily_cap = math.floor(adv * participation / price / lot) * lot"),
    ("M17 except block keeps simulated_market_tradable", D,
     "execution_available=False, market_tradable=False, simulated_market_tradable=None,",
     "execution_available=False, market_tradable=False,"),
    ("M18 except block keeps simulated eligible qty", D,
     "daily_executable_quantity=0, simulated_daily_eligible_quantity=0,\n",
     "daily_executable_quantity=0,\n"),
    ("M19 real path skips raise (acts on real cases)", D,
     '        raise ValueError("REAL_CASE_PIT_ADAPTER_NOT_READY: verified market and portfolio inputs required")',
     '        pass'),
    ("M20 synthetic flag decoupled from ticker prefix", D,
     "if type(synthetic) is not bool or synthetic != ticker.startswith(\"SYNTH_\"):",
     "if type(synthetic) is not bool:"),
]
NEW_TESTS = ["tests/test_decision_support.py::DecisionSupportTests::test_qualified_synthetic_case_buys_within_limits",
             "tests/test_decision_support.py::DecisionSupportTests::test_synthetic_source_and_identity_namespaces_cannot_be_mixed",
             "tests/test_decision_support.py::DecisionSupportTests::test_cli_json_distinguishes_simulation_from_executable_quantity"]


def run(cmd):
    return subprocess.run(cmd, cwd=wt, capture_output=True, text=True)


# discover real name of the clean-BUY test (first test in class) for NEW_TESTS
names = re.findall(r"def (test_\w+)", (wt / "tests/test_decision_support.py").read_text())
NEW_TESTS[0] = f"tests/test_decision_support.py::DecisionSupportTests::{names[0]}"

SID = re.compile(r"SYNTH_[A-Za-z0-9][A-Za-z0-9_-]*")
cases = {c["id"]: c for c in json.load(open(cases_path, encoding="utf-8"))}
base = {r["id"]: r for r in json.load(open(base_out, encoding="utf-8"))["results"]}
sys.path.insert(0, str(HERE))


def invariant_violations(res):
    import analyze_lib
    return analyze_lib.violations(cases, res)


rows = []
for name, path, old, new in MUTANTS:
    target = wt / path
    text = target.read_text()
    assert text.count(old) == 1, (name, text.count(old))
    target.write_text(text.replace(old, new))
    try:
        full = run([py, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_decision_support.py", "tests/test_market_evidence.py"])
        newt = run([py, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", *NEW_TESTS])
        out = HERE / "out_mut.json"
        r = run([py, "-I", str(HERE / "run_cases.py"), str(wt), cases_path, str(out)])
        res = {x["id"]: x for x in json.load(open(out, encoding="utf-8"))["results"]}
        inv = invariant_violations(res)
        diff = sum(1 for k in res if json.dumps(res[k].get("card"), sort_keys=True, default=str)
                   != json.dumps(base[k].get("card"), sort_keys=True, default=str) or res[k].get("escaped") != base[k].get("escaped"))
        rows.append((name, full.returncode != 0, newt.returncode != 0, sum(inv.values()) > 0,
                     ",".join(sorted(k for k, v in inv.items() if v)), diff))
    finally:
        target.write_text(text)
print(f"{'mutant':52} {'PR suites':>9} {'PR new3':>8} {'invariants':>10} {'diff_vs_base':>12}  violated")
for name, a, b, c, kinds, d in rows:
    print(f"{name:52} {'KILL' if a else 'live':>9} {'KILL' if b else 'live':>8} {'KILL' if c else 'live':>10} {d:>12}  {kinds}")
