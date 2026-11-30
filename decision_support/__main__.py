"""Offline entry point: python -m decision_support --demo or --case PRIVATE_CASE.json."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from .decision import evaluate_case
from .policy import ROOT, load_policy
from .scenarios import TransmissionEdge, propagate


def _constant(value):
    raise ValueError(f"Non-standard JSON number: {value}")


def load_case(path: Path) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=_constant, object_pairs_hook=unique)


def _code_version() -> dict:
    """Git identity only. Never read credentials or user financial files."""
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                             text=True, check=True, timeout=5).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                               text=True, check=True, timeout=5).stdout != ""
        return {"code_sha": sha, "working_tree_dirty": dirty}
    except (OSError, subprocess.SubprocessError):
        return {"code_sha": None, "working_tree_dirty": None}


def demo() -> dict:
    template = load_case(ROOT / "examples/decision_case.synthetic.json")
    policy = load_policy()
    cards = []
    for label, price, quantity, thesis, expiry in (
        ("qualified_price", 5000, 0, "VALID", False),
        ("wait_for_price", 10000, 0, "VALID", False),
        ("hold_existing_position", 10000, 1000, "VALID", False),
        ("reduce_valuation_gap", 20000, 1000, "VALID", False),
        ("exit_invalidated_thesis", 10000, 1000, "INVALID", False),
        ("expired_data_review", 5000, 0, "VALID", True),
    ):
        case = deepcopy(template)
        case["case_id"] = f"SYNTH_{label}"
        case["thesis"]["status"] = thesis
        values = {"price": price, "current_quantity": quantity,
                  "sector_exposure_value": quantity * price}
        for fact in case["facts"]:
            if fact["fact_id"] in values:
                fact["value"] = values[fact["fact_id"]]
        evaluated = "2026-12-10T00:00:00+00:00" if expiry else case["as_of"]
        cards.append(evaluate_case(case, policy, evaluated_at=evaluated))
    macro = propagate({"fx_change": {"value": 0.05, "unit": "fraction"}}, [
        TransmissionEdge("fx_change", "export_revenue", 0.6, "fraction", "fraction", 30,
                         "Assumed foreign-currency revenue exposure", ("SYNTHETIC:fx",)),
        TransmissionEdge("fx_change", "import_cost", 0.4, "fraction", "fraction", 30,
                         "Assumed imported input exposure", ("SYNTHETIC:fx",)),
        TransmissionEdge("export_revenue", "operating_profit", 1.5, "fraction", "fraction", 30,
                         "Assumed revenue operating leverage", ("SYNTHETIC:margin",)),
        TransmissionEdge("import_cost", "operating_profit", -1.0, "fraction", "fraction", 30,
                         "Assumed input-cost pressure", ("SYNTHETIC:margin",)),
    ], horizon_days=90)
    return {"synthetic_only": True, "economic_validation": "NOT_VALIDATED",
            "description": "Synthetic functional examples; these are not historical investment results",
            **_code_version(), "decisions": cards, "macro_scenario": macro}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--case", type=Path, help="Private local JSON case; output is stdout only")
    parser.add_argument("--evaluated-at", help="Explicit replay time with timezone; default is current UTC")
    args = parser.parse_args()
    try:
        if args.demo:
            if args.evaluated_at:
                parser.error("--demo uses its declared synthetic scenario times")
            result = demo()
        else:
            evaluated_at = args.evaluated_at or datetime.now(timezone.utc).isoformat()
            result = evaluate_case(load_case(args.case), load_policy(), evaluated_at=evaluated_at)
            result.update(_code_version())
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
