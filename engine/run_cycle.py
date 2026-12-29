"""Một vòng học: DATA → FEATURES → REGIME → RESEARCH (meta-learning chọn phương pháp) → PROMOTION
→ LIVE PREDICTION → DECAY → PAPER TRADE → ATTRIBUTION → REPORT.
Chạy: python -m engine.run_cycle [--source live|store|synthetic] [--as-of YYYY-MM-DD] [--trials N] [--mode auto|ops|research]
  live = tải dữ liệu mới theo config data.sources (hiện: yahoo) rồi chạy; "vnstock" là tên cũ của "live".

Chế độ (F1a, QĐ-10 của ADR-0016):
  - research (mặc định khi gọi tay): như trước — nghiên cứu (đăng ký và chạy lần thử L-06, thăng hạng, theo dõi suy giảm),
    dự báo, sổ giấy, chuyên gia, báo cáo;
  - ops: phần vận hành mỗi phiên — dự báo của mô hình đã có, sổ giấy, phân rã, chấm Ledger và scorecard, báo cáo. KHÔNG
    đăng ký hay chạy lần thử, không thăng hạng, không theo dõi suy giảm, không llm_review, không chuyên gia, không tải tin,
    không ghi state/bandit.json. Chỉ nhận --trials 0;
  - auto (lượt theo lịch): CHỈ theo dữ liệu, không theo đồng hồ máy chạy. Phiên được xét MỚI HƠN ENGINE_STATE.as_of:
    là thứ Sáu thì research với research.trials_per_cycle lần thử, ngày khác thì ops. Bằng nhau (đã xử lý) thì chỉ làm mới
    scorecard như trước. Cũ hơn (giá lùi, hay --as-of về phiên cũ) thì DỪNG, không ghi gì. auto không nhận --force: phiên
    xử lý chỉ tiến lên theo thời gian, không chạy lại nghiên cứu (L-06).

auto và ops không có --as-of, không có --force đi LẦN LƯỢT từng phiên sau ENGINE_STATE.as_of (session_plan), không nhảy tới ngày
cuối của kho: phiên đủ giá của cả rổ thì xử lý rồi xét phiên kế trong cùng lượt; chưa đủ, hay đã qua mà kho chưa có dòng nào, thì
chờ lượt sau; chưa đủ mà rổ đã có giá phiên sau nữa thì xử lý với số mã đang có và nêu tên mã thiếu. Sổ giấy có vị thế hay lệnh
chờ, hoặc sổ mô hình khác rỗng, thì chưa được bù phiên (_guard). Đồng hồ chỉ được đọc ở hai chỗ ấy (_yesterday), để biết phiên nào
đã qua; chế độ và phiên được xử lý vẫn chỉ theo dữ liệu."""
import argparse, datetime as dt, json
import numpy as np, pandas as pd
from .config import CFG, ROOT, path, load_json, save_json
from . import data, features, regime, research, meta, knowledge, paper, attribution, report, llm_review
from . import ledger, experts, facts, knowledge_notes, fwd, risk_gate
from decision_support.policy import PolicyError, require_legacy_research

MODES = ("auto", "ops", "research")

def load_ledger():
    p = ROOT / "research/trials.csv"
    return pd.read_csv(p) if p.exists() else None

def select_mode(mode, newest, last, trials=None, force=False):
    """→ (chế độ chạy "ops"|"research", số lần thử) hoặc None khi phiên mới nhất đã xử lý (chỉ làm mới scorecard).
    Chỉ dựa trên dữ liệu: `newest` là phiên mới nhất có giá trong kho, `last` là ENGINE_STATE.as_of. Không đọc đồng hồ."""
    if mode not in MODES:
        raise ValueError(f"--mode phải là một trong {MODES}, không phải {mode!r}")
    if mode == "ops" and trials not in (None, 0):
        raise ValueError(f"--mode ops chỉ nhận --trials 0, không phải {trials!r}")
    if mode == "auto" and trials is not None:
        raise ValueError("--mode auto tự chọn số lần thử; không truyền --trials")
    if mode == "auto":
        if force:
            raise ValueError("--mode auto không nhận --force: lượt theo lịch chỉ xử lý phiên mới hơn ENGINE_STATE.as_of")
        if last is not None and pd.Timestamp(newest) < pd.Timestamp(last):
            raise ValueError(f"--mode auto: phiên mới nhất có giá {newest} cũ hơn phiên đã xử lý {last} — dừng, không "
                             "xử lý lại phiên cũ")
        if last is not None and pd.Timestamp(newest) == pd.Timestamp(last):
            return None                                             # đã xử lý: không nghiên cứu lại
        if pd.Timestamp(newest).weekday() == 4:                     # phiên thứ Sáu
            return "research", int(CFG["research"]["trials_per_cycle"])
        return "ops", 0
    if last == newest and not force:
        return None
    if mode == "ops":
        return "ops", 0
    return "research", trials

