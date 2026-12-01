"""Evaluate a case battery against the decision_support package located at <repo_root>.

Usage: python -I run_cases.py <repo_root> <cases.json> <out.json>
Records the returned card, or the escaping exception type/message (no card).
"""
import json
import sys
from pathlib import Path

root, cases_path, out_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(root))
from decision_support import __version__  # noqa: E402
from decision_support.decision import evaluate_case  # noqa: E402
from decision_support.policy import load_policy  # noqa: E402

policy = load_policy(root)
results = []
for item in json.loads(cases_path.read_text(encoding="utf-8")):
    rec = {"id": item["id"], "family": item["family"]}
    try:
        card = evaluate_case(item["case"], policy, evaluated_at=item["evaluated_at"] or "2026-11-30T09:00:00Z")
        json.dumps(card, allow_nan=False)  # output must stay strict JSON
        rec["card"] = card
    except Exception as exc:  # noqa: BLE001 - we want to see every escape
        rec["escaped"] = f"{type(exc).__name__}: {exc}"[:300]
    results.append(rec)
out_path.write_text(json.dumps({"version": __version__, "root": str(root), "results": results},
                               ensure_ascii=False, default=str), encoding="utf-8")
print(__version__, len(results), "evaluated")
