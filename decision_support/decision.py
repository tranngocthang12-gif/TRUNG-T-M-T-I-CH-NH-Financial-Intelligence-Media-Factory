"""Pure, deterministic conditional decision cards for paper research.

This is an inspectable first strategy, not a learned investor or an order router.
DCF gaps are NOT forecasts of realized returns. Source meaning still requires review.
"""
import hashlib
import json
import math
from datetime import date
from zoneinfo import ZoneInfo

from . import __version__
from .facts import Fact, FactBook, instant, number
from .policy import Policy
from .valuation import dcf, expectation_surface


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def evaluate_case(case: dict, policy: Policy, *, evaluated_at: str) -> dict:
    """Produce a paper decision or NEEDS_REVIEW; never writes a ledger or submits an order."""
    policy.require("conditional_decisions")
    if not isinstance(case, dict):
        raise ValueError("Case must be an object")
    # Non-standard JSON (NaN, Infinity) is refused, including in otherwise unused fields.
    serialized = json.dumps(case, sort_keys=True, ensure_ascii=False, allow_nan=False)
    card = {"schema_version": 1, "case_id": case.get("case_id"), "ticker": case.get("ticker"),
            "as_of": case.get("as_of"), "evaluated_at": evaluated_at, "valid_until": case.get("valid_until"),
            "mode": "paper", "software_version": __version__, "economic_validation": "NOT_VALIDATED",
            "input_sha256": hashlib.sha256(serialized.encode()).hexdigest(),
            "action": "NEEDS_REVIEW", "reasons": [], "proposed_quantity": 0,
            "daily_executable_quantity": 0,
            "execution_available": False, "live_order_authorized": False,
            "risk_gate": "BLOCKED", "limitations": [
                "Source review is declared input; this module does not prove the cited table's meaning",
                "DCF and macro assumptions are conditional, not calibrated return probabilities",
                "No broker routing, actual fills, correlation model or validated investment edge"]}
    try:
        _evaluate(case, policy, evaluated_at, card)
    except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
        card.update(action="NEEDS_REVIEW", proposed_quantity=0, risk_gate="BLOCKED",
                    daily_executable_quantity=0, execution_available=False, reasons=[f"INPUT_REVIEW_REQUIRED: {exc}"])
    return card