def _yesterday():
    """Ngày lịch VN trước hôm nay: phiên tới hết ngày này là phiên đã qua, cùng nghĩa với data.ingest."""
    return (pd.Timestamp.now(tz="UTC").tz_localize(None) + pd.Timedelta(hours=7)).normalize() - pd.Timedelta(days=1)

def session_plan(last, newest):
    """Việc của từng phiên sau `last` (ENGINE_STATE.as_of) tới `newest` (ngày cuối của kho) → [(phiên, việc, các mã thiếu)].
    Có tệp lịch thì xét cả phiên đã qua sau `newest`: kho chưa có dòng nào của nó là đang chờ giá, không phải ngày nghỉ.
    Việc: "run" xử lý; "gap" phiên không mã nào của rổ có dòng, ghi vào danh sách rồi đi tiếp; "wait" chờ đủ giá, luôn đứng cuối.
    Phiên lấy từ lịch HOSE như cổng nạp giá (data._accept_sessions), không lấy từ ngày có dòng trong kho; không có tệp lịch mới
    dùng ngày của kho. Rổ tại D: mã của `universe` có ít nhất một dòng tới và gồm D, đọc thẳng dòng gốc vì load_market bỏ mã
    thiếu lịch sử và điền giá phiên trước. Có dòng là đủ, kể cả khối lượng 0: dòng đã vào kho là dòng đã qua cổng nạp.
    Thiếu mã thì chờ, tới khi một mã của `universe` có dòng ở phiên sau D: mã ngừng giao dịch không giữ cả hệ thống đứng lại.
    `last` None (lượt đầu, sổ trống): chỉ một phiên, là phiên cuối đủ giá; chưa có phiên nào đủ thì chờ."""
    s, cal, end = data.load_store(), risk_gate.load_calendar(ROOT), pd.Timestamp(newest)
    if last is not None and end < pd.Timestamp(last):
        raise SystemExit(f"[cycle] phiên mới nhất có giá {newest} cũ hơn phiên đã xử lý {last} — dừng, không xử lý lại phiên cũ")
    dates = set(s["date"])
    s = s[s["ticker"].isin(data._universe_columns(sorted(set(s["ticker"])), "config", None, data.is_test_store(s))[0])]
    after = s["date"].min() - pd.Timedelta(days=1) if last is None else pd.Timestamp(last)
    until = end if last is None else max(end, _yesterday())
    days = sorted(d for d in dates if after < d <= end) if cal is None else risk_gate._future_sessions(after, until, cal)
    first, have = s.groupby("ticker")["date"].min(), s.groupby("date")["ticker"].agg(set).to_dict()
    witness = max((d for d in days if d in have), default=after)              # phiên cuối có dòng của một mã trong universe

    def look(d):
        missing = sorted(set(first.index[first <= d]) - have.get(d, set()))
        if d in have and (not missing or d < witness):
            return str(d.date()), "run", missing
        return str(d.date()), "wait" if d >= witness else "gap", missing
    plan = [look(d) for d in days]
    if last is None:
        return [x for x in plan if x[1] == "run" and not x[2]][-1:] or [(d, "wait", m) for d, _, m in plan[-1:]]
    return plan[:next((i for i, x in enumerate(plan, 1) if x[1] == "wait"), None)]

