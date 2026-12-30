"""Inspectable FCFF DCF and conditional market-implied growth. No price forecasting claim."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
import math
import re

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


# ------------------------------------------------------------------ G2 (ADR-0069): số hữu tỷ chính xác
# Chỉ đường lịch phải thu gọi nhóm này. Không số thực, không làm tròn trước khi so; các hàm số thực ở trên giữ nguyên.
EXACT_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", re.ASCII)
EXACT_MIN_SPREAD, EXACT_MAX_TERMINAL = Fraction(1, 100), Fraction(99, 100)
EXACT_SEARCH = (Fraction(-4, 5), Fraction(1))
EXACT_STEPS = 100
EXACT_DOMAINS = {"growth": (Fraction(-95, 100), Fraction(2)), "discount_rate": (Fraction(1, 10000), Fraction(1)),
                 "terminal_growth": (Fraction(-1, 2), Fraction(1, 2))}


def exact(value, name: str, *, minimum=None, maximum=None) -> Fraction:
    """Đọc đúng giá trị chữ của một số thập phân toàn phần kết thúc. Không số mũ, không -0, không số thực JSON."""
    if type(value) is not str or not EXACT_DECIMAL.fullmatch(value) or (value[0] == "-" and not value.strip("-0.")):
        raise ValueError(f"{name}: an exact decimal string is required")
    result = Fraction(Decimal(value))    # int(str) có trần số chữ số, Decimal thì không: chữ dài mấy cũng đọc đủ
    if minimum is not None and result < minimum:
        raise ValueError(f"{name}: below minimum {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name}: above maximum {maximum}")
    return result


def exact_text(value) -> str:
    """Phân số tối giản dạng tử/mẫu, mẫu 1 chỉ ghi tử. Đi qua Decimal vì str(int) có trần số chữ số."""
    value = Fraction(value)
    top = format(Decimal(value.numerator), "f")
    return top if value.denominator == 1 else f"{top}/{format(Decimal(value.denominator), 'f')}"


def exact_order(text) -> Fraction:
    """Đọc lại chuỗi do `exact_text` ghi, để so thứ tự. Cũng đi qua Decimal vì int(str) có cùng cái trần ấy."""
    top, _, bottom = text.partition("/")
    return Fraction(Decimal(top)) / Fraction(Decimal(bottom or "1"))


def dcf_exact(base_fcff, growth, years, discount_rate, terminal_growth, net_debt, shares, moved=Fraction(0)) -> dict:
    """DCF thuận trên phân số. `moved` = A đã dời từ năm 1 sang năm 2; giá trị cuối luôn lấy dòng gốc năm n."""
    original = [base_fcff * (1 + growth) ** year for year in range(1, years + 1)]
    flows = [original[0] - moved, original[1] + moved, *original[2:]] if moved else list(original)
    discount = 1 / (1 + discount_rate)
    pv_flows = sum(cf * discount ** year for year, cf in enumerate(flows, 1))
    terminal = original[-1] * (1 + terminal_growth) / (discount_rate - terminal_growth)
    pv_terminal = terminal * discount ** years
    enterprise = pv_flows + pv_terminal
    equity = enterprise - net_debt
    return {"original": original, "forecast_fcff": flows, "pv_flows": pv_flows, "terminal": terminal,
            "pv_terminal": pv_terminal, "enterprise_value": enterprise, "equity_value": equity,
            "value_per_share": max(Fraction(0), equity) / shares,
            "pv_terminal_fraction": pv_terminal / enterprise if enterprise > 0 else None,
            "equity_nonpositive": equity <= 0}


def implied_growth_exact(price, *, base_fcff, years, discount_rate, terminal_growth, net_debt, shares, moved) -> dict:
    """Dò ngược trên đúng khung đang xét: 100 lần chia đôi, không dừng sớm, không từ chối EV không dương."""
    lower, upper = EXACT_SEARCH

    def value(growth):
        return dcf_exact(base_fcff, growth, years, discount_rate, terminal_growth, net_debt, shares, moved)["value_per_share"]

    bounds = [value(lower), value(upper)]
    cell = {"discount_rate": discount_rate, "terminal_growth": terminal_growth, "years": years, "price_bounds": bounds}
    if not bounds[0] <= price <= bounds[1]:
        return {**cell, "status": "OUTSIDE_SEARCH_RANGE", "growth": None}
    # Giá > 0 nên «giá mô hình < giá» tương đương «vốn chủ < giá x cổ phần»: so một đa thức hệ số nguyên theo (1+h).
    discount = 1 / (1 + discount_rate)
    weights = [base_fcff * discount ** year for year in range(1, years + 1)]
    weights[-1] += base_fcff * (1 + terminal_growth) / (discount_rate - terminal_growth) * discount ** years
    constant = moved * (discount ** 2 - discount) - net_debt - price * shares
    scale = math.lcm(constant.denominator, *(w.denominator for w in weights))
    low_order = [int(constant * scale), *(int(w * scale) for w in weights)]

    def below(growth):
        top, bottom, power = (1 + growth).numerator, (1 + growth).denominator, 1
        total = low_order[-1]
        for coefficient in reversed(low_order[:-1]):
            power *= bottom
            total = total * top + coefficient * power
        return total < 0

    lo, hi = lower, upper
    for _ in range(EXACT_STEPS):
        middle = (lo + hi) / 2
        lo, hi = (middle, hi) if below(middle) else (lo, middle)
    growth = (lo + hi) / 2
    return {**cell, "status": "CONDITIONAL_SOLUTION", "growth": growth, "residual_price": value(growth) - price}


def expectation_surface_exact(price, *, discount_rates, terminal_growths, **terms) -> list[dict]:
    """Lưới tích r x g đã khử trùng, r tăng ở vòng ngoài. Chỉ để chẩn đoán: không ô nào chặn hay cấp quyền."""
    cells = []
    for r in sorted(set(discount_rates)):
        for g in sorted(set(terminal_growths)):
            if r <= g or r - g < EXACT_MIN_SPREAD:
                status = "INVALID_ASSUMPTION_COMBINATION" if r <= g else "UNSTABLE_FOR_DECISION"
                cells.append({"discount_rate": r, "terminal_growth": g, "status": status, "growth": None})
            else:
                cells.append(implied_growth_exact(price, discount_rate=r, terminal_growth=g, **terms))
    return cells


def anniversary(day: date, years: int) -> date:
    """Cùng tháng, cùng ngày sau `years` năm tính từ ngày gốc; 29/02 không có thì lấy 28/02."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def horizons(scenarios):
    """R10: 2–10 kịch bản có tên khác nhau, có `base`, mỗi kỳ nguyên 2–30 năm. Sai bất kỳ điều nào ⇒ None."""
    if type(scenarios) is not list or not 2 <= len(scenarios) <= 10 or not all(type(s) is dict for s in scenarios):
        return None
    names, years = [s.get("name") for s in scenarios], [s.get("years") for s in scenarios]
    if not all(type(n) is str and n.strip() for n in names) or len(set(names)) != len(names) or "base" not in names:
        return None
    return years if all(type(n) is int and 2 <= n <= 30 for n in years) else None


