"""Inspectable FCFF DCF and conditional market-implied growth. No price forecasting claim."""
import math

from .facts import number

# Provisional paper-decision stability guardrails, not economic laws or calibrated alpha.
MIN_DECISION_SPREAD = 0.01
MAX_TERMINAL_FRACTION = 0.99


def decision_spread_ok(discount_rate, terminal_growth):
    r = number(discount_rate, "discount_rate", minimum=0.0001, maximum=1)
    g = number(terminal_growth, "terminal_growth", minimum=-0.5, maximum=0.5)
    spread = r - g
    return spread > 0 and (spread >= MIN_DECISION_SPREAD or
                           math.isclose(spread, MIN_DECISION_SPREAD, rel_tol=0, abs_tol=1e-12))


def dcf(base_fcff: float, growth: float, years: int, discount_rate: float,
        terminal_growth: float, net_debt: float, shares: float) -> dict:
    base_fcff = number(base_fcff, "base_fcff", minimum=0)
    growth = number(growth, "growth", minimum=-0.95, maximum=2)
    r = number(discount_rate, "discount_rate", minimum=0.0001, maximum=1)
    g = number(terminal_growth, "terminal_growth", minimum=-0.5, maximum=0.5)
    debt = number(net_debt, "net_debt")
    shares = number(shares, "shares", minimum=1e-12)
    if type(years) is not int or not 1 <= years <= 30:
        raise ValueError("years must be an integer from 1 to 30")
    if r <= g:
        raise ValueError("discount_rate must exceed terminal_growth")
    if base_fcff == 0:
        raise ValueError("This narrow DCF requires positive normalized base FCFF")
    cash_flows = [base_fcff * (1 + growth) ** year for year in range(1, years + 1)]
    pv_flows = sum(cf / (1 + r) ** year for year, cf in enumerate(cash_flows, 1))
    pv_terminal = cash_flows[-1] * (1 + g) / (r - g) / (1 + r) ** years
    enterprise = number(pv_flows + pv_terminal, "enterprise_value")
    if enterprise <= 0:
        raise ValueError("DCF underflow: enterprise value is outside the supported numeric scale")
    equity = number(enterprise - debt, "equity_value")
    return {"method": "FCFF_DCF", "enterprise_value": enterprise, "equity_value": equity,
            "value_per_share": number(max(0.0, equity) / shares, "value_per_share"),
            "equity_nonpositive": equity <= 0,
            "pv_terminal_fraction": pv_terminal / enterprise, "forecast_fcff": cash_flows,
            "assumptions": {"growth": growth, "years": years, "discount_rate": r,
                            "terminal_growth": g, "net_debt": debt, "shares": shares},
            "interpretation": "Conditional model value, not a calibrated price forecast"}


def implied_growth(price: float, *, base_fcff: float, years: int, discount_rate: float,
                   terminal_growth: float, net_debt: float, shares: float,
                   lower: float = -0.8, upper: float = 1.0) -> dict:
    """One solution conditional on all other inputs; not a uniquely observable market belief."""
    target = number(price, "price", minimum=1e-12)
    lower = number(lower, "lower", minimum=-0.95, maximum=2)
    upper = number(upper, "upper", minimum=-0.95, maximum=2)
    if lower >= upper:
        raise ValueError("Growth search bounds must be ordered")

    def value(growth):
        return dcf(base_fcff, growth, years, discount_rate, terminal_growth, net_debt, shares)["value_per_share"]

    low_price, high_price = value(lower), value(upper)
    common = {"discount_rate": discount_rate, "terminal_growth": terminal_growth,
              "years": years, "search_bounds": [lower, upper],
              "interpretation": "Growth conditional on fixed FCFF, debt, shares and discount assumptions"}
    if not low_price <= target <= high_price:
        return {**common, "status": "OUTSIDE_SEARCH_RANGE", "growth": None}
    lo, hi = lower, upper
    for _ in range(100):
        middle = (lo + hi) / 2
        if value(middle) < target:
            lo = middle
        else:
            hi = middle
    growth = (lo + hi) / 2
    return {**common, "status": "CONDITIONAL_SOLUTION", "growth": growth,
            "residual_price": value(growth) - target}


def expectation_surface(price: float, *, discount_rates: list[float], terminal_growths: list[float],
                        base_fcff: float, years: int, net_debt: float, shares: float,
                        decision_screen: bool = False) -> list[dict]:
    if not discount_rates or not terminal_growths:
        raise ValueError("Sensitivity axes must be nonempty")
    if len(discount_rates) * len(terminal_growths) > 100:
        raise ValueError("At most 100 assumption combinations are supported")
    rates = [number(r, "discount_rate", minimum=0.0001, maximum=1) for r in discount_rates]
    growths = [number(g, "terminal_growth", minimum=-0.5, maximum=0.5) for g in terminal_growths]
    result = []
    for r in rates:
        for g in growths:
            if r <= g:
                result.append({"status": "INVALID_ASSUMPTION_COMBINATION", "growth": None,
                               "discount_rate": r, "terminal_growth": g,
                               "reason": "discount_rate must exceed terminal_growth"})
            elif decision_screen and not decision_spread_ok(r, g):
                result.append({"status": "UNSTABLE_FOR_DECISION", "growth": None,
                               "discount_rate": r, "terminal_growth": g,
                               "reason": "Spread below paper decision floor"})
            else:
                result.append(implied_growth(price, base_fcff=base_fcff, years=years, discount_rate=r,
                                             terminal_growth=g, net_debt=net_debt, shares=shares))
    return result