def _check_books(last):
    """Trước khi tải giá: ENGINE_STATE.as_of phải là một phiên đúng dạng YYYY-MM-DD, vì robot đi tiếp từ đó; và các sổ trong paper/
    không được đi trước nó (lượt trước hỏng giữa chừng, chạy lại sẽ ghi lặp). Sổ không trống thì last_date phải có và bằng as_of:
    thiếu nó thì không biết sổ dừng ở đâu, đi tiếp có thể mất phiên. Chưa có as_of thì mọi sổ phải trống."""
    st, ends = load_json("paper/state.json", {}), {}
    for name in ("nav", "drawdown", "trades", "decisions"):
        p = ROOT / f"paper/{name}.csv"
        days = pd.read_csv(p, dtype=str)["date"] if p.exists() else []
        if len(days):
            ends[f"paper/{name}.csv"] = max(days.dropna(), default="")
    book = st.get("last_date")
    if book:
        ends["paper/state.json"] = book
    used = ends or st.get("positions") or st.get("pending") is not None
    if last is None:
        if used:
            raise SystemExit("[cycle] ENGINE_STATE chưa có as_of nhưng sổ giấy không trống — dừng, không ghi thêm")
        return
    try:
        day = pd.Timestamp(dt.date.fromisoformat(last))
    except (TypeError, ValueError):
        day = None
    if day is None or str(day.date()) != last:
        raise SystemExit(f"[cycle] ENGINE_STATE.as_of là {last!r}, không đúng dạng YYYY-MM-DD — dừng")
    cal = risk_gate.load_calendar(ROOT)
    if cal is not None and not risk_gate._future_sessions(day - pd.Timedelta(days=1), day, cal):
        raise SystemExit(f"[cycle] ENGINE_STATE.as_of là {last}, lịch ghi không phải phiên — dừng")
    for rel, end in ends.items():
        if end > last:
            raise SystemExit(f"[cycle] sổ giấy đã có phiên {end} ({rel}), sau phiên đã xử lý {last} — dừng, không ghi lặp")
    if used and not book:
        raise SystemExit(f"[cycle] sổ giấy không trống nhưng paper/state.json thiếu last_date (ENGINE_STATE.as_of {last}) — dừng, "
                         "không biết sổ dừng ở phiên nào")
    if book and book != last:
        raise SystemExit(f"[cycle] sổ giấy dừng ở phiên {book}, trước ENGINE_STATE.as_of {last} — dừng, không bỏ phiên")

def _guard(day, missing, newest):
    """Chốt an toàn: sổ giấy có vị thế hay lệnh chờ, hoặc sổ mô hình khác rỗng, thì chỉ được xử lý phiên đủ giá và là phiên cuối đã
    qua theo lịch. Bù phiên khi ấy có thể khóa sụt giảm muộn, gỡ khóa sớm, hay dùng tin quyền biết sau phiên. Phiên đã qua theo
    nghĩa của data.ingest: ngày lịch VN trước hôm nay. Không có tệp lịch thì phiên cuối là ngày cuối của kho."""
    st, cal, d = load_json("paper/state.json", {}), risk_gate.load_calendar(ROOT), pd.Timedelta(days=1)
    held = [w for w, x in (("vị thế", st.get("positions")), ("lệnh chờ", st.get("pending") is not None),
                           ("sổ mô hình khác rỗng", load_json("state/model_registry.json", {}))) if x]
    if not held:
        return
    past = [newest] if cal is None else [str(x.date()) for x in risk_gate._future_sessions(pd.Timestamp(day) - d, _yesterday(), cal)]
    if missing or past[-1:] != [day]:
        raise SystemExit(f"[cycle] bù phiên khi có vị thế chưa được phép — dừng ở phiên {day}, đang có {', '.join(held)}"
                         + (f"; thiếu giá {', '.join(missing)}" if missing else "")
                         + (f"; phiên cuối đã qua là {past[-1]}" if past[-1:] not in ([], [day]) else ""))

def _note_sessions(last, gaps, thin, wait=None, ing=None):
    """Ghi vào ENGINE_STATE nhật ký tải, các phiên thiếu dữ liệu, các mã thiếu theo phiên và phiên đang chờ. Hai danh sách đầu tích
    lũy qua các lượt: phần của phiên tới `last` thì giữ, phần sau `last` là của lượt bị ngắt nên tính lại. Không đổi gì thì không
    ghi tệp."""
    st = load_json("state/ENGINE_STATE.json", {})
    new = st | ({} if ing is None else {"data_ingest": ing}) | {
        "sessions_without_data": sorted({d for d in st.get("sessions_without_data", []) if last and d <= last} | set(gaps)),
        "session_missing": {d: m for d, m in st.get("session_missing", {}).items() if last and d <= last} | thin,
        "session_waiting": wait}
    new = {k: v for k, v in new.items() if v or not k.startswith("session")}
    if new != st:
        save_json("state/ENGINE_STATE.json", new)

