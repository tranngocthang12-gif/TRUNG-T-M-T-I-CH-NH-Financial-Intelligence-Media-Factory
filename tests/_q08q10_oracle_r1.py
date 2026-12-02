"""Oracle độc lập vòng sửa lệnh 12 (PR #163): miền kinh tế 1+p, 1+v; ngữ nghĩa tăng trưởng; đối soát lãi vay.

Không import mã `decision_support` (không import implementation). `Fraction` thuần, công thức theo docs/Q08Q10_INTEGRATION.md
§4 và §10. Khóa trước khi sửa; cùng ghế tác giả nên chỉ là kiểm tính toán, không phải holdout.
"""
from fractions import Fraction as F

FX0 = F(25000)
DEMO_EXPO = {"revenue": F(60000), "revenue_domestic": F(42000), "revenue_export": F(18000), "revenue_export_usd": F(720),
             "import_cost": F(30000), "import_cost_usd": F(1200), "other_cash_opex": F(15000)}
BIG_IMPORT_EXPO = dict(DEMO_EXPO, import_cost=F(90000), import_cost_usd=F(3600))
ZERO_DOMESTIC_EXPO = dict(DEMO_EXPO, revenue_domestic=F(0), revenue_export=F(60000), revenue_export_usd=F(2400))
PERIODS = ("FY2026", "FY2027")


def bn(usd_mn, rate):
    return usd_mn * rate / 1000


def path(expo, s, pi, eps, lag, hedge=F(1, 2), hedge_periods=("FY2026",)):
    """p_t, v_t, mức doanh thu nội địa, ΔEBIT, ΔDoanh thu từng kỳ (không áp cổng)."""
    rd, alpha = expo["revenue_domestic"], expo["revenue_domestic"] / expo["revenue"]
    imp_vnd = bn(expo["import_cost_usd"], FX0)
    out = {}
    for t, label in enumerate(PERIODS, 1):
        p = pi * alpha * imp_vnd * s / rd if t >= 1 + lag else F(0)
        v = eps * p
        hed = hedge * bn(expo["import_cost_usd"] - expo["revenue_export_usd"], FX0) * s if label in hedge_periods else F(0)
        d_ebit = (bn(expo["revenue_export_usd"], FX0) * s - imp_vnd * s + hed + rd * p
                  + v * (rd * (1 + p) - alpha * (bn(expo["import_cost_usd"], FX0 * (1 + s)) + expo["other_cash_opex"])))
        out[label] = {"p": p, "v": v, "price_level_factor": 1 + p, "volume_level_factor": 1 + v,
                      "domestic_revenue_level": rd * (1 + p) * (1 + v), "delta_ebit": d_ebit,
                      "delta_revenue": rd * ((1 + p) * (1 + v) - 1) + bn(expo["revenue_export_usd"], FX0) * s}
    return out


def violations(expo, s, pi, eps, lag):
    """Kỳ vi phạm miền mô hình tuyến tính: 1+p <= 0 hoặc 1+v <= 0 (biên = 0 cũng vi phạm)."""
    return [label for label, r in path(expo, s, pi, eps, lag).items()
            if r["price_level_factor"] <= 0 or r["volume_level_factor"] <= 0]


# Ca khóa: (tên, expo, s, pi, eps, lag, kỳ vi phạm mong đợi)
GATE_CASES = (
    ("s30", DEMO_EXPO, F(30, 100), F(1), F(-10), 0, ["FY2026", "FY2027"]),
    ("s25", DEMO_EXPO, F(25, 100), F(1), F(-10), 0, ["FY2026", "FY2027"]),
    ("s21", DEMO_EXPO, F(21, 100), F(1), F(-10), 0, ["FY2026", "FY2027"]),
    ("s20_boundary_v", DEMO_EXPO, F(20, 100), F(1), F(-10), 0, ["FY2026", "FY2027"]),
    ("s1999_inside", DEMO_EXPO, F(1999, 10000), F(1), F(-10), 0, []),
    ("s80_pi30", DEMO_EXPO, F(80, 100), F(3, 10), F(-10), 0, ["FY2026", "FY2027"]),
    ("fy2027_only_lag1", DEMO_EXPO, F(30, 100), F(1), F(-10), 1, ["FY2027"]),
    ("price_factor_negative", BIG_IMPORT_EXPO, F(-80, 100), F(1), F(-1, 2), 0, ["FY2026", "FY2027"]),
    ("price_factor_zero", BIG_IMPORT_EXPO, F(-2, 3), F(1), F(-1, 2), 0, ["FY2026", "FY2027"]),
    ("demo_s1", DEMO_EXPO, F(1, 10), F(9, 10), F(-1, 2), 1, []),
    ("demo_s2", DEMO_EXPO, F(1, 10), F(1, 5), F(-3, 2), 0, []),
)
# Hằng tính tay đối chiếu với phân xử (#163/7353792505, báo cáo Grok do Owner chuyển)
HAND = {"s30": {"p": F(15, 100), "v": F(-15, 10), "domestic_revenue_level": F(-24150), "delta_ebit": F(-11250)},
        "s21": {"p": F(105, 1000), "v": F(-105, 100), "domestic_revenue_level": F("-2320.5"), "delta_ebit": F(-7875)},
        "s80_pi30": {"p": F(12, 100), "v": F(-12, 10), "domestic_revenue_level": F(-9408)}}
# ΔFCFF FY2026 của ca s=.30 nếu KHÔNG chặn (Grok): ΔNOPAT + |ΔNWC| = -9000 + 10125
UNGATED_S30_DFCFF_FY2026 = F(1125)


# ----------------------------------------------------------------------------- E163-2: ngữ nghĩa tăng trưởng
def fcff(nopat, rr):
    return nopat * (1 - rr)


COUNTEREXAMPLE = {"nopat_0": F(100), "nopat_1": F(100), "rr_0": F(1, 2), "rr_1": F(36, 100)}


def counterexample():
    c = COUNTEREXAMPLE
    f0, f1 = fcff(c["nopat_0"], c["rr_0"]), fcff(c["nopat_1"], c["rr_1"])
    return {"fcff_0": f0, "fcff_1": f1, "g_fcff": f1 / f0 - 1, "g_nopat": c["nopat_1"] / c["nopat_0"] - 1}


DEMO_NOPAT_0, DEMO_NOPAT_1_BASELINE = F(8000), F(8660)
DEMO_NOPAT_FIRST_STEP_GROWTH = DEMO_NOPAT_1_BASELINE / DEMO_NOPAT_0 - 1          # 0.0825


# ----------------------------------------------------------------------------- N2: lịch lãi kỳ gốc so dữ kiện FY2025
def schedule_at_base(ref_rate, fixed=F(15000), fixed_rate=F(7, 100), floating=F(10000), spread=F(2, 100)):
    return fixed * fixed_rate + floating * (ref_rate + spread)


INTEREST_FACT_FY2025 = F(1750)
