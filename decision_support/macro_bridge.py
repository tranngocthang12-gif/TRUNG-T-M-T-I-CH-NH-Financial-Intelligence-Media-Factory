"""Q08 — truyền dẫn FX/lãi suất hai kỳ cho doanh nghiệp phi tài chính hư cấu. SYNTHETIC / có điều kiện, không nhân quả.

Hàm thuần, `Fraction` chính xác. Hợp đồng: docs/Q08Q10_INTEGRATION.md §4.
* `period_bridge`: mức cơ sở / delta / mức kịch bản của EBIT → NOPAT → FCFF, dùng đúng `valuation_constrained.fcff_identity`.
  Mọi khoản phải khai rõ; thiếu ⇒ MISSING_INPUT (không tự điền 0).
* `mechanism_deltas`: ΔEBIT từng kỳ theo exposure có đơn vị. Phòng hộ tài chính và chuyển giá thương mại là hai cơ chế
  riêng trên hai dòng khác nhau; tổng các đóng góp đúng bằng ΔEBIT. Thiếu pass-through/độ trễ/độ co giãn ⇒ UNKNOWN.
  Miền mô hình tuyến tính (lệnh 12, §10.1): hệ số mức giá 1+p > 0 và mức lượng 1+v > 0 ở MỌI kỳ, kiểm chính xác trước khi
  dựng cầu; vi phạm (kể cả biên = 0) ⇒ OUTSIDE_DOMAIN có chẩn đoán, không clamp. Không có doanh thu nội địa mà có cơ chế
  nội địa ⇒ UNSUPPORTED trước mọi phép chia (fail closed; chưa có nhánh không-nội-địa).
* `interest_schedule`: lãi vay chỉ đổi khi nợ tái giá đúng kỳ; tách khỏi FCFF và không suy WACC.
* `propagate_comparison`: baseline `scenarios.propagate` theo kỳ, cùng exposure/cú sốc/đơn vị; `propagate` vẫn là thay đổi
  mức theo DAG/độ trễ cộng dồn, không phải tổng FCFF nhiều kỳ.
"""
from fractions import Fraction

from .scenarios import TransmissionEdge, propagate
from .valuation_constrained import Refuse, exact, fcff_identity

MECHANISM_VERSION = "q08-fx-rate-2period-2"
PERIOD_LABELS = ("FY2026", "FY2027")
DAYS_PER_PERIOD = 365
CONTRIBUTIONS = ("export_translation", "import_cost_spot", "hedge_settlement", "commercial_pass_through", "demand_volume")
BRIDGE_ITEMS = ("ebit", "da", "capex", "delta_nwc")
EXPOSURE_ITEMS = ("revenue", "revenue_domestic", "revenue_export", "revenue_export_usd", "import_cost", "import_cost_usd",
                  "other_cash_opex")
MECHANISM_PARAMS = ("pass_through", "pass_through_lag_periods", "demand_elasticity")
CAUSAL_STATUS = "CONDITIONAL_SCENARIO_NOT_CAUSAL"


def _bn(usd_mn, rate):
    """USD_MN × (VND/USD) → VND_BN."""
    return usd_mn * rate / 1000


def period_bridge(base, delta, tax_rate):
    """Cầu một kỳ: {base, delta, scenario} cho ebit, nopat, da, capex, delta_nwc, fcff (Fraction)."""
    for label, d in (("base", base), ("delta", delta)):
        if not isinstance(d, dict):
            raise Refuse("METADATA_INVALID", f"{label} phải là dict các khoản")
        for k in BRIDGE_ITEMS:
            if k not in d:
                raise Refuse("MISSING_INPUT", f"{label}.{k} phải khai rõ (không tự điền 0)")
    b = {k: exact(base[k], f"base.{k}") for k in BRIDGE_ITEMS}
    dl = {k: exact(delta[k], f"delta.{k}") for k in BRIDGE_ITEMS}
    t = exact(tax_rate, "tax_rate")
    out = {}
    for label, lv in (("base", b), ("scenario", {k: b[k] + dl[k] for k in BRIDGE_ITEMS})):
        ident = fcff_identity(lv["ebit"], t, lv["da"], lv["capex"], lv["delta_nwc"])
        out[label] = {"ebit": lv["ebit"], "nopat": ident["nopat"], "da": lv["da"], "capex": lv["capex"],
                      "delta_nwc": lv["delta_nwc"], "fcff": ident["fcff"]}
    out["delta"] = {k: out["scenario"][k] - out["base"][k] for k in out["base"]}
    d = out["delta"]
    if d["nopat"] != dl["ebit"] * (1 - t) or d["fcff"] != d["nopat"] + dl["da"] - dl["capex"] - dl["delta_nwc"]:
        raise Refuse("INTERNAL_INCONSISTENCY", "đồng nhất thức delta của cầu không khớp")
    return out


