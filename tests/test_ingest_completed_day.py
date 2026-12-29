"""Biên tiếp nhận giá theo NGÀY ĐÃ QUA (#148/7644960737, bảo trì Q05): data.ingest THẬT chỉ ghi dòng của ngày lịch VN
(UTC+7) đã qua tính theo đồng hồ của lô; dòng của hôm nay (phiên chưa xong) và của ngày tương lai bị bỏ trước khi ghi.
Ca 6–11 (TTC-GD1-Q05-CHAN-DONG-GIU-CHO-20261229): ngày mà mọi mã đều là dòng giữ chỗ không được ghi, và mỗi mã chỉ được ghi
các phiên nối liền sau ngày cuối trong kho theo lịch phiên; mỗi lần chặn phải nêu ngày trong `errors`.
Nguồn giá và sự kiện quyền là hàm giả, đồng hồ lô cố định, kho tạm riêng, dữ liệu bịa; không gọi mạng, không đụng kho thật.
Chạy: python -m tests.test_ingest_completed_day"""
import datetime, os, pathlib, shutil, tempfile, types, yaml
from unittest import mock
home = pathlib.Path(tempfile.mkdtemp(prefix="ttc_ingest_completed_day_"))
repo = pathlib.Path(__file__).resolve().parents[1]
cfg = yaml.safe_load((repo / "config.yaml").read_text(encoding="utf-8"))
cfg["universe"], cfg["data"]["ingest_extra"] = ["S00", "S01", "S02"], []
cfg["data"]["sources"] = ["yahoo", "vnstock"]          # nguồn chính rồi nguồn dự phòng; cả hai đều là hàm giả
(home / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
os.environ["TTC_HOME"] = str(home)
import pandas as pd
from engine import data

TICKERS, MONTH = cfg["universe"], cfg["data"]["store_dir"] + "/2026-12.csv"
FEED, CALLS = {"yahoo": {}, "vnstock": {}}, []

def provider(name):                                    # nguồn giả: trả nguyên bảng đã nạp, KHÔNG cắt theo start/end
    def fetch(t, start, end):
        CALLS.append((name, t, start, end))
        return FEED[name].get(t)
    return fetch
data.FETCHERS.update(yahoo=provider("yahoo"), vnstock=provider("vnstock"))
data.fetch_yahoo_actions = lambda: []                  # sự kiện quyền là luồng riêng: hàm giả, không ghi, không mạng

def bars(px_by_day):                                   # bảng một nguồn trả cho một mã: mỗi ngày một dòng, bốn giá bằng nhau
    px, vol = zip(*[v if isinstance(v, tuple) else (v, 1e5) for v in px_by_day.values()])            # (giá, khối lượng) hoặc giá
    return pd.DataFrame({"date": pd.to_datetime(list(px_by_day)), "open": px, "high": px, "low": px, "close": px, "volume": vol})

def feed(px_by_day, name="yahoo"):
    FEED[name].update({t: bars(px_by_day) for t in TICKERS})

def disk():                                            # byte thật của mọi tệp dưới gốc tạm, trừ config và lịch phiên giả
    return {p.relative_to(home).as_posix(): p.read_bytes() for p in sorted(home.rglob("*"))
            if p.is_file() and p.name not in ("config.yaml", "trading_calendar.csv")}

def seed(last, skip=()):                               # kho tạm mới qua save_store thật: mỗi mã một dòng giá 50 từ 01/12 đến `last`
    shutil.rmtree(home / "data", ignore_errors=True)
    FEED["yahoo"].clear(); FEED["vnstock"].clear()
    days = [d for d in pd.date_range("2026-12-01", last) if str(d.date()) not in skip]
    df = pd.DataFrame([{"date": d, "ticker": t, "open": 50.0, "high": 50.0, "low": 50.0, "close": 50.0, "volume": 1e5,
                        "observed_at": d + pd.Timedelta(hours=26), "source": "seed"} for d in days for t in TICKERS])
    assert data.save_store(df) == len(df) and set(disk()) == {MONTH}
    return disk()

def ingest(utc, end=None):                             # một lượt data.ingest THẬT: đồng hồ lô = `utc`, ngày máy = ngày UTC (runner)
    t = pd.Timestamp(utc)
    CALLS.clear()
    with mock.patch.object(pd.Timestamp, "now", classmethod(lambda cls, tz=None: t.tz_localize(tz))), \
         mock.patch.object(data, "dt", types.SimpleNamespace(date=types.SimpleNamespace(today=lambda: t.date()))):
        return data.ingest(end)

def added(before):                                     # các dòng NỐI THÊM vào tệp tháng 12; byte cũ phải là tiền tố, không tệp nào khác
    now = disk()
    assert set(now) == {MONTH}, f"tệp lạ dưới gốc tạm: {sorted(now)}"
    assert now[MONTH].startswith(before[MONTH]), "byte cũ của tệp tháng bị đổi"
    return now[MONTH][len(before[MONTH]):].decode("utf-8").splitlines()

def lines(at, *day_px):                                # dòng CSV kỳ vọng của một lô: theo ngày rồi theo mã, nguồn yahoo
    return [f"{d},{t},{px},{px},{px},{px},100000.0,{at},yahoo" for d, px in day_px for t in TICKERS]

def asked():                                           # yêu cầu đã gửi nguồn: (nguồn, start, end) theo từng mã
    return [(name, s, e) for name, _, s, e in CALLS]

def c1():
    before = seed("2026-12-10")
    feed({"2026-12-11": 61.0, "2026-12-12": 62.0, "2026-12-14": 64.0, "2027-01-04": 70.0})
    r = ingest("2026-12-12 02:39:29")                  # 09:39 giờ VN ngày 12/12
    assert (r["at"], r["end"]) == ("2026-12-12T02:39:29", "2026-12-12"), f"kết quả {r}"
    assert asked() == [("yahoo", "2026-12-11", "2026-12-12")] * 3, f"yêu cầu gửi nguồn {CALLS}"
    assert r["new_rows"] == 3 and r["rows_by_source"] == {"yahoo": 3}, f"kết quả {r}"
    assert r["tickers_no_new_data"] == [] and r["errors"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-12 02:39:29", ("2026-12-11", 61.0)), "chỉ 11/12 được nối; 12/12 trở đi thì không"
    assert set(r["last_date_by_ticker"].values()) == {"2026-12-11"} and data.load_store().date.max() == pd.Timestamp("2026-12-11")

def c2():
    before = seed("2026-12-08")
    feed({"2026-12-09": 59.0, "2026-12-10": 60.0})     # nguồn trả vượt `end`
    r = ingest("2026-12-10 04:08:56", end=datetime.date(2026, 12, 9))        # 11:08 giờ VN ngày 10/12
    assert r["end"] == "2026-12-09" and asked() == [("yahoo", "2026-12-09", "2026-12-09")] * 3, f"kết quả {r}"
    assert r["new_rows"] == 3 and r["tickers_no_new_data"] == [] and r["errors"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-10 04:08:56", ("2026-12-09", 59.0)), "chỉ 09/12 được nối; 10/12 (hôm nay) thì không"

def c3():
    before = seed("2026-12-10")
    feed({"2026-12-11": 61.0, "2026-12-12": 62.0})
    r = ingest("2026-12-11 16:59:59")                  # 23:59:59 giờ VN ngày 11/12: 11/12 vẫn là hôm nay
    assert r["new_rows"] == 0 and r["tickers_no_new_data"] == TICKERS and disk() == before, f"kết quả {r}"
    r = ingest("2026-12-11 17:30:00")                  # 00:30 giờ VN ngày 12/12; ngày UTC và ngày máy vẫn là 11/12
    assert r["end"] == "2026-12-11" and r["new_rows"] == 3 and r["tickers_no_new_data"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-11 17:30:00", ("2026-12-11", 61.0)), "11/12 phải được nhận, 12/12 thì không"

def c4():
    before = seed("2026-12-09", skip=("2026-12-08",))  # kho có 09/12 giá 50 và thiếu 08/12
    feed({"2026-12-08": 58.0, "2026-12-09": 77.0, "2026-12-10": 60.0, "2026-12-11": 61.0, "2026-12-12": 62.0})
    r = ingest("2026-12-12 02:39:29")
    # new_rows đếm dòng đã chuẩn hóa còn được nhận sau biên (gồm bản trùng 09/12), không phải số dòng thật sự nối vào tệp
    assert r["new_rows"] == 12 and r["rows_by_source"] == {"yahoo": 12} and r["errors"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-12 02:39:29", ("2026-12-08", 58.0), ("2026-12-10", 60.0), ("2026-12-11", 61.0))
    raw, s = disk()[MONTH].decode("utf-8"), data.load_store()
    assert ",77.0," not in raw and raw.count("2026-12-09,") == 3 and (s[s.date == "2026-12-09"].close == 50.0).all()
    assert len(s) == 24 + 9 and not s.duplicated(["date", "ticker"]).any() and s.date.max() == pd.Timestamp("2026-12-11")

def c5():
    before = seed("2026-12-10")
    feed({"2026-12-11": 55.0})                         # nguồn chính chỉ có dòng của hôm nay (giá giữa phiên)
    feed({"2026-12-10": 99.0, "2026-12-11": 99.0}, "vnstock")                # nguồn dự phòng: không được hỏi tới
    r = ingest("2026-12-11 04:00:00")                  # 11:00 giờ VN ngày 11/12
    assert r["new_rows"] == 0 and r["rows_by_source"] == {} and r["errors"] == [], f"kết quả {r}"
    assert r["tickers_no_new_data"] == TICKERS and set(r["last_date_by_ticker"].values()) == {"2026-12-10"}, f"kết quả {r}"
    assert asked() == [("yahoo", "2026-12-11", "2026-12-11")] * 3, f"lọc hôm nay không được kéo nguồn dự phòng: {CALLS}"
    assert disk() == before, "lô bị loại hết vẫn ghi vào gốc tạm"
    feed({"2026-12-11": 61.0, "2026-12-12": 62.0, "2027-01-04": 70.0})
    r = ingest("2026-12-11 18:30:00")                  # 01:30 giờ VN ngày 12/12 (dòng lịch đầu của robot)
    assert asked() == [("yahoo", "2026-12-11", "2026-12-11")] * 3, f"last+1 phải hỏi lại đúng ngày đã từ chối: {CALLS}"
    assert r["new_rows"] == 3 and r["tickers_no_new_data"] == [] and r["errors"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-11 18:30:00", ("2026-12-11", 61.0)), "dòng đã từ chối phải vào, mang giá sau phiên"
    once = disk()
    r = ingest("2026-12-11 20:17:00")                  # lượt dự phòng cùng ngày máy: start 12/12 > end 11/12, không hỏi nguồn
    assert r["new_rows"] == 0 and CALLS == [] and disk() == once, f"kết quả {r}"
    feed({"2026-12-11": 88.0, "2026-12-12": 62.0, "2027-01-04": 70.0})
    r = ingest("2026-12-12 02:39:29")                  # nguồn gửi lại 11/12 với giá khác cùng 12/12 và ngày tương lai
    assert asked() == [("yahoo", "2026-12-12", "2026-12-12")] * 3 and r["rows_by_source"] == {"yahoo": 3}, f"kết quả {r}"
    assert disk() == once, "11/12 chỉ được ghi một lần; 12/12 và ngày tương lai không được ghi"
    shutil.rmtree(home / "data"); feed({"2026-12-11": 55.0})                 # kho rỗng + lô bị loại hết: vẫn dừng như cũ
    try: ingest("2026-12-11 04:00:00"); raised = False
    except RuntimeError: raised = True
    assert raised and disk() == {}, "kho rỗng không có dòng nhận được thì phải dừng và không ghi tệp giá"

def stop(px=50.0): return (px, 0.0)                     # dòng khối lượng 0, bốn giá bằng nhau

def calendar(special):                                 # lịch phiên giả của tháng 12/2026: {ngày: (is_session, source_id)}
    out = ["date,is_session,source_id"]
    for d in pd.date_range("2026-12-01", "2026-12-31"):
        x, src = special.get(str(d.date()), (1, "HOSE_DEFAULT") if d.weekday() < 5 else (0, "WEEKEND"))
        out.append(f"{d.date()},{x},{src}")
    (home / "data" / "trading_calendar.csv").write_text("\n".join(out) + "\n", encoding="utf-8")

def blocked(r, ticker, *days):                         # số lỗi của `ticker` nêu đủ các ngày
    return len([e for e in r["errors"] if e["ticker"] == ticker and all(d in e["error"] for d in days)])

def c6():                                              # thứ Sáu 11/12: 3/3 mã là dòng giữ chỗ lặp giá phiên trước
    before = seed("2026-12-10")
    feed({"2026-12-11": stop()})
    r = ingest("2026-12-11 22:47:00")
    assert disk() == before, f"dòng giữ chỗ đã vào kho: {added(before)}"
    assert r["new_rows"] == 0 and r["rows_by_source"] == {} and r["tickers_no_new_data"] == TICKERS, f"kết quả {r}"
    assert len(r["errors"]) == 1 and blocked(r, "*", "2026-12-11") == 1, f"chặn mà không nêu ngày: {r['errors']}"
    assert set(r["last_date_by_ticker"].values()) == {"2026-12-10"}, f"kết quả {r}"
    feed({"2026-12-11": 61.0})                         # lượt sau cùng đêm: nguồn đã có số thật
    r = ingest("2026-12-12 02:39:29")
    assert asked() == [("yahoo", "2026-12-11", "2026-12-12")] * 3 and r["errors"] == [], f"phải hỏi lại đúng 11/12: {CALLS}"
    assert added(before) == lines("2026-12-12 02:39:29", ("2026-12-11", 61.0)), "11/12 phải vào kho với số thật"

def c7():                                              # D = 11/12 giữ chỗ; hôm sau nguồn trả D đúng và D+1 = 14/12 giữ chỗ
    before = seed("2026-12-10")
    feed({"2026-12-11": stop()}); ingest("2026-12-11 22:47:00")
    feed({"2026-12-11": 61.0, "2026-12-14": stop(61.0)})
    r = ingest("2026-12-14 22:47:00")
    assert added(before) == lines("2026-12-14 22:47:00", ("2026-12-11", 61.0)), f"chỉ 11/12 được nối: {added(before)}"
    assert r["new_rows"] == 3 and len(r["errors"]) == 1 and blocked(r, "*", "2026-12-14") == 1, f"kết quả {r}"
    mid = disk()
    feed({"2026-12-14": 64.0, "2026-12-15": 65.0})
    r = ingest("2026-12-15 22:47:00")
    assert asked() == [("yahoo", "2026-12-12", "2026-12-15")] * 3 and r["errors"] == [], f"last+1 là thứ Bảy 12/12: {CALLS}"
    assert added(mid) == lines("2026-12-15 22:47:00", ("2026-12-14", 64.0), ("2026-12-15", 65.0))

def c8():                                              # nguồn bỏ qua D = 11/12, chỉ trả D+1 = 14/12 với số thật
    before = seed("2026-12-10")
    for px in ({"2026-12-14": 64.0}, {"2026-12-11": stop(), "2026-12-14": 64.0}):       # thiếu hẳn D, hoặc D còn giữ chỗ
        feed(px)
        r = ingest("2026-12-14 22:47:00")
        assert disk() == before, f"14/12 vào kho khi còn thiếu 11/12: {added(before)}"
        assert r["new_rows"] == 0 and r["tickers_no_new_data"] == TICKERS, f"kết quả {r}"
        assert all(blocked(r, t, "2026-12-11", "2026-12-14") == 1 for t in TICKERS), f"kết quả {r['errors']}"
    feed({"2026-12-11": 61.0, "2026-12-14": 64.0})
    r = ingest("2026-12-15 02:39:29")
    assert asked() == [("yahoo", "2026-12-11", "2026-12-15")] * 3 and r["errors"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-15 02:39:29", ("2026-12-11", 61.0), ("2026-12-14", 64.0))

def c9():                                              # một mã ngừng giao dịch trong ngày thị trường có giao dịch
    at = "2026-12-12 02:39:29"
    halted = f"2026-12-11,S01,50.0,50.0,50.0,50.0,0.0,{at},yahoo"
    before = seed("2026-12-10")
    feed({"2026-12-11": 61.0}); FEED["yahoo"]["S01"] = bars({"2026-12-11": stop()})
    r = ingest(at)
    want = lines(at, ("2026-12-11", 61.0)); want[1] = halted
    assert added(before) == want and r["new_rows"] == 3 and r["errors"] == [], f"mã lẻ khối lượng 0: giữ hành vi cũ; {r}"
    before = seed("2026-12-10")                        # S01 lỡ lượt trước: lô sau chỉ mình S01 hỏi 11/12, kho đã có 11/12 của mã khác
    feed({"2026-12-11": 61.0}); FEED["yahoo"]["S01"] = None
    ingest(at); mid = disk()
    FEED["yahoo"].update(S00=None, S01=bars({"2026-12-11": stop()}), S02=None)           # mã đã đủ thì nguồn không trả lại 11/12
    r = ingest(at)
    assert added(mid) == [halted] and r["errors"] == [], f"kho cho thấy 11/12 có giao dịch: S01 phải được ghi; {r}"
    before = seed("2026-12-10")                        # nguồn bỏ hẳn dòng 11/12 của S01: chỉ S01 chờ, mã khác vẫn ghi
    feed({"2026-12-11": 61.0, "2026-12-14": 64.0}); FEED["yahoo"]["S01"] = bars({"2026-12-14": 64.0})
    r = ingest("2026-12-15 02:39:29")
    want = [x for x in lines("2026-12-15 02:39:29", ("2026-12-11", 61.0), ("2026-12-14", 64.0)) if ",S01," not in x]
    assert added(before) == want and r["new_rows"] == 4 and r["tickers_no_new_data"] == ["S01"], f"kết quả {r}"
    assert len(r["errors"]) == 1 and blocked(r, "S01", "2026-12-11", "2026-12-14") == 1, f"kết quả {r['errors']}"

def c10():                                             # thứ Hai 14/12 là ngày nghỉ, rồi là ngày chưa có thông báo
    at, off = "2026-12-16 02:39:29", {"2026-12-14": (0, "hose-gia")}
    for px, n in (({"2026-12-14": stop(), "2026-12-15": 65.0}, 1), ({"2026-12-15": 65.0}, 0)):
        before = seed("2026-12-11"); calendar(off); feed(px)
        r = ingest(at)
        assert added(before) == lines(at, ("2026-12-15", 65.0)), f"ngày nghỉ không được làm kho đứng: {added(before)}"
        assert len(r["errors"]) == n == blocked(r, "*", "2026-12-14"), f"kết quả {r['errors']}"
    before = seed("2026-12-11"); calendar(off); feed({"2026-12-14": 64.0, "2026-12-15": 65.0})
    r = ingest(at)                                     # nguồn có giao dịch ở ngày lịch ghi nghỉ: không phải phiên thì không ghi
    assert added(before) == lines(at, ("2026-12-15", 65.0)) and blocked(r, "S00", "2026-12-14") == 1, f"kết quả {r}"
    un = {"2026-12-14": (1, "CHUA_CO_THONG_BAO")}      # QĐ-11a: chỉ là phiên khi có mã có giao dịch
    before = seed("2026-12-11"); calendar(un); feed({"2026-12-14": stop(), "2026-12-15": 65.0})
    r = ingest(at)
    assert added(before) == lines(at, ("2026-12-15", 65.0)) and blocked(r, "*", "2026-12-14") == 1, f"kết quả {r}"
    before = seed("2026-12-11"); calendar(un)
    feed({"2026-12-14": 64.0, "2026-12-15": 65.0}); FEED["yahoo"]["S02"] = bars({"2026-12-15": 65.0})
    r = ingest(at)                                     # mã khác có giao dịch 14/12: 14/12 là phiên, S02 phải chờ
    want = [x for x in lines(at, ("2026-12-14", 64.0), ("2026-12-15", 65.0)) if ",S02," not in x]
    assert added(before) == want and blocked(r, "S02", "2026-12-14", "2026-12-15") == 1, f"kết quả {r}"
    before = seed("2026-12-11"); calendar({"2026-12-14": (2, "hose-gia")}); feed({"2026-12-14": 64.0})
    try: ingest(at); raised = False
    except ValueError: raised = True
    assert raised and disk() == before, "lịch hỏng: phải dừng và không ghi, không đếm phiên theo dự phòng"

def c11():                                             # kho rỗng: cổng nối liền không áp, cổng giữ chỗ vẫn áp
    at = "2026-12-12 02:39:29"
    seed("2026-12-01"); shutil.rmtree(home / "data")
    feed({"2026-12-08": 58.0, "2026-12-10": stop(58.0), "2026-12-11": 61.0})             # 09/12 thiếu, 10/12 giữ chỗ
    r = ingest(at)
    assert disk()[MONTH].decode("utf-8").splitlines()[1:] == lines(at, ("2026-12-08", 58.0), ("2026-12-11", 61.0)), "kho rỗng"
    assert r["new_rows"] == 6 and len(r["errors"]) == 1 and blocked(r, "*", "2026-12-10") == 1, f"kết quả {r}"
    shutil.rmtree(home / "data"); feed({"2026-12-11": stop()})
    try: ingest(at); raised = False
    except RuntimeError as e: raised = "2026-12-11" in str(e)
    assert raised and disk() == {}, "kho rỗng mà chỉ có dòng giữ chỗ: dừng như cũ, lỗi nêu ngày"

failed = []
try:
    for name, fn in (("1 lô 02:39:29Z 12/12: nhận 11/12, bỏ 12/12 và ngày tương lai", c1),
                     ("2 lô 04:08:56Z 10/12, end 09/12, nguồn trả cả 10/12: chỉ nhận 09/12, byte cũ nguyên", c2),
                     ("3 lô 17:30Z 11/12 (00:30 giờ VN 12/12): nhận 11/12, bỏ 12/12; 16:59:59Z thì 11/12 còn là hôm nay", c3),
                     ("4 khóa cũ giữ giá 50 trước bản trùng giá 77; chỉ nối khóa còn thiếu, byte cũ là tiền tố", c4),
                     ("5 lô chỉ có hôm nay: không ghi, không lỗi, không kéo nguồn dự phòng; sang ngày VN mới thì nhận đúng một lần", c5),
                     ("6 toàn bảng giữ chỗ: không ghi mã nào, lỗi nêu ngày, lượt sau hỏi lại đúng ngày đó", c6),
                     ("7 D giữ chỗ, hôm sau D đúng và D+1 giữ chỗ: chỉ ghi D, rồi D+1 khi có số thật", c7),
                     ("8 nguồn chỉ trả D+1, hoặc D còn giữ chỗ: không ghi D+1 khi thiếu D", c8),
                     ("9 một mã ngừng giao dịch: dòng khối lượng 0 vẫn ghi; mã bị nguồn bỏ dòng thì riêng mã đó chờ", c9),
                     ("10 ngày nghỉ và ngày chưa có thông báo không làm kho đứng; lịch hỏng thì dừng", c10),
                     ("11 kho rỗng: chặn ngày giữ chỗ, không đòi nối liền", c11)):
        try:
            fn(); print(f"OK {name}")
        except AssertionError as e:
            failed.append(name.split()[0]); print(f"FAIL {name} — {e}")
        except Exception as e:
            failed.append(name.split()[0]); print(f"FAIL {name} — {type(e).__name__}: {e}")
finally:
    shutil.rmtree(home, ignore_errors=True)
assert not failed, f"biên tiếp nhận giá theo ngày đã qua: không đạt ca {failed}"
