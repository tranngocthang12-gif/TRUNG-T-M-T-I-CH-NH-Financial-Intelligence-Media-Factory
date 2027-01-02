"""Pure, deterministic conditional decision cards for paper research.

This is an inspectable first strategy, not a learned investor or an order router.
DCF gaps are NOT forecasts of realized returns. Source meaning still requires review.
"""
import hashlib
import json
import math
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
from zoneinfo import ZoneInfo

from . import __version__
from .facts import Fact, FactBook, instant, number, synthetic_id
from .policy import Policy
from .valuation import (EXACT_DOMAINS, EXACT_MAX_TERMINAL, EXACT_MIN_SPREAD, MAX_TERMINAL_FRACTION, cash_path_exact, dcf,
                        dcf_exact, decision_spread_ok, exact, exact_text, expectation_surface, expectation_surface_exact,
                        horizons)

SCHEDULE_KEY = "receivable_schedule"   # G2: chỉ đường lịch phải thu đặt khóa này vào hồ sơ thẻ
UNIT_VND = 1_000_000                   # khung kiểm toán ghi tiền doanh nghiệp theo triệu đồng
CAUSES = ("THESIS_INVALIDATED", "POSITION", "SECTOR")      # thứ tự ưu tiên khi hai trần bằng nhau (R56)
UNCERTAIN_REASON = "THESIS_UNCERTAIN_NO_ADDITIONAL_RISK"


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
        (_evaluate_schedule if SCHEDULE_KEY in case else _evaluate)(case, policy, evaluated_at, card)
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


def _open_case(case, evaluated_at, card):
    """Phần mở hồ sơ dùng chung cho cả hai đường: lược đồ, miền giả lập, giờ, kỳ hạn, múi giờ."""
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
    return ticker, synthetic, now, until, currency, scope, calendar_timezone, tz, now.astimezone(tz).date()


def _portfolio_ids(case):
    portfolio = case["portfolio"]
    if not isinstance(portfolio, dict) or set(portfolio) != {"portfolio_id", "sector_id"} or "market_tradable" in case:
        raise ValueError("Schema v2 requires typed risk facts, not raw portfolio values or a raw tradability flag")
    portfolio_id = _text(portfolio["portfolio_id"], "portfolio_id")
    sector_id = _text(portfolio["sector_id"], "sector_id")
    if not (synthetic_id(portfolio_id) and synthetic_id(sector_id)):
        raise ValueError("Synthetic portfolio and sector require valid SYNTH_ namespaces")
    return portfolio_id, sector_id


def _thesis_texts(thesis):
    if thesis["status"] not in {"VALID", "INVALID", "UNCERTAIN"}:
        raise ValueError("Unknown thesis status")
    for key in ("reasons", "invalidation_conditions", "evidence_ids"):
        if not isinstance(thesis[key], list) or not thesis[key] or not all(isinstance(v, str) and v.strip() for v in thesis[key]):
            raise ValueError(f"thesis.{key} must be a nonempty string list")


def _evaluate(case, policy, evaluated_at, card):
    ticker, synthetic, now, until, currency, scope, calendar_timezone, tz, calendar_now = _open_case(case, evaluated_at, card)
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
    portfolio_id, sector_id = _portfolio_ids(case)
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
    _thesis_texts(thesis)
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


# ------------------------------------------------------------------ G2 (ADR-0069): đường quyết định có lịch phải thu
def _texts(value, unit=1):
    """Mọi phân số trong một khối kết quả thành chuỗi tối giản, sau khi chia `unit`; số nguyên JSON và ngày giữ nghĩa."""
    if isinstance(value, Fraction):
        return exact_text(value / unit)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _texts(v, unit) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_texts(v, unit) for v in value]
    return value


