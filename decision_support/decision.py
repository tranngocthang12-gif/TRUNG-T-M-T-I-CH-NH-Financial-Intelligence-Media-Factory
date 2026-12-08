"""Pure, deterministic conditional decision cards for paper research.

This is an inspectable first strategy, not a learned investor or an order router.
DCF gaps are NOT forecasts of realized returns. Source meaning still requires review.

Schema v3 (Q05-Q10 delta, DRAFT): valuation and decision authority are separated. A v3 case carries an external
valuation input computed at the decision instant by a separate valuation function; this module does not value it,
it checks identity, time, units, guardrails and the equity bridge against its own balance facts, then applies the
SAME decision, staleness and risk rules as v2. Schema v2 is unchanged.

B1 (ADR-0032 B-01): an exposure increase (BUY) additionally needs an economic basis re-derived from numbers, never
from labels: for every registered scenario the Q09 implied growth on the declared domain at the gated price (unique,
stable root consistent with the forward value) and the Q08 explicit-path reconciliation, which must not flip the BUY
rule. A positive forward gap never overrides that veto; risk reduction is never blocked by it.
"""
from fractions import Fraction
import hashlib
import json
import math
import re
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


V2_VALUATION_BINDINGS = frozenset({"base_fcff", "net_debt", "shares"})
# v1 (Q05-Q10 PARKED candidate, never released) carried forward values only. v2 (B1) adds `economic_checks`
# (B-01): implied growth on the declared domain and explicit-path reconciliation per scenario. v1 is refused.
V3_VALUATION_SCHEMA = "Q09_VALUATION_INPUT_v2"
ECONOMIC_CONTRACT = "B01_ECONOMIC_BASIS_v1"
B01_VETO = "B01_ECONOMIC_VETO_NO_EXPOSURE_INCREASE"
ECONOMIC_CHECK_KEYS = frozenset({"name", "price", "forward_growth", "implied_growth", "forward_reverse",
                                 "reconciliation"})
IMPLIED_GROWTH_KEYS = frozenset({"status", "eligibility", "eligibility_reasons", "domain", "intervals",
                                 "value_slope_signs", "target_enterprise_value"})
RECONCILIATION_KEYS = frozenset({"status", "role", "enterprise_value", "difference", "value_per_share"})
V3_PROVENANCE = "Q09_RECOMPUTED_AT_DECISION"
V3_UNITS = {"enterprise_value": "VND", "value_per_share": "VND_PER_SHARE", "shares": "SHARES"}
# Fields of a diagnostic analysis card or of a price path: never a decision input, whatever the schema label says.
V3_FORBIDDEN_KEYS = frozenset({"diagnostic_only", "decision_authorized", "card_sha256", "q09", "reverse", "roots",
                               "price_path", "target_price", "expected_price", "price_forecast", "forecast_price",
                               "verification"})
V3_VERIFIED = "RECOMPUTED_FROM_Q06_FRAME"
_EXACT = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?|-?(0|[1-9][0-9]*)/[1-9][0-9]*", re.ASCII)


def _exact(value, name):
    if not isinstance(value, str) or len(value) > 200 or not _EXACT.fullmatch(value):
        raise ValueError(f"{name} must be an exact decimal or fraction string")
    return Fraction(value)


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