def _note_report(as_of, gaps, missing):
    """Nêu ở đầu báo cáo phiên: mã thiếu giá của phiên này, và các phiên thiếu dữ liệu bị bỏ qua ngay trước nó."""
    p = path(f"reports/cycle_{as_of}.md")
    lines = p.read_text(encoding="utf-8").split("\n")
    lines[2:2] = [*([f"- **Phiên này thiếu giá {len(missing)} mã trong rổ: {', '.join(missing)}.** Các số dưới đây không có giá "
                     "mới của các mã ấy"] if missing else []),
                  *([f"- **Phiên thiếu dữ liệu, không mã nào trong rổ có giá, không xử lý: {', '.join(gaps)}**"] if gaps else [])]
    p.write_text("\n".join(lines), encoding="utf-8")

def _mark_mode(as_of, mode, research_as_of):
    """Ghi chế độ vào state/ENGINE_STATE.json (khóa mode, research_as_of) và vào dòng đầu báo cáo phiên."""
    st = load_json("state/ENGINE_STATE.json", {})
    st["mode"] = mode
    if research_as_of is not None:
        st["research_as_of"] = research_as_of
    save_json("state/ENGINE_STATE.json", st)
    p = path(f"reports/cycle_{as_of}.md")
    lines = p.read_text(encoding="utf-8").split("\n")
    lines[0] = f"{lines[0]} — chế độ {mode}"
    p.write_text("\n".join(lines), encoding="utf-8")

