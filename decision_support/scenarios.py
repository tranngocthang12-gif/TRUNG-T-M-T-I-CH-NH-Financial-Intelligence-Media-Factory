"""Deterministic, conditional linear macro scenarios; never causal forecasts.

Units are explicit, exact labels. An edge's coefficient has dimensions
``output_unit / input_unit``; the module never infers or converts units. A value
of 1 in ``percentage_points`` is therefore distinct from 1 in ``fraction``.
Evidence references explain the assumptions; their presence does not validate
the coefficients or establish causal identification.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from heapq import heapify, heappop, heappush
from math import fsum, isfinite
from numbers import Real
from typing import Any


CAVEAT = (
    "Linear conditional scenario with assumed coefficients and fixed lags; "
    "not an identified causal forecast, calibrated probability, valuation, "
    "or recommendation. No interaction effects or feedback loops are modeled."
)
ADDITIVE_WARNING = (
    "Converging paths are summed under an explicit additive assumption. "
    "Distinct graph paths are not proof of independent economic mechanisms; "
    "check overlapping exposures to avoid double counting."
)
MAX_PATH_CONTRIBUTIONS = 10_000


def _label(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError(f"{name} must be a nonempty label without outer whitespace")
    return value


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number, not bool")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite real number") from exc
    if not isfinite(result):
        raise ValueError(f"{name} must be a finite real number")
    return result


def _days(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


@dataclass(frozen=True)
class TransmissionEdge:
    """One assumed linear response; its lag adds to upstream lags in days."""

    source: str
    target: str
    coefficient: float
    input_unit: str
    output_unit: str
    lag_days: int
    mechanism: str
    evidence_refs: tuple[str, ...]
    status: str = field(default="ASSUMPTION", init=False)

    def __post_init__(self) -> None:
        for name in ("source", "target", "input_unit", "output_unit", "mechanism"):
            _label(getattr(self, name), name)
        if self.source == self.target:
            raise ValueError("self-loop edges are not allowed")
        object.__setattr__(self, "coefficient", _number(self.coefficient, "coefficient"))
        _days(self.lag_days, "lag_days")
        if isinstance(self.evidence_refs, (str, bytes)) or not isinstance(
            self.evidence_refs, Sequence
        ) or not self.evidence_refs:
            raise ValueError("evidence_refs must contain at least one reference label")
        refs = tuple(_label(ref, "evidence reference") for ref in self.evidence_refs)
        object.__setattr__(self, "evidence_refs", tuple(dict.fromkeys(refs)))


def propagate(
    shocks: Mapping[str, Mapping[str, Any]],
    edges: Sequence[TransmissionEdge],
    horizon_days: int,
) -> dict[str, Any]:
    """Propagate level changes along a DAG within a cumulative lag horizon.

    Every graph root must have an exogenous shock. A shock cannot also be an
    endogenous graph target, and unused shocks are rejected. Contributions
    arriving exactly at the horizon are included. Values are changes in the
    explicitly labeled units, not baseline levels or forecast probabilities.

    Distinct paths retain their provenance, including paths from the same root.
    Aggregate impacts are their conditional additive sum. No shock or edge is
    written to storage, and inputs are not mutated.
    """
    _days(horizon_days, "horizon_days")
    if not isinstance(shocks, Mapping) or not shocks:
        raise ValueError("shocks must be a nonempty mapping")
    if isinstance(edges, (str, bytes)) or not isinstance(edges, Sequence) or not edges:
        raise ValueError("edges must be a nonempty sequence of TransmissionEdge")

    node_units: dict[str, str] = {}
    outgoing: dict[str, list[TransmissionEdge]] = defaultdict(list)
    indegree: dict[str, int] = {}
    pairs: set[tuple[str, str]] = set()
    targets: set[str] = set()

    def register_unit(node: str, unit: str) -> None:
        if node in node_units and node_units[node] != unit:
            raise ValueError(
                f"unit mismatch for {node}: {node_units[node]!r} versus {unit!r}"
            )
        node_units[node] = unit

    for edge in edges:
        if not isinstance(edge, TransmissionEdge):
            raise ValueError("every edge must be a TransmissionEdge")
        pair = (edge.source, edge.target)
        if pair in pairs:
            raise ValueError(f"duplicate edge: {edge.source} -> {edge.target}")
        pairs.add(pair)
        register_unit(edge.source, edge.input_unit)
        register_unit(edge.target, edge.output_unit)
        outgoing[edge.source].append(edge)
        targets.add(edge.target)
        indegree.setdefault(edge.source, 0)
        indegree[edge.target] = indegree.get(edge.target, 0) + 1

    roots = set(indegree) - targets
    pending = sorted(roots)
    heapify(pending)
    remaining = indegree.copy()
    visited = 0
    while pending:
        node = heappop(pending)
        visited += 1
        for edge in outgoing.get(node, ()):
            remaining[edge.target] -= 1
            if remaining[edge.target] == 0:
                heappush(pending, edge.target)
    if visited != len(indegree):
        raise ValueError("transmission graph must be a DAG; cycle detected")

    normalized_shocks: dict[str, dict[str, Any]] = {}
    for name, shock in shocks.items():
        _label(name, "shock name")
        if not isinstance(shock, Mapping) or set(shock) != {"value", "unit"}:
            raise ValueError(f"shock {name} must contain exactly value and unit")
        unit = _label(shock["unit"], f"shock {name} unit")
        value = _number(shock["value"], f"shock {name} value")
        if name in targets:
            raise ValueError(f"shock {name} is also a graph target; ambiguous double count")
        if name not in roots:
            raise ValueError(f"unused or unknown shock source: {name}")
        register_unit(name, unit)
        normalized_shocks[name] = {"value": value, "unit": unit}
    missing = roots - set(normalized_shocks)
    if missing:
        raise ValueError(f"missing shocks for graph sources: {', '.join(sorted(missing))}")

    # Queue entries retain complete paths so cumulative lags and converging
    # contributions cannot be silently replaced by a single-node arrival time.
    queue = deque(
        (name, value["value"], (name,), 0, (), ())
        for name, value in sorted(normalized_shocks.items())
    )
    contributions: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    totals: dict[str, list[float]] = defaultdict(list)
    attempted_paths = 0
    while queue:
        node, value, path, elapsed, mechanisms, evidence_refs = queue.popleft()
        for edge in sorted(outgoing.get(node, ()), key=lambda item: item.target):
            attempted_paths += 1
            if attempted_paths > MAX_PATH_CONTRIBUTIONS:
                raise ValueError("scenario exceeds the supported path contribution limit")
            cumulative_lag = elapsed + edge.lag_days
            next_path = path + (edge.target,)
            if cumulative_lag > horizon_days:
                excluded.append({
                    "path": list(next_path),
                    "cumulative_lag_days": cumulative_lag,
                    "reason": "BEYOND_HORIZON",
                })
                continue
            contribution = _number(value * edge.coefficient, "propagated contribution")
            next_mechanisms = mechanisms + (edge.mechanism,)
            next_refs = tuple(dict.fromkeys(evidence_refs + edge.evidence_refs))
            contributions.append({
                "status": "ASSUMPTION",
                "source": path[0],
                "target": edge.target,
                "path": list(next_path),
                "value": contribution,
                "unit": edge.output_unit,
                "cumulative_lag_days": cumulative_lag,
                "mechanisms": list(next_mechanisms),
                "evidence_refs": list(next_refs),
            })
            totals[edge.target].append(contribution)
            queue.append((
                edge.target, contribution, next_path, cumulative_lag,
                next_mechanisms, next_refs,
            ))

    impacts: dict[str, dict[str, Any]] = {}
    for target, values in sorted(totals.items()):
        try:
            total = _number(fsum(values), f"aggregate impact for {target}")
        except OverflowError as exc:
            raise ValueError(f"nonfinite aggregate impact for {target}") from exc
        impacts[target] = {
            "value": total,
            "unit": node_units[target],
            "path_count": len(values),
        }
    contributions.sort(key=lambda item: (item["target"], item["source"], item["path"]))
    excluded.sort(key=lambda item: item["path"])
    return {
        "status": "ASSUMPTION",
        "horizon_days": horizon_days,
        "shocks": dict(sorted(normalized_shocks.items())),
        "path_contributions": contributions,
        "aggregate_impacts": impacts,
        "excluded_paths": excluded,
        "warnings": [ADDITIVE_WARNING],
        "caveat": CAVEAT,
    }