def _schedule_scenarios(rows, base_fcff, shares):
    """D12: miền của mọi kịch bản trước, rồi mới tới chênh r - g của từng kịch bản."""
    if base_fcff <= 0 or shares <= 0:
        return "DCF_BASIS_INVALID", None
    scenarios = []
    for row in rows:
        try:
            values = {k: exact(row[k], k, minimum=lo, maximum=hi) for k, (lo, hi) in EXACT_DOMAINS.items()}
        except (KeyError, ValueError):
            return "DCF_BASIS_INVALID", None
        scenarios.append({"name": row["name"], "years": row["years"], **values})
    if any(s["discount_rate"] - s["terminal_growth"] < EXACT_MIN_SPREAD for s in scenarios):
        return "SPREAD_INVALID", None
    return None, scenarios


def _schedule_value(case, view, read, price, today, card):
    """Một khung đọc: tiền từng ngày trên dòng gốc, DCF thuận trên dòng sau dời, lưới ngược chẩn đoán.
    Trả (mã lỗi | None, khung kiểm toán | None, các số mà bước chọn hành động cần)."""
    rules, terms = case["rules"], view["terms"]
    base_fcff, debt, shares = (exact(read(name), name) for name in ("base_fcff", "net_debt", "shares"))
    if horizons(case["valuation_scenarios"]) is None:
        return "HORIZON_INVALID", None, None
    error, scenarios = _schedule_scenarios(case["valuation_scenarios"], base_fcff, shares)
    if error:
        return error, None, None
    mos = exact(rules["margin_of_safety"], "margin_of_safety", minimum=0, maximum=Fraction(95, 100))
    cost = exact(rules["round_trip_cost"], "round_trip_cost", minimum=0, maximum=Fraction(1, 2))
    buy_gap = exact(rules["min_valuation_gap"], "min_valuation_gap", minimum=0)
    hold_gap = exact(rules["hold_gap"], "hold_gap", minimum=-1)
    if hold_gap >= buy_gap:
        raise ValueError("hold_gap must be below min_valuation_gap (hysteresis)")
    amount, due, old_due = exact(terms["amount"], "amount"), *(date.fromisoformat(terms[k]) for k in ("effective_due", "old_due"))
    moved = amount if due != old_due else Fraction(0)
    flows = [(date.fromisoformat(f["due"]), exact(f["amount"], "flow")) for f in view["flows"]]
    values, cash = [], []
    for s in scenarios:
        value = dcf_exact(base_fcff, s["growth"], s["years"], s["discount_rate"], s["terminal_growth"], debt, shares, moved)
        values.append(value)
        cash.append(cash_path_exact(opening=exact(view["free_cash"], "free_cash"), original=value["original"], amount=amount,
                                    due=due, flows=flows, today=today, origin=date.fromisoformat(view["origin"])))
    base = next(i for i, s in enumerate(scenarios) if s["name"] == "base")
    per_share = [v["value_per_share"] for v in values]
    ceiling, gap = min(per_share) * (1 - mos), per_share[base] / price - 1 - cost
    surface = expectation_surface_exact(price, base_fcff=base_fcff, years=scenarios[base]["years"], net_debt=debt, shares=shares,
                                        moved=moved, discount_rates=[s["discount_rate"] for s in scenarios],
                                        terminal_growths=[s["terminal_growth"] for s in scenarios])
    ratios = {"value_per_share", "pv_terminal_fraction"}        # đồng/cp và tỷ số, không quy về triệu đồng

    def rows(unit):
        return [{"name": s["name"], "assumptions": _texts({**{k: s[k] for k in EXACT_DOMAINS}, "years": s["years"]}),
                 **{k: _texts(x, 1 if k in ratios else unit) for k, x in v.items()}} for s, v in zip(scenarios, values)]

    summary = _texts({"value_range": [min(per_share), max(per_share)], "entry_ceiling": ceiling,
                      "valuation_gap_after_cost": gap})
    surface = _texts(surface)
    frame = {"frame": view["frame"], "effective_due": terms["effective_due"], "liquidity": _texts(cash, UNIT_VND),
             "valuation": {"scenarios": rows(UNIT_VND), **summary, "implied_expectations": surface}}
    if any(v["enterprise_value"] <= 0 for v in values):
        return "FORWARD_NONPOSITIVE", frame, None
    if any(v["pv_terminal_fraction"] > EXACT_MAX_TERMINAL for v in values):
        return "TERMINAL_DOMINANCE", frame, None
    card.update(valuation={"scenarios": rows(1), **summary, "gap_is_return_forecast": False, "diagnostic_only": True},
                implied_expectations=surface)
    return None, frame, {"ceiling": ceiling, "gap": gap, "buy_gap": buy_gap, "hold_gap": hold_gap,
                         "shortfall": any(c["first_negative"] is not None for c in cash)}