def _external_valuation(vi, claims, *, ticker, currency, periods, market_period, evaluated_at):
    """Schema v3: bind a valuation computed elsewhere to this case. Never values, never fits, never a price path."""
    if not isinstance(vi, dict) or vi.get("schema") != V3_VALUATION_SCHEMA:
        raise ValueError("valuation_input schema unsupported")
    bad = sorted(set(_keys(vi)) & V3_FORBIDDEN_KEYS)
    if bad:
        raise ValueError("valuation_input carries diagnostic-card or price-path fields: " + ", ".join(bad))
    prov = vi["provenance"]
    if not isinstance(prov, dict) or prov.get("kind") != V3_PROVENANCE:
        raise ValueError("valuation_input provenance must be a valuation recomputed at the decision instant")
    if prov.get("computed_at") != evaluated_at:
        raise ValueError("valuation_input was not computed at this decision instant")
    if vi["entity"] != ticker or vi["currency"] != currency:
        raise ValueError("valuation_input entity or currency differs from the case")
    if vi["units"] != V3_UNITS:
        raise ValueError("valuation_input units unsupported")
    if vi["value_is_price_forecast"] is not False:
        raise ValueError("A valuation is not a future market price path")
    if (vi["base_period_end"], vi["balance_date"], vi["valuation_date"]) != (
            periods["base_flow"], periods["balance"], market_period):
        raise ValueError("valuation_input periods differ from the case periods")
    if _exact(vi["other_claims"], "other_claims") != 0:
        raise ValueError("Other equity claims are not supported by schema v3")
    gross, cash = Fraction(claims["gross_debt"]), Fraction(claims["cash"])
    basic, dilutive = Fraction(claims["basic_shares"]), Fraction(claims["dilutive_shares"])
    if gross < 0 or cash < 0 or dilutive < 0 or basic + dilutive <= 0:
        raise ValueError("Balance claims outside the supported domain")
    scenarios = vi["scenarios"]
    if not isinstance(scenarios, list) or not 2 <= len(scenarios) <= 10:
        raise ValueError("Use 2 to 10 named valuation scenarios")
    values, names = [], set()
    for scenario in scenarios:
        name = _text(scenario["name"], "scenario.name")
        if name in names:
            raise ValueError("Duplicate valuation scenario")
        names.add(name)
        if scenario["status"] != "OK":
            raise ValueError(f"{name}: valuation status {scenario['status']!r} is not decision grade")
        rate, growth = _exact(scenario["discount_rate"], "discount_rate"), _exact(scenario["terminal_growth"], "terminal_growth")
        if not decision_spread_ok(float(rate), float(growth)):
            raise ValueError(f"{name}: DCF discount/terminal spread below paper decision floor")
        if _exact(scenario["pv_terminal_fraction"], "pv_terminal_fraction") > Fraction(str(MAX_TERMINAL_FRACTION)):
            raise ValueError(f"{name}: terminal value dominance exceeds paper decision ceiling")
        ev = _exact(scenario["enterprise_value"], f"{name}.enterprise_value")
        vps = _exact(scenario["value_per_share"], f"{name}.value_per_share")
        if ev - (gross - cash) != vps * (basic + dilutive):
            raise ValueError(f"{name}: EQUITY_BRIDGE_MISMATCH: value_per_share x (basic + dilutive shares) "
                             "must equal EV - gross debt + cash of this case")
        if vps <= 0:
            raise ValueError(f"{name}: equity value per share is not positive")
        values.append({"name": name, "value_per_share": float(vps), "value_per_share_exact": scenario["value_per_share"],
                       "enterprise_value_exact": scenario["enterprise_value"],
                       "input_digest": _text(scenario["input_digest"], "scenario.input_digest")})
    base_name = _text(vi["base_scenario"], "base_scenario")
    if base_name not in names:
        raise ValueError("A named base scenario is required")
    meta = {"source": "EXTERNAL_VALUATION_INPUT", "valuation_schema": V3_VALUATION_SCHEMA,
            "provenance_kind": V3_PROVENANCE, "base_scenario": base_name, "value_is_price_forecast": False,
            "implied_expectations": "NOT_COMPUTED: the v2 expectation surface is not computed for an external "
                                    "valuation; B-01 implied growth is in valuation.economic_basis",
            "equity_bridge": "value_per_share x (basic + dilutive) = EV - gross_debt + cash (exact)"}
    return values, next(v for v in values if v["name"] == base_name), meta


def _sign(x):
    return (x > 0) - (x < 0)


def economic_basis(checks, values, *, base_scenario, price, rules, claims=None):
    """B-01 economic basis of an exposure increase, RE-DERIVED from numbers (labels are checked, never trusted).

    `checks`: valuation_input["economic_checks"]; `values`: the bound scenarios (name, value_per_share_exact);
    `price`: the case market price; `claims`: the case balance claims (reconciliation equity bridge is exact).
    ELIGIBLE needs, for every scenario, a UNIQUE_ROOT with ALL_ROOTS_STABLE inside the declared domain, consistent
    with the forward value (sign of value - price equals slope x sign of forward growth - implied growth), and a
    computed reconciliation. An exposure increase is SUPPORTED only if, in addition, the BUY price/gap rule still
    holds on the reconciliation values. Malformed or unreproducible labels and a forward/implied-growth contradiction
    raise ValueError (model or input error), they never pass."""
    try:
        return _economic_basis(checks, values, base_scenario, price, rules, claims)
    except (TypeError, KeyError, AttributeError, ZeroDivisionError) as exc:
        raise ValueError(f"ECONOMIC_CHECK_SHAPE: {type(exc).__name__}: {exc}") from None