def exposures(values, fx_base):
    """Exposure FY2025 có đơn vị (VND_BN, USD_MN). Chặn tổng segment lệch và tỷ giá ngầm định khác giả định gốc."""
    v = {k: exact(values.get(k), k) for k in EXPOSURE_ITEMS}
    s0 = exact(fx_base, "fx_base")
    if s0 <= 0 or v["revenue"] <= 0 or any(v[k] < 0 for k in EXPOSURE_ITEMS):
        raise Refuse("INVALID_INPUT", "exposure/tỷ giá gốc phải dương")
    if v["revenue_domestic"] + v["revenue_export"] != v["revenue"]:
        raise Refuse("SEGMENT_SUM_MISMATCH", "doanh thu nội địa + xuất khẩu khác tổng doanh thu")
    for vnd, usd in (("revenue_export", "revenue_export_usd"), ("import_cost", "import_cost_usd")):
        if (v[usd] == 0) != (v[vnd] == 0) or (v[usd] and v[vnd] * 1000 / v[usd] != s0):
            raise Refuse("EXPOSURE_INCONSISTENT", f"tỷ giá ngầm định {vnd}/{usd} khác giả định tỷ giá gốc")
    v["fx_base"] = s0
    v["alpha"] = v["revenue_domestic"] / v["revenue"]
    v["net_short_usd"] = v["import_cost_usd"] - v["revenue_export_usd"]
    v["contribution_base"] = v["revenue_domestic"] - v["alpha"] * (v["import_cost"] + v["other_cash_opex"])
    return v


def _mechanism(mech):
    missing = [k for k in MECHANISM_PARAMS if mech.get(k) is None]
    if missing:
        return None, missing
    pi = exact(mech["pass_through"], "pass_through")
    lag = mech["pass_through_lag_periods"]
    eps = exact(mech["demand_elasticity"], "demand_elasticity")
    h = exact(mech.get("hedge_ratio"), "hedge_ratio")
    hp = mech.get("hedge_periods")
    if type(lag) is not int or lag < 0:
        raise Refuse("INVALID_INPUT", "pass_through_lag_periods phải là int >= 0")
    if not 0 <= pi <= 1 or not -10 <= eps <= 0 or not 0 <= h <= 1:
        raise Refuse("OUTSIDE_DOMAIN", "pass-through ∈ [0,1], độ co giãn ∈ [-10,0], tỷ lệ phòng hộ ∈ [0,1] (miền khai báo)")
    if not isinstance(hp, (list, tuple)) or tuple(hp) != PERIOD_LABELS[:len(hp)]:
        raise Refuse("METADATA_INVALID", "hedge_periods phải là các kỳ đầu liên tiếp (hợp đồng phòng hộ từ đầu FY2026)")
    return {"pi": pi, "lag": lag, "eps": eps, "h": h, "hedge_periods": tuple(hp)}, []


