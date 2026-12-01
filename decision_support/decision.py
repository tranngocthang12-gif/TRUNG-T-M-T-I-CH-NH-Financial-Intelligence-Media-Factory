"""Pure, deterministic conditional decision cards for paper research.

This is an inspectable first strategy, not a learned investor or an order router.
DCF gaps are NOT forecasts of realized returns. Source meaning still requires review.
"""
import hashlib
import json
import math
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from . import __version__
from .facts import Fact, FactBook, instant, number, synthetic_id
from .policy import Policy
from .valuation import dcf, expectation_surface, decision_spread_ok, MAX_TERMINAL_FRACTION


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _observation_expiry(period, max_days, tz):
    # Age checks use local calendar dates and integer elapsed days.
    boundary = date.fromisoformat(period) + timedelta(days=math.floor(max_days) + 1)
    return (datetime.combine(boundary, time.min, tzinfo=tz).astimezone(timezone.utc)
            - timedelta(microseconds=1))


def evaluate_case(case: dict, policy: Policy, *, evaluated_at: str) -> dict:
    """Produce a paper decision or NEEDS_REVIEW; never writes a ledger or submits an order."""
    policy.require("conditional_decisions")
    if not isinstance(case, dict):
        raise ValueError("Case must be an object")
    # Non-standard JSON (NaN, Infinity) is refused, including in otherwise unused fields.
    serialized = json.dumps(case, sort_keys=True, ensure_ascii=False, allow_nan=False)
    card = {"schema_version": 2, "case_id": case.get("case_id"), "ticker": case.get("ticker"),
            "as_of": case.get("as_of"), "evaluated_at": evaluated_at, "valid_until": None,
            "requested_valid_until": case.get("valid_until"),
            "mode": "paper", "software_version": __version__, "economic_validation": "NOT_VALIDATED",
            "input_sha256": hashlib.sha256(serialized.encode()).hexdigest(),
            "action": "NEEDS_REVIEW", "reasons": [], "proposed_quantity": 0,
            "daily_executable_quantity": 0, "simulated_daily_eligible_quantity": 0,
            "execution_available": False, "live_order_authorized": False,
            "market_tradable": False, "simulated_market_tradable": None,
            "market_evidence": {"status": "UNVALIDATED", "real_case_authorized": False},
            "risk_gate": "BLOCKED", "limitations": [
                "Source review is declared input; this module does not prove the cited table's meaning",
                "DCF and macro assumptions are conditional, not calibrated return probabilities",
                "No broker routing, actual fills, correlation model or validated investment edge"]}
    try:
        _evaluate(case, policy, evaluated_at, card)
    except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
        card.update(action="NEEDS_REVIEW", proposed_quantity=0, risk_gate="BLOCKED",
                    daily_executable_quantity=0, simulated_daily_eligible_quantity=0,
                    execution_available=False, market_tradable=False, simulated_market_tradable=None,
                    valid_until=None,
                    reasons=[f"INPUT_REVIEW_REQUIRED: {exc}"])
    if "valuation" in card:
        card["valuation"]["diagnostic_only"] = card["risk_gate"] != "PASS" or card["action"] == "NEEDS_REVIEW"
    if card["risk_gate"] != "PASS" or card["action"] == "NEEDS_REVIEW":
        card.pop("wait_conditions", None)
    return card