def _economic_basis(checks, values, base_scenario, price, rules, claims):
    if not isinstance(checks, list) or not checks:
        raise ValueError("ECONOMIC_CHECKS_MISSING: B-01 needs implied growth and reconciliation for every scenario")
    forward = {v["name"]: _exact(v["value_per_share_exact"], "value_per_share") for v in values}
    names = [c.get("name") if isinstance(c, dict) else None for c in checks]
    if len(set(names)) != len(names) or set(names) != set(forward):
        raise ValueError("ECONOMIC_CHECKS_SCENARIOS_DIFFER: exactly one check per registered scenario")
    px = Fraction(str(number(price, "price", minimum=1e-12)))
    reasons, scenarios, recon = [], {}, {}
    for c in checks:
        name = c["name"]
        if set(c) != ECONOMIC_CHECK_KEYS:
            raise ValueError(f"ECONOMIC_CHECK_SHAPE:{name}")
        if _exact(c["price"], "price") != px:
            raise ValueError(f"ECONOMIC_CHECK_PRICE_DIFFERS_FROM_CASE:{name}")
        g_fwd = _exact(c["forward_growth"], "forward_growth")
        ig = c["implied_growth"]
        if not isinstance(ig, dict) or set(ig) != IMPLIED_GROWTH_KEYS:
            raise ValueError(f"ECONOMIC_CHECK_SHAPE:{name}:implied_growth")
        status, elig = _text(ig["status"], "implied_growth.status"), _text(ig["eligibility"], "eligibility")
        dom = ig["domain"]
        if not isinstance(dom, list) or len(dom) != 2:
            raise ValueError(f"ECONOMIC_CHECK_SHAPE:{name}:domain")
        d_lo, d_hi = _exact(dom[0], "domain"), _exact(dom[1], "domain")
        if not isinstance(ig["intervals"], list) or not isinstance(ig["value_slope_signs"], list) \
                or not isinstance(ig["eligibility_reasons"], list):
            raise ValueError(f"ECONOMIC_CHECK_SHAPE:{name}:intervals")
        intervals = [(_exact(a, "g_lo"), _exact(b, "g_hi")) for a, b in ig["intervals"]]
        slopes = ig["value_slope_signs"]
        if len(slopes) != len(intervals) or any(type(x) is not int or x not in (-1, 0, 1) for x in slopes):
            raise ValueError(f"ECONOMIC_CHECK_SHAPE:{name}:value_slope_signs")
        if any(not d_lo <= a <= b <= d_hi for a, b in intervals):
            raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:interval outside the declared domain")
        if status in ("UNIQUE_ROOT", "MULTIPLE_ROOTS"):
            if (status == "UNIQUE_ROOT") != (len(intervals) == 1) or not intervals:
                raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:root count")
            if elig not in ("ALL_ROOTS_STABLE", "ROOTS_NEED_REVIEW") or \
                    (elig == "ALL_ROOTS_STABLE") != (ig["eligibility_reasons"] == []):
                raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:eligibility")
        elif intervals or elig != "NOT_APPLICABLE":
            raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:no root but intervals or eligibility")
        relation = "NOT_APPLICABLE"
        if status == "UNIQUE_ROOT":
            (g_lo, g_hi), slope = intervals[0], slopes[0]
            dv = _sign(forward[name] - px)
            dg = 1 if g_fwd > g_hi else -1 if g_fwd < g_lo else 0
            relation = "NOT_DETERMINED" if slope == 0 or dg == 0 else \
                ("CONSISTENT" if dv == slope * dg else "INCONSISTENT")
        if c["forward_reverse"] != relation:
            raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:forward_reverse")
        if relation == "INCONSISTENT":
            raise ValueError(f"ECONOMIC_MODEL_INCONSISTENT:{name}: forward value and implied growth disagree")
        rc = c["reconciliation"]
        if not isinstance(rc, dict) or set(rc) != RECONCILIATION_KEYS:
            raise ValueError(f"ECONOMIC_CHECK_SHAPE:{name}:reconciliation")
        rc_status = _text(rc["status"], "reconciliation.status")
        if rc_status == "OK":
            if rc["role"] != "RECONCILIATION_ONLY_NOT_ADDED":
                raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:reconciliation role")
            ev, vps = _exact(rc["enterprise_value"], "reconciliation.ev"), _exact(rc["value_per_share"], "reconciliation.vps")
            _exact(rc["difference"], "reconciliation.difference")
            if claims is not None:
                gross, cash = Fraction(claims["gross_debt"]), Fraction(claims["cash"])
                shares = Fraction(claims["basic_shares"]) + Fraction(claims["dilutive_shares"])
                if ev - (gross - cash) != vps * shares:
                    raise ValueError(f"{name}: EQUITY_BRIDGE_MISMATCH: reconciliation value per share")
            recon[name] = vps
        elif any(rc[k] is not None for k in ("enterprise_value", "difference", "value_per_share")):
            raise ValueError(f"ECONOMIC_LABEL_NOT_REPRODUCED:{name}:reconciliation values without status OK")
        if status != "UNIQUE_ROOT":
            reasons.append(f"IMPLIED_GROWTH_{status}:{name}")
        elif elig != "ALL_ROOTS_STABLE":
            reasons.append(f"IMPLIED_GROWTH_{elig}:{name}")
        elif relation != "CONSISTENT":
            reasons.append(f"FORWARD_IMPLIED_GROWTH_{relation}:{name}")
        if rc_status != "OK":
            reasons.append(f"RECONCILIATION_{rc_status}:{name}")
        scenarios[name] = {"implied_growth_status": status, "eligibility": elig, "forward_reverse": relation,
                           "reconciliation_status": rc_status}
    exposure = list(reasons)
    if not reasons:
        mos, cost, buy_gap = (Fraction(str(number(rules[k], k))) for k in
                              ("margin_of_safety", "round_trip_cost", "min_valuation_gap"))
        if not (px <= min(recon.values()) * (1 - mos) and recon[base_scenario] / px - 1 - cost >= buy_gap):
            exposure.append("RECONCILIATION_FLIPS_EXPOSURE_DECISION")
    return {"contract": ECONOMIC_CONTRACT, "status": "ELIGIBLE" if not reasons else "NOT_ELIGIBLE",
            "reasons": reasons, "exposure_increase": "SUPPORTED" if not exposure else "NOT_SUPPORTED",
            "exposure_reasons": exposure, "scenarios": scenarios,
            "labels_trusted": "NONE: implied-growth and reconciliation labels re-derived from numbers"}


