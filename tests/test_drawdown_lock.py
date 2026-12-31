"""R1b (QĐ-5, QĐ-5a của ADR-0016; O-R của Owner): ngắt khi sụt giảm NAV 15% cho sổ giấy chính.

- engine.risk_gate: drawdown_path (hàm thuần), drawdown_problem, release_check (gỡ khóa chỉ khi Owner gộp PR đổi
  paper.risk_lock_release đúng bằng risk_lock.since), git_last_release_commit.
- engine.paper: đo NAV từng phiên (giá gốc của kho, sự kiện quyền theo phiên) giữa hai lần chạy, khóa, thanh lý, không đo được.
Fixture: kho giá và sổ giấy trong thư mục tạm (config.ROOT, paper.ROOT được vá). Không lịch phiên: trục phiên = ngày kho giá.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from engine import adjust, attribution, config, data, paper, report, risk_gate as rg  # noqa: E402

IDX = pd.bdate_range("2026-03-02", periods=30)
D = [str(x.date()) for x in IDX]
NONE_PREDS = pd.DataFrame(columns=["date", "model_id", "ticker", "score"])
CASH0, SH0 = 100_000_000.0, 90_000            # NAV ban đầu = 100 triệu + 90.000 × 10.000 = 1 tỷ = paper.initial_cash


def _prices(drop_at=None, drop_to=8_000.0, recover=9_800.0, tickers=("A", "B")):
    px = pd.DataFrame({t: 10_000.0 + 0 * np.arange(len(IDX)) for t in tickers}, index=IDX)
    if drop_at is not None:
        px.loc[IDX[drop_at], "A"] = drop_to
        px.loc[IDX[drop_at + 1]:, "A"] = recover
    return px


def _home(tmp, raw, skip=(), vol=None):
    vol = vol or {}
    rows = [{"date": d.strftime("%Y-%m-%d"), "ticker": t, "open": raw.at[d, t], "high": raw.at[d, t], "low": raw.at[d, t],
             "close": raw.at[d, t], "volume": vol.get(t, 10_000_000.0), "observed_at": "2026-03-01", "source": "fixture"}
            for d in raw.index for t in raw.columns if (str(d.date()), t) not in skip and pd.notna(raw.at[d, t])]
    data.save_store(pd.DataFrame(rows, columns=data.COLS), root=tmp)
    return tmp


def _state(home, last, positions=None, cash=CASH0, pending=None, **extra):
    positions = {"A": SH0} if positions is None else positions
    st = {"cash": cash, "positions": positions, "pending": pending, "last_rebalance": last, "costs_paid": 0.0,
          "n_rebalance": 0, "last_date": last,
          "dd": {"peak": 1_000_000_000.0, "peak_date": last, "checked_through": last,
                 "runs": [{"date": last, "positions": dict(positions), "cash": cash}]}, **extra}
    (home / "paper").mkdir(parents=True, exist_ok=True)
    (home / "paper" / "state.json").write_text(json.dumps(st), encoding="utf-8")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(paper, "ROOT", tmp_path)
    monkeypatch.setattr(adjust, "ROOT", tmp_path)                # tệp sự kiện quyền cũng ở thư mục tạm
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", None)
    return tmp_path


def _run(home, i, close, events=None, frozen=False, reg=None, preds=None):
    nav, decision = paper.run(D[i], close, NONE_PREDS if preds is None else preds, reg or {}, IDX, events=events,
                              frozen=frozen)
    return decision, _st(home)


def _st(home):
    return json.loads((home / "paper" / "state.json").read_text(encoding="utf-8"))


def _csv(home, name):
    p = home / "paper" / name
    return pd.read_csv(p, dtype=str) if p.exists() else pd.DataFrame()


# ---------- 1. hàm thuần ----------

def test_drawdown_path_measures_each_session_and_stops_at_a_gap():
    r = rg.drawdown_path([("s1", 1000.0), ("s2", 1100.0), ("s3", 930.0), ("s4", None), ("s5", 500.0)], 1000.0, 0.15)
    assert [x["date"] for x in r["rows"]] == ["s1", "s2", "s3"] and r["stopped_at"] == "s4"
    assert r["peak"] == 1100.0 and r["peak_date"] == "s2"
    assert r["breach"]["date"] == "s3" and abs(r["breach"]["drawdown"] - (1 - 930 / 1100)) < 1e-12
    assert rg.drawdown_path([("s1", 860.0)], 1000.0, 0.15)["breach"] is None            # 14% < 15%
    assert rg.drawdown_path([("s1", 850.0)], 1000.0, 0.15)["breach"]["date"] == "s1"    # đúng 15%: chạm ngưỡng
    with pytest.raises(ValueError):
        rg.drawdown_path([("s1", 1.0)], 0.0, 0.15)


@pytest.mark.parametrize("bad", [None, {}, {"max_drawdown": "TODO"}, {"max_drawdown": 0}, {"max_drawdown": 1.0},
                                 {"max_drawdown": True}, {"max_drawdown": float("nan")}])
def test_drawdown_problem_rejects_missing_or_broken_thresholds(bad):
    assert rg.drawdown_problem(bad)
    assert rg.drawdown_problem({"max_drawdown": 0.15}) is None
    assert config.CFG["paper"]["risk_limits"]["max_drawdown"] == 0.15
    assert "max_drawdown" not in rg.LIMIT_KEYS                                          # R1a giữ nguyên


# ---------- 2. khóa ở phiên chạm ngưỡng giữa hai lần chạy ----------

def test_breach_between_two_runs_locks_at_that_session(env):
    raw = _prices(drop_at=23)                                   # A: 10.000 → 8.000 ở IDX[23] (NAV 820 triệu, −18%), hồi 9.800
    home = _home(env, raw)
    _state(home, D[20])
    dec, st = _run(home, 25, raw)                               # lần chạy kế: IDX[25], đo IDX[21..25]
    lock = st["risk_lock"]
    assert lock["since"] == D[23] and lock["detected_on"] == D[25] and lock["liquidation"] == "PENDING"
    assert abs(lock["drawdown"] - 0.18) < 1e-6 and lock["nav"] == 820_000_000 and lock["peak"] == 1_000_000_000
    assert dec["action"] == "RISK_CASH_WAIT_OWNER" and dec["targets"] == "" and "thanh lý PENDING" in dec["models"]
    assert st["pending"] == [] and st["dd"]["checked_through"] == D[25]
    dd = _csv(home, "drawdown.csv")
    assert dd.date.tolist() == D[21:26] and dd.verified.unique().tolist() == ["True"]
    # NAV đã hồi (IDX[25]: 982 triệu, −1,8%) nhưng khóa vẫn còn
    dec, st = _run(home, 26, raw)
    assert "risk_lock" in st and st["positions"] == {} and st["risk_lock"]["liquidation"] == "DONE"
    assert st["risk_lock"]["liquidated_on"] == D[26]
    trd = _csv(home, "trades.csv")
    assert trd[(trd.date == D[26]) & (trd.side == "SELL")].asset.tolist() == ["A"]


def test_lock_blocks_buys_and_skips_models_while_it_holds(env):
    raw = _prices(drop_at=23)
    home = _home(env, raw)
    _state(home, D[20], pending=["A", "B"])                     # lệnh chờ: giữ A, mua B
    dec, st = _run(home, 25, raw)
    trd = _csv(home, "trades.csv")
    assert trd[trd.side == "UNFILLED_RISK_LOCK"].asset.tolist() == ["B"] and "B" not in st["positions"]
    reg = {"M": {"state": "ACTIVE", "backtest": {"ic_t": 3.0}}}
    preds = pd.DataFrame([(IDX[29], "M", t, float(k)) for k, t in enumerate("AB")], columns=["date", "model_id", "ticker",
                                                                                            "score"])
    for i in (26, 27, 28, 29):
        dec, st = _run(home, i, raw, reg=reg, preds=preds)
    decs = _csv(home, "decisions.csv")
    assert set(decs.action) == {"RISK_CASH_WAIT_OWNER"} and "REBALANCE" not in decs.action.tolist()
    assert "risk_lock" in st and st["positions"] == {}


# ---------- 3. sự kiện quyền giữa hai lần chạy ----------

def _events(rows):
    ev = pd.DataFrame(rows)
    for c in ("ex_date", "trade_date"):
        ev[c] = pd.to_datetime(ev[c])
    return ev


def test_split_between_runs_is_not_a_drawdown_and_cash_dividend_counts_from_its_session(env):
    raw = _prices()
    raw.loc[IDX[23]:, "A"] = 5_000.0                            # chia tách 2:1 ở IDX[23]: giá gốc giảm một nửa
    raw.loc[IDX[22], "B"] = 10_000.0
    home = _home(env, raw)
    _state(home, D[20], positions={"A": SH0, "B": 1_000})
    ev = _events([{"ticker": "A", "ex_date": D[23], "trade_date": D[23], "type": "stock_split", "ratio": 2.0,
                   "cash_per_share": np.nan, "status": "APPLIED"},
                  {"ticker": "B", "ex_date": D[22], "trade_date": D[22], "type": "cash_dividend", "ratio": np.nan,
                   "cash_per_share": 1_000.0, "status": "APPLIED"}])
    adj = raw.copy()
    adj.loc[:IDX[22], "A"] /= 2                                  # giá điều chỉnh neo tại as_of (như load_market)
    dec, st = _run(home, 25, adj, events=ev)
    assert "risk_lock" not in st and dec is None
    dd = _csv(home, "drawdown.csv").set_index("date")
    tax = config.CFG["costs"].get("dividend_tax", 0.0)
    assert float(dd.at[D[21], "nav"]) == round(CASH0 + SH0 * 10_000 + 1_000 * 10_000)
    assert float(dd.at[D[22], "nav"]) == round(CASH0 + 1_000 * 1_000 * (1 - tax) + SH0 * 10_000 + 1_000 * 10_000)
    assert float(dd.at[D[23], "nav"]) == float(dd.at[D[22], "nav"])                  # 2 × 90.000 × 5.000 = 90.000 × 10.000
    assert st["positions"]["A"] == 2 * SH0


# ---------- 4. không đo được ----------

def test_missing_raw_price_is_unverified_blocks_buys_then_resumes_and_locks(env, monkeypatch):
    """Thiếu giá gốc của A ở IDX[2], ngoài cửa sổ ADV 20 phiên của cổng R1a ở các phiên khớp, nên cổng R1a đạt và chỉ R1b chặn."""
    monkeypatch.setitem(config.CFG["paper"]["risk_limits"], "max_weight", 0.9)
    raw = _prices(drop_at=24)                                   # sụt 18% ở IDX[24]
    home = _home(env, raw, skip={(D[2], "A")})
    _state(home, D[1], pending=["A", "B"])
    close = raw.copy()                                           # bảng close có giá cho mọi phiên (như sau ffill)
    dec, st = _run(home, 25, close)
    assert dec["action"] == "DRAWDOWN_UNVERIFIED" and D[2] in dec["models"] and "thiếu giá gốc" in dec["models"]
    assert st["dd"]["checked_through"] == D[1] and "risk_lock" not in st
    trd = _csv(home, "trades.csv")
    assert trd[trd.side == "UNFILLED_RISK_UNVERIFIED"].asset.tolist() == ["B"] and "B" not in st["positions"]
    assert "UNFILLED_RISK_GATE" not in trd.side.tolist() and st["positions"] == {"A": SH0}       # không ép bán
    dec, st = _run(home, 26, close)                              # vẫn thiếu IDX[2]: lần chạy này cũng ghi
    decs = _csv(home, "decisions.csv")
    assert decs.action.tolist().count("DRAWDOWN_UNVERIFIED") == 2 and st["dd"]["checked_through"] == D[1]
    assert not (home / "paper" / "drawdown.csv").exists()
    # bổ sung giá gốc IDX[2] (kho chỉ ghi thêm): lần chạy sau đo tiếp từ IDX[2] và khóa ở IDX[24]
    data.save_store(pd.DataFrame([{"date": D[2], "ticker": "A", "open": 10_000.0, "high": 10_000.0, "low": 10_000.0,
                                   "close": 10_000.0, "volume": 1e7, "observed_at": "2026-04-20", "source": "fixture"}],
                                 columns=data.COLS), root=home)
    dec, st = _run(home, 27, close)
    assert st["risk_lock"]["since"] == D[24] and st["dd"]["checked_through"] == D[27]
    assert _csv(home, "drawdown.csv").date.tolist() == D[2:28]


def test_sessions_before_a_trade_made_while_unverified_are_valued_with_the_old_holdings(env):
    """Đo kẹt ở IDX[2]; lần chạy IDX[25] vẫn khớp lệnh bán A đang chờ (không ép bán, nhưng lệnh cũ vẫn khớp). Khi có giá
    IDX[2], các phiên IDX[2..25] phải định giá theo vị thế trước lần bán (còn A), phiên IDX[26] theo trạng thái sau lần bán."""
    raw = _prices()
    home = _home(env, raw, skip={(D[2], "A")})
    _state(home, D[1], pending=[])                               # lệnh chờ: bán hết A
    dec, st = _run(home, 25, raw)
    assert dec["action"] == "DRAWDOWN_UNVERIFIED" and st["positions"] == {} and st["dd"]["checked_through"] == D[1]
    cash_after = st["cash"]
    assert [r["date"] for r in st["dd"]["runs"]] == [D[1], D[25]]
    data.save_store(pd.DataFrame([{"date": D[2], "ticker": "A", "open": 10_000.0, "high": 10_000.0, "low": 10_000.0,
                                   "close": 10_000.0, "volume": 1e7, "observed_at": "2026-04-20", "source": "fixture"}],
                                 columns=data.COLS), root=home)
    dec, st = _run(home, 26, raw)
    dd = _csv(home, "drawdown.csv").set_index("date")
    assert dd.index.tolist() == D[2:27]
    assert {float(dd.at[x, "nav"]) for x in D[2:26]} == {CASH0 + SH0 * 10_000}
    assert float(dd.at[D[26], "nav"]) == round(cash_after)
    assert [r["date"] for r in st["dd"]["runs"]] == [D[26]]


@pytest.mark.parametrize("bad", [None, "TODO", 2.0])
def test_missing_or_broken_threshold_is_unverified(env, monkeypatch, bad):
    lim = dict(config.CFG["paper"]["risk_limits"])
    lim.pop("max_drawdown")
    if bad is not None:
        lim["max_drawdown"] = bad
    monkeypatch.setitem(config.CFG["paper"], "risk_limits", lim)
    raw = _prices()
    home = _home(env, raw)
    _state(home, D[20])
    dec, st = _run(home, 21, raw)
    assert dec["action"] == "DRAWDOWN_UNVERIFIED" and "max_drawdown" in dec["models"]
    assert st["dd"]["checked_through"] == D[20] and not (home / "paper" / "drawdown.csv").exists()


def test_broken_calendar_is_unverified(env):
    raw = _prices()
    home = _home(env, raw)
    _state(home, D[20])
    (home / "data").mkdir(exist_ok=True)
    (home / "data" / "trading_calendar.csv").write_text("date,is_session\n2026-03-02,2\n", encoding="utf-8")
    dec, st = _run(home, 21, raw)
    assert dec["action"] == "DRAWDOWN_UNVERIFIED" and "lịch" in dec["models"]


# ---------- 5. thanh lý khi khóa sàn ----------

def test_floor_locked_sell_stays_pending_and_is_not_reported_as_sold(env):
    raw = _prices(drop_at=23)
    raw.loc[IDX[26], "A"] = 9_800.0 * 0.93                       # IDX[26]: A giảm sàn −7% → không bán được
    raw.loc[IDX[27]:, "A"] = 9_000.0
    home = _home(env, raw)
    _state(home, D[20])
    _run(home, 25, raw)
    dec, st = _run(home, 26, raw)
    assert st["positions"] == {"A": SH0} and st["pending"] == [] and st["risk_lock"]["liquidation"] == "PENDING"
    assert "UNFILLED_LIMIT_DOWN" in _csv(home, "trades.csv").side.tolist()
    dec, st = _run(home, 27, raw)
    assert st["positions"] == {} and st["risk_lock"]["liquidation"] == "DONE" and st["risk_lock"]["liquidated_on"] == D[27]
    for i in range(28, 30):
        dec, st = _run(home, i, raw)
    lines = _csv(home, "decisions.csv")
    first = lines[lines.date == D[25]].models.item()
    assert "thanh lý PENDING, còn 1 mã (A)" in first and "DONE" not in first


# ---------- 5b. thanh lý theo giới hạn thanh khoản, giá gốc, chạy lại (bản chấm L-09 PR #91 vòng 1) ----------

def _cap(raw, vol, i, ticker="A"):
    """Số cổ phiếu được bán ở phiên IDX[i]: max_participation × giá trị giao dịch bình quân adv_sessions phiên / giá gốc,
    làm tròn xuống lô (tính độc lập với mã: từ bảng giá fixture)."""
    lim, lot = config.CFG["paper"]["risk_limits"], config.CFG["lot_size"]
    n = int(lim["adv_sessions"])
    p = raw[ticker].iloc[i - n + 1:i + 1].to_numpy(dtype=float)
    adv = float((p * vol).mean())
    return int(float(lim["max_participation"]) * adv / float(raw[ticker].iloc[i])) // lot * lot


def test_rerun_of_the_lock_session_does_not_sell_early(env):
    raw = _prices(drop_at=23)
    home = _home(env, raw)
    _state(home, D[20])
    _, st1 = _run(home, 25, raw)                                 # phát hiện, đặt lệnh thanh lý cho phiên sau
    assert st1["pending"] == [] and st1["pending_set_on"] == D[25]
    trd1 = _csv(home, "trades.csv")
    _, st2 = _run(home, 25, raw)                                 # chạy lại cùng phiên: không khớp, không ghi giao dịch
    assert _csv(home, "trades.csv").equals(trd1) and "SELL" not in trd1.get("side", pd.Series(dtype=str)).tolist()
    for k in ("positions", "cash", "pending", "pending_set_on", "risk_lock"):
        assert st2[k] == st1[k], k
    _, st3 = _run(home, 26, raw)                                 # phiên sau mới bán
    trd = _csv(home, "trades.csv")
    assert trd[trd.side == "SELL"].date.tolist() == [D[26]] and st3["positions"] == {}
    assert st3["risk_lock"]["liquidated_on"] == D[26] and "pending_set_on" not in st3


def test_liquidation_sells_within_the_participation_limit_and_flags_overdue(env):
    raw, v = _prices(drop_at=23), 200_000.0                      # A: 200.000 cp/phiên → ~20.100 cp/phiên được bán
    home = _home(env, raw, vol={"A": v})
    _state(home, D[20])
    _run(home, 25, raw)
    held = SH0
    for i in (26, 27, 28, 29):
        dec, st = _run(home, i, raw)
        if i == 26:                                              # chạy lại phiên vừa bán một phần: không bán thêm
            trd_before, st_before = _csv(home, "trades.csv"), st
            _, st_again = _run(home, 26, raw)
            assert _csv(home, "trades.csv").equals(trd_before) and st_again["positions"] == st_before["positions"]
            assert st_again["risk_lock"]["exit_sessions"] == 1
        cap = _cap(raw, v, i)
        trd = _csv(home, "trades.csv")
        sold = trd[(trd.date == D[i]) & (trd.side == "SELL")]
        assert sold.quantity.astype(int).tolist() == [min(cap, held)], i
        held -= min(cap, held)
        assert st["positions"] == ({"A": held} if held else {}) and st["risk_lock"]["exit_sessions"] == i - 25
        assert st["risk_lock"]["liquidation"] == "PENDING" and held > 0
    decs = _csv(home, "decisions.csv")
    assert decs[decs.action == "LIQUIDATION_PENDING"].date.tolist() == D[26:30]
    assert decs[decs.action == "LIQUIDATION_OVERDUE"].date.tolist() == D[28:30]          # sau 3 phiên khớp vẫn còn
    assert "max_exit_days 3" in decs[decs.action == "LIQUIDATION_OVERDUE"].models.iloc[0]
    assert st["risk_lock"]["overdue_since"] == D[28]


def test_liquidation_without_the_raw_price_of_the_session_waits_and_is_not_done(env):
    raw = _prices(drop_at=23)
    home = _home(env, raw, skip={(D[26], "A")})                  # kho thiếu giá gốc A phiên IDX[26]
    _state(home, D[20])
    _run(home, 25, raw)
    dec, st = _run(home, 26, raw)                                # bảng close (đã ffill) vẫn có giá A ở IDX[26]
    trd = _csv(home, "trades.csv")
    assert "SELL" not in trd.side.tolist() and trd[trd.side == "UNFILLED_NO_PRICE"].asset.tolist() == ["A"]
    assert st["positions"] == {"A": SH0} and st["risk_lock"]["liquidation"] == "PENDING"
    decs = _csv(home, "decisions.csv")
    assert "thiếu giá đóng cửa gốc phiên " + D[26] in decs[decs.action == "LIQUIDATION_PENDING"].models.item()
    data.save_store(pd.DataFrame([{"date": D[26], "ticker": "A", "open": 9_800.0, "high": 9_800.0, "low": 9_800.0,
                                   "close": 9_800.0, "volume": 1e7, "observed_at": "2026-04-20", "source": "fixture"}],
                                 columns=data.COLS), root=home)
    dec, st = _run(home, 27, raw)                                # có giá: thử lại và bán
    assert st["positions"] == {} and st["risk_lock"]["liquidation"] == "DONE" and st["risk_lock"]["liquidated_on"] == D[27]


@pytest.mark.parametrize("broken", ["TODO", None])
def test_broken_threshold_while_locked_keeps_the_lock_and_saves_the_state(env, monkeypatch, broken):
    """Ngưỡng hỏng SAU khi đã khóa (broken=None: mất cả khối risk_limits): tới kỳ ghi lại RISK_CASH_WAIT_OWNER, lần chạy không
    dừng; ngưỡng trong thông báo lấy từ risk_lock; vẫn ghi DRAWDOWN_UNVERIFIED, giữ khóa và lưu trạng thái."""
    monkeypatch.setitem(config.CFG["paper"], "rebalance_days", 1)          # tới kỳ mỗi phiên
    raw = _prices(drop_at=23)
    home = _home(env, raw)
    _state(home, D[20])
    _, st = _run(home, 25, raw)
    assert st["risk_lock"]["threshold"] == 0.15 and st["risk_lock"]["max_exit_days"] == 3
    _, st = _run(home, 26, raw)                                  # bán hết
    assert st["risk_lock"]["liquidation"] == "DONE"
    if broken is None:
        monkeypatch.setitem(config.CFG["paper"], "risk_limits", None)
    else:
        monkeypatch.setitem(config.CFG["paper"]["risk_limits"], "max_drawdown", broken)
    dec, st = _run(home, 27, raw)
    today = _csv(home, "decisions.csv").query("date == @D[27]")
    assert {"DRAWDOWN_UNVERIFIED", "RISK_CASH_WAIT_OWNER"} <= set(today.action)
    assert "ngưỡng 15%" in today[today.action == "RISK_CASH_WAIT_OWNER"].models.item()
    assert dec["action"] == "RISK_CASH_WAIT_OWNER" and st["last_date"] == D[27] and "risk_lock" in st


def test_liquidation_with_broken_limits_sells_nothing_and_retries(env, monkeypatch):
    raw = _prices(drop_at=23)
    home = _home(env, raw)
    _state(home, D[20])
    _run(home, 25, raw)
    monkeypatch.setitem(config.CFG["paper"], "risk_limits", None)
    dec, st = _run(home, 26, raw)
    trd = _csv(home, "trades.csv")
    assert trd[trd.date == D[26]].side.tolist() == ["UNFILLED_LIQUIDITY"] and st["positions"] == {"A": SH0}
    assert st["risk_lock"]["liquidation"] == "PENDING" and st["risk_lock"]["exit_sessions"] == 1 and st["pending"] == []
    decs = _csv(home, "decisions.csv").query("date == @D[26]")
    assert "thiếu paper.risk_limits" in decs[decs.action == "LIQUIDATION_PENDING"].models.item()
    assert "DRAWDOWN_UNVERIFIED" in decs.action.tolist()


# ---------- 6. chạy lại cùng phiên, dữ liệu đóng băng ----------

def test_running_the_same_session_twice_adds_no_row_and_keeps_the_state(env):
    raw = _prices()
    home = _home(env, raw)
    _state(home, D[20])
    _, st1 = _run(home, 22, raw)
    rows1 = _csv(home, "drawdown.csv")
    _, st2 = _run(home, 22, raw)
    assert _csv(home, "drawdown.csv").equals(rows1) and st1["dd"] == st2["dd"]
    assert rows1.date.tolist() == D[21:23]


def test_frozen_data_still_measures_and_locks(env):
    raw = _prices(drop_at=23)
    home = _home(env, raw)
    _state(home, D[20])
    dec, st = _run(home, 25, raw, frozen=True)
    assert st["risk_lock"]["since"] == D[23] and st["pending"] == [] and st["positions"] == {"A": SH0}
    assert set(_csv(home, "decisions.csv").action) == {"RISK_CASH_WAIT_OWNER", "NO_DECISION_DATA_QUALITY"}
    dec, st = _run(home, 26, raw)                                # hết đóng băng: lệnh bán chờ mới khớp
    assert st["positions"] == {} and st["risk_lock"]["liquidation"] == "DONE"


# ---------- 7. chỉ Owner gỡ khóa ----------

class Api:
    def __init__(self, merged_by="owner", base="main", merged=True, fail=False, pulls=None):
        self.merged_by, self.base, self.merged, self.fail, self.pulls, self.calls = merged_by, base, merged, fail, pulls, []

    def __call__(self, path):
        self.calls.append(path)
        if self.fail:
            raise OSError("mạng lỗi")
        if path.startswith("commits/"):
            return self.pulls if self.pulls is not None else [
                {"number": 91, "merged_at": "2026-04-10T00:00:00Z" if self.merged else None, "base": {"ref": self.base}}]
        return {"number": 91, "merged": self.merged, "merged_at": "2026-04-10T00:00:00Z", "merged_by": {"login": self.merged_by}}


def _git(value):
    """git_last_release_commit giả: commit đổi giá trị mới nhất là 'aaaa…' và đặt `value`."""
    return lambda root: ("a" * 40, value, None)


GIT = _git("2026-03-25")


@pytest.mark.parametrize("value, api, git, ok, why", [
    ("2026-03-25", Api(), GIT, True, "chủ kho"),
    (None, Api(), GIT, False, None),
    ("2026-03-24", Api(), GIT, False, "khác risk_lock.since"),
    ("2026-03-25", Api(merged_by="ai-khac"), GIT, False, "không phải chủ kho"),
    ("2026-03-25", Api(base="feature"), GIT, False, "không thuộc PR nào đã gộp vào main"),
    ("2026-03-25", Api(merged=False), GIT, False, "không thuộc PR nào đã gộp vào main"),
    ("2026-03-25", Api(pulls=[]), GIT, False, "không thuộc PR nào"),
    ("2026-03-25", Api(fail=True), GIT, False, "API GitHub"),
    ("2026-03-25", Api(), lambda root: (None, None, "kho nông (shallow clone)"), False, "kho nông"),
    ("2026-03-25", Api(), _git("2026-03-24"), False, "lần đổi giá trị paper.risk_lock_release mới nhất"),
    ("2026-03-25", Api(), _git(None), False, "khác risk_lock.since"),
])
def test_release_check_needs_the_exact_value_and_an_owner_merged_pr(value, api, git, ok, why):
    got, reason = rg.release_check({"since": "2026-03-25"}, value, root=".", git=git, api=api, owner="owner")
    assert got is ok and (reason is None if why is None else why in reason)
    import datetime as dt
    assert rg.release_check({"since": "2026-03-25"}, dt.date(2026, 3, 25), root=".", git=GIT, api=Api(), owner="owner")[0]
    assert not rg.release_check({"since": "2026-03-25"}, "2026-03-25", root=".", git=GIT, api=Api(), owner="")[0]


def _locked_home(env):
    raw = _prices(drop_at=23)
    home = _home(env, raw)
    _state(home, D[20])
    _run(home, 25, raw)
    _run(home, 26, raw)                                          # bán hết
    assert _st(home)["risk_lock"]["since"] == D[23]
    return home, raw


def test_recovered_nav_or_wrong_release_does_not_unlock(env, monkeypatch):
    home, raw = _locked_home(env)
    monkeypatch.setattr(rg, "git_last_release_commit", _git(D[23]))
    monkeypatch.setattr(rg, "github_api", Api())
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "owner")
    _run(home, 27, raw)                                          # chưa đặt giá trị gỡ: NAV hồi cũng không gỡ
    assert "risk_lock" in _st(home)
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", D[22])
    dec, st = _run(home, 28, raw)
    assert "risk_lock" in st and dec["action"] == "RISK_LOCK_RELEASE_UNVERIFIED" and "khác risk_lock.since" in dec["models"]


@pytest.mark.parametrize("api, git, why", [
    (Api(merged_by="ai-khac"), _git(D[23]), "không phải chủ kho"),
    (Api(fail=True), _git(D[23]), "API GitHub"),
    (Api(), _git(D[22]), "lần đổi giá trị paper.risk_lock_release mới nhất"),
    (Api(), lambda root: (None, None, "kho nông (shallow clone): thiếu lịch sử git"), "kho nông"),
])
def test_release_without_owner_merge_keeps_the_lock(env, monkeypatch, api, git, why):
    home, raw = _locked_home(env)
    monkeypatch.setattr(rg, "git_last_release_commit", git)
    monkeypatch.setattr(rg, "github_api", api)
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "owner")
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", D[23])
    dec, st = _run(home, 27, raw)
    assert "risk_lock" in st and dec["action"] == "RISK_LOCK_RELEASE_UNVERIFIED" and why in dec["models"]


def test_owner_release_unlocks_and_resets_the_peak(env, monkeypatch):
    home, raw = _locked_home(env)
    monkeypatch.setattr(rg, "git_last_release_commit", _git(D[23]))
    monkeypatch.setattr(rg, "github_api", Api())
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "owner")
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", D[23])
    dec, st = _run(home, 27, raw)
    assert "risk_lock" not in st and dec["action"] == "RISK_LOCK_RELEASED_BY_OWNER"
    assert st["risk_lock_released"] == {"since": D[23], "on": D[27]}
    assert st["dd"]["peak"] == st["dd"]["nav"] and st["dd"]["peak_date"] == D[27]
    dec, st = _run(home, 28, raw)                                # giá trị cũ còn trong config: không còn khóa nào để gỡ
    assert dec is None or dec["action"] not in ("RISK_LOCK_RELEASED_BY_OWNER", "RISK_LOCK_RELEASE_UNVERIFIED")


def _repo(path):
    """Kho git tạm: → (git, commit); commit(nội dung, thông điệp[, tệp]) ghi tệp, commit và trả sha."""
    path.mkdir(parents=True, exist_ok=True)

    def git(*a):
        return subprocess.run(["git", *a], cwd=path, check=True, capture_output=True, text=True).stdout.strip()

    def commit(text, msg, name="config.yaml"):
        (path / name).write_text(text, encoding="utf-8")
        git("add", name)
        git("commit", "-q", "-m", msg)
        return git("rev-parse", "HEAD")
    git("init", "-q")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    return git, commit


def test_git_release_commit_follows_the_yaml_value_and_refuses_shallow_clones(tmp_path):
    """Bản chấm L-09 PR #91 vòng 2, BLOCKER 2: chỉ commit đổi GIÁ TRỊ paper.risk_lock_release mới tính; commit chỉ sửa chú
    thích có tên field, đổi ngoặc kép, đổi định dạng hay khóa khác thì không; dòng đổi giá trị không chứa tên field vẫn tính."""
    src = tmp_path / "src"
    _, commit = _repo(src)
    commit("paper:\n  risk_lock_release: null\n", "a")                                      # commit gốc: null, chưa đổi
    b = commit("paper:\n  risk_lock_release: 2026-03-25\n", "b")                            # đổi giá trị
    commit("x", "c", name="note.txt")                                                       # không đụng config.yaml
    commit("paper:\n  # risk_lock_release: chỉ chủ kho đổi\n  risk_lock_release: '2026-03-25'\n", "d")  # chú thích, ngoặc
    commit("paper:\n  risk_lock_release:\n    2026-03-25\n  other: 1\n", "e")               # định dạng, khóa khác
    assert rg.git_last_release_commit(src) == (b, "2026-03-25", None)
    f = commit("paper:\n  risk_lock_release:\n    2026-03-27\n  other: 1\n", "f")           # dòng đổi không có tên field
    assert rg.git_last_release_commit(src) == (f, "2026-03-27", None)
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{src}", str(shallow)], check=True, capture_output=True)
    sha, value, why = rg.git_last_release_commit(shallow)
    assert sha is None and value is None and "kho nông" in why
    commit("paper: [\n", "g")                                                                # YAML hỏng: không đoán
    sha, value, why = rg.git_last_release_commit(src)
    assert sha is None and value is None and "không phải YAML hợp lệ" in why
    root = tmp_path / "root"
    _, commit = _repo(root)
    r0 = commit("paper:\n  risk_lock_release: 2026-03-25\n", "gốc")                         # commit gốc đặt giá trị
    assert rg.git_last_release_commit(root) == (r0, "2026-03-25", None)
    added = tmp_path / "added"
    _, commit = _repo(added)
    commit("x", "gốc", name="note.txt")
    a1 = commit("paper:\n  risk_lock_release: 2026-03-25\n", "thêm config.yaml")             # commit cha chưa có tệp
    assert rg.git_last_release_commit(added) == (a1, "2026-03-25", None)
    never = tmp_path / "never"
    _, commit = _repo(never)
    commit("paper:\n  risk_lock_release: null  # risk_lock_release\n", "n0")
    commit("paper:\n  risk_lock_release: null  # risk_lock_release: sửa chú thích\n", "n1")
    sha, value, why = rg.git_last_release_commit(never)
    assert sha is None and "không tìm thấy commit nào đổi giá trị" in why


class ShaApi:
    """API GitHub giả theo commit: commits/{sha}/pulls → PR prs[sha] đã gộp vào main; pulls/{số} → người gộp merged_by[số]."""
    def __init__(self, prs, merged_by):
        self.prs, self.merged_by, self.calls = prs, merged_by, []

    def __call__(self, path):
        self.calls.append(path)
        kind, key = path.split("/")[:2]
        if kind == "commits":
            return ([{"number": self.prs[key], "merged_at": "2026-04-10T00:00:00Z", "base": {"ref": "main"}}]
                    if key in self.prs else [])
        n = int(key)
        return {"number": n, "merged": True, "merged_at": "2026-04-10T00:00:00Z", "merged_by": {"login": self.merged_by[n]}}


def test_owner_comment_commit_after_an_unapproved_value_change_keeps_the_lock(env, monkeypatch):
    """Bản chấm L-09 PR #91 vòng 2, BLOCKER 2 (đối kháng, git thật): giá trị gỡ do một PR không phải chủ kho gộp đặt; sau đó chủ
    kho gộp PR chỉ sửa chú thích có tên field. Commit được xác minh là commit đổi GIÁ TRỊ → giữ khóa. Đối chứng: chủ kho gộp
    PR đổi giá trị thì gỡ."""
    home, raw = _locked_home(env)                                # khóa từ D[23], đã bán hết
    _, commit = _repo(home)
    commit("paper:\n  risk_lock_release: null\n", "nền")
    bad = commit(f"paper:\n  risk_lock_release: {D[23]}\n", "đổi giá trị, không do chủ kho gộp")
    note = commit(f"paper:\n  # risk_lock_release: chỉ chủ kho gộp PR đổi giá trị này\n  risk_lock_release: {D[23]}\n",
                  "chỉ sửa chú thích")
    api = ShaApi({bad: 7, note: 8}, {7: "ai-khac", 8: "owner"})
    monkeypatch.setattr(rg, "github_api", api)
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "owner")
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", D[23])
    dec, st = _run(home, 27, raw)
    assert "risk_lock" in st and dec["action"] == "RISK_LOCK_RELEASE_UNVERIFIED"
    assert "không phải chủ kho" in dec["models"] and "#7: ai-khac" in dec["models"]
    assert f"commits/{bad}/pulls" in api.calls and f"commits/{note}/pulls" not in api.calls
    commit("paper:\n  risk_lock_release: null\n", "về null")                                 # đối chứng
    good = commit(f"paper:\n  risk_lock_release: {D[23]}\n", "chủ kho gộp PR đặt lại giá trị")
    api.prs[good], api.merged_by[9] = 9, "owner"
    _, st = _run(home, 28, raw)
    rel = _csv(home, "decisions.csv").query("date == @D[28] and action == 'RISK_LOCK_RELEASED_BY_OWNER'")
    assert "risk_lock" not in st and "PR #9" in rel.models.item() and good[:7] in rel.models.item()


def test_owner_release_during_liquidation_waits_until_everything_is_sold(env, monkeypatch):
    """Bản chấm L-09 PR #91 vòng 2, BLOCKER 1; Owner chọn 22/11/2026 «Hoãn gỡ tới khi thanh lý xong»: Owner gỡ khi đã bán một
    phần → giữ khóa, RISK_LOCK_RELEASE_UNVERIFIED «thanh lý chưa xong», không phiên nào bán quá giới hạn thanh khoản; lần
    chạy đầu tiên sau khi thanh lý DONE thì gỡ, đỉnh đặt lại."""
    raw, v = _prices(drop_at=23), 400_000.0                      # A: ~40.200 cp/phiên được bán → hết sau 3 phiên khớp
    home = _home(env, raw, vol={"A": v})
    _state(home, D[20])
    _run(home, 25, raw)
    _, st = _run(home, 26, raw)                                  # phiên khớp thứ nhất: bán một phần
    assert st["positions"] == {"A": SH0 - _cap(raw, v, 26)} and st["risk_lock"]["liquidation"] == "PENDING"
    monkeypatch.setattr(rg, "git_last_release_commit", _git(D[23]))
    monkeypatch.setattr(rg, "github_api", Api())
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "owner")
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", D[23])  # Owner gỡ khi còn vị thế
    for i in (27, 28):
        before = st["positions"]["A"]
        _, st = _run(home, i, raw)
        trd = _csv(home, "trades.csv")
        sold = trd[(trd.date == D[i]) & (trd.side == "SELL")].quantity.astype(int).tolist()
        assert sold == [min(_cap(raw, v, i), before)], i         # bán theo giới hạn, không bán hết một lần
        assert "risk_lock" in st and "risk_lock_released" not in st
        day = D[i]
        rel = _csv(home, "decisions.csv").query("date == @day and action == 'RISK_LOCK_RELEASE_UNVERIFIED'")
        assert "thanh lý chưa xong, còn 1 mã (A)" in rel.models.item() and "chủ kho" in rel.models.item()
    assert st["positions"] == {} and st["risk_lock"]["liquidation"] == "DONE" and st["risk_lock"]["liquidated_on"] == D[28]
    decs = _csv(home, "decisions.csv")
    assert not {"RISK_LOCK_RELEASED_BY_OWNER", "LIQUIDATION_OVERDUE"} & set(decs.action)
    _, st = _run(home, 29, raw)                                  # lần chạy đầu tiên sau khi thanh lý xong: gỡ
    assert "risk_lock" not in st and st["risk_lock_released"] == {"since": D[23], "on": D[29]}
    assert _csv(home, "decisions.csv").query("date == @D[29]").action.tolist().count("RISK_LOCK_RELEASED_BY_OWNER") == 1
    assert st["dd"]["peak"] == st["dd"]["nav"] and st["dd"]["peak_date"] == D[29]


def test_owner_release_with_a_position_that_cannot_be_sold_keeps_the_lock_and_flags_overdue(env, monkeypatch):
    """Owner 22/11/2026: mã không bán được mãi (ở đây: giao dịch quá ít, giới hạn chưa đủ một lô) thì khóa còn mãi, kèm
    LIQUIDATION_OVERDUE; mỗi lần chạy ghi RISK_LOCK_RELEASE_UNVERIFIED «thanh lý chưa xong»."""
    raw = _prices(drop_at=23)
    home = _home(env, raw, vol={"A": 100.0})
    _state(home, D[20])
    _run(home, 25, raw)
    monkeypatch.setattr(rg, "git_last_release_commit", _git(D[23]))
    monkeypatch.setattr(rg, "github_api", Api())
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "owner")
    monkeypatch.setitem(config.CFG["paper"], "risk_lock_release", D[23])
    for i in (26, 27, 28, 29):
        _, st = _run(home, i, raw)
    assert "risk_lock" in st and st["positions"] == {"A": SH0} and st["risk_lock"]["liquidation"] == "PENDING"
    decs = _csv(home, "decisions.csv")
    rel = decs[decs.action == "RISK_LOCK_RELEASE_UNVERIFIED"]
    assert rel.date.tolist() == D[26:30] and rel.models.str.contains("thanh lý chưa xong, còn 1 mã").all()
    assert decs[decs.action == "LIQUIDATION_OVERDUE"].date.tolist() == D[28:30]
    assert "RISK_LOCK_RELEASED_BY_OWNER" not in decs.action.tolist() and "SELL" not in _csv(home, "trades.csv").side.tolist()


# ---------- 8. sổ không có vị thế: đầu ra cũ không đổi ----------

def _book_without_positions(home, monkeypatch, measure):
    monkeypatch.setattr(config, "ROOT", home)
    monkeypatch.setattr(paper, "ROOT", home)
    if not measure:                                             # như trước R1b: không đo, không khóa
        monkeypatch.setattr(paper, "_measure_drawdown", lambda *a, **k: (None, None))
    raw = _prices()
    _home(home, raw)
    for i in (20, 21, 22, 25, 29):
        paper.run(D[i], raw, NONE_PREDS, {}, IDX)
    monkeypatch.undo()
    out = {n: (home / "paper" / n).read_bytes() for n in ("nav.csv", "decisions.csv") if (home / "paper" / n).exists()}
    st = json.loads((home / "paper" / "state.json").read_text(encoding="utf-8"))
    return out, st


def test_book_without_positions_keeps_its_outputs_byte_for_byte(tmp_path, monkeypatch):
    new, st_new = _book_without_positions(tmp_path / "r1b", monkeypatch, measure=True)
    old, st_old = _book_without_positions(tmp_path / "old", monkeypatch, measure=False)
    assert new == old and not (tmp_path / "r1b" / "paper" / "trades.csv").exists()
    dd = st_new.pop("dd")
    st_old.pop("dd")
    assert st_new == st_old and dd["checked_through"] == D[29] and dd["peak"] == 1_000_000_000.0
    rows = pd.read_csv(tmp_path / "r1b" / "paper" / "drawdown.csv", dtype=str)
    assert rows.date.tolist() == D[20:30] and set(rows.drawdown) == {"0.0"}


# ---------- 9. phiên khớp mã không có giá (TTC-GD1-Q05 vòng sửa 1, B01): không khớp bằng giá điền tiếp ----------
# «Có giá» theo ADR-0016 QĐ-11a mục 1: có dòng giá gốc với khối lượng > 0. Bảng close truyền vào vẫn có giá A ở D[26] (ffill).

SIX = tuple("ABCDEF")


def _unpriced_home(env, kind, **prices):
    raw = _prices(**prices)
    p = float(raw.at[IDX[26], "A"])
    home = _home(env, raw, skip={(D[26], "A")})
    if kind == "volume_0":
        data.save_store(pd.DataFrame([{"date": D[26], "ticker": "A", "open": p, "high": p, "low": p, "close": p,
                                       "volume": 0.0, "observed_at": "2026-04-20", "source": "fixture"}], columns=data.COLS),
                        root=home)
    return home, raw


@pytest.mark.parametrize("kind", ["thieu_dong", "volume_0"])
def test_a_normal_sell_waits_for_a_traded_price(env, kind):
    home, raw = _unpriced_home(env, kind)
    _state(home, D[25], pending=[])
    _, st = _run(home, 26, raw)
    trd = _csv(home, "trades.csv")
    assert trd[["date", "asset", "side", "quantity", "fees"]].values.tolist() == [[D[26], "A", "UNFILLED_NO_PRICE", "0", "0"]]
    assert st["positions"] == {"A": SH0} and st["cash"] == CASH0 and st["pending"] == [] and st["n_rebalance"] == 0
    _, st = _run(home, 27, raw)                                  # phiên sau A có giá: lệnh chờ khớp đúng một lần
    trd = _csv(home, "trades.csv")
    assert trd[trd.side == "SELL"][["date", "quantity"]].values.tolist() == [[D[27], str(SH0)]] and st["positions"] == {}


def test_a_buy_waits_when_the_session_has_no_volume(env):
    home, raw = _unpriced_home(env, "volume_0", tickers=SIX)
    _state(home, D[25], positions={}, cash=1_000_000_000.0, pending=list(SIX))
    _, st = _run(home, 26, raw)
    trd = _csv(home, "trades.csv")
    assert trd[trd.side == "UNFILLED_NO_PRICE"].asset.tolist() == ["A"] and trd[trd.side == "BUY"].asset.tolist() == list("BCDEF")
    assert st["pending"] == list(SIX) and "A" not in st["positions"]
    _, st = _run(home, 27, raw)
    trd = _csv(home, "trades.csv")
    assert trd[trd.date == D[27]][["asset", "side"]].values.tolist() == [["A", "BUY"]] and st["pending"] is None


def test_a_buy_without_a_store_row_is_stopped_by_the_liquidity_gate(env):
    home, raw = _unpriced_home(env, "thieu_dong", tickers=SIX)
    _state(home, D[25], positions={}, cash=1_000_000_000.0, pending=list(SIX))
    _, st = _run(home, 26, raw)                                  # cổng R1a (thanh khoản 20 phiên) chặn sẵn, không cần luật mới
    assert set(_csv(home, "trades.csv").side) == {"UNFILLED_RISK_GATE"} and st["positions"] == {}


def test_liquidation_waits_when_the_session_has_no_volume(env):
    home, raw = _unpriced_home(env, "volume_0", drop_at=23, recover=8_000.0)
    _state(home, D[20])
    _run(home, 25, raw)                                          # sụt giảm ≥ 15%: khóa, đặt lệnh thanh lý
    _, st = _run(home, 26, raw)
    trd = _csv(home, "trades.csv")
    assert trd[["asset", "side"]].values.tolist() == [["A", "UNFILLED_NO_PRICE"]]
    assert st["positions"] == {"A": SH0} and st["risk_lock"]["liquidation"] == "PENDING"
    decs = _csv(home, "decisions.csv")
    assert "khối lượng lớn hơn 0" in decs[decs.action == "LIQUIDATION_PENDING"].models.item()
    _, st = _run(home, 27, raw)
    assert _csv(home, "trades.csv").side.tolist()[-1] == "SELL"


# ---------- 10. mã đang giữ không định giá được (TTC-GD1-Q05 vòng sửa 2, C3) ----------

def _gap_book(env, tickers=("A", "B"), **state):
    """Kho thiếu giá A từ D[20]; bảng close điền tiếp tối đa 5 phiên như load_market, nên từ D[25] A không có giá."""
    raw = _prices(tickers=tickers)
    home = _home(env, raw, skip={(d, "A") for d in D[20:28]})
    close = raw.copy()
    close.loc[IDX[25]:IDX[27], "A"] = np.nan
    _state(home, D[24], **state)
    return home, close


def test_a_session_that_cannot_be_valued_writes_no_nav_and_keeps_the_orders(env):
    home, close = _gap_book(env, tickers=SIX, pending=["B", "C", "D", "E", "F"])
    for i in (25, 26, 27):
        dec, st = _run(home, i, close)
        assert st["positions"] == {"A": SH0} and st["cash"] == CASH0 and st["pending"] == ["B", "C", "D", "E", "F"]
    assert _csv(home, "nav.csv").empty and set(_csv(home, "trades.csv").side) == {"UNFILLED_NO_PRICE"}
    decs = _csv(home, "decisions.csv")
    rows = decs[decs.action == "NAV_UNPRICED"]
    assert rows.date.tolist() == D[25:28] and rows.models.str.contains(r"\bA\b").all()
    assert set(decs.action) == {"NAV_UNPRICED", "DRAWDOWN_UNVERIFIED"}
    _, st = _run(home, 28, close)                                # A có giá lại: định giá được, lệnh bán chờ khớp một lần
    nav, trd = _csv(home, "nav.csv"), _csv(home, "trades.csv")
    assert nav.date.tolist() == [D[28]] and nav.nav.notna().all()
    assert trd[trd.side == "SELL"][["date", "asset"]].values.tolist() == [[D[28], "A"]] and "A" not in st["positions"]


def test_buy_orders_survive_when_the_unpriced_holding_is_itself_a_target(env):
    home, close = _gap_book(env, tickers=SIX, pending=list(SIX))         # A đang giữ và vẫn thuộc mục tiêu: không có lệnh bán chờ
    _, st = _run(home, 25, close)
    assert st["pending"] == list(SIX) and st["positions"] == {"A": SH0} and _csv(home, "trades.csv").empty


def test_no_new_target_is_set_while_a_holding_has_no_price(env):
    home, close = _gap_book(env, last_rebalance=None)            # đến kỳ tái cơ cấu đúng phiên không định giá được
    reg = {"m": {"state": "ACTIVE", "backtest": {"ic_t": 4.0}}}
    preds = pd.DataFrame({"date": D[25], "model_id": "m", "ticker": ["A", "B"], "score": [0.1, 0.9]})
    _, st = _run(home, 25, close, reg=reg, preds=preds)
    assert st["pending"] is None and st["last_rebalance"] is None        # kỳ vẫn đến hạn: quyết định lại khi định giá được
    assert not set(_csv(home, "decisions.csv").action) & {"REBALANCE", "RISK_GATE_FAIL", "NO_ACTION_CASH"}


def test_liquidation_and_frozen_sessions_also_write_no_empty_nav(env):
    home, close = _gap_book(env)
    _, st = _run(home, 25, close, frozen=True)
    lock = {"since": D[24], "detected_on": D[24], "drawdown": 0.16, "peak": 1e9, "nav": 8.4e8, "threshold": 0.15,
            "max_exit_days": 3, "exit_sessions": 0, "liquidation": "PENDING"}
    _state(home, D[25], pending=[], risk_lock=lock)
    _, st = _run(home, 26, close)
    assert _csv(home, "nav.csv").empty and _csv(home, "decisions.csv").action.tolist().count("NAV_UNPRICED") == 2
    assert st["positions"] == {"A": SH0} and st["pending"] == [] and st["risk_lock"]["liquidation"] == "PENDING"


def test_a_holding_missing_from_the_price_table_does_not_stop_the_run(env):
    home, close = _gap_book(env, pending=[])
    _, st = _run(home, 28, close.drop(columns="A"))              # mã rời config.universe khi còn giữ: kho có giá, bảng thì không
    assert st["positions"] == {"A": SH0} and st["cash"] == CASH0 and st["pending"] == [] and _csv(home, "nav.csv").empty
    assert _csv(home, "trades.csv").side.tolist() == ["UNFILLED_NO_PRICE"]
    assert "NAV_UNPRICED" in _csv(home, "decisions.csv").action.tolist()


# Mã rời bảng giá khi sổ đang thanh lý (bản chấm vòng 1 của gói hẹp, C1): bán theo giá gốc của kho. Ca BSR: giá thật 10–15/12/2026,
# giữ 6.000 cổ phần và 719 triệu, khóa ngày 11/12, từ 14/12 bảng giá không còn BSR; A là mã khác, còn trong bảng.
XD = pd.bdate_range(end="2026-12-16", periods=30)
E10, E11, E14, E15, E16 = (str(x.date()) for x in XD[-5:])


def _bsr(env, bsr=None, vol=5e6, day_vol=None, a=None, table_a=None, held=None, upto=E16, extra=()):
    """Chạy sổ các phiên 11/12 → `upto`. bsr, a: giá đóng cửa gốc ghi đè theo ngày (None: kho thiếu dòng); day_vol: khối lượng BSR theo ngày;
    table_a: giá A trong bảng (mặc định bằng giá gốc); extra: (ngày, mã, giá đóng cửa) thêm vào kho. → {ngày: trạng thái sổ sau phiên}"""
    raw = pd.DataFrame({"BSR": 22_050.0, "A": 10_000.0}, index=XD)
    for t, px in (("BSR", {E11: 21_700.0, E14: 20_950.0, E15: 21_100.0, E16: 21_100.0, **(bsr or {})}), ("A", a or {})):
        for d, p in px.items():
            raw.loc[pd.Timestamp(d), t] = np.nan if p is None else p
    data.save_store(pd.DataFrame([{"date": d, "ticker": t, "open": p, "high": p, "low": p, "close": p, "observed_at": "2026-12-20", "source": "fixture",
                                   "volume": (day_vol or {}).get(str(d.date()), vol) if t == "BSR" else 1e8}
                                  for d in XD for t, p in raw.loc[d].items() if pd.notna(p)], columns=data.COLS), root=env)
    if extra:
        data.save_store(pd.DataFrame([{"date": d, "ticker": t, "open": 1e4, "high": 1e4, "low": 1e4, "close": p, "volume": 5e6,
                                       "observed_at": "2026-12-20", "source": "fixture"} for d, t, p in extra], columns=data.COLS), root=env)
    held = held or {"BSR": 6_000}
    _state(env, E10, positions=held, cash=719e6 - 1e4 * held.get("A", 0))
    close, out = raw.ffill(limit=5), {}
    for d, p in (table_a or {}).items():
        close.loc[pd.Timestamp(d), "A"] = p
    for d in (E11, E14, E15, E16):
        if d <= upto:
            paper.run(d, close if d == E11 else close[["A"]], NONE_PREDS, {}, XD)
            out[d] = _st(env)
    assert out[E11]["risk_lock"]["since"] == E11 and out[E11]["positions"] == held
    return out


def _rows(home, name, *cols):
    df = _csv(home, name)
    return df[list(cols)].values.tolist() if len(df) else []


def test_liquidation_sells_a_holding_that_left_the_price_table(env):
    st = _bsr(env)[E14]
    assert _rows(env, "trades.csv", "date", "asset", "side", "quantity", "price") == [[E14, "BSR", "SELL", "6000", "20929.05"]]
    assert st["positions"] == {} and st["cash"] == pytest.approx(844_260_364.25) and st["pending"] is None
    assert st["risk_lock"]["liquidation"] == "DONE" and st["risk_lock"]["liquidated_on"] == E14
    assert _rows(env, "nav.csv", "date", "nav", "n_positions") == [[E11, "849200000.0", "1"], [E14, "844260364.0", "0"], [E15, "844260364.0", "0"],
                                                                   [E16, "844260364.0", "0"]]
    assert _csv(env, "decisions.csv").action.tolist() == ["RISK_CASH_WAIT_OWNER"]


def test_a_partly_sold_holding_that_left_the_price_table_has_no_nav_until_it_is_gone(env):
    out = _bsr(env, vol=30_000.0)                                # giới hạn thanh khoản: hơn 3.000 cổ phần mỗi phiên
    lim, n = config.CFG["paper"]["risk_limits"], int(config.CFG["paper"]["risk_limits"]["adv_sessions"])
    px = [22_050.0] * (n - 2) + [21_700.0, 20_950.0]
    cap = int(float(lim["max_participation"]) * 30_000.0 * sum(px) / n / 20_950.0) // 100 * 100
    assert 3_000 <= cap < 6_000 and out[E14]["positions"] == {"BSR": 6_000 - cap} and out[E14]["risk_lock"]["liquidation"] == "PENDING"
    assert _rows(env, "trades.csv", "date", "side", "quantity") == [[E14, "SELL", str(cap)], [E15, "SELL", str(6_000 - cap)]]
    assert _csv(env, "nav.csv").date.tolist() == [E11, E15, E16] and out[E15]["risk_lock"]["liquidated_on"] == E15
    decs = _csv(env, "decisions.csv")
    assert decs[decs.action == "NAV_UNPRICED"].date.tolist() == [E14] == decs[decs.action == "LIQUIDATION_PENDING"].date.tolist()


@pytest.mark.parametrize("kw, side", [
    ({"day_vol": {E14: 0.0}}, "UNFILLED_NO_PRICE"),              # dòng khối lượng 0
    ({"bsr": {E14: 20_200.0}}, "UNFILLED_LIMIT_DOWN"),           # 21.700 → 20.200: −6,91%, chạm sàn theo giá gốc
    ({"bsr": {E14: 20_300.0}}, "SELL"),                          # −6,45%: chưa chạm (ngưỡng 95% × 7%)
])
def test_a_holding_that_left_the_price_table_waits_like_any_other(env, kw, side):
    out = _bsr(env, **kw)
    trd = _rows(env, "trades.csv", "date", "side", "quantity")
    if side == "SELL":
        assert trd == [[E14, "SELL", "6000"]]
        return
    assert trd == [[E14, side, "0"], [E15, "SELL", "6000"]]
    assert out[E14]["positions"] == {"BSR": 6_000} and out[E14]["cash"] == 719e6 and out[E15]["risk_lock"]["liquidated_on"] == E15
    assert _csv(env, "nav.csv").date.tolist() == [E11, E15, E16]
    note = _csv(env, "decisions.csv").query("action == 'LIQUIDATION_PENDING'").models.item()
    assert ("khóa sàn" if side == "UNFILLED_LIMIT_DOWN" else "thiếu giá đóng cửa gốc") in note


def test_the_raw_floor_check_compares_with_the_last_priced_session(env):
    out = _bsr(env, bsr={E14: None, E15: 20_200.0}, upto=E15)    # 14/12 kho thiếu dòng: 15/12 so với 11/12
    assert _rows(env, "trades.csv", "date", "side") == [[E14, "UNFILLED_NO_PRICE"], [E15, "UNFILLED_LIMIT_DOWN"]]
    assert out[E15]["positions"] == {"BSR": 6_000} and out[E15]["cash"] == 719e6


@pytest.mark.parametrize("bsr, day_vol, side", [                 # dòng khối lượng 0 có thể là dòng giữ chỗ: không làm phiên tham chiếu
    ({E10: 21_700.0, E11: 22_500.0}, {E11: 0.0}, "SELL"),        # −3,46% so với 10/12; −6,89% so với dòng khối lượng 0
    ({E14: 20_550.0}, {E11: 0.0}, "UNFILLED_LIMIT_DOWN"),        # −6,80% so với 10/12; −5,30% so với dòng khối lượng 0
])
def test_the_raw_floor_check_ignores_a_session_without_volume(env, bsr, day_vol, side):
    out = _bsr(env, bsr=bsr, day_vol=day_vol, a={d: 9_500.0 for d in (E11, E14, E15, E16)}, held={"BSR": 6_000, "A": 50_000}, upto=E14)[E14]
    assert dict(_rows(env, "trades.csv", "asset", "side")) == {"BSR": side, "A": "SELL"}
    assert out["positions"] == ({} if side == "SELL" else {"BSR": 6_000})


def test_the_raw_floor_check_ignores_a_day_that_is_not_a_session(env):
    (env / "data").mkdir()
    shutil.copy(REPO / "data" / "trading_calendar.csv", env / "data" / "trading_calendar.csv")
    out = _bsr(env, extra=[("2026-12-13", "BSR", 22_600.0)], upto=E14)[E14]      # Chủ nhật: 20.950 là −7,30% so với dòng này, −3,46% so với 11/12
    assert _rows(env, "trades.csv", "date", "side") == [[E14, "SELL"]] and out["risk_lock"]["liquidation"] == "DONE"


@pytest.mark.parametrize("extra", [["Q"], []])
def test_a_holding_unknown_to_the_store_stops_the_book_only_when_nothing_loads_its_price(env, monkeypatch, extra):
    """Kho không có dòng nào của Q. Q còn được tải giá: các mã khác vẫn chạy. Q ngoài cả hai danh sách: dừng, sổ không đổi byte nào."""
    monkeypatch.setitem(config.CFG["data"], "ingest_extra", extra)
    raw = _prices()
    home = _home(env, raw)
    lock = {"since": D[24], "detected_on": D[24], "drawdown": 0.16, "peak": 1e9, "nav": 8.4e8, "threshold": 0.15, "max_exit_days": 3,
            "exit_sessions": 0, "liquidation": "PENDING"}
    _state(home, D[25], positions={"A": SH0, "Q": 100}, pending=[], risk_lock=lock)
    if not extra:
        before = _paper_files(home)
        with pytest.raises(RuntimeError, match=r"mã đang giữ Q .*data\.ingest_extra"):
            _run(home, 26, raw)
        assert _paper_files(home) == before and set(before) == {"state.json"}
        return
    _, st = _run(home, 26, raw)
    assert dict(_rows(home, "trades.csv", "asset", "side")) == {"A": "SELL", "Q": "UNFILLED_NO_PRICE"} and st["positions"] == {"Q": 100}


@pytest.mark.parametrize("day", ["2026-12-02", E14])
def test_a_text_price_of_another_ticker_does_not_stop_the_liquidation(env, day):
    out = _bsr(env, extra=[(day, "ZZZ", "X")], upto=E14)[E14]                    # một ô chữ làm pandas đọc cả cột của tháng thành chữ
    assert _rows(env, "trades.csv", "date", "side", "price") == [[E14, "SELL", "20929.05"]] and out["last_date"] == E14


def _paper_files(home):
    return {p.name: p.read_bytes() for p in (home / "paper").iterdir()}


def _five_buys(env, cash, gone, c=9_300.0, frozen=False, pending="HGFED"):
    """Chạy sổ ngày 14/12: giữ A, B, C mỗi mã 10.000, chờ mua H, G, F, E, D; A, B còn 9.800, C còn `c`; các mã `gone` rời bảng giá, kho vẫn đủ giá."""
    raw = pd.DataFrame(10_000.0, index=XD, columns=list("ABCDEFGH"))
    raw.loc[E14:, ["A", "B", "C"]] = [9_800.0, 9_800.0, c]
    data.save_store(pd.DataFrame([{"date": d, "ticker": t, "open": p, "high": p, "low": p, "close": p, "volume": 1e8, "observed_at": "2026-12-20",
                                   "source": "fixture"} for d in XD for t, p in raw.loc[d].items()], columns=data.COLS), root=env)
    _state(env, E11, positions={t: 10_000 for t in "ABC"}, cash=cash, pending=list(pending))
    paper.run(E14, raw.drop(columns=list(gone)), NONE_PREDS, {}, XD, frozen=frozen)
    return _st(env)


@pytest.mark.parametrize("gone", ["C", "CH", "CHGFED"])
@pytest.mark.parametrize("cash, locked", [(560e6, True), (700e6, False)])
def test_pending_buys_leave_a_trace_when_the_lock_meets_an_unpriced_holding(env, cash, locked, gone):
    """C chạm sàn và rời bảng. Khóa thì năm lệnh mua chờ bị từ chối, mỗi lệnh một dòng, kể cả mã bảng không còn giá; không khóa thì giữ nguyên."""
    st = _five_buys(env, cash, gone)
    trd = _rows(env, "trades.csv", "asset", "side")
    assert [float(p) for t, p in _rows(env, "trades.csv", "asset", "price") if t in "HGFED"] == [0 if t in gone else 1e4 for t in "HGFED" if locked]
    assert ("risk_lock" in st) == locked and st["positions"] == {"C": 10_000} and st["pending"] == ([] if locked else list("HGFED"))
    assert trd == [["A", "SELL"], ["B", "SELL"], ["C", "UNFILLED_LIMIT_DOWN" if locked else "UNFILLED_NO_PRICE"]] + \
        [[t, "UNFILLED_RISK_LOCK"] for t in "HGFED" if locked]
    note = _csv(env, "decisions.csv").query("action == 'NAV_UNPRICED'").models.item()
    assert note.endswith("không giữ lệnh mua chờ vì khóa rủi ro" if locked else "mục tiêu mới, giữ lệnh chờ") and _csv(env, "nav.csv").empty


def test_without_a_lock_a_buy_without_a_price_does_not_stop_the_other_buys(env):
    st = _five_buys(env, 700e6, "H", c=9_400.0)                  # như main: mã mất cột giá không mua được và không có dòng nào
    assert "risk_lock" not in st and sorted(st["positions"]) == list("DEFG") and st["pending"] is None
    assert _rows(env, "trades.csv", "asset", "side") == [[t, "SELL"] for t in "ABC"] + [[t, "BUY"] for t in "GFED"]


@pytest.mark.parametrize("gone", ["H", "HGFED"])
def test_a_refused_buy_without_a_price_leaves_a_trace_when_every_holding_is_sold(env, gone):
    st = _five_buys(env, 555e6, gone, c=9_400.0)
    assert st["risk_lock"]["liquidation"] == "DONE" and st["positions"] == {} and st["pending"] is None
    assert _rows(env, "trades.csv", "asset", "side") == [[t, "SELL"] for t in "ABC"] + [[t, "UNFILLED_RISK_LOCK"] for t in "HGFED"]
    assert _csv(env, "nav.csv").date.tolist() == [E14]


@pytest.mark.parametrize("gone", ["", "H", "CH"])
def test_a_frozen_session_that_locks_leaves_a_trace_of_the_buys_it_drops(env, gone):
    st = _five_buys(env, 555e6, gone, frozen=True, pending="AHGFED")               # dữ liệu lỗi: không khớp lệnh nào, vẫn đo và vẫn khóa
    want = [[t, "UNFILLED_RISK_LOCK", "0" if t in gone else "10000.0"] for t in "HGFED"]
    assert _rows(env, "trades.csv", "asset", "side", "price") == want
    assert "risk_lock" in st and st["pending"] == [] and st["positions"] == {t: 10_000 for t in "ABC"}
    raw = pd.DataFrame(10_000.0, index=XD, columns=list("ABCDEFGH"))
    paper.run(E15, raw, NONE_PREDS, {}, XD, frozen=True)         # lần sau không ghi trùng
    assert len(_rows(env, "trades.csv", "asset")) == 5


def test_a_floor_price_without_volume_is_reported_as_no_price(env):
    raw = pd.DataFrame(10_000.0, index=XD, columns=["A", "B"])
    raw.loc[E14:, "A"] = 9_300.0
    home = _home(env, raw)
    s = data.load_store(root=home)
    s.loc[(s["ticker"] == "A") & (s["date"] == E14), "volume"] = 0.0
    shutil.rmtree(home / "data" / "store")
    data.save_store(s, root=home)
    _state(home, E11, positions={"A": 1_000}, cash=990e6, pending=[])
    paper.run(E14, raw, NONE_PREDS, {}, XD)
    assert _rows(home, "trades.csv", "asset", "side") == [["A", "UNFILLED_NO_PRICE"]]


def test_a_repeated_pending_buy_is_handled_once(env):
    st = _five_buys(env, 700e6, "", c=9_400.0, pending="HGFEDHG")
    assert _rows(env, "trades.csv", "asset", "side") == [[t, "SELL"] for t in "ABC"] + [[t, "BUY"] for t in "HGFED"]
    bought = {t: float(q) * float(p) for t, s, q, p in _rows(env, "trades.csv", "asset", "side", "quantity", "price") if s == "BUY"}
    assert st["pending"] is None and st["cash"] == pytest.approx(700e6 + (2 * 98e6 + 94e6) * 0.999 * 0.9975 - sum(bought.values()) * 1.0015)


def test_the_liquidation_note_names_a_holding_kept_by_an_older_target(env):
    st = _five_buys(env, 555e6, "", pending="CHG")               # mục tiêu đặt trước khi khóa vẫn gồm C: phiên này không bán C
    assert st["positions"] == {"C": 10_000} and st["risk_lock"]["liquidation"] == "PENDING"
    note = _csv(env, "decisions.csv").query("action == 'LIQUIDATION_PENDING'").models.item()
    assert "C: chưa bán vì thuộc mục tiêu đặt trước khi khóa" in note and "A:" not in note and "B:" not in note


# Quyền của mã đang giữ khi mã rời rổ, hoặc giá của nó về muộn, đúng ngày giao dịch không hưởng quyền (11/12/2026). Lỗ hổng cũ: sổ đã qua phiên
# mà sự kiện chưa được áp, nên tiền cổ tức mất hẳn và NAV đo thiếu 21%, khóa sai.
def _entitled(home, monkeypatch, kind, locked, mode):
    """Chạy load_market và sổ thật 10/12 → 16/12. mode: "in" không rời rổ; "extra" 11/12 chuyển sang ingest_extra; "out" 11/12 ngoài cả hai danh sách,
    kho chưa có giá; "late" vẫn trong rổ, giá 11/12 tới hôm sau mới có. Từ phiên sau mọi thứ như cũ. → (trạng thái cuối, các dòng quyền)"""
    monkeypatch.setattr(data, "MIN_HISTORY_ROWS", 5)
    monkeypatch.setitem(config.CFG["data"], "ingest_extra", [])
    monkeypatch.setitem(config.CFG, "universe", ["VNM", "FPT", "ACB"])
    for m in (config, paper, adjust):
        monkeypatch.setattr(m, "ROOT", home)
    cash_dividend = kind == "cash_dividend"
    after = 43_000.0 if cash_dividend else 29_000.0
    px = lambda t, d: 70_000.0 if t == "FPT" else 58_000.0 if d < E11 else after
    (home / "data").mkdir(parents=True)
    div = lambda t, d, c: {"ticker": t, "ex_date": d, "type": "cash_dividend", "ratio": np.nan, "cash_per_share": c, "source": "thử"}
    # VNM: một lần đã qua, một lần chưa tới; FPT: một lần cùng ngày, một lần bất thường (không được áp); ACB: không giữ, từ 11/12 không có giá.
    events = [div("VNM", "2026-12-07", 100.0), div("VNM", "2026-12-25", 100.0), div("FPT", E11, 200.0), div("FPT", E14, 60_000.0), div("ACB", E11, 100.0)]
    event = div("VNM", E11, 15_000.0) if cash_dividend else {"ticker": "VNM", "ex_date": E11, "type": kind, "ratio": 2.0, "source": "yahoo"}
    (home / "data" / "derived").mkdir()
    pd.DataFrame(events + [event] * cash_dividend).to_csv(home / "data" / "corporate_actions.csv", index=False)
    pd.DataFrame([event]).to_csv(home / "data" / "derived" / "yahoo_actions.csv", index=False)       # cổ tức có ở cả hai tệp: chỉ áp một lần
    lock = {"risk_lock": {"since": E10, "detected_on": E10, "drawdown": 0.16, "peak": 1.2e9, "nav": 1e9, "threshold": 0.15, "max_exit_days": 3,
                          "exit_sessions": 0, "liquidation": "PENDING"}} if locked else {}
    _state(home, E10, positions={"VNM": 15_000, "FPT": 1_000}, cash=130e6, pending=[] if locked else None, **lock)
    days, wait = [str(d.date()) for d in XD], []
    for d in days[:days.index(E10) + 1] + [E11, E14, E15, E16]:
        wait += [(d, t) for t in ("VNM", "FPT", "ACB")[:2 if d >= E11 else 3]]
        now = [k for k in wait if not (k[1] == "VNM" and d == E11 and mode in ("out", "late"))]
        wait = [k for k in wait if k not in now]
        data.save_store(pd.DataFrame([{"date": x, "ticker": t, "open": px(t, x), "high": px(t, x), "low": px(t, x), "close": px(t, x), "volume": 1e8,
                                       "observed_at": d, "source": "fixture"} for x, t in now], columns=data.COLS), root=home)
        if d < E11:
            continue
        gone = d == E11 and mode in ("extra", "out")
        config.CFG["universe"][:] = ["FPT", "ACB"] if gone else ["VNM", "FPT", "ACB"]
        config.CFG["data"]["ingest_extra"][:] = ["VNM"] if gone and mode == "extra" else []
        mk = data.load_market(d)
        before = _paper_files(home)
        try:
            paper.run(d, mk["close"], NONE_PREDS, {}, mk["close"].index, events=mk["events"])
        except RuntimeError as e:
            assert gone and mode == "out" and "VNM" in str(e) and _paper_files(home) == before
        else:
            assert not (gone and mode == "out")
            assert _st(home)["dd"]["runs"][-1].get("ca_wait") == (["VNM 2026-12-11"] if mode == "late" and d == E11 else None)
    rights = sorted(_rows(home, "trades.csv", "asset", "side", "quantity"))
    rights = [r for r in rights if r[1] in ("CASH_DIVIDEND", "STOCK_ADJUST")]
    return _st(home), rights


@pytest.mark.parametrize("mode", ["extra", "out", "late"])
@pytest.mark.parametrize("locked", [False, True])
@pytest.mark.parametrize("kind", ["cash_dividend", "stock_split"])
def test_an_entitlement_reaches_the_book_when_the_holding_is_away_on_the_ex_date(tmp_path, monkeypatch, kind, locked, mode):
    want, one = _entitled(tmp_path / "in", monkeypatch, kind, locked, "in")
    got, rights = _entitled(tmp_path / mode, monkeypatch, kind, locked, mode)
    assert one == rights == [["FPT", "CASH_DIVIDEND", "1000"], ["VNM", "CASH_DIVIDEND" if kind == "cash_dividend" else "STOCK_ADJUST", "15000"]]      # đúng một lần
    assert (got["cash"], got["positions"]) == (pytest.approx(want["cash"]), want["positions"])
    assert ("risk_lock" in got) == ("risk_lock" in want) == locked and (locked or got["dd"]["peak"] == want["dd"]["peak"])
    assert got["dd"]["checked_through"] == E16 and got["dd"]["nav"] == pytest.approx(want["dd"]["nav"])
    assert not any("ca_wait" in r for r in got["dd"]["runs"]) and want["positions"] == ({} if locked else {"VNM": 15_000 if kind == "cash_dividend" else 30_000, "FPT": 1_000})


@pytest.mark.parametrize("given", [False, True])
def test_the_drawdown_of_an_old_session_counts_the_entitlement_of_a_holding_sold_since(env, given):
    """Phiên 11/12 chưa đo được nên còn đo từ nền 10/12, lúc đó sổ giữ A. Nay A đã bán và đã rời bảng: vẫn phải tính cổ tức ngày 11/12."""
    raw = pd.DataFrame({"A": np.where(XD < E11, 10_000.0, 8_000.0), "B": 10_000.0}, index=XD)
    home = _home(env, raw)
    ev = pd.DataFrame([{"ticker": "A", "ex_date": pd.Timestamp(E11), "type": "cash_dividend", "ratio": np.nan, "cash_per_share": 2_000.0, "source": "thử"}])
    ev.to_csv(home / "data" / "corporate_actions.csv", index=False)
    base = [{"date": E10, "positions": {"A": 50_000}, "cash": 500e6}, {"date": E14, "positions": {"B": 1_000}, "cash": 985e6}]
    _state(home, E14, positions={"B": 1_000}, cash=985e6, pending=None, dd={"peak": 1e9, "peak_date": E10, "checked_through": E10, "runs": base})
    events = adjust.build_events(raw, None, adjust.load_manual(), adjust.load_yahoo())                            # còn sẵn sự kiện của mã đã rời: không áp hai lần
    paper.run(E15, raw[["B"]], NONE_PREDS, {}, XD, events=events if given else None)
    assert _rows(home, "drawdown.csv", "date", "nav") == [[E11, "995000000.0"], [E14, "995000000.0"], [E15, "995000000.0"]]
    assert "risk_lock" not in _st(home)


@pytest.mark.parametrize("a, table_a, side, held_after", [
    ({}, {}, "SELL", {}),                                                                     # cả hai bán hết cùng phiên
    ({E14: 9_300.0}, {}, "UNFILLED_LIMIT_DOWN", {"A": 1_000}),                                # A còn cột, chạm sàn theo bảng: chờ
    ({E14: 9_000.0, E15: 9_000.0, E16: 9_000.0}, {E14: 10_000.0, E15: 10_000.0, E16: 10_000.0}, "SELL", {}),      # ngày quyền của A: giá gốc −10%, bảng đi ngang
])
def test_a_holding_still_in_the_table_keeps_its_own_checks(env, a, table_a, side, held_after):
    out = _bsr(env, a=a, table_a=table_a, held={"BSR": 6_000, "A": 1_000}, upto=E14)[E14]
    assert dict(_rows(env, "trades.csv", "asset", "side")) == {"BSR": "SELL", "A": side} and out["positions"] == held_after
    assert _rows(env, "nav.csv", "date", "n_positions") == [[E11, "2"], [E14, str(len(held_after))]]
    assert out["risk_lock"]["liquidation"] == ("PENDING" if held_after else "DONE")


def _store_unreadable_in(monkeypatch, *callers):
    """Đọc kho ném lỗi khi nơi gọi có tên trong `callers`; không nêu tên nào thì mọi lần đọc đều lỗi."""
    real = data.load_store

    def load_store(root=None):
        if not callers or sys._getframe(1).f_code.co_name in callers:
            raise OSError("đọc kho hỏng")
        return real(root)
    monkeypatch.setattr(data, "load_store", load_store)


@pytest.mark.parametrize("lock", [{}, {"risk_lock": {"since": D[24], "detected_on": D[24], "drawdown": 0.16, "peak": 1e9, "nav": 8.4e8, "threshold": 0.15,
                                                      "max_exit_days": 3, "exit_sessions": 0, "liquidation": "PENDING"}}])
@pytest.mark.parametrize("callers", [("_no_price",), ()])
def test_an_unreadable_store_finishes_the_session_without_a_fill(env, monkeypatch, callers, lock):
    raw = _prices()
    home = _home(env, raw)
    _state(home, D[25], pending=[], **lock)
    with monkeypatch.context() as m:
        _store_unreadable_in(m, *callers)
        _, st = _run(home, 26, raw)
    trd = _csv(home, "trades.csv")
    assert trd[["asset", "side", "quantity"]].values.tolist() == [["A", "UNFILLED_NO_PRICE", "0"]]
    if lock:                                                     # ghi chú thanh lý nêu lỗi đọc kho, không nói kho thiếu giá
        assert _csv(home, "decisions.csv").query("action == 'LIQUIDATION_PENDING'").models.item().endswith("A: OSError: đọc kho hỏng")
    assert st["last_date"] == D[26] and st["pending"] == [] and st["positions"] == {"A": SH0} and st["cash"] == CASH0
    _, st = _run(home, 27, raw)                                  # đọc được lại: khớp một lần, mỗi phiên đo đúng một dòng
    assert _csv(home, "trades.csv").side.tolist() == ["UNFILLED_NO_PRICE", "SELL"] and st["positions"] == {}
    assert _csv(home, "drawdown.csv").date.tolist() == [D[26], D[27]]


def test_a_buy_that_passed_the_gate_waits_when_the_store_cannot_be_read(env, monkeypatch):
    raw = _prices(tickers=SIX)
    home = _home(env, raw)
    _state(home, D[25], positions={}, cash=1_000_000_000.0, pending=list(SIX))
    with monkeypatch.context() as m:
        _store_unreadable_in(m, "_no_price")
        _, st = _run(home, 26, raw)
    assert set(_csv(home, "trades.csv").side) == {"UNFILLED_NO_PRICE"} and st["pending"] == list(SIX) and st["positions"] == {}


def test_a_price_needs_a_finite_positive_close_and_volume(env):
    rows = {"A": (10_000.0, 5.0), "B": (0.0, 5.0), "C": (np.inf, 5.0), "D": (np.nan, 5.0), "E": (10_000.0, 0.0), "F": (10_000.0, np.inf)}
    data.save_store(pd.DataFrame([{"date": D[0], "ticker": t, "open": p, "high": p, "low": p, "close": p, "volume": v,
                                   "observed_at": "2026-04-20", "source": "fixture"} for t, (p, v) in rows.items()],
                                 columns=data.COLS), root=env)
    assert paper._no_price(D[0], [*rows, "G"]) == (set("BCDEFG"), None)


# ---------- 11. phiên không có NAV đi qua cả lượt chạy (TTC-GD1-Q05 vòng sửa 3, P4) ----------

_CYCLE = """
import json, sys
from unittest import mock
import pandas as pd
from engine import config, data, risk_gate, run_cycle
cal = risk_gate.load_calendar(config.ROOT)
D = risk_gate._future_sessions(pd.Timestamp("2025-03-01"), pd.Timestamp("2026-04-08"), cal)[-277:]
gap = {d for d in D if pd.Timestamp("2026-03-31") <= d <= pd.Timestamp("2026-04-07")}
rows = [{"date": d, "ticker": t, "open": p, "high": p, "low": p, "close": p, "volume": 1e7, "observed_at": "2026-04-09", "source": "gia"}
        for d in D for t in ("ACB", "BCM") for p in [10_500.0 if t == "BCM" and d >= pd.Timestamp("2026-04-07") else 10_000.0]
        if not (t == "ACB" and d in gap)]
