"""Typed facts prevent accidental metric/period/unit substitution, not false source attestations.

The reviewer still has to check the cited table against the source. A hash and a
declared REVIEWED flag alone do not prove the financial meaning of a statement.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
import math
import re
from zoneinfo import ZoneInfo


def number(value, name: str, *, minimum=None, maximum=None) -> float:
    if type(value) not in (int, float):
        raise ValueError(f"{name}: a finite number is required")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name}: number is outside supported range") from exc
    if not math.isfinite(value):
        raise ValueError(f"{name}: a finite number is required")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name}: below minimum {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name}: above maximum {maximum}")
    return value


def instant(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string with timezone")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Invalid timestamp: {value!r}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Timezone is required")
    return dt.astimezone(timezone.utc)


def synthetic_id(value: str) -> bool:
    """Namespace check, not authentication of the underlying data."""
    return isinstance(value, str) and re.fullmatch(r"SYNTH_[A-Za-z0-9][A-Za-z0-9_-]*", value) is not None


@dataclass(frozen=True)
class Fact:
    fact_id: str
    entity: str
    metric: str
    period_start: str
    period_end: str
    period_basis: str
    scope: str
    unit: str
    currency: str
    value: float
    available_at: str
    source_id: str
    source_sha256: str
    source_locator: str
    review_status: str

    def validate(self, as_of: str, synthetic: bool, calendar_timezone: str = "Asia/Ho_Chi_Minh") -> None:
        for key in ("fact_id", "entity", "metric", "scope", "unit", "currency", "source_id", "source_locator"):
            if not isinstance(getattr(self, key), str) or not getattr(self, key).strip():
                raise ValueError(f"Fact {key} must be nonempty")
        number(self.value, self.fact_id)
        if not isinstance(self.source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.source_sha256):
            raise ValueError(f"{self.fact_id}: source SHA-256 required")
        if instant(self.available_at) > instant(as_of):
            raise ValueError(f"{self.fact_id}: source was unavailable at decision time")
        tz = ZoneInfo(calendar_timezone)
        start, end = date.fromisoformat(self.period_start), date.fromisoformat(self.period_end)
        if start > end or end > instant(as_of).astimezone(tz).date():
            raise ValueError(f"{self.fact_id}: historical fact has a future period")
        if instant(self.available_at).astimezone(tz).date() < end:
            raise ValueError(f"{self.fact_id}: availability precedes the observation period")
        if self.period_basis not in {"ANNUAL_NORMALIZED", "INSTANT", "TRAILING_AVERAGE"}:
            raise ValueError(f"{self.fact_id}: unsupported period basis")
        if self.period_basis == "INSTANT" and start != end:
            raise ValueError(f"{self.fact_id}: instant balances require one observation date")
        if self.period_basis == "ANNUAL_NORMALIZED" and not 350 <= (end - start).days <= 380:
            raise ValueError(f"{self.fact_id}: annual FCFF requires an explicit annual source window")
        allowed = {"SYNTHETIC"} if synthetic else {"REVIEWED"}
        if self.review_status not in allowed:
            raise ValueError(f"{self.fact_id}: unreviewed or mixed synthetic/real fact")
        if synthetic and not (synthetic_id(self.entity)
                              and re.fullmatch(r"SYNTHETIC_[A-Za-z0-9][A-Za-z0-9_-]*", self.source_id)
                              and re.fullmatch(r"synthetic:[^\s]+", self.source_locator)):
            raise ValueError(f"{self.fact_id}: synthetic entity, source and locator namespaces required")
        if not synthetic and (self.entity.startswith("SYNTH_") or self.source_id.upper().startswith("SYNTHETIC")
                              or self.source_locator.lower().startswith("synthetic:")):
            raise ValueError(f"{self.fact_id}: synthetic provenance cannot be relabeled as real")


class FactBook:
    def __init__(self, facts: list[Fact], as_of: str, synthetic: bool, calendar_timezone: str = "Asia/Ho_Chi_Minh"):
        self.facts = {}
        for fact in facts:
            fact.validate(as_of, synthetic, calendar_timezone)
            if fact.fact_id in self.facts:
                raise ValueError(f"Duplicate fact: {fact.fact_id}")
            self.facts[fact.fact_id] = fact

    def require(self, fact_id: str, *, entity: str, metric: str, period_end: str,
                scope: str, unit: str, currency: str, period_basis: str) -> float:
        if fact_id not in self.facts:
            raise ValueError(f"Missing fact: {fact_id}")
        fact = self.facts[fact_id]
        for key, wanted in {"entity": entity, "metric": metric, "period_end": period_end,
                            "scope": scope, "unit": unit, "currency": currency, "period_basis": period_basis}.items():
            if getattr(fact, key) != wanted:
                raise ValueError(f"{fact_id}: {key} is {getattr(fact, key)!r}, expected {wanted!r}")
        return float(fact.value)