def _evaluate(case, policy, evaluated_at, card):
    if type(case.get("schema_version")) is not int or case["schema_version"] != 1:
        raise ValueError("Unsupported case schema")
    _text(case["case_id"], "case_id")
    ticker = _text(case["ticker"], "ticker")
    synthetic = case["synthetic"]
    if type(synthetic) is not bool or synthetic != ticker.startswith("SYNTH_"):
        raise ValueError("Synthetic cases require an explicit boolean and a SYNTH_ ticker")
    now, as_of, until = instant(evaluated_at), instant(case["as_of"]), instant(case["valid_until"])
    if not as_of <= now <= until:
        raise ValueError("Case is future-dated or expired")
    horizon = _integer(case["horizon_days"], "horizon_days", 1)
    if horizon > 3650:
        raise ValueError("horizon_days exceeds supported range")
    card.update(synthetic=synthetic, horizon_days=horizon)
    currency = _text(case["currency"], "currency")
    scope = _text(case["scope"], "scope")
    calendar_timezone = _text(case["calendar_timezone"], "calendar_timezone")
    calendar_now = now.astimezone(ZoneInfo(calendar_timezone)).date()
    facts = [Fact(**row) for row in case["facts"]]
    book = FactBook(facts, case["as_of"], synthetic, calendar_timezone)
    bindings = case["fact_bindings"]

    def require(name, metric, period, unit, basis, ccy=currency):
        return book.require(bindings[name], entity=ticker, metric=metric, period_end=period,
                            scope=scope, unit=unit, currency=ccy, period_basis=basis)

    periods, market_period = case["financial_periods"], case["market_period"]
    base_fcff = require("base_fcff", "normalized_fcff", periods["base_fcff"], "currency", "ANNUAL_NORMALIZED")
    debt = require("net_debt", "net_debt", periods["net_debt"], "currency", "INSTANT")
    shares = require("shares", "diluted_shares", periods["shares"], "shares", "INSTANT", "NONE")
    price = number(require("price", "last_price", market_period, "currency_per_share", "INSTANT"), "price", minimum=1e-12)
    adv = number(require("adv", "average_daily_traded_value", market_period, "currency", "TRAILING_AVERAGE"), "adv", minimum=0)
    rules = case["rules"]
    max_flow_age = number(rules["max_financial_age_days"], "max_financial_age_days", minimum=1, maximum=730)
    max_balance_age = number(rules["max_balance_age_days"], "max_balance_age_days", minimum=1, maximum=370)
    max_market_age = number(rules["max_market_age_days"], "max_market_age_days", minimum=0, maximum=10)
    for name in ("base_fcff", "net_debt", "shares"):
        maximum = max_flow_age if name == "base_fcff" else max_balance_age
        if (calendar_now - date.fromisoformat(periods[name])).days > maximum:
            raise ValueError(f"{name} observation period is stale")
    if (calendar_now - date.fromisoformat(market_period)).days > max_market_age:
        raise ValueError("Market observation period is stale even if recently received")
    max_age = number(rules["max_quote_age_hours"], "max_quote_age_hours", minimum=0, maximum=168)
    for name in ("price", "adv"):
        fact = book.facts[bindings[name]]
        age = (now - instant(fact.available_at)).total_seconds() / 3600
        if age > max_age:
            raise ValueError(f"{name} quote is stale")
    thesis = case["thesis"]
    if thesis["status"] not in {"VALID", "INVALID", "UNCERTAIN"}:
        raise ValueError("Unknown thesis status")
    for key in ("reasons", "invalidation_conditions", "evidence_ids"):
        if not isinstance(thesis[key], list) or not thesis[key] or not all(isinstance(v, str) and v.strip() for v in thesis[key]):
            raise ValueError(f"thesis.{key} must be a nonempty string list")
    if set(thesis["evidence_ids"]) - set(book.facts):
        raise ValueError("Thesis references a missing fact")
    scenarios = case["valuation_scenarios"]
    if not isinstance(scenarios, list) or not 2 <= len(scenarios) <= 10:
        raise ValueError("Use 2 to 10 named valuation scenarios")
    values, names = [], set()
    for scenario in scenarios:
        name = _text(scenario["name"], "scenario.name")
        if name in names:
            raise ValueError("Duplicate valuation scenario")
        names.add(name)
        values.append({"name": name, **dcf(base_fcff, scenario["growth"], scenario["years"],
                        scenario["discount_rate"], scenario["terminal_growth"], debt, shares)})
    if "base" not in names:
        raise ValueError("A named base scenario is required")
    conservative = min(v["value_per_share"] for v in values)
    optimistic = max(v["value_per_share"] for v in values)
    base = next(v for v in values if v["name"] == "base")
    mos = number(rules["margin_of_safety"], "margin_of_safety", minimum=0, maximum=0.95)
    cost = number(rules["round_trip_cost"], "round_trip_cost", minimum=0, maximum=0.5)
    buy_gap = number(rules["min_valuation_gap"], "min_valuation_gap", minimum=0)
    hold_gap = number(rules["hold_gap"], "hold_gap", minimum=-1)
    if hold_gap >= buy_gap:
        raise ValueError("hold_gap must be below min_valuation_gap (hysteresis)")
    entry_ceiling = conservative * (1 - mos)
    valuation_gap = number(base["value_per_share"] / price - 1 - cost, "valuation_gap")
    card.update(valuation={"scenarios": values, "value_range": [conservative, optimistic],
                          "entry_ceiling": entry_ceiling, "valuation_gap_after_cost": valuation_gap,
                          "gap_is_return_forecast": False},
                source_fact_ids=sorted(book.facts), thesis=thesis,
                implied_expectations=expectation_surface(price, base_fcff=base_fcff,
                    years=base["assumptions"]["years"], net_debt=debt, shares=shares,
                    discount_rates=sorted(set(v["assumptions"]["discount_rate"] for v in values)),
                    terminal_growths=sorted(set(v["assumptions"]["terminal_growth"] for v in values))))
    portfolio = case["portfolio"]
    nav = number(portfolio["nav"], "nav", minimum=1e-12)
    cash = number(portfolio["available_cash"], "available_cash", minimum=0, maximum=nav)
    quantity = _integer(portfolio["current_quantity"], "current_quantity")
    current = quantity * price
    sector = number(portfolio["sector_exposure_value"], "sector_exposure_value", minimum=current, maximum=nav)
    if sector + cash > nav * (1 + 1e-10):
        raise ValueError("Cash and sector holdings exceed unlevered portfolio NAV")
    max_position = number(rules["max_position_weight"], "max_position_weight", minimum=0, maximum=1) * nav
    max_sector = number(rules["max_sector_weight"], "max_sector_weight", minimum=0, maximum=1) * nav
    target = number(rules["target_weight"], "target_weight", minimum=0, maximum=1) * nav
    participation = number(rules["max_adv_participation"], "max_adv_participation", minimum=0, maximum=1)
    lot = _integer(rules["lot_size"], "lot_size", 1)
    tradable = case["market_tradable"]
    if type(tradable) is not bool:
        raise ValueError("market_tradable must be boolean")
    card["market_tradable"] = tradable
    card["risk_limits"] = {"max_position_value": max_position, "max_sector_value": max_sector,
                           "max_daily_trade_value": adv * participation}
    max_buy_value = max(0.0, min(target - current, max_position - current, max_sector - sector,
                                  cash / (1 + cost), adv * participation))
    buy_quantity = math.floor(max_buy_value / price / lot) * lot

    def decide(action, reason, proposed=0, risk="PASS"):
        card.update(action=action, reasons=[reason], proposed_quantity=proposed, risk_gate=risk)

    if thesis["status"] == "INVALID":
        decide("EXIT" if quantity else "WAIT", "THESIS_INVALIDATED", quantity)
    elif quantity and (current > max_position or sector > max_sector):
        excess = max(current - max_position, sector - max_sector)
        sell_quantity = min(quantity, math.ceil(excess / price / lot) * lot)
        decide("REDUCE", "PORTFOLIO_LIMIT_EXCEEDED", sell_quantity)
        if thesis["status"] == "UNCERTAIN":
            card["reasons"].append("THESIS_REVIEW_REQUIRED_KNOWN_RISK_LIMIT_STILL_APPLIES")
    elif thesis["status"] == "UNCERTAIN":
        decide("NEEDS_REVIEW", "THESIS_UNCERTAIN_NO_ADDITIONAL_RISK", risk="BLOCKED")
    elif quantity and valuation_gap <= hold_gap:
        decide("REDUCE", "VALUATION_GAP_NO_LONGER_JUSTIFIES_POSITION", quantity)
    elif price <= entry_ceiling and valuation_gap >= buy_gap and buy_quantity > 0 and tradable:
        decide("BUY", "PRICE_THESIS_AND_PORTFOLIO_CONDITIONS_MET", buy_quantity)
    elif quantity:
        decide("HOLD", "THESIS_VALID_NO_QUALIFIED_ADDITION_OR_EXIT")
    else:
        reason = ("MARKET_NOT_TRADABLE" if not tradable else "RISK_OR_LOT_CAPACITY_ZERO"
                  if buy_quantity == 0 else "WAIT_FOR_PRICE_OR_VALUATION_GAP")
        decide("WAIT", reason, risk="BLOCKED" if not tradable or buy_quantity == 0 else "PASS")
    if not tradable and card["action"] in {"REDUCE", "EXIT"}:
        card["reasons"].append("EXIT_INTENT_ONLY_MARKET_NOT_TRADABLE")
    if card["action"] in {"BUY", "REDUCE", "EXIT"}:
        daily_cap = math.floor(adv * participation / price / lot) * lot if tradable else 0
        eligible = math.floor(min(card["proposed_quantity"], daily_cap) / lot) * lot
        card["daily_executable_quantity"] = eligible
        card["execution_available"] = eligible > 0
        if eligible == 0:
            card["risk_gate"] = "BLOCKED"
            card["reasons"].append("NO_DAILY_EXECUTION_CAPACITY_INTENT_ONLY")
        elif eligible < card["proposed_quantity"]:
            card["reasons"].append("DAILY_EXECUTION_CAPPED_BY_LIQUIDITY")
        if card["proposed_quantity"] % lot:
            card["reasons"].append("ODD_LOT_RESIDUAL_REQUIRES_SEPARATE_EXECUTION_POLICY")
    card["wait_conditions"] = {"price_at_or_below": entry_ceiling,
                               "review_on": case["valid_until"],
                               "invalidate_on": list(thesis["invalidation_conditions"])}
