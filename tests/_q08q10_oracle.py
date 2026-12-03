"""Oracle độc lập cho lát cắt Q08–Q10 (SYNTHETIC ONLY). Viết TRƯỚC mã thực thi, khóa cùng hợp đồng.

Không import bất kỳ module nào của `decision_support` (không import solver). Mọi số tính bằng `Fraction` từ công thức
khai trong docs/Q08Q10_INTEGRATION.md. Oracle do cùng ghế tác giả viết: là phép kiểm tính toán độc lập về mã, KHÔNG phải
holdout hay review khác hãng.

Đơn vị: tiền VND_BN (tỷ đồng), ngoại tệ USD_MN (triệu USD), cổ phiếu MN_SHARES, giá VND/cp, tỷ giá VND/USD, tỷ lệ là phân số.
Quy đổi: VND_BN = USD_MN × (VND/USD) / 1000.
"""
from decimal import Decimal
from fractions import Fraction as F

# ----------------------------------------------------------------------------- dữ kiện Q06 FY2025 (fixture)
FACTS = {
    "revenue": F(60000), "revenue_domestic": F(42000), "revenue_export": F(18000), "revenue_export_usd": F(720),
    "import_cost": F(30000), "import_cost_usd": F(1200), "other_cash_opex": F(15000), "da": F(5000),
    "capex_cash": F(-9000), "chg_receivables": F(-1000), "chg_inventory": F(-1500), "chg_payables": F(1000),
    "cit_rate": F(1, 5), "cash": F(5000), "receivables": F(7000), "inventory": F(8000), "payables": F(5000),
    "debt_fixed": F(15000), "debt_floating": F(10000), "debt_fixed_rate": F(7, 100),
    "debt_floating_spread": F(2, 100), "shares_out": F(6000), "dilutive_shares": F(150),
}

# ----------------------------------------------------------------------------- giả định synthetic (demo)
FX_BASE = F(25000)                 # VND/USD
FX_SHOCK = F(1, 10)                # VND mất giá 10% so với USD từ đầu FY2026
RATE_REF_BASE = F(5, 100)
RATE_SHOCK = F(2, 100)             # +200 điểm cơ bản từ đầu FY2026
HEDGE_RATIO = F(1, 2)              # tỷ lệ của vị thế USD ròng bán khống, chỉ FY2026
RHO = F(12, 100)                   # lợi suất trên tái đầu tư ròng FY2025 (chuyển kỳ)
SCENARIOS = {                      # (pass-through, lag kỳ, độ co giãn cầu nội địa)
    "BASELINE": None,
    "S1_IMPORT_PARITY": (F(9, 10), 1, F(-1, 2)),
    "S2_DOMESTIC_COMPETITION": (F(1, 5), 0, F(-3, 2)),
}
PERIODS = ("FY2026", "FY2027")
WACC, ROIC_NEW, G_T, ROIC_T, YEARS, G_FWD = F(1, 10), F(15, 100), F(3, 100), F(12, 100), 5, F(5, 100)
PRICE = F(12800)                   # VND/cp, ngày 2026-04-14, SYNTHETIC_FIXTURE
REVERSE_DOMAIN = (F(-5, 100), F(15, 100))


def bn(usd_mn, rate):
    return usd_mn * rate / 1000


# ----------------------------------------------------------------------------- cầu kỳ gốc
def base_bridge():
    f = FACTS
    ebit = f["revenue"] - f["import_cost"] - f["other_cash_opex"] - f["da"]
    capex = -f["capex_cash"]
    dnwc = -(f["chg_receivables"] + f["chg_inventory"] + f["chg_payables"])
    nopat = ebit * (1 - f["cit_rate"])
    fcff = nopat + f["da"] - capex - dnwc
    return {"ebit": ebit, "nopat": nopat, "da": f["da"], "capex": capex, "delta_nwc": dnwc, "fcff": fcff,
            "net_reinvestment": capex - f["da"] + dnwc}


def bridge(base, delta, tax):
    """Cầu mức cơ sở / delta / mức kịch bản; mọi khoản phải khai rõ (không tự điền 0)."""
    out = {}
    for name, d in (("base", base), ("scenario", {k: base[k] + delta[k] for k in ("ebit", "da", "capex", "delta_nwc")})):
        nopat = d["ebit"] * (1 - tax)
        out[name] = {"ebit": d["ebit"], "nopat": nopat, "da": d["da"], "capex": d["capex"], "delta_nwc": d["delta_nwc"],
                     "fcff": nopat + d["da"] - d["capex"] - d["delta_nwc"]}
    out["delta"] = {k: out["scenario"][k] - out["base"][k] for k in out["base"]}
    return out