def _limit_reduction(quantity, current, sector, max_position, max_sector, price, lot):
    """Shared by the REDUCE branch and `risk_reduction_plan` (same float expressions as v2)."""
    excess = max(current - max_position, sector - max_sector)
    return min(quantity, math.ceil(excess / price / lot) * lot)


def _daily_cap(adv, participation, price, lot, tradable):
    return math.floor(adv * participation / price / lot) * lot if tradable else 0


def risk_reduction_plan(market: dict, rules: dict) -> dict:
    """ADR-0032 B-01, last clause: a risk-limit reduction that does not depend on thesis or valuation.

    Inputs are the K5-gated market/portfolio projection (q0607 `Market` fields) and the case rules; the formulas are
    the ones of the REDUCE branch and of the daily capacity of `_evaluate`. Simulated eligible quantity only: never an
    order, never a fill; actual executable quantity is always 0. Invalid inputs raise ValueError."""
    if not isinstance(market, dict) or not isinstance(rules, dict):
        raise ValueError("risk reduction needs a market projection and rules")
    price = number(market["price"], "price", minimum=1e-12)
    adv = number(market["adv"], "adv", minimum=0)
    nav = number(market["nav"], "nav", minimum=1e-12)
    quantity = _integer(market["quantity"], "quantity")
    if type(market["tradable"]) is not int or market["tradable"] not in (0, 1):
        raise ValueError("tradable must be integer 0 or 1")
    tradable = bool(market["tradable"])
    current = number(quantity * price, "position_value", minimum=0)
    sector = number(market["sector_value"], "sector_value", minimum=0)
    max_position = number(rules["max_position_weight"], "max_position_weight", minimum=0, maximum=1) * nav
    max_sector = number(rules["max_sector_weight"], "max_sector_weight", minimum=0, maximum=1) * nav
    participation = number(rules["max_adv_participation"], "max_adv_participation", minimum=0, maximum=1)
    lot = _integer(rules["lot_size"], "lot_size", 1)
    required = bool(quantity and (current > max_position or sector > max_sector))
    proposed = _limit_reduction(quantity, current, sector, max_position, max_sector, price, lot) if required else 0
    cap = _daily_cap(adv, participation, price, lot, tradable)
    eligible = math.floor(min(proposed, cap) / lot) * lot if required else 0
    return {"required": required, "proposed_quantity": proposed, "simulated_daily_eligible_quantity": eligible,
            "daily_capacity": cap, "tradable": tradable, "position_value": current,
            "max_position_value": max_position, "sector_value": sector, "max_sector_value": max_sector,
            "residual_position_value_after_simulation": (quantity - eligible) * price,
            "actual_executable_quantity": 0}