def cash_path_exact(*, opening, original, amount, due, flows, today, origin) -> dict:
    """R21–R29: tiền từng ngày từ ngày sau quyết định tới hết năm n, trên dòng gốc.

    Mỗi ngày: trừ phần âm chưa biết ngày (rải đều cả năm) và mọi khoản chi TRƯỚC, kiểm số dư, rồi mới cộng khoản thu.
    Giữa hai mốc có dòng tiền, số dư chỉ giảm đều nên ngày âm đầu tiên tính được bằng phép chia, không cần chạy từng ngày."""
    balance, start, years, minimum, first_negative = opening, today + timedelta(days=1), [], None, None
    for k, planned in enumerate(original, 1):
        end = anniversary(origin, k)
        days = (end - start).days + 1
        paid, received = defaultdict(Fraction), defaultdict(Fraction)
        for day, value in flows:
            day = max(day, today + timedelta(days=1))              # đã quá hạn mà chưa tất toán: ngày đầu của năm 1
            if start <= day <= end:
                (received if value > 0 else paid)[day] += abs(value)
        dated = sum(received.values(), Fraction(0)) - sum(paid.values(), Fraction(0))
        gap = min(Fraction(0), planned - (amount if k == 1 else 0) - dated)
        if start <= due <= end:
            received[due] += amount
        daily, year_opening, nodes, last = gap / days, balance, [], 0
        for day in sorted({*paid, *received, end}):
            j = (day - start).days + 1
            before = balance + (j - last) * daily - paid[day]
            if first_negative is None:
                step = 1 if balance < 0 else math.floor(balance / -daily) + 1 if daily < 0 else j - last
                if step < j - last or before < 0:
                    first_negative = start + timedelta(days=min(last + step, j) - 1)
            minimum = before if minimum is None else min(minimum, before)
            balance, last = before + received[day], j
            nodes.append([j, paid[day], received[day], before, balance])
        years.append({"days": days, "X": dated, "U": gap, "daily": daily, "opening": year_opening,
                      "nodes": nodes, "closing": balance})
        start = end + timedelta(days=1)
    return {"years": years, "first_negative": first_negative, "minimum": minimum}