def _evaluate_schedule(case, policy, evaluated_at, card):
    """Thứ tự ở hợp đồng G2, 02A §3: trần độc lập trước mọi điểm có thể mất giá trị, rồi giá trị, rồi chọn MỘT quyền."""
    view, rules = case[SCHEDULE_KEY], case["rules"]
    ticker, synthetic, now, until, currency, scope, calendar_timezone, tz, today = _open_case(case, evaluated_at, card)
    # Trị số nằm trong hồ sơ dưới dạng chữ. FactBook kiểm định danh, kỳ, nguồn, giờ; số đọc riêng, không qua số thực.
    book = FactBook([Fact(**{**row, "value": 0}) for row in case["facts"]], case["as_of"], synthetic, calendar_timezone)
    values, bindings, used = {row["fact_id"]: row["value"] for row in case["facts"]}, case["fact_bindings"], set()
    portfolio_id, sector_id = _portfolio_ids(case)
    card["market_evidence"]["status"] = "SYNTHETIC_ONLY"
    market, periods = case["market_period"], case["financial_periods"]
    roles = {   # vai: (chỉ tiêu, kỳ, đơn vị, cơ sở kỳ, tiền tệ, thực thể, phạm vi)
        "base_fcff": ("normalized_fcff", periods["base_fcff"], "currency", "ANNUAL_NORMALIZED", currency, ticker, scope),
        "net_debt": ("net_debt", periods["net_debt"], "currency", "INSTANT", currency, ticker, scope),
        "shares": ("diluted_shares", periods["shares"], "shares", "INSTANT", "NONE", ticker, scope),
        "price": ("last_price", market, "currency_per_share", "INSTANT", currency, ticker, scope),
        "adv": ("average_daily_traded_value", market, "currency", "TRAILING_AVERAGE", currency, ticker, scope),
        "nav": ("portfolio_nav", market, "currency", "INSTANT", currency, portfolio_id, portfolio_id),
        "available_cash": ("available_cash", market, "currency", "INSTANT", currency, portfolio_id, portfolio_id),
        "current_quantity": ("position_quantity", market, "shares", "INSTANT", "NONE", ticker, portfolio_id),
        "sector_exposure_value": ("sector_exposure_value", market, "currency", "INSTANT", currency, sector_id, portfolio_id),
        "market_tradable": ("market_tradable", market, "flag", "INSTANT", "NONE", ticker, scope)}

    def read(name):
        metric, period, unit, basis, ccy, entity, fact_scope = roles[name]
        book.require(bindings[name], entity=entity, metric=metric, period_end=period, scope=fact_scope, unit=unit,
                     currency=ccy, period_basis=basis)
        used.add(bindings[name])
        return values[bindings[name]]

    # 1. Nguồn giá, vị thế, chính sách: thiếu thì không có trần nào để xuất.
    price, adv, nav, cash, sector = (exact(read(k), k, minimum=0)
                                     for k in ("price", "adv", "nav", "available_cash", "sector_exposure_value"))
    quantity, tradable = _integer(read("current_quantity"), "current_quantity"), read("market_tradable")
    if type(tradable) is not int or tradable not in (0, 1):
        raise ValueError("market_tradable fact must be integer 0 or 1")
    if price == 0 or nav == 0 or sector < price * quantity or sector + cash > nav:
        raise ValueError("Price, position, cash and NAV do not form one unlevered portfolio")
    max_market_age = number(rules["max_market_age_days"], "max_market_age_days", minimum=0, maximum=10)
    max_quote_age = number(rules["max_quote_age_hours"], "max_quote_age_hours", minimum=0, maximum=168)
    expiries = {"case": until, "market_period": _observation_expiry(market, max_market_age, tz)}
    for name in ("price", "adv", "nav", "available_cash", "current_quantity", "sector_exposure_value", "market_tradable"):
        expiries[name + "_availability"] = instant(book.facts[bindings[name]].available_at) + timedelta(hours=max_quote_age)
    if now > min(expiries.values()):
        raise ValueError("Market observation or risk snapshot is stale")
    weight, sector_weight, participation = (exact(rules[k], k, minimum=0, maximum=1) for k in (
        "max_position_weight", "max_sector_weight", "max_adv_participation"))
    lot, current = _integer(rules["lot_size"], "lot_size", 1), price * quantity
    daily_cap = lot * math.floor(adv * participation / (price * lot)) if tradable else 0
    raw_caps = {"POSITION": weight * nav / price, "SECTOR": max(Fraction(0), sector_weight * nav - (sector - current)) / price}
    if view["refuted"]:
        raw_caps["THESIS_INVALIDATED"] = Fraction(0)
    grounds = sorted(({"cause": c, "raw_cap": exact_text(raw), "cap": math.floor(raw), "by": view["deadline"]}
                      for c, raw in raw_caps.items() if quantity > raw), key=lambda g: (g["cap"], CAUSES.index(g["cause"])))
    reduce_qty = lot * math.ceil(Fraction(quantity - grounds[0]["cap"], lot)) if grounds else None

    # 2. Giá trị. Lỗi ở đây chỉ làm mất quyền mua và quyền bán theo giá, không làm mất trần ở bước 1.
    thesis, error, frame, value, bounds = case["thesis"], view["error"], None, None, None
    try:
        max_flow_age = number(rules["max_financial_age_days"], "max_financial_age_days", minimum=1, maximum=730)
        max_balance_age = number(rules["max_balance_age_days"], "max_balance_age_days", minimum=1, maximum=370)
        for name in ("base_fcff", "net_debt", "shares"):
            read(name)
            maximum = max_flow_age if name == "base_fcff" else max_balance_age
            expiries[name + "_period"] = _observation_expiry(periods[name], maximum, tz)
            if (today - date.fromisoformat(periods[name])).days > maximum:
                raise ValueError(f"{name} observation period is stale")
        cost = exact(rules["round_trip_cost"], "round_trip_cost", minimum=0, maximum=Fraction(1, 2))
        # R44 chỉ dùng tỷ trọng mục tiêu cho mua, không dùng để tính trần giảm.
        target = exact(rules["target_weight"], "target_weight", minimum=0, maximum=1)
        bounds = [target * nav - current, weight * nav - current, sector_weight * nav - sector, cash / (1 + cost),
                  adv * participation]
        _thesis_texts(thesis)
        if set(thesis["evidence_ids"]) - set(book.facts) or not used <= set(thesis["evidence_ids"]):
            raise ValueError("Thesis evidence must cite exactly known facts and cover all valuation and risk facts")
        if error is None:
            error, frame, value = _schedule_value(case, view, read, price, today, card)
    except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
        error = error or f"INPUT_REVIEW_REQUIRED: {exc}"
        card.pop("valuation", None)
    valid_until = min(expiries.values())
    card.update(valid_until=valid_until.isoformat(), validity_limits={k: v.isoformat() for k, v in expiries.items()},
                source_fact_ids=sorted(used), thesis=thesis, simulated_market_tradable=bool(tradable),
                risk_limits={"max_position_value": exact_text(weight * nav), "max_sector_value": exact_text(sector_weight * nav),
                             "max_daily_trade_value": exact_text(adv * participation)})

    # 3. Chọn đúng một quyền. INVALID tự khai mà không có phép bác đã xác thực thì xử như UNCERTAIN (D5).
    status = thesis.get("status") if isinstance(thesis, dict) else None
    uncertain = status != "VALID" and not (view["refuted"] and status == "INVALID")
    buy_quantity = lot * math.floor(max(Fraction(0), min(bounds)) / (price * lot)) if bounds else 0
    value_exit = value is not None and value["gap"] <= value["hold_gap"]
    right, proposed, risk = None, 0, "PASS"
    if grounds:
        refuted = grounds[0]["cause"] == "THESIS_INVALIDATED"
        action, reasons = ("EXIT", ["THESIS_INVALIDATED"]) if refuted else ("REDUCE", ["PORTFOLIO_LIMIT_EXCEEDED"])
        if uncertain and not refuted:
            reasons.append("THESIS_REVIEW_REQUIRED_KNOWN_RISK_LIMIT_STILL_APPLIES")
        right, proposed = "MANDATORY", reduce_qty
    elif error or uncertain:
        action, reasons, risk = "NEEDS_REVIEW", [error or UNCERTAIN_REASON], "BLOCKED"
    elif quantity and value_exit:
        action, reasons, right, proposed = "REDUCE", ["VALUATION_GAP_NO_LONGER_JUSTIFIES_POSITION"], "VOLUNTARY", quantity
    elif value["shortfall"]:
        action, reasons, risk = "NEEDS_REVIEW", ["CASH_SHORTFALL"], "BLOCKED"
    elif view["refuted"]:
        action, reasons = "WAIT", ["THESIS_INVALIDATED"]
    elif price <= value["ceiling"] and value["gap"] >= value["buy_gap"] and buy_quantity > 0 and tradable:
        action, reasons, right, proposed = "BUY", ["PRICE_THESIS_AND_PORTFOLIO_CONDITIONS_MET"], "BUY", buy_quantity
    elif quantity:
        action, reasons = "HOLD", ["THESIS_VALID_NO_QUALIFIED_ADDITION_OR_EXIT"]
    else:
        action, risk = "WAIT", "BLOCKED" if not tradable or not buy_quantity else "PASS"
        reasons = ["MARKET_NOT_TRADABLE" if not tradable else "RISK_OR_LOT_CAPACITY_ZERO" if not buy_quantity
                   else "WAIT_FOR_PRICE_OR_VALUATION_GAP"]
    first, eligible = reasons[0], min(proposed, daily_cap)
    if proposed and not eligible:
        reasons, risk = [*reasons, "NO_DAILY_EXECUTION_CAPACITY_INTENT_ONLY"], "BLOCKED"
    elif eligible < proposed:
        reasons = [*reasons, "DAILY_EXECUTION_CAPPED_BY_LIQUIDITY"]
    card.update(action=action, reasons=reasons, risk_gate=risk, proposed_quantity=proposed,
                simulated_daily_eligible_quantity=eligible)

    # 4. Cờ dừng trước Q12 và một mã duy nhất cho hồ sơ kiểm toán.
    outlives = right in ("BUY", "VOLUNTARY") and instant(view["intent_expires_at"]) > valid_until
    stop = "INTENT_OUTLIVES_EVIDENCE" if outlives else "DAILY_CAP_STOP" if eligible < proposed else None
    shortfall = value is not None and value["shortfall"]
    card[SCHEDULE_KEY] = {
        "frame": frame, "error": error, "right": right, "stop": stop,
        "reason": (stop if outlives else error or (UNCERTAIN_REASON if uncertain else "CASH_SHORTFALL" if shortfall
                                                   else stop or first)),
        "buy_bounds": _texts(bounds), "daily_cap": daily_cap,
        "reduction": {"primary": grounds[0]["cause"] if grounds else None, "grounds": grounds, "N": reduce_qty,
                      "value_secondary": bool(grounds) and value_exit, "V": quantity if right == "VOLUNTARY" else None}}
    if action != "NEEDS_REVIEW" and value is not None:
        card["wait_conditions"] = {"price_at_or_below": exact_text(value["ceiling"]), "review_on": card["valid_until"],
                                   "invalidate_on": list(thesis["invalidation_conditions"])}