def mechanism_deltas(expo, fx_shock, mech, periods=PERIOD_LABELS):
    """ΔEBIT và ΔDoanh thu từng kỳ. mech None ⇒ không cú sốc (BASELINE). Thiếu tham số ⇒ {status: UNKNOWN, missing}."""
    s = exact(fx_shock, "fx_shock")
    if s <= -1:
        raise Refuse("OUTSIDE_DOMAIN", "cú sốc tỷ giá phải > -100%")
    out = {"status": "OK", "periods": {}}
    if mech is None:
        for label in periods:
            out["periods"][label] = {"contributions": {k: Fraction(0) for k in CONTRIBUTIONS}, "delta_ebit": Fraction(0),
                                     "delta_revenue": Fraction(0), "domestic_price_change": Fraction(0),
                                     "domestic_volume_change": Fraction(0)}
        return out
    m, missing = _mechanism(mech)
    if missing:
        return {"status": "UNKNOWN", "missing": missing}
    declared = {"pass_through": m["pi"], "pass_through_lag_periods": m["lag"], "demand_elasticity": m["eps"],
                "hedge_ratio": m["h"], "hedge_periods": list(m["hedge_periods"])}
    s0, rd, opex, alpha = expo["fx_base"], expo["revenue_domestic"], expo["other_cash_opex"], expo["alpha"]
    imp_usd, exp_usd = expo["import_cost_usd"], expo["revenue_export_usd"]
    if rd == 0:
        return {"status": "UNSUPPORTED", "mechanism": declared,
                "reason": "NO_DOMESTIC_REVENUE: cơ chế chuyển giá/cầu nội địa không xác định khi doanh thu nội địa = 0; "
                          "nhánh không-nội-địa chưa có hợp đồng (fail closed, không phải dữ liệu thiếu)"}
    levels, violations = {}, []
    for t, label in enumerate(periods, 1):
        p = m["pi"] * alpha * _bn(imp_usd, s0) * s / rd if t >= 1 + m["lag"] else Fraction(0)
        v = m["eps"] * p
        levels[label] = (p, v)
        rule = (["PRICE_LEVEL_FACTOR_NONPOSITIVE"] if 1 + p <= 0 else []) + \
               (["VOLUME_LEVEL_FACTOR_NONPOSITIVE"] if 1 + v <= 0 else [])
        if rule:
            violations.append({"period": label, "p": p, "v": v, "price_level_factor": 1 + p, "volume_level_factor": 1 + v,
                               "domestic_revenue_level": rd * (1 + p) * (1 + v), "rule": "+".join(rule)})
    if violations:
        return {"status": "OUTSIDE_DOMAIN", "mechanism": declared, "violations": violations,
                "reason": "LINEAR_LEVEL_FACTOR_NONPOSITIVE: mô hình tuyến tính cần 1+p > 0 và 1+v > 0 ở mọi kỳ; "
                          "không clamp, không dùng kỳ còn lại"}
    for t, label in enumerate(periods, 1):
        p, v = levels[label]
        parts = {
            "export_translation": _bn(exp_usd, s0) * s,
            "import_cost_spot": -_bn(imp_usd, s0) * s,
            "hedge_settlement": m["h"] * _bn(expo["net_short_usd"], s0) * s if label in m["hedge_periods"] else Fraction(0),
            "commercial_pass_through": rd * p,
            "demand_volume": v * (rd * (1 + p) - alpha * (_bn(imp_usd, s0 * (1 + s)) + opex)),
        }
        out["periods"][label] = {"contributions": parts, "delta_ebit": sum(parts.values(), Fraction(0)),
                                 "delta_revenue": rd * ((1 + p) * (1 + v) - 1) + _bn(exp_usd, s0) * s,
                                 "domestic_price_change": p, "domestic_volume_change": v}
    return out


def scenario_path(base_levels, mech_out, nwc_ratio, tax_rate, *, da_shock, capex_shock, periods=PERIOD_LABELS):
    """Cầu theo kỳ: ΔNWC_t = tỷ lệ NWC × (ΔDoanh thu_t - ΔDoanh thu_{t-1}); ΔD&A, ΔCapex là giả định khai rõ."""
    ratio, prev, out = exact(nwc_ratio, "nwc_ratio"), Fraction(0), {}
    da_shock, capex_shock = exact(da_shock, "da_shock"), exact(capex_shock, "capex_shock")
    for label in periods:
        row = mech_out["periods"][label]
        dnwc = ratio * (row["delta_revenue"] - prev)
        prev = row["delta_revenue"]
        out[label] = dict(row, bridge=period_bridge(base_levels, {"ebit": row["delta_ebit"], "da": da_shock,
                                                                 "capex": capex_shock, "delta_nwc": dnwc}, tax_rate))
    return out