def _evaluate(case, policy, evaluated_at, card):
    if type(case.get("schema_version")) is not int or case["schema_version"] != 2:
        raise ValueError("Unsupported case schema")
    case_id = _text(case["case_id"], "case_id")
    ticker = _text(case["ticker"], "ticker")
    synthetic = case["synthetic"]
    if type(synthetic) is not bool or synthetic != ticker.startswith("SYNTH_"):
        raise ValueError("Synthetic cases require an explicit boolean and a SYNTH_ ticker")
    if synthetic and not (synthetic_id(ticker) and synthetic_id(case_id)):
        raise ValueError("Synthetic case_id and ticker require valid SYNTH_ namespaces")
    now, as_of, until = instant(evaluated_at), instant(case["as_of"]), instant(case["valid_until"])
    if not as_of <= now <= until:
        raise ValueError("Case is future-dated or expired")
    horizon = _integer(case["horizon_days"], "horizon_days", 1)
    if horizon > 3650:
        raise ValueError("horizon_days exceeds supported range")
    card.update(synthetic=synthetic, horizon_days=horizon)
    # Q05-A: no verified market/portfolio source adapter exists yet.
    # Do not accept caller-asserted REVIEWED/positive-volume flags as PIT proof.
    if not synthetic:
        card["market_evidence"]["status"] = "PIT_ADAPTER_NOT_READY"
        raise ValueError("REAL_CASE_PIT_ADAPTER_NOT_READY: verified market and portfolio inputs required")
    currency = _text(case["currency"], "currency")
    scope = _text(case["scope"], "scope")
    calendar_timezone = _text(case["calendar_timezone"], "calendar_timezone")
    tz = ZoneInfo(calendar_timezone)
    calendar_now = now.astimezone(tz).date()
    facts = [Fact(**row) for row in case["facts"]]
    book = FactBook(facts, case["as_of"], synthetic, calendar_timezone)
    bindings = case["fact_bindings"]

    used = set()

    def require(name, metric, period, unit, basis, ccy=currency, *, entity=ticker, fact_scope=scope):
        fid = bindings[name]
        value = book.require(fid, entity=entity, metric=metric, period_end=period,
                             scope=fact_scope, unit=unit, currency=ccy, period_basis=basis)
        used.add(fid)
        return value

    periods, market_period = case["financial_periods"], case["market_period"]
    base_fcff = require("base_fcff", "normalized_fcff", periods["base_fcff"], "currency", "ANNUAL_NORMALIZED")
    debt = require("net_debt", "net_debt", periods["net_debt"], "currency", "INSTANT")
    shares = require("shares", "diluted_shares", periods["shares"], "shares", "INSTANT", "NONE")
    price = number(require("price", "last_price", market_period, "currency_per_share", "INSTANT"), "price", minimum=1e-12)
    adv = number(require("adv", "average_daily_traded_value", market_period, "currency", "TRAILING_AVERAGE"), "adv", minimum=0)
    portfolio = case["portfolio"]
    if not isinstance(portfolio, dict) or set(portfolio) != {"portfolio_id", "sector_id"} or "market_tradable" in case:
        raise ValueError("Schema v2 requires typed risk facts, not raw portfolio values or a raw tradability flag")
    portfolio_id = _text(portfolio["portfolio_id"], "portfolio_id")
    sector_id = _text(portfolio["sector_id"], "sector_id")
    if not (synthetic_id(portfolio_id) and synthetic_id(sector_id)):
        raise ValueError("Synthetic portfolio and sector require valid SYNTH_ namespaces")
    card["market_evidence"]["status"] = "SYNTHETIC_ONLY"
    nav = number(require("nav", "portfolio_nav", market_period, "currency", "INSTANT",
                         entity=portfolio_id, fact_scope=portfolio_id), "nav", minimum=1e-12)
    cash = number(require("available_cash", "available_cash", market_period, "currency", "INSTANT",
                          entity=portfolio_id, fact_scope=portfolio_id), "available_cash", minimum=0, maximum=nav)
    require("current_quantity", "position_quantity", market_period, "shares", "INSTANT", "NONE",
            fact_scope=portfolio_id)
    quantity = _integer(book.facts[bindings["current_quantity"]].value, "current_quantity")
    current = number(quantity * price, "position_value", minimum=0)
    sector = number(require("sector_exposure_value", "sector_exposure_value", market_period, "currency", "INSTANT",
                            entity=sector_id, fact_scope=portfolio_id),
                    "sector_exposure_value", minimum=current, maximum=nav)
    require("market_tradable", "market_tradable", market_period, "flag", "INSTANT", "NONE")
    tradable_raw = book.facts[bindings["market_tradable"]].value
    if type(tradable_raw) is not int or tradable_raw not in (0, 1):
        raise ValueError("market_tradable fact must be integer 0 or 1")
    tradable = bool(tradable_raw)
    rules = case["rules"]
    max_flow_age = number(rules["max_financial_age_days"], "max_financial_age_days", minimum=1, maximum=730)
    max_balance_age = number(rules["max_balance_age_days"], "max_balance_age_days", minimum=1, maximum=370)
    max_market_age = number(rules["max_market_age_days"], "max_market_age_days", minimum=0, maximum=10)
    expiries = {"case": until}
    for name in ("base_fcff", "net_debt", "shares"):
        maximum = max_flow_age if name == "base_fcff" else max_balance_age
        if (calendar_now - date.fromisoformat(periods[name])).days > maximum:
            raise ValueError(f"{name} observation period is stale")
        expiries[name + "_period"] = _observation_expiry(periods[name], maximum, tz)
    if (calendar_now - date.fromisoformat(market_period)).days > max_market_age:
        raise ValueError("Market observation period is stale even if recently received")
    expiries["market_period"] = _observation_expiry(market_period, max_market_age, tz)
    max_age = number(rules["max_quote_age_hours"], "max_quote_age_hours", minimum=0, maximum=168)
    for name in ("price", "adv", "nav", "available_cash", "current_quantity", "sector_exposure_value", "market_tradable"):
        fact = book.facts[bindings[name]]
        expiry = instant(fact.available_at) + timedelta(hours=max_age)
        if now > expiry:
            raise ValueError(f"{name} quote or risk snapshot is stale")
        expiries[name + "_availability"] = expiry
    effective_until = min(expiries.values())
    if now > effective_until:
        raise ValueError("Effective evidence validity has expired")
    card["valid_until"] = effective_until.isoformat()
    card["validity_limits"] = {key: value.isoformat() for key, value in expiries.items()}
    thesis = case["thesis"]
    if thesis["status"] not in {"VALID", "INVALID", "UNCERTAIN"}:
        raise ValueError("Unknown thesis status")
    for key in ("reasons", "invalidation_conditions", "evidence_ids"):
        if not isinstance(thesis[key], list) or not thesis[key] or not all(isinstance(v, str) and v.strip() for v in thesis[key]):
            raise ValueError(f"thesis.{key} must be a nonempty string list")
    cited = set(thesis["evidence_ids"])
    if cited - set(book.facts):
        raise ValueError("Thesis references a missing fact")
    if not used <= cited:
        raise ValueError("Thesis evidence does not cover all valuation and risk facts: " + ", ".join(sorted(used - cited)))
    scenarios = case["valuation_scenarios"]
    if not isinstance(scenarios, list) or not 2 <= len(scenarios) <= 10:
        raise ValueError("Use 2 to 10 named valuation scenarios")
    values, names = [], set()
    for scenario in scenarios:
        name = _text(scenario["name"], "scenario.name")
        if name in names:
            raise ValueError("Duplicate valuation scenario")
        names.add(name)
        if not decision_spread_ok(scenario["discount_rate"], scenario["terminal_growth"]):
            raise ValueError(f"{name}: DCF discount/terminal spread below paper decision floor")
        value = dcf(base_fcff, scenario["growth"], scenario["years"],
                    scenario["discount_rate"], scenario["terminal_growth"], debt, shares)
        if value["pv_terminal_fraction"] > MAX_TERMINAL_FRACTION:
            raise ValueError(f"{name}: terminal value dominance exceeds paper decision ceiling")
        values.append({"name": name, **value})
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
                          "gap_is_return_forecast": False, "diagnostic_only": True},
                source_fact_ids=sorted(used), thesis=thesis,
                implied_expectations=expectation_surface(price, base_fcff=base_fcff,
                    years=base["assumptions"]["years"], net_debt=debt, shares=shares,
                    discount_rates=sorted(set(v["assumptions"]["discount_rate"] for v in values)),
                    terminal_growths=sorted(set(v["assumptions"]["terminal_growth"] for v in values)),
                    decision_screen=True))
    if sector + cash > nav * (1 + 1e-10):
        raise ValueError("Cash and sector holdings exceed unlevered portfolio NAV")
    max_position = number(rules["max_position_weight"], "max_position_weight", minimum=0, maximum=1) * nav
    max_sector = number(rules["max_sector_weight"], "max_sector_weight", minimum=0, maximum=1) * nav
    target = number(rules["target_weight"], "target_weight", minimum=0, maximum=1) * nav
    participation = number(rules["max_adv_participation"], "max_adv_participation", minimum=0, maximum=1)
    lot = _integer(rules["lot_size"], "lot_size", 1)
    # This is a fixture assumption, never evidence that the market is executable.
    card["simulated_market_tradable"] = tradable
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
        card["simulated_daily_eligible_quantity"] = eligible
        # No simulated capacity may be represented as actual executable quantity.
        # Both daily_executable_quantity and execution_available remain fail-closed.
        if eligible == 0:
            card["risk_gate"] = "BLOCKED"
            card["reasons"].append("NO_DAILY_EXECUTION_CAPACITY_INTENT_ONLY")
        elif eligible < card["proposed_quantity"]:
            card["reasons"].append("DAILY_EXECUTION_CAPPED_BY_LIQUIDITY")
        if card["proposed_quantity"] % lot:
            card["reasons"].append("ODD_LOT_RESIDUAL_REQUIRES_SEPARATE_EXECUTION_POLICY")
    card["wait_conditions"] = {"price_at_or_below": entry_ceiling,
                               "review_on": card["valid_until"],
                               "invalidate_on": list(thesis["invalidation_conditions"])}