def _canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _verify_recomputed(case, claims, book, bindings, evaluated_at, q06_store, q06_frame):
    """Trust boundary of schema 3. Nothing the caller declares is trusted: not the valuation, not a provenance label,
    digest, hash or token. The valuation is RECOMPUTED with the single Q08/Q09 path on the Q06 frame under evaluation
    (the frame itself must be derivable from the store: as-of base reading or one confuser-library reading); the
    supplied valuation and the balance facts of the case must be reproduced exactly. Any failure fails closed."""
    if q06_store is None or q06_frame is None:
        raise ValueError("VALUATION_UNVERIFIED: schema v3 recomputes the valuation from the Q06 store and the frame "
                         "under evaluation; a caller-supplied valuation, provenance label, hash or token is never trusted")
    from .q05q10_chain import recompute_valuation       # lazy: the chain module imports constants from this module
    try:
        out = recompute_valuation(q06_store, q06_frame, case, evaluated_at)
    except Exception as exc:                            # noqa: BLE001 - any failure fails closed, never passes
        raise ValueError(f"VALUATION_NOT_RECOMPUTABLE_FROM_Q06_FRAME: {type(exc).__name__}: {exc}") from None
    if _canon(out["valuation_input"]) != _canon(case["valuation_input"]):
        raise ValueError("VALUATION_INPUT_NOT_REPRODUCED_FROM_Q06_FRAME: the supplied valuation differs from the "
                         "valuation recomputed on the frame under evaluation")
    for name in ("gross_debt", "cash", "basic_shares", "dilutive_shares"):
        fact = book.facts[bindings[name]]
        if Fraction(str(claims[name])) != Fraction(out["balance"][name]) or \
                fact.source_sha256 != out["balance_sources"][name]:
            raise ValueError(f"BALANCE_FACT_NOT_REPRODUCED_FROM_Q06_FRAME: {name}")
    return {"status": V3_VERIFIED, "reading": out["reading"], "store_namespace": out["store_namespace"],
            "store_chain_head_at_decision": out["store_head"], "q06_version_ids_sha256": out["q06_version_ids_sha256"],
            "assumptions_sha256": out["assumptions_sha256"],
            "caller_declarations_trusted": "NONE: valuation, provenance labels, digests and tokens are recomputed"}


def evaluate_case(case: dict, policy: Policy, *, evaluated_at: str, q06_store=None, q06_frame=None) -> dict:
    """Produce a paper decision or NEEDS_REVIEW; never writes a ledger or submits an order.

    Schema 3 only: `q06_store` (the FactStore) and `q06_frame` (the as-of frame under evaluation, base reading or a
    confuser-library reading of it) are the ONLY basis on which the supplied valuation is accepted. The valuation is
    recomputed from them and must be reproduced exactly; without them the case fails closed (NEEDS_REVIEW, quantity 0).
    Schema 2 ignores both arguments."""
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
        _evaluate(case, policy, evaluated_at, card, q06_store, q06_frame)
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


