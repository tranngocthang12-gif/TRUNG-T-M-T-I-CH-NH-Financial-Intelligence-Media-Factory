"""Attribution & Counterfactual: tách beta thị trường khỏi alpha; so với 'không làm gì' và chỉ số."""
import numpy as np, pandas as pd
from .config import CFG, ROOT, save_json, load_json
from .regime import market_returns

def _num(x):
    """Số hữu hạn → float; còn lại → None: kết quả và JSON không mang NaN hay Infinity."""
    return float(x) if np.isfinite(x) else None

def run(close, bad=None):
    p = ROOT / "paper/nav.csv"
    if not p.exists():
        return None
    nav = pd.read_csv(p, parse_dates=["date"]).drop_duplicates("date", keep="last").set_index("date")["nav"].dropna()
    if len(nav) < 20:
        return {"status": "CHƯA ĐỦ DỮ LIỆU", "n_days": int(len(nav))}
    r = nav.pct_change(fill_method=None).iloc[1:]        # đủ mọi khoảng, kể cả khoảng không tính được (NAV trước bằng 0)
    mr = market_returns(close, bad)
    at = mr.index.searchsorted(nav.index, side="right")  # khoảng (NAV trước, NAV sau]: một phiên thì lấy thẳng lợi suất, nhiều phiên thì nhân tích
    m = pd.Series([mr.iloc[j - 1] if j - i == 1 else (1 + mr.iloc[i:j]).prod() - 1 for i, j in zip(at, at[1:])], index=r.index)
    beta = beta_ret = alpha = t_alpha = None             # có khoảng không hữu hạn: không có số thống kê, không kết luận kỹ năng
    if np.isfinite(r).all() and np.isfinite(m).all():
        flat = m.std(ddof=0) <= 16 * np.finfo(float).eps                       # thị trường không đổi, chỉ còn sai số làm tròn
        beta = 0.0 if flat else _num(np.cov(r, m)[0, 1] / m.var())
        if beta is not None:
            resid = r - beta * m
            beta_ret, alpha = _num((1 + beta * m).prod() - 1), _num(resid.mean() * 252)
            t_alpha = _num(resid.mean() / resid.std() * np.sqrt(len(resid))) if resid.std() > 0 else 0.0
    st = load_json("paper/state.json", {})
    nreb = st.get("n_rebalance", 0)
    actual, index, costs = _num(nav.iloc[-1] / nav.iloc[0] - 1), _num((1 + m).prod() - 1), _num(st.get("costs_paid", 0))
    rep = {"period": {"start": str(nav.index[0].date()), "end": str(nav.index[-1].date()), "n_days": int(len(r))},
           "actual_return": actual,
           "counterfactuals": {"no_trade": 0.0, "index": index},
           "components": {"market_beta": beta, "beta_return": beta_ret, "residual_alpha_ann": alpha, "alpha_t": t_alpha},
           "costs_paid": costs, "n_rebalance": nreb}
    if None not in (actual, index, costs, beta, beta_ret, alpha, t_alpha):     # thiếu số nào thì không có khóa này: report.py không in mục
        if nreb < 12:
            rep["skill_assessment"] = f"CHƯA ĐỦ MẪU ({nreb} lần tái cơ cấu < 12) — không kết luận về kỹ năng"
        elif t_alpha >= 2:
            rep["skill_assessment"] = "CÓ DẤU HIỆU ALPHA (t ≥ 2) — cần tiếp tục theo dõi"
        else:
            rep["skill_assessment"] = "CHƯA PHÂN BIỆT ĐƯỢC VỚI MAY MẮN"
    save_json("reports/attribution_latest.json", rep)
    return rep