def cycle(as_of=None, trials=None, write_report=True, use_llm=True, seed=None, live=False, ingest=None, mode="research",
          run_fwd=True):
    if mode not in ("ops", "research"):
        raise ValueError(f"cycle chỉ chạy chế độ ops hoặc research, không phải {mode!r}")
    if mode == "ops" and trials not in (None, 0):
        raise ValueError(f"chế độ ops chỉ nhận trials 0, không phải {trials!r}")
    if mode == "research":
        requested = CFG["research"]["trials_per_cycle"] if trials is None else trials
        require_legacy_research(ROOT, requested)  # ADR-0030: before reads with side effects or registry writes
    ops = mode == "ops"
    prev_research_as_of = load_json("state/ENGINE_STATE.json", {}).get("research_as_of")
    mk = data.load_market(as_of)                    # GIÁ ĐIỀU CHỈNH point-in-time + cờ lỗi dữ liệu
    close, volume, bad, quality = mk["close"], mk["volume"], mk["bad"], mk["quality"]
    as_of = str((pd.Timestamp(as_of) if as_of else close.index[-1]).date())
    close, volume, bad = close.loc[:as_of], volume.loc[:as_of], bad.loc[:as_of]
    skip = quality["skip"]                          # lỗi dữ liệu vượt ngưỡng → không nghiên cứu, không dự báo
    udates = close.index
    h = CFG["horizon_days"]
    ds = features.dataset(close, volume, h, bad)
    reg_lab = regime.regimes(close, bad)
    regime_now = str(reg_lab.iloc[-1])

    # RESEARCH — meta-learning phân bổ ngân sách thử nghiệm
    rng = np.random.default_rng(seed if seed is not None else int(pd.Timestamp(as_of).strftime("%Y%m%d")))
    bandit, ledger_df = meta.load(), load_ledger()
    registry = knowledge.load_registry()
    done = []
    if not ops:                                       # ops: không đăng ký, không chạy lần thử, không ghi bandit
        n_trials = 0 if skip else (CFG["research"]["trials_per_cycle"] if trials is None else trials)
        for _ in range(n_trials):
            method, spec = meta.next_spec(bandit, rng, ledger_df)
            if spec is None:
                break
            n_total = research.next_trial_number(ledger_df)
            thr = research.threshold(n_total)
            reg_hash = research.register_trial(f"T{n_total:05d}", as_of, method, spec, thr)   # L-06: đăng ký trước
            oos, folds = research.walk_forward(ds, spec)
            m = research.metrics(oos, folds, reg_lab)
            status = research.classify(m, thr)
            mid = research.spec_id(spec)
            prev_sr = (pd.to_numeric(ledger_df["sharpe"], errors="coerce").dropna().tolist()
                       if ledger_df is not None and "sharpe" in ledger_df else [])
            var_sr = research.sharpe_variance(prev_sr, m["sharpe"], m["sr_T"])   # N = mọi lần thử từ đầu (kể cả chưa ghi Sharpe)
            dsr = research.deflated_sharpe(m["sharpe"], m["sr_T"], m["sr_skew"], m["sr_kurt"], n_total, var_sr)
            row = {"trial_id": f"T{n_total:05d}", "cycle_date": as_of, "method": method, "spec_id": mid,
                   "features": ";".join(spec["features"]), "model": spec["model"], "ic_mean": m["ic_mean"],
                   "ic_t": m["ic_t"], "net_ann": m["net_ann"], "fold_pos": m["fold_pos"], "threshold": thr,
                   "status": status, "regimes": json.dumps(m["regimes"]),
                   "sharpe": m["sharpe"], "sharpe_ann": m["sharpe_ann"], "dsr": dsr, "registry_hash": reg_hash,
                   "max_dd": m["max_dd"]}        # max_dd chỉ vào báo cáo; research/trials.csv giữ đúng 17 cột (L-06)
            ledger_df = pd.concat([ledger_df, pd.DataFrame([row])], ignore_index=True) if ledger_df is not None else pd.DataFrame([row])
            meta.update(bandit, method, status)
            if status != "REJECTED":
                knowledge.write_candidate(mid, spec, m, status, row["trial_id"], as_of)
            was_new = mid not in registry
            knowledge.promote(registry, mid, spec, m, status, as_of)
            if was_new and mid in registry and use_llm:
                llm_review.review(mid, load_json(f"knowledge/candidates/{mid}.json", {}), m, as_of)
            done.append(row)
        research.append_trial_results(done)                   # chỉ ghi thêm; dòng cũ giữ nguyên từng ký tự (L-06)
        meta.save(bandit)

    # LIVE PREDICTION + DECAY
    if skip:
        preds_today, alerts = pd.DataFrame(columns=["date", "model_id", "ticker", "score"]), []
    else:
        preds_today, allp = knowledge.live_predict(ds, registry, as_of, udates)
        if ops:
            alerts = []                                  # ops: không theo dõi suy giảm (decay chỉ ở lượt research)
        else:
            alerts = knowledge.decay(registry, allp, ds, as_of)
    knowledge.save_registry(registry)

    # PAPER + ATTRIBUTION
    nav, decision = paper.run(as_of, close, preds_today, registry, udates, events=mk["events"], frozen=skip)
    fwd.run(as_of) if run_fwd else None                   # F1b: sổ FWD theo phiên; chưa đăng ký thì không làm gì
    attr = attribution.run()
    n_total = research.total_trials(ledger_df)            # kể cả lần thử đăng ký rồi bỏ dở (L-06)

    # ---- v1.0 GĐ1: PREDICTION LEDGER ----
    resolved = ledger.resolve(close, as_of, bad)
    news = facts.ingest_news(as_of) if live and not ops else {"new_items": 0, "errors": []}
    if skip:
        ex = {"ran": False, "reasons": [f"tạm dừng: tỷ lệ lỗi dữ liệu {quality['error_rate_window']:.2%} "
                                        f"> ngưỡng {quality['max_error_rate']:.2%}"]}
    elif ops:
        ex = {"ran": False, "reasons": ["chế độ ops: chuyên gia chỉ chạy ở lượt nghiên cứu"]}
    else:
        ex = experts.run(as_of, close) if use_llm else {"ran": False, "reasons": ["tắt bởi --no-llm"]}
    sc = ledger.scorecard(as_of)
    outdated = knowledge_notes.mark_outdated(ROOT)        # L-08: ghi chú dựa trên văn bản hết hiệu lực → OUTDATED

    if write_report:
        report.write(as_of, regime_now, done, bandit, registry, nav, decision, attr, alerts,
                     research.threshold(max(1, n_total)), n_total, quality=quality, ingest=ingest,
                     news_errors=news["errors"])
        _mark_mode(as_of, mode, as_of if not ops else prev_research_as_of)
        L = ["", "## Prediction Ledger (v1.0)", f"- Tin mới vào Fact Layer: {news['new_items']}"
             + (f" | lỗi nguồn: {len(news['errors'])}" if news["errors"] else ""),
             f"- Chuyên gia: " + (f"ghi {ex.get('recorded', 0)} dự báo, loại {ex.get('rejected', 0)}, "
                                   f"Devil's Advocate {ex.get('devils_advocate', 0)}" if ex.get("ran")
                                   else "KHÔNG CHẠY — " + "; ".join(ex.get("reasons", []))),
             f"- Dự báo đã chấm hôm nay: {len(resolved)} | Tổng: {sc['total_predictions']} dự báo, {sc['resolved']} đã chấm",
             "- Dự báo từ Issue: " + (", ".join(f"ghế {k}: {v['n']} (đã phân định {v['resolved']}, VOID {v['void']}, chờ {v['pending']})"
                                                 for k, v in sorted(sc["issue_forecasts"]["by_seat"].items()))
                                       or "chưa có")
             + (f" | dòng hỏng bị bỏ qua: {sc['issue_forecasts']['malformed']}" if sc["issue_forecasts"].get("malformed") else ""),
             "- Thời điểm (L-05, ADR-0011): ghi {recorded}, có bằng chứng hợp lệ {timing_valid}, đã phân định {resolved}, đã phân định "
             "và hợp lệ {resolved_timing_valid}".format(**sc["issue_forecasts"]["counts"])
             + f" — nguồn xác nhận: {sc['issue_forecasts']['timing_verification_source']}. Số năng lực dưới đây chỉ tính dự báo hợp lệ; "
             "số toàn sổ nằm ở raw_audit trong reports/scorecard.json (không phải bằng chứng năng lực).",
             "- Cặp A–B: {pairs} cặp (lẻ {unpaired}, khác ngày {not_same_day}), bất đồng trong phạm vi phép thử {disagreements} "
             "(ngoài phạm vi — event_before_date, ADR-0002: {disagreements_out_of_scope}), đã phân định "
             "{disagreements_resolved}, VOID {disagreements_void}, A đúng {a_correct}, mâu thuẫn {inconsistent_outcomes} — {verdict}".format(**sc["issue_forecasts"]["ab"])
             + ("  ⚠ " + sc["issue_forecasts"]["ab"]["warning_inconsistent"] if "warning_inconsistent" in sc["issue_forecasts"]["ab"] else ""),
             "- VOID (câu hỏi bị hủy; trong kiểm định A–B tính theo hướng bất lợi cho kết luận đang xét): "
             + (", ".join(f"ghế {k}: {v['void']}/{v['closed']} đã đóng, Brier nếu VOID tính là sai "
                          f"{'chưa có' if v['brier_void_worst'] is None else v['brier_void_worst']}"
                          for k, v in sc["issue_forecasts"]["void"]["by_seat"].items()) or "chưa có")
             + " | cặp: {void}/{closed}".format(**sc["issue_forecasts"]["void"]["pairs"])
             + " | cặp bất đồng: {void}/{closed}".format(**sc["issue_forecasts"]["void"]["disagreements"]),
             f"- Ghi chú chuyển OUTDATED (L-08): {', '.join(outdated) if outdated else 'không có'}",
             "- Lần thử đã đăng ký nhưng không có kết quả (L-06; vẫn tính vào số lần thử): "
             + (", ".join(research.abandoned_trials(ledger_df)) or "không có"), ""]
        if sc["procedures"]:
            L += ["| Chuyên gia | n | Brier | Brier baseline TỰ KHAI/đồng xu (lấy cái mạnh hơn) | Skill | Độ chính xác chiều | Tỷ lệ YES quan sát | Kết luận |",
                  "|---|---|---|---|---|---|---|---|"]
            L += [f"| {k} | {v['n']} | {v['brier']} | {v['brier_base_rate']} | {v['brier_skill']} | "
                  f"{'—' if v['directional_accuracy'] is None else v['directional_accuracy']} | {v['observed_yes_rate']} | {v['verdict']} |"
                  for k, v in sc["procedures"].items()]
            L += ["", "Độ chính xác chiều: p>0,5 gọi YES, p<0,5 gọi NO; p=0,5 không vào mẫu số. "
                  "Tỷ lệ YES quan sát không phải tỷ lệ đúng. Brier và skill giữ nguyên công thức. "
                  "'HƠN BASELINE' chỉ thắng base_rate do dòng tự khai hoặc đồng xu 0,5 — chưa có baseline độc lập đã ghim."]
        with open(path(f"reports/cycle_{as_of}.md"), "a", encoding="utf-8") as f:
            f.write("\n".join(L) + "\n")
    return {"as_of": as_of, "trials": done, "alerts": alerts, "nav": nav, "decision": decision,
            "experts": ex, "resolved": len(resolved), "quality": quality, "mode": mode}