def _evaluate(case, policy, evaluated_at, card, q06_store=None, q06_frame=None):
    if type(case.get("schema_version")) is not int or case["schema_version"] not in (2, 3):
        raise ValueError("Unsupported case schema")
    external = case["schema_version"] == 3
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
    if external:
        if set(bindings) & V2_VALUATION_BINDINGS or "valuation_scenarios" in case or any(
                f.metric == "normalized_fcff" for f in facts):
            raise ValueError("Schema v3 takes an external valuation; internal DCF/normalized FCFF inputs are refused")
        balance = periods["balance"]
        claims = {"gross_debt": require("gross_debt", "gross_debt", balance, "currency", "INSTANT"),
                  "cash": require("cash", "cash_and_equivalents", balance, "currency", "INSTANT"),
                  "basic_shares": require("basic_shares", "basic_shares", balance, "shares", "INSTANT", "NONE"),
                  "dilutive_shares": require("dilutive_shares", "dilutive_potential_shares", balance, "shares",
                                             "INSTANT", "NONE")}
    else:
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
    for name in (("base_flow", "balance") if external else ("base_fcff", "net_debt", "shares")):
        maximum = max_flow_age if name in ("base_fcff", "base_flow") else max_balance_age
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
    if external:
        values, base, external_meta = _external_valuation(
            case["valuation_input"], claims, ticker=ticker, currency=currency, periods=periods,
            market_period=market_period, evaluated_at=evaluated_at)
        external_meta["verification"] = _verify_recomputed(case, claims, book, bindings, evaluated_at,
                                                           q06_store, q06_frame)
        conservative = min(v["value_per_share"] for v in values)
        optimistic = max(v["value_per_share"] for v in values)
    else:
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
    econ = economic_basis(case["valuation_input"].get("economic_checks"), values, base_scenario=base["name"],
                          price=price, rules=rules, claims=claims) if external else None
    entry_ceiling = conservative * (1 - mos)
    valuation_gap = number(base["value_per_share"] / price - 1 - cost, "valuation_gap")
    card.update(valuation={"scenarios": values, "value_range": [conservative, optimistic],
                          "entry_ceiling": entry_ceiling, "valuation_gap_after_cost": valuation_gap,
                          "gap_is_return_forecast": False, "diagnostic_only": True},
                source_fact_ids=sorted(used), thesis=thesis,
                implied_expectations=[] if external else expectation_surface(price, base_fcff=base_fcff,
                    years=base["assumptions"]["years"], net_debt=debt, shares=shares,
                    discount_rates=sorted(set(v["assumptions"]["discount_rate"] for v in values)),
                    terminal_growths=sorted(set(v["assumptions"]["terminal_growth"] for v in values)),
                    decision_screen=True))
    if external:
        card["valuation"].update(external_meta)
        card["valuation"]["economic_basis"] = econ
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
        sell_quantity = _limit_reduction(quantity, current, sector, max_position, max_sector, price, lot)
        decide("REDUCE", "PORTFOLIO_LIMIT_EXCEEDED", sell_quantity)
        if thesis["status"] == "UNCERTAIN":
            card["reasons"].append("THESIS_REVIEW_REQUIRED_KNOWN_RISK_LIMIT_STILL_APPLIES")
    elif thesis["status"] == "UNCERTAIN":
        decide("NEEDS_REVIEW", "THESIS_UNCERTAIN_NO_ADDITIONAL_RISK", risk="BLOCKED")
    elif quantity and valuation_gap <= hold_gap:
        decide("REDUCE", "VALUATION_GAP_NO_LONGER_JUSTIFIES_POSITION", quantity)
    elif price <= entry_ceiling and valuation_gap >= buy_gap and buy_quantity > 0 and tradable:
        if econ is not None and econ["exposure_increase"] != "SUPPORTED":
            # B-01: the forward gap is positive but the economic basis does not support an exposure increase.
            decide("HOLD" if quantity else "WAIT", B01_VETO, risk="BLOCKED")
            card["reasons"].extend(econ["exposure_reasons"])
        else:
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
        daily_cap = _daily_cap(adv, participation, price, lot, tradable)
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