def interest_schedule(debt, ref_base, ref_shock, fixed_maturity, periods=PERIOD_LABELS):
    """Tranche cố định giữ lãi tới hết kỳ đáo hạn rồi tái tài trợ ở tham chiếu + spread; tranche thả nổi tái giá đầu kỳ."""
    fixed, floating = exact(debt.get("fixed"), "debt_fixed"), exact(debt.get("floating"), "debt_floating")
    fixed_rate, spread = exact(debt.get("fixed_rate"), "debt_fixed_rate"), exact(debt.get("floating_spread"), "spread")
    r0, dr = exact(ref_base, "rate_ref_base"), exact(ref_shock, "rate_shock")
    if fixed_maturity not in periods:
        raise Refuse("METADATA_INVALID", "kỳ đáo hạn tranche cố định phải là nhãn kỳ")
    mature = periods.index(fixed_maturity)
    rows = {}
    for i, label in enumerate(periods):
        row = {}
        for case, shock in (("base", Fraction(0)), ("scenario", dr)):
            fl = r0 + shock + spread
            row[case] = fixed * (fixed_rate if i <= mature else fl) + floating * fl
        row["delta"] = row["scenario"] - row["base"]
        rows[label] = row
    return {"periods": rows, "included_in_fcff": False, "wacc_link": "NONE_WACC_IS_SEPARATE_SCENARIO_ASSUMPTION",
            "repricing": {"floating": "đầu mỗi kỳ, trễ 0", "fixed": f"giữ lãi cố định tới hết {fixed_maturity}, sau đó "
                                                                    "tái tài trợ ở tham chiếu + spread"}}


def propagate_comparison(expo, fx_shock, mech, mech_out, periods=PERIOD_LABELS):
    """Baseline `propagate` theo kỳ (horizon 365·t ngày từ cuối kỳ gốc; trễ cạnh 1 + 365·L; hết hạn phòng hộ là cạnh âm).

    Trả phần bậc nhất chính xác, tương tác bậc hai chính xác (= ΔEBIT - bậc nhất) và kết quả float của `propagate`.
    """
    if mech is None:
        return {"status": "NO_SHOCK"}
    if mech_out.get("status") != "OK":
        return {"status": f"NOT_COMPUTED_Q08_{mech_out.get('status')}"}
    if expo["revenue_domestic"] == 0:
        return {"status": "UNSUPPORTED_NO_DOMESTIC_REVENUE"}
    m, _ = _mechanism(mech)
    s, s0 = exact(fx_shock, "fx_shock"), expo["fx_base"]
    imp, net, cb = _bn(expo["import_cost_usd"], s0), _bn(expo["net_short_usd"], s0), expo["contribution_base"]
    hedge_end = 1 + DAYS_PER_PERIOD * len(m["hedge_periods"])

    def e(src, dst, coef, lag, unit_in="fraction", why=""):
        return TransmissionEdge(src, dst, float(coef), unit_in, "VND_BN", lag, why or f"{src} -> {dst}",
                                ("ASSUMPTION:SYNTHETIC_EXPOSURE_FY2025",))
    edges = [e("fx_shock", "export_translation", _bn(expo["revenue_export_usd"], s0), 1, why="quy đổi doanh thu USD"),
             e("fx_shock", "import_cost_spot", -imp, 1, why="chi phí nhập khẩu giao ngay"),
             e("fx_shock", "hedge_settlement", m["h"] * net, 1, why="phòng hộ tài chính vị thế USD ròng"),
             e("fx_shock", "hedge_expiry", -m["h"] * net, hedge_end, why="phòng hộ hết hạn"),
             e("fx_shock", "commercial_pass_through", m["pi"] * expo["alpha"] * imp, 1 + DAYS_PER_PERIOD * m["lag"],
               why="chuyển giá thương mại nội địa"),
             e("commercial_pass_through", "demand_volume", m["eps"] * cb / expo["revenue_domestic"], 0, "VND_BN",
               why="độ co giãn cầu bậc nhất")]
    edges += [e(k, "delta_ebit", 1, 0, "VND_BN", why="cộng vào EBIT") for k in
              ("export_translation", "import_cost_spot", "hedge_settlement", "hedge_expiry", "commercial_pass_through",
               "demand_volume")]
    rows = {}
    for t, label in enumerate(periods, 1):
        horizon = DAYS_PER_PERIOD * t
        res = propagate({"fx_shock": {"value": float(s), "unit": "fraction"}}, edges, horizon)
        row = mech_out["periods"][label]
        p = row["domestic_price_change"]
        c = row["contributions"]
        first = c["export_translation"] + c["import_cost_spot"] + c["hedge_settlement"] + c["commercial_pass_through"] \
            + m["eps"] * p * cb
        rows[label] = {"horizon_days": horizon,
                       "propagate_delta_ebit": res["aggregate_impacts"].get("delta_ebit", {"value": 0.0})["value"],
                       "linear_terms_exact": first, "interaction_exact": row["delta_ebit"] - first,
                       "excluded_paths": len(res["excluded_paths"])}
    return {"status": "OK", "periods": rows}