def refresh_scorecard_report(as_of, attempts=3, while_writing=None):
    """Viết lại reports/scorecard.json từ Ledger hiện tại. Không đăng ký trial, không backtest, không đụng NAV giấy hay model.
    Nếu sổ đổi trong lúc ghi, thử lại tối đa `attempts` lần. Hết lần mà chưa FRESH thì trả 1 — kể cả khi lần ghi cuối
    tình cờ khớp sổ vừa bị sửa — và không coi bản đó là được phát hành. Đã FRESH đúng `as_of` thì không ghi lại
    (`generated_at` không đổi). Không bật TTC_PROVENANCE_ONLINE: điểm năng lực chỉ do scorecard() phát khi xuất xứ GitHub
    đã được xác nhận.
    `while_writing(i)` nếu có: gọi sau khi chụp sổ và trước scorecard(), để thử nghiệm mô phỏng robot ghi xen giữa."""
    from tools.laws_checks import scorecard_freshness, scorecard_sources
    root = ROOT
    attempts = max(1, int(attempts))
    if while_writing is None:
        status, _why = scorecard_freshness(root)
        if status == "FRESH":
            try:
                current = json.loads((root / "reports" / "scorecard.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                current = {}
            if current.get("as_of") == as_of:
                print(f"[scorecard] đã FRESH as_of={as_of} — không ghi lại")
                return 0
    last = None
    for i in range(attempts):
        before = scorecard_sources(root)
        if while_writing is not None:
            while_writing(i)
        sc = ledger.scorecard(as_of)
        after = scorecard_sources(root)
        recorded = (sc.get("freshness") or {}).get("sources")
        if before != after or recorded != after:
            last = ("drift",)
            print("[scorecard] sổ đổi trong lúc ghi — thử lại")
            continue
        status, why = scorecard_freshness(root)
        if status == "FRESH":
            print(f"[scorecard] FRESH as_of={as_of} predictions={sc.get('total_predictions')}")
            return 0
        last = (status, why)
        if status == "INVALID":
            print(f"[scorecard] INVALID — không phát hành: {why}")
            return 1
    print(f"[scorecard] không ổn định sau {attempts} lần: {last}")
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=CFG["data"]["source"])
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--mode", default="research", choices=MODES,
                    help="auto: lượt theo lịch, chế độ theo phiên mới nhất có giá; ops: vận hành, không nghiên cứu; "
                         "research: như trước")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--force", action="store_true", help="chạy lại dù ngày này đã xử lý")
    ap.add_argument("--scorecard-only", action="store_true",
                    help="chỉ sinh lại scorecard từ Ledger; không nghiên cứu, không trial, không paper, không model")
    a = ap.parse_args()
    if a.mode == "ops" and a.trials not in (None, 0):
        ap.error("--mode ops chỉ nhận --trials 0")
    if a.mode == "auto" and a.trials is not None:
        ap.error("--mode auto tự chọn số lần thử; không truyền --trials")
    if a.mode == "auto" and a.force:
        ap.error("--mode auto không nhận --force: lượt theo lịch chỉ xử lý phiên mới hơn ENGINE_STATE.as_of")
    if a.scorecard_only:
        as_of = a.as_of or str(data.load_panel(None)[0].index[-1].date())
        raise SystemExit(refresh_scorecard_report(as_of))
    try:
        requested = (a.trials if a.trials is not None else CFG["research"]["trials_per_cycle"]) if a.mode != "ops" else 0
        require_legacy_research(ROOT, requested)  # fail before price ingestion, API calls, or writes
    except PolicyError as exc:
        ap.error(str(exc))
    step = a.mode != "research" and a.as_of is None and not a.force       # đi lần lượt từng phiên
    last = load_json("state/ENGINE_STATE.json", {}).get("as_of")
    if step:
        _check_books(last)                           # trước khi tải và ghi giá
    live = a.source in ("live", "vnstock")
    ing = None
    if live:
        ing = data.ingest()
        print(f"[ingest] nguồn {ing['sources']} | dòng mới {ing['new_rows']} {ing['rows_by_source']} | "
              f"lỗi {len(ing['errors'])}")
        for e in ing["errors"]:
            print(f"   lỗi {e['ticker']} [{e['source']}]: {e['error']}")
        print("[derived] tính lại hệ số điều chỉnh + cờ lỗi dữ liệu lúc", data.write_derived())
    elif a.source == "synthetic" and not (ROOT / CFG["data"]["store"]).exists():
        from .synthetic import make_store
        make_store()
    newest = str(data.load_panel(a.as_of)[0].index[-1].date())
    gaps, told, thin, wait = [], [], {}, None
    plan = session_plan(last, newest) if step else [(newest, "run", [])]
    while True:
        day, job, missing = plan.pop(0) if plan else (last, "done", [])
        if step and job in ("run", "gap"):
            _guard(day, missing, newest)
        if job == "gap":
            gaps.append(day)
            print(f"[cycle] Phiên {day} thiếu dữ liệu: không mã nào trong rổ có dòng giá. Không xử lý, xét phiên kế")
            continue
        if job == "wait":
            wait = {"date": day, "missing": missing, "note": "chờ đủ giá của rổ"}
            print(f"[cycle] Phiên {day} chờ đủ giá, còn thiếu {len(missing)} mã trong rổ: {', '.join(missing)}. Chưa xử lý")
        try:
            sel = select_mode(a.mode, day, last, a.trials, a.force) if job == "run" else None
        except ValueError as e:                      # auto gặp phiên cũ hơn phiên đã xử lý: dừng trước mọi bước ghi
            raise SystemExit(f"[cycle] {e}")
        if sel is None:                              # không còn phiên nào xử lý được
            # vẫn lưu nhật ký tải (kể cả lỗi), phiên thiếu dữ liệu và phiên đang chờ dù không chạy vòng học
            _note_sessions(last, gaps, thin, wait, ing)
            # F1b (Owner xác nhận 23/11/2026): sổ FWD đang chờ (VERIFY_WAIT, WAIT_PRICES) thì lượt dự phòng thử lại; không chờ
            # gì thì fwd.run không ghi byte nào. Không chạy nghiên cứu, sổ giấy, sổ mô hình. FWD nhận ngày cuối của kho cả khi
            # phiên ấy còn chờ: rổ lịch sử của FWD khác `universe`, giữ lại thì FWD lỡ hạn niêm phong.
            fwd.run(newest)
            if wait is None:                         # nội dung cố định: lượt không có phiên mới cũng không để lại số phân rã cũ
                attribution.run()                    # còn phiên đang chờ thì không ghi (ADR-0065 §2.5)
            # Giá không đổi không có nghĩa Ledger không đổi. Chỉ viết lại scorecard; không mở trial.
            if refresh_scorecard_report(newest) != 0:
                raise SystemExit(1)
            print("[cycle] Chưa có phiên nào được xử lý." if last is None else
                  f"[cycle] Ngày {last} đã xử lý{'' if wait else ' (có thể hôm nay nghỉ giao dịch)'}. Bỏ qua nghiên cứu.")
            return
        mode, trials = sel
        if missing:
            thin[day] = missing
        if step:                                     # trước khi as_of đi qua phiên trắng: lượt bị ngắt không làm mất dấu của nó
            _note_sessions(last, gaps, thin)
        # mỗi lượt gọi FWD đúng một lần, với ngày cuối của kho: chưa phải ngày ấy, hay còn phiên chờ, thì để nhánh trên gọi
        final = not step or (day == newest and not plan)
        r = cycle(day if step else a.as_of, trials, use_llm=not a.no_llm, live=live, ingest=ing, mode=mode, run_fwd=final)
        last = day
        if missing or gaps != told:
            _note_report(day, [d for d in gaps if d not in told], missing)
            told = list(gaps)
        nav = "không định giá được" if r["nav"] is None else f"{r['nav']:,.0f}"
        print(f"[cycle] {r['as_of']} | thử nghiệm: {len(r['trials'])} | cảnh báo: {r['alerts']} | NAV: {nav}"
              + (f" | thiếu giá: {', '.join(missing)}" if missing else ""))
        if final:
            return

if __name__ == "__main__":
    main()