# ----------------------------------------------------------------------------- Q08 cơ chế
def nwc_ratio():
    f = FACTS
    return (f["receivables"] + f["inventory"] - f["payables"]) / f["revenue"]


def alpha():
    return FACTS["revenue_domestic"] / FACTS["revenue"]


def contributions(sid, t, *, fx_shock=FX_SHOCK, hedge=HEDGE_RATIO):
    """Đóng góp ΔEBIT kỳ t (1 = FY2026, 2 = FY2027); cộng lại đúng ΔEBIT (không trừ hai lần)."""
    f = FACTS
    zero = {"export_translation": F(0), "import_cost_spot": F(0), "hedge_settlement": F(0),
            "commercial_pass_through": F(0), "demand_volume": F(0)}
    if SCENARIOS[sid] is None:
        return zero, F(0)
    pi, lag, eps = SCENARIOS[sid]
    s = fx_shock
    exp_tr = bn(f["revenue_export_usd"], FX_BASE) * s
    imp = -bn(f["import_cost_usd"], FX_BASE) * s
    hed = hedge * bn(f["import_cost_usd"] - f["revenue_export_usd"], FX_BASE) * s if t == 1 else F(0)
    p = pi * alpha() * bn(f["import_cost_usd"], FX_BASE) * s / f["revenue_domestic"] if t >= 1 + lag else F(0)
    v = eps * p
    price = f["revenue_domestic"] * p
    vol = v * (f["revenue_domestic"] * (1 + p) - alpha() * (bn(f["import_cost_usd"], FX_BASE * (1 + s)) + f["other_cash_opex"]))
    d_rev = f["revenue_domestic"] * ((1 + p) * (1 + v) - 1) + exp_tr
    return {"export_translation": exp_tr, "import_cost_spot": imp, "hedge_settlement": hed,
            "commercial_pass_through": price, "demand_volume": vol}, d_rev


def scenario_periods(sid):
    base = base_bridge()
    out, prev_rev = {}, F(0)
    for t, label in enumerate(PERIODS, 1):
        parts, d_rev = contributions(sid, t)
        d_ebit = sum(parts.values(), F(0))
        d_nwc = nwc_ratio() * (d_rev - prev_rev)
        prev_rev = d_rev
        br = bridge({k: base[k] for k in ("ebit", "da", "capex", "delta_nwc")},
                    {"ebit": d_ebit, "da": F(0), "capex": F(0), "delta_nwc": d_nwc}, FACTS["cit_rate"])
        out[label] = {"contributions": parts, "delta_revenue": d_rev, "bridge": br}
    return out


def interest_schedule(rate_shock=RATE_SHOCK):
    """Tranche cố định 15000 @7% đáo hạn cuối FY2026, tái tài trợ ở lãi tham chiếu + spread; thả nổi tái giá đầu mỗi kỳ."""
    f = FACTS
    out = {}
    for t, label in enumerate(PERIODS, 1):
        rows = {}
        for case, shock in (("base", F(0)), ("scenario", rate_shock)):
            floating_rate = RATE_REF_BASE + shock + f["debt_floating_spread"]
            fixed_rate = f["debt_fixed_rate"] if t == 1 else floating_rate
            rows[case] = f["debt_fixed"] * fixed_rate + f["debt_floating"] * floating_rate
        rows["delta"] = rows["scenario"] - rows["base"]
        out[label] = rows
    return out


# ----------------------------------------------------------------------------- Q09 (tổng trực tiếp)
def nopat_next(sid):
    b = base_bridge()
    d1 = scenario_periods(sid)["FY2026"]["bridge"]["delta"]["nopat"]
    return b["nopat"] + RHO * b["net_reinvestment"] + d1


def two_stage_flows(nopat1, g, *, N=YEARS, R=ROIC_NEW, gT=G_T, RT=ROIC_T):
    nop, flows = nopat1, []
    for t in range(1, N + 1):
        flows.append(nop * (1 - (g / R if t < N else gT / RT)))
        if t < N:
            nop *= 1 + g
    return flows, nop


def ev_two_stage(nopat1, g, *, N=YEARS, W=WACC, R=ROIC_NEW, gT=G_T, RT=ROIC_T):
    flows, nopN = two_stage_flows(nopat1, g, N=N, R=R, gT=gT, RT=RT)
    pv = sum((cf / (1 + W) ** t for t, cf in enumerate(flows, 1)), F(0))
    tv = nopN * (1 + gT) * (1 - gT / RT) / (W - gT)
    return pv + tv / (1 + W) ** N, tv / (1 + W) ** N