data.save_store(pd.DataFrame(rows, columns=data.COLS))
S = [str(d.date()) for d in D]
last = S[-1 - len(gap) - 1]
book = {"positions": {"ACB": 90_000}, "cash": 1e8}
config.save_json("paper/state.json", {**book, "pending": [], "last_rebalance": last, "costs_paid": 0.0, "n_rebalance": 1, "last_date": last,
                 "dd": {"peak": 1e9, "peak_date": last, "checked_through": last, "runs": [{"date": last, **book}]}})
at = S.index(last) + 1
pd.DataFrame({"date": S[at - 20:at], "nav": 1e9, "cash": 1e8, "n_positions": 1}).to_csv(config.path("paper/nav.csv"), index=False)
out = []
def bad(x):
    raise ValueError(x)
for d in S[at:]:
    r = run_cycle.cycle(d, mode="ops", use_llm=False)
    if r["nav"] is None:                       # dòng in cuối của main() chịu được phiên không có NAV
        argv = ["run_cycle", "--source", "kho-san-co", "--as-of", d, "--mode", "ops", "--no-llm"]          # không tải giá, không gọi mạng
        with mock.patch.object(sys, "argv", argv), mock.patch.object(run_cycle, "cycle", lambda *a, **k: r), \\
             mock.patch.object(run_cycle, "select_mode", lambda *a, **k: ("ops", 0)), \\
             mock.patch.object(data, "ingest", side_effect=AssertionError("không được tải giá")):
            run_cycle.main()
    st = json.loads((config.ROOT / "state/ENGINE_STATE.json").read_text(encoding="utf-8"), parse_constant=bad)
    a = json.loads((config.ROOT / "reports/attribution_latest.json").read_text(encoding="utf-8"), parse_constant=bad)
    out.append({"date": d, "nav": r["nav"], "state": st["paper_nav"], "missing": st.get("paper_nav_missing"), "skip": r["quality"]["skip"],
                "attribution": a,
                "report": (config.ROOT / f"reports/cycle_{d}.md").read_text(encoding="utf-8")})
