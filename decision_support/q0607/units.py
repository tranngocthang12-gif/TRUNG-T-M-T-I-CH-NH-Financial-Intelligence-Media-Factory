"""Typed quantities: explicit dimension, currency, power-of-ten scale and declared rounding."""
from dataclasses import dataclass
from decimal import Decimal

DIMS = frozenset({"money", "shares", "money_per_share", "ratio", "ratio_change_pp", "flag"})
SCALES = frozenset({0, 3, 6, 9})


@dataclass(frozen=True)
class Unit:
    dim: str
    currency: str | None
    scale_exp: int = 0

    def __post_init__(self):
        if self.dim not in DIMS:
            raise ValueError(f"unknown dimension {self.dim!r}")
        if type(self.scale_exp) is not int or self.scale_exp not in SCALES:
            raise ValueError("scale must be 10^0, 10^3, 10^6 or 10^9")
        money_like = self.dim in {"money", "money_per_share"}
        if money_like != (self.currency is not None):
            raise ValueError("currency is required exactly for money dimensions")
        if self.dim in {"ratio", "ratio_change_pp", "flag"} and self.scale_exp:
            raise ValueError("dimensionless quantities carry no scale")


@dataclass(frozen=True)
class Quantity:
    value: Decimal
    unit: Unit

    def __post_init__(self):
        if not isinstance(self.value, Decimal) or not self.value.is_finite():
            raise ValueError("quantity value must be a finite Decimal")

    def base(self) -> Decimal:
        return self.value.scaleb(self.unit.scale_exp)

    def same_kind(self, other: "Quantity") -> bool:
        return self.unit.dim == other.unit.dim and self.unit.currency == other.unit.currency


@dataclass(frozen=True)
class Rounding:
    """Declared by the source (e.g. 'rounded to the printed unit'). Missing => UNKNOWN (D-Q06-5).

    step_exp is in PRINTED units: printed values are multiples of 10**step_exp printed units.
    The absolute half-width in base units therefore moves with the reading's scale.
    """
    policy: str          # HALF_UP or EXACT
    step_exp: int = 0

    def __post_init__(self):
        if self.policy not in {"HALF_UP", "EXACT"} or type(self.step_exp) is not int:
            raise ValueError("rounding policy must be HALF_UP or EXACT with an integer step")

    def half_width_base(self, scale_exp: int) -> Decimal:
        return Decimal(0) if self.policy == "EXACT" else Decimal(5).scaleb(self.step_exp + scale_exp - 1)


def q(value, dim, currency=None, scale_exp=0) -> Quantity:
    return Quantity(Decimal(str(value)), Unit(dim, currency, scale_exp))