def ev_steady(nopat1, g, W, R):
    return nopat1 * (1 - g / R) / (W - g)


def net_debt():
    return FACTS["debt_fixed"] + FACTS["debt_floating"] - FACTS["cash"]


def diluted_shares():
    return FACTS["shares_out"] + FACTS["dilutive_shares"]


def target_ev(price=PRICE):
    return price * diluted_shares() / 1000 + net_debt()


def reconciliation(sid, g=G_FWD):
    """Đường tường minh 2 kỳ (Q08) + phần tiếp nối cùng mô hình; KHÔNG cộng vào EV chính."""
    b = base_bridge()
    base1 = b["nopat"] + RHO * b["net_reinvestment"]
    per = scenario_periods(sid)
    d1, d2 = per["FY2026"]["bridge"]["delta"], per["FY2027"]["bridge"]["delta"]
    flows_b, _ = two_stage_flows(base1, g)
    nop2 = base1 * (1 + g) + d2["nopat"]
    flows = [flows_b[0] + d1["fcff"], flows_b[1] + d2["fcff"]]
    nop = nop2
    for t in range(3, YEARS + 1):
        nop *= 1 + g
        flows.append(nop * (1 - (g / ROIC_NEW if t < YEARS else G_T / ROIC_T)))
    pv = sum((cf / (1 + WACC) ** t for t, cf in enumerate(flows, 1)), F(0))
    tv = nop * (1 + G_T) * (1 - G_T / ROIC_T) / (WACC - G_T)
    return pv + tv / (1 + WACC) ** YEARS


def roots_by_scan(fn, lo, hi, steps=2000, iters=80):
    """Quét dấu dày + chia đôi (Fraction). Đối chứng, không phải chứng minh; chỉ dùng cho ca biết trước cấu trúc."""
    xs = [lo + (hi - lo) * i / steps for i in range(steps + 1)]
    vals = [fn(x) for x in xs]
    out = []
    for i, x in enumerate(xs):
        if vals[i] == 0:
            out.append(x)
        elif i + 1 < len(xs) and vals[i] * vals[i + 1] < 0:
            a, b, fa = x, xs[i + 1], vals[i]
            for _ in range(iters):
                m = (a + b) / 2
                fm = fn(m)
                if fm == 0:
                    a = b = m
                    break
                if (fm < 0) == (fa < 0):
                    a, fa = m, fm
                else:
                    b = m
            out.append((a + b) / 2)
    return out


# ----------------------------------------------------------------------------- fixture Q09 gốc (tham chiếu bội/biên)
def roic_terminal_for_peak(nopat1, N, W, R, gT, g0):
    """ROIC_T sao cho dEV/dg = 0 tại g0 (đạo hàm giải tích, tuyến tính theo u = 1 - g_T/ROIC_T)."""
    x, q = 1 + g0, 1 / (1 + W)
    s1 = sum(q ** t * (-(x ** (t - 1)) / R + (1 - g0 / R) * (t - 1) * x ** (t - 2)) for t in range(1, N))
    m2 = (1 + W) / (W - gT)
    u = -s1 / ((N - 1) * x ** (N - 2) * q ** N * m2)
    return gT / (1 - u)


RT_MIX = roic_terminal_for_peak(F(8400), 10, F(1, 10), F(1, 5), F(4, 100), F(11, 100))


def ev_mix(g):
    return ev_two_stage(F(8400), F(g), N=10, W=F(1, 10), R=F(1, 5), gT=F(4, 100), RT=RT_MIX)[0]


def ev_same(g):
    return ev_two_stage(F(8400), F(g), N=5, W=F(1, 10), R=F(15, 100), gT=F(3, 100), RT=F(12, 100))[0]


# ----------------------------------------------------------------------------- tuần tự hóa
def exact_str(x):
    """Thập phân hữu hạn chính xác nếu mẫu số chỉ có ước 2 và 5; ngược lại 'p/q' tối giản. Không '-0'."""
    x = F(x)
    d, k = x.denominator, 0
    for p in (2, 5):
        e = 0
        while d % p == 0:
            d //= p
            e += 1
        k = max(k, e)
    if d != 1:
        return f"{x.numerator}/{x.denominator}"
    scaled = abs(x.numerator) * 10 ** k // x.denominator        # chính xác: 10^k chia hết cho mẫu số
    digits = str(scaled).rjust(k + 1, "0")
    s = digits if k == 0 else (digits[:-k] + "." + digits[-k:]).rstrip("0").rstrip(".")
    return ("-" + s) if x < 0 else s


def parse_exact(s):
    return F(s) if "/" in s else F(Decimal(s))