print("KET_QUA" + json.dumps(out))
"""


PAUSED = {"status": "TẠM NGỪNG", "reason": "Khi tạm ngừng, sổ giấy toàn tiền nên phân rã không nói gì về kỹ năng, và hai vòng chấm "
                                           "liền tìm ra alpha giả ở khoảng nhiều phiên; mở lại phải có ADR riêng."}


def test_a_session_without_nav_goes_through_the_whole_cycle(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(REPO / "config.yaml", tmp_path / "config.yaml")
    shutil.copy(REPO / "data" / "trading_calendar.csv", tmp_path / "data" / "trading_calendar.csv")
    p = subprocess.run([sys.executable, "-c", _CYCLE], cwd=REPO, env={**os.environ, "TTC_HOME": str(tmp_path), "PYTHONIOENCODING": "utf-8"},
                       capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr[-3000:]
    out = json.loads(p.stdout.split("KET_QUA")[1])
    assert "NAV: không định giá được" in p.stdout
    assert [x["date"] for x in out] == ["2026-03-31", "2026-04-01", "2026-04-02", "2026-04-03", "2026-04-06", "2026-04-07", "2026-04-08"]
    *priced, gap, after = out
    assert all(x["nav"] == x["state"] == 1e9 and x["missing"] is None and not x["skip"] for x in priced)
    assert gap["nav"] is None and gap["state"] is None and "ACB" in gap["missing"]["reason"]
    assert gap["missing"]["last_nav_date"] == "2026-04-06"
    assert " nan" not in gap["report"].lower() and "Chưa có giao dịch giấy" not in gap["report"]
    assert "NAV chốt gần nhất: 2026-04-06" in gap["report"]
    assert after["nav"] == after["state"] == 996_852_250 and after["missing"] is None
    for x in out:                                                # phân rã tạm ngừng: mọi phiên cùng một nội dung, báo cáo chỉ còn một dòng
        assert x["attribution"] == PAUSED, x["attribution"]
        assert [y for y in x["report"].splitlines() if "phân rã" in y.lower()] == [f"Phân rã lợi nhuận: tạm ngừng. {PAUSED['reason']}"]
        assert not [w for w in ("Attribution", "Beta:", "Alpha năm hóa", "Chỉ số:", "Đánh giá:") if w in x["report"]], x["report"]


def test_engine_state_numbers_are_strict_json():
    got = report._strict({"a": [np.nan, np.inf, 1.5], "b": {"c": np.float64("nan"), "d": "x", "e": None, "f": 3}, "g": (True, -np.inf)})
    assert got == {"a": [None, None, 1.5], "b": {"c": None, "d": "x", "e": None, "f": 3}, "g": [True, None]}
    assert report._strict([np.float32("nan"), np.float16("inf"), np.longdouble("-inf"), np.float32(1.5)]) == [None, None, None, 1.5]


def test_the_last_nav_date_never_comes_after_the_session(env):
    (env / "paper").mkdir()
    pd.DataFrame({"date": [E14], "action": ["NAV_UNPRICED"], "models": ["vì sao"]}).to_csv(env / "paper" / "decisions.csv", index=False)
    for rows, last in (([E10, E11, E15, E16], E11), ([E15], None), ([None, E10], E10)):          # chạy lại phiên cũ: sổ đã có NAV của phiên sau
        pd.DataFrame({"date": rows, "nav": 1e9}).to_csv(env / "paper" / "nav.csv", index=False)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(report, "ROOT", env)
            assert report.nav_missing(E14) == {"reason": "vì sao", "last_nav_date": last} and report.nav_missing(E15) is None


_NO_NEW_SESSION = """
import json, sys
from unittest import mock
import pandas as pd
from engine import config, data, risk_gate, run_cycle
D = risk_gate._future_sessions(pd.Timestamp("2026-10-01"), pd.Timestamp("2026-12-15"), risk_gate.load_calendar(config.ROOT))
data.save_store(pd.DataFrame([{"date": d, "ticker": t, "open": 1e4, "high": 1e4, "low": 1e4, "close": 1e4, "volume": 1e6, "observed_at": "2026-12-16",
                               "source": "gia"} for d in D for t in data.ingest_tickers()], columns=data.COLS))
config.save_json("state/ENGINE_STATE.json", {"as_of": str(D[-1].date())})
p = config.path("reports/attribution_latest.json")
asked = []
def nothing(*a):
    asked.append(a)
out = []
with mock.patch.dict(data.FETCHERS, yahoo=nothing, vnstock=nothing), mock.patch.object(data, "fetch_yahoo_actions", lambda: []), \\
     mock.patch.object(pd.Timestamp, "now", classmethod(lambda cls, tz=None: cls("2026-12-15T18:30", tz="UTC").tz_convert(tz))), \\
     mock.patch.object(run_cycle, "refresh_scorecard_report", lambda *a, **k: 0), \\
     mock.patch.object(run_cycle, "cycle", side_effect=AssertionError("không có phiên mới: không chạy vòng")):
    for source in ("store", "live"):
        p.write_text(json.dumps({"counterfactuals": {"index": -0.112}, "components": {"alpha_t": 2.7}}), encoding="utf-8")
        for _ in range(2):
            with mock.patch.object(sys, "argv", ["run_cycle", "--source", source, "--mode", "auto", "--no-llm"]):
                run_cycle.main()
            out.append([source, len(asked), p.read_bytes().decode("utf-8")])
print("KET_QUA" + json.dumps(out))
"""


def test_a_run_without_a_new_session_also_replaces_the_old_attribution(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(REPO / "config.yaml", tmp_path / "config.yaml")
    shutil.copy(REPO / "data" / "trading_calendar.csv", tmp_path / "data" / "trading_calendar.csv")
    p = subprocess.run([sys.executable, "-c", _NO_NEW_SESSION], cwd=REPO, env={**os.environ, "TTC_HOME": str(tmp_path), "PYTHONIOENCODING": "utf-8"},
                       capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr[-3000:]
    out = json.loads(p.stdout.split("KET_QUA")[1])
    assert [x[0] for x in out] == ["store", "store", "live", "live"] and out[1][1] == 0 < out[2][1]        # live: có hỏi nguồn, nguồn trả rỗng
    assert len({x[2] for x in out}) == 1 and json.loads(out[0][2]) == PAUSED


def test_attribution_is_paused_and_reads_neither_the_book_nor_prices(env):
    out = env / "reports" / "attribution_latest.json"
    (env / "paper").mkdir(exist_ok=True)
    seen = []
    for nav in (None, "không phải csv", "date,nav\n" + "".join(f"{d},{1e9 * 1.01 ** i}\n" for i, d in enumerate(D))):
        if nav is not None:                                      # sổ hỏng, rồi sổ 30 phiên tăng đều và đủ lần tái cơ cấu
            (env / "paper" / "nav.csv").write_text(nav, encoding="utf-8")
            config.save_json("paper/state.json", {"n_rebalance": 99, "costs_paid": 5.0})
        got = attribution.run()
        assert got == PAUSED
        got["status"] = "nơi gọi sửa"                            # không đổi nội dung của lượt sau
        seen.append(out.read_bytes())
    assert len(set(seen)) == 1 and json.loads(seen[0]) == PAUSED and not any(c.isdigit() for c in seen[0].decode("utf-8"))
