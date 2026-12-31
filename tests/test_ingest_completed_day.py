"""Biên tiếp nhận giá theo NGÀY ĐÃ QUA (#148/7644960737, bảo trì Q05): data.ingest THẬT chỉ ghi dòng của ngày lịch VN
(UTC+7) đã qua tính theo đồng hồ của lô; dòng của hôm nay (phiên chưa xong) và của ngày tương lai bị bỏ trước khi ghi.
Ca 6–22 (TTC-GD1-Q05-CHAN-DONG-GIU-CHO-20261229 và gói hẹp TTC-GD1-Q05-CONG-GIA-HEP-20261229): mỗi mã chỉ được ghi các phiên nối liền sau ngày cuối trong
kho theo lịch phiên; dòng khối lượng 0 chỉ được ghi khi ngày đó đã có giao dịch được ghi và nguồn đã trả cho mã một phiên muộn hơn
có giao dịch; mã chưa có dòng nào trong kho đang chạy thì không tự nạp; khóa (ngày, mã) có hai dòng khác nhau, hay dòng có số không hợp lệ, thì không ghi;
bảng có dù chỉ một ô ngày không đọc được thì bị từ chối cả bảng; mỗi lần chặn phải nêu ngày trong `errors`.
Nguồn giá và sự kiện quyền là hàm giả, đồng hồ lô cố định, kho tạm riêng, dữ liệu bịa; không gọi mạng, không đụng kho thật.
Chạy: python -m tests.test_ingest_completed_day"""
import datetime, decimal, os, pathlib, random, zoneinfo, shutil, sys, tempfile, types, yaml
from unittest import mock
home = pathlib.Path(tempfile.mkdtemp(prefix="ttc_ingest_completed_day_"))
repo = pathlib.Path(__file__).resolve().parents[1]
cfg = yaml.safe_load((repo / "config.yaml").read_text(encoding="utf-8"))
cfg["universe"], cfg["data"]["ingest_extra"] = ["S00", "S01", "S02"], []
cfg["data"]["sources"] = ["yahoo", "vnstock"]          # nguồn chính rồi nguồn dự phòng; cả hai đều là hàm giả
(home / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
os.environ["TTC_HOME"] = str(home)
import numpy as np, pandas as pd
from engine import data

TICKERS, MONTH = cfg["universe"], cfg["data"]["store_dir"] + "/2026-12.csv"
FEED, CALLS = {"yahoo": {}, "vnstock": {}}, []

def provider(name):                                    # nguồn giả: trả nguyên bảng đã nạp, KHÔNG cắt theo start/end
    def fetch(t, start, end):
        CALLS.append((name, t, start, end))
        return FEED[name].get(t)
    return fetch
data.FETCHERS.update(yahoo=provider("yahoo"), vnstock=provider("vnstock"))
real_actions = data.fetch_yahoo_actions
data.fetch_yahoo_actions = lambda: []                  # sự kiện quyền là luồng riêng: hàm giả, không ghi, không mạng

def bars(px_by_day):                                   # bảng một nguồn trả cho một mã: mỗi ngày một dòng, bốn giá bằng nhau
    px, vol = zip(*[v if isinstance(v, tuple) else (v, 1e5) for v in px_by_day.values()])            # (giá, khối lượng) hoặc giá
    return pd.DataFrame({"date": pd.to_datetime(list(px_by_day)), "open": px, "high": px, "low": px, "close": px, "volume": vol})

def feed(px_by_day, name="yahoo"):
    FEED[name].update({t: bars(px_by_day) for t in TICKERS})

def disk():                                            # byte thật của mọi tệp dưới gốc tạm, trừ config và lịch phiên giả
    return {p.relative_to(home).as_posix(): p.read_bytes() for p in sorted(home.rglob("*"))
            if p.is_file() and p.name not in ("config.yaml", "trading_calendar.csv")}

def seed(last, skip=(), new=()):                       # kho tạm mới qua save_store thật: mỗi mã một dòng giá 50 từ 01/12 đến `last`
    shutil.rmtree(home / "data", ignore_errors=True)
    FEED["yahoo"].clear(); FEED["vnstock"].clear()
    days = [d for d in pd.date_range("2026-12-01", last) if str(d.date()) not in skip]
    df = pd.DataFrame([{"date": d, "ticker": t, "open": 50.0, "high": 50.0, "low": 50.0, "close": 50.0, "volume": 1e5,
                        "observed_at": d + pd.Timedelta(hours=26), "source": "seed"} for d in days for t in TICKERS if t not in new])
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
        assert len(r["errors"]) == 1 == blocked(r, "*", "2026-12-11", "2026-12-14"), f"kết quả {r['errors']}"
    feed({"2026-12-11": 61.0, "2026-12-14": 64.0})
    r = ingest("2026-12-15 02:39:29")
    assert asked() == [("yahoo", "2026-12-11", "2026-12-15")] * 3 and r["errors"] == [], f"kết quả {r}"
    assert added(before) == lines("2026-12-15 02:39:29", ("2026-12-11", 61.0), ("2026-12-14", 64.0))

def c9():                                              # một mã ngừng giao dịch: chờ tới khi giao dịch lại, không giữ mã khác
    nights = (("2026-12-12 02:39:29", {"2026-12-11": stop()}), ("2026-12-15 02:39:29", {"2026-12-11": stop(), "2026-12-14": stop()}))
    before = seed("2026-12-10")
    for (at, s01), px in zip(nights, ({"2026-12-11": 61.0}, {"2026-12-14": 64.0})):      # chưa phân biệt được với dòng giữ chỗ
        mid = disk(); feed(px); FEED["yahoo"]["S01"] = bars(s01)
        r = ingest(at)
        assert added(mid) == [x for x in lines(at, *px.items()) if ",S01," not in x], f"kết quả {r}"
        assert len(r["errors"]) == 1 == blocked(r, "S01", "2026-12-11") and r["tickers_no_new_data"] == ["S01"], f"kết quả {r}"
    mid, at = disk(), "2026-12-16 02:39:29"
    feed({"2026-12-15": 65.0}); FEED["yahoo"]["S01"] = bars({"2026-12-11": stop(), "2026-12-14": stop(), "2026-12-15": 65.0})
    r = ingest(at)                                     # giao dịch lại: mọi phiên khối lượng 0 vào kho đủ
    want = [f"{d},S01,50.0,50.0,50.0,50.0,0.0,{at},yahoo" for d in ("2026-12-11", "2026-12-14")]
    assert sorted(added(mid)) == sorted(want + lines(at, ("2026-12-15", 65.0))) and r["errors"] == [], f"kết quả {r}"
    at2 = "2026-12-15 02:39:29"
    before = seed("2026-12-10")                        # nguồn bỏ hẳn dòng 11/12 của S01: chỉ S01 chờ, mã khác vẫn ghi
    feed({"2026-12-11": 61.0, "2026-12-14": 64.0}); FEED["yahoo"]["S01"] = bars({"2026-12-14": 64.0})
    r = ingest(at2)
    want = [x for x in lines(at2, ("2026-12-11", 61.0), ("2026-12-14", 64.0)) if ",S01," not in x]
    assert added(before) == want and r["new_rows"] == 4 and r["tickers_no_new_data"] == ["S01"], f"kết quả {r}"
    assert len(r["errors"]) == 1 == blocked(r, "S01", "2026-12-11", "2026-12-14"), f"kết quả {r['errors']}"

def c10():                                             # thứ Hai 14/12 là ngày nghỉ có thông báo; lịch hỏng
    at, off = "2026-12-16 02:39:29", {"2026-12-14": (0, "hose-gia")}
    for px, n in (({"2026-12-14": stop(), "2026-12-15": 65.0}, 1), ({"2026-12-15": 65.0}, 0),
                  ({"2026-12-14": 64.0, "2026-12-15": 65.0}, 1)):     # giữ chỗ, không dòng, có giao dịch: đều không phải phiên
        before = seed("2026-12-11"); calendar(off); feed(px)
        r = ingest(at)
        assert added(before) == lines(at, ("2026-12-15", 65.0)), f"ngày nghỉ không được làm kho đứng: {added(before)}"
        assert len(r["errors"]) == n == blocked(r, "*", "2026-12-14"), f"kết quả {r['errors']}"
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

def c12():                                             # ngày CHUA_CO_THONG_BAO là phiên: thiếu thì dừng và đòi cập nhật lịch
    at, hint = "2026-12-16 02:39:29", "cần cập nhật data/trading_calendar.csv theo thông báo HOSE"
    for px in ({"2026-12-15": 65.0}, {"2026-12-14": stop(), "2026-12-15": 65.0}):       # nguồn bỏ hẳn, hoặc trả dòng giữ chỗ
        before = seed("2026-12-11"); calendar({"2026-12-14": (1, "CHUA_CO_THONG_BAO")}); feed(px)
        r = ingest(at)
        assert disk() == before, f"15/12 vào kho khi 14/12 chưa rõ có phải phiên: {added(before)}"
        assert len(r["errors"]) == 1 == blocked(r, "*", "2026-12-14", "2026-12-15", hint), f"kết quả {r['errors']}"
    calendar({"2026-12-14": (0, "hose-gia")})          # lịch đã sửa: đi tiếp, không mất ngày nào
    r = ingest(at)
    assert added(before) == lines(at, ("2026-12-15", 65.0)), f"kết quả {r}"

def c13():                                             # lịch THẬT quanh Tết Dương lịch 2027; thiếu phiên nào thì dừng ở phiên đó
    real = pathlib.Path(__file__).resolve().parents[1] / "data" / "trading_calendar.csv"
    for last, miss, day in (("2026-12-28", "2026-12-29", "2026-12-30"), ("2026-12-29", "2026-12-30", "2026-12-31"),
                            ("2026-12-30", "2026-12-31", "2027-01-04")):
        before = seed(last); shutil.copy(real, home / "data" / "trading_calendar.csv")
        feed({day: 64.0}); r = ingest(f"{pd.Timestamp(day).date() + pd.Timedelta(days=1)} 02:39:29")
        assert disk() == before, f"kho {last} nhận {day}, mất {miss}"
        assert len(r["errors"]) == 1 == blocked(r, "*", miss, day), f"kết quả {r['errors']}"
    seed("2026-12-31"); shutil.copy(real, home / "data" / "trading_calendar.csv")
    feed({"2027-01-01": stop(), "2027-01-04": 64.0}); r = ingest("2027-01-05 02:39:29")     # 01/01/2027 nghỉ: không đứng
    assert r["new_rows"] == 3 and set(r["last_date_by_ticker"].values()) == {"2027-01-04"}, f"kết quả {r}"
    # giao dịch thật từng bị chặn không được quên: S00 lỡ 28/12, rồi có 29/12 (bị chặn), rồi nguồn bù 28/12 mà bỏ 29/12
    seed("2026-12-25"); shutil.copy(real, home / "data" / "trading_calendar.csv")
    feed({"2026-12-28": 58.0}); FEED["yahoo"]["S00"] = None; ingest("2026-12-29 02:39:29")
    FEED["yahoo"].update(S00=bars({"2026-12-29": 59.0}), S01=None, S02=None); ingest("2026-12-30 02:39:29")
    feed({"2026-12-30": 60.0}); FEED["yahoo"]["S00"] = bars({"2026-12-28": 58.0, "2026-12-30": 60.0})
    r = ingest("2026-12-31 02:39:29")
    assert set(r["last_date_by_ticker"].values()) == {"2026-12-28"}, f"30/12 vào kho, mất 29/12: {r['last_date_by_ticker']}"
    assert r["new_rows"] == 1 and len(r["errors"]) == 1 == blocked(r, "*", "2026-12-29", "2026-12-30"), f"kết quả {r}"

def c14():                                             # bằng chứng giao dịch chỉ là dòng khối lượng > 0 thật sự được ghi
    odd = pd.DataFrame({"date": pd.to_datetime(["2026-12-14", "2026-12-15"]), "open": 50.0, "high": 52.0, "low": 49.0,
                        "close": 51.0, "volume": 0.0})
    for s00, lost in ((bars({"2026-12-14": 64.0, "2026-12-15": 65.0}), True), (odd, False)):
        seed("2026-12-10"); feed({"2026-12-11": 61.0})
        if lost:                                       # S00 lỡ 11/12: giao dịch 14, 15/12 của nó sẽ bị cổng nối liền chặn
            FEED["yahoo"]["S00"] = None
        ingest("2026-12-12 02:39:29"); before = disk()
        feed({"2026-12-14": stop(), "2026-12-15": 65.0}); FEED["yahoo"]["S00"] = s00
        r = ingest("2026-12-16 02:39:29")
        assert disk() == before and r["new_rows"] == 0, f"dòng giữ chỗ vào kho nhờ bằng chứng không có thật: {added(before)}"
        assert blocked(r, "*", "2026-12-14") + blocked(r, "S01,S02", "2026-12-14") == 1, f"kết quả {r['errors']}"

def c15():                                             # nguồn cập nhật dở dang: chỉ ghi mã đã có số thật
    at, at2 = "2026-12-12 00:50:19", "2026-12-15 02:39:29"
    for late in (True, False):                         # như 23/11/2026: mã tải trễ gặp giữ chỗ khi kho đã có mã khác; hoặc cùng một lô
        before = seed("2026-12-10")
        feed({"2026-12-11": stop()}); FEED["yahoo"]["S00"] = bars({"2026-12-11": 61.0})
        if late:
            FEED["yahoo"].update(S01=None, S02=None); ingest("2026-12-11 21:34:33")
            FEED["yahoo"].update(S00=None, S01=bars({"2026-12-11": stop()}), S02=bars({"2026-12-11": stop()}))
        r = ingest(at)
        assert len(added(before)) == 1 and ",S00,61.0," in added(before)[0], f"chỉ S00 có số thật: {added(before)}"
        assert len(r["errors"]) == 1 and "2026-12-11" in r["errors"][0]["error"], f"kết quả {r['errors']}"
        mid = disk()
        feed({"2026-12-14": 64.0}); FEED["yahoo"].update({t: bars({"2026-12-11": 61.0, "2026-12-14": 64.0}) for t in ("S01", "S02")})
        r = ingest(at2)
        want = [x for x in lines(at2, ("2026-12-11", 61.0), ("2026-12-14", 64.0)) if not x.startswith("2026-12-11,S00,")]
        assert added(mid) == want and r["errors"] == [], f"lượt sau phải ghi số thật: {added(mid)}"

def c16():                                             # nguồn trả dòng ngày nghỉ cho mã này không được chặn phiên của mã khác
    real = pathlib.Path(__file__).resolve().parents[1] / "data" / "trading_calendar.csv"
    before = seed("2026-12-31"); shutil.copy(real, home / "data" / "trading_calendar.csv")
    feed({"2027-01-04": 64.0}); FEED["yahoo"]["S00"] = bars({"2027-01-01": stop()})
    r = ingest("2027-01-05 02:39:29")
    assert [r["last_date_by_ticker"][t] for t in TICKERS] == ["2026-12-31", "2027-01-04", "2027-01-04"], f"kết quả {r}"
    assert len(r["errors"]) == 1 == blocked(r, "S00", "2027-01-01") and set(disk()) > set(before), f"kết quả {r['errors']}"

def c17():                                             # hai dòng khác nhau cho cùng (ngày, mã): không ghi, không làm bằng chứng
    at, two = "2026-12-15 02:39:29", lambda *rows: pd.concat([bars(x) for x in rows], ignore_index=True)
    for pair in ((stop(), 54.0), (54.0, stop())):
        before = seed("2026-12-10")
        feed({"2026-12-11": stop(), "2026-12-14": 55.0})
        FEED["yahoo"]["S00"] = two(*({"2026-12-11": x} for x in pair), {"2026-12-14": 55.0})
        r = ingest(at)
        assert disk() == before and r["new_rows"] == 0, f"bằng chứng lấy từ dòng không được ghi: {added(before)}"
        assert blocked(r, "S00", "2026-12-11", "2026-12-14", "hai dòng khác nhau") == 1 == blocked(r, "S01,S02", "2026-12-11"), r["errors"]
    before = seed("2026-12-10"); feed({"2026-12-11": 61.0}); FEED["yahoo"]["S00"] = two({"2026-12-11": 61.0}, {"2026-12-11": 61.0})
    r = ingest(at)                                     # trùng y hệt: giữ một dòng, số dòng báo cáo đúng số dòng vào kho
    assert added(before) == lines(at, ("2026-12-11", 61.0)) and r["new_rows"] == 3 and r["errors"] == [], f"kết quả {r}"

    big, F53 = 10 ** 12, 2 ** 53                       # trần của cổng; từ 2^53 float64 ghép hai số nguyên khác nhau thành một: chặn, không coi là trùng y hệt
    for a, b in ((F53, F53 + 1), (F53 - 1, F53 - 2), (big, big + 1), (big - 1, big - 2), (big, 300), (300, big + 1)):
        for kind in ("int64", "Int64", "float64", object):
            for col in ("volume", "close"):            # cùng phiên, hai dòng chỉ khác một cột; S00 đi cùng cột float64 của mã khác, rồi đứng một mình
                q = two({"2026-12-11": 61.0}, {"2026-12-11": 61.0}, {"2026-12-14": 55.0}); q[col] = pd.array([a, b, 100], dtype=kind)
                for alone in (False, True):
                    before = seed("2026-12-10"); FEED["yahoo"]["S00"] = q
                    if not alone: FEED["yahoo"].update({t: bars({"2026-12-11": stop(), "2026-12-14": 55.0}) for t in ("S01", "S02")})
                    r = ingest(at); tag = f"{col} {a}, {b} kiểu {kind}, đứng một mình {alone}"
                    assert disk() == before and r["new_rows"] == 0, f"{tag}: {added(before)}"
                    whys = [w for w in ("giá hoặc khối lượng không hợp lệ", "hai dòng khác nhau") if blocked(r, "S00", "2026-12-11", w, "tới 2026-12-14") == 1]
                    assert len(whys) == 1 == len(r["errors"]) - (not alone) and (max(a, b) >= big or "khác nhau" in whys[0]), f"{tag}: {r['errors']}"
    for day in ((61.0, big), (float(big), 300), (61.0, F53 - 1), (61.0, big - 0.5), (big - 0.5, 300), (61.0, 999_999_999_999.9999), (999_999_999_999.9999, 300)):
        # một dòng, trên trần 10^12 − 1: không ghi. 999999999999.9999 từng được ghi rồi đọc lại thành 10^12
        before = seed("2026-12-10"); FEED["yahoo"]["S00"] = bars({"2026-12-11": day}); r = ingest(at)
        assert disk() == before and blocked(r, "S00", "2026-12-11", "không hợp lệ") == 1, f"{day}: {r['errors']}"
    for n in (big - 1, big - 2, 123_456_789_013, 4_221_402_277):                 # dưới trần: đúng từng đơn vị khi đọc lại kho, đứng riêng hay đi cùng mã khác
        for kind in ("Int64", "int64", "float64", object):
            for col in ("volume", "close"):
                for mates in ((), ("S01", "S02")):
                    seed("2026-12-10"); FEED["yahoo"].update({t: bars({"2026-12-11": 61.0}) for t in ("S00", *mates)})
                    FEED["yahoo"]["S00"][col] = pd.array([n], dtype=kind); r = ingest(at); s = data.load_store()
                    got = s.loc[(s["ticker"] == "S00") & (s["date"] == "2026-12-11"), col].tolist()
                    assert r["errors"] == [] and got == [n], f"{col} {n} kiểu {kind}, cùng {mates}: đọc lại {got}, {r['errors']}"

    empty = lambda: (seed("2026-12-10"), shutil.rmtree(home / "data"))
    for start in (lambda: seed("2026-12-10"), empty):  # float32: cùng ngưỡng và cùng chữ dù đứng riêng, đi cùng mã khác, hay mã bên cạnh bị từ chối
        for n in (999_999_995_904, 123_456_768):       # hai số float32 giữ đúng
            for col in ("volume", "close"):
                for mate in (None, 61.0, "hỏng"):
                    start(); FEED["yahoo"]["S00"] = bars({"2026-12-11": 61.0}); FEED["yahoo"]["S00"][col] = np.array([n], dtype="float32")
                    if mate: FEED["yahoo"]["S01"] = bars({"2026-12-11": 61.0})
                    if mate == "hỏng": FEED["yahoo"]["S01"]["date"] = pd.Series(["x"], dtype=object)
                    r = ingest(at); s = data.load_store(); got = s.loc[(s["ticker"] == "S00") & (s["date"] == "2026-12-11"), col].tolist()
                    assert got == [n] and len(r["errors"]) == (mate == "hỏng"), f"float32 {col} {n}, mã bên {mate}: đọc lại {got}, {r['errors']}"
    for dtype, v in (("float32", 51.1), ("float16", 51.1), ("float32", 123_456_768)):      # cả cột float32, float16 của numpy: mọi ô là float, ghi đúng số cột giữ
        for col in ("volume", "close"):
            seed("2026-12-10"); FEED["yahoo"]["S00"] = bars({"2026-12-11": 61.0}); FEED["yahoo"]["S00"][col] = np.array([v], dtype=dtype); r = ingest(at); s = data.load_store()
            got = s.loc[(s["ticker"] == "S00") & (s["date"] == "2026-12-11"), col].item()          # 17 chữ số: read_csv có thể lệch vài đơn vị cuối
            assert abs(got - float(np.array(v, dtype=dtype))) < 1e-12 and r["errors"] == [], f"cột {dtype} {col} {v}: {got}, {r}"
    dec, table = decimal.Decimal, lambda col, cells, dtype=object: bars({"2026-12-11": 61.0, "2026-12-14": 62.0}).assign(**{col: pd.Series(cells, dtype=dtype)})
    odd_kinds = [dec("300"), dec("300.5"), dec("NaN"), dec("sNaN"), dec("Infinity"), dec("1e400"), np.float32(51.1), np.float32(300), np.float16(300), np.longdouble(300)]
    for col in ("volume", "close"):                    # ô không phải int, float hay số nguyên của numpy: đổi về float64 có thể lệch chữ số cuối, nên không ghi và có lỗi
        for cell in odd_kinds:
            seed("2026-12-10"); FEED["yahoo"]["S00"] = table(col, [300, cell]); r = ingest(at)
            assert r["new_rows"] == 1 and blocked(r, "S00", "2026-12-14", "không hợp lệ") == 1 == len(r["errors"]), f"{type(cell).__name__} {cell} ở {col} chỉ chặn dòng của nó: {r}"
        for cells, dtype in (([dec("300"), dec("301")], object), ([51.1, 52.0], "Float32"), ([np.longdouble(300)] * 2, "longdouble")):            # cả cột kiểu ấy: không dòng nào
            before = seed("2026-12-10"); FEED["yahoo"]["S00"] = table(col, cells, dtype); r = ingest(at)
            assert disk() == before and len(r["errors"]) == 1 and r["errors"][0]["ticker"] == "S00", f"cả cột {dtype} ở {col}: {r}"
        class Odd(int): __float__ = lambda self: None  # float() ném TypeError
        for cell in (np.timedelta64("NaT"), np.timedelta64(51, "ns"), np.timedelta64(1, "D"), Odd(51)):          # thời lượng nằm dưới np.integer: không phải số
            seed("2026-12-10"); FEED["yahoo"]["S00"] = bars({"2026-12-11": 61.0, "2026-12-14": 62.0})
            FEED["yahoo"]["S00"][col] = pd.Series([300, cell], dtype=object); r = ingest(at)
            assert r["new_rows"] == 1 and blocked(r, "S00", "2026-12-14", "không hợp lệ") == 1 == len(r["errors"]), f"{cell!r} ở {col} chỉ chặn dòng của nó: {r}"
            before = seed("2026-12-10"); FEED["yahoo"]["S00"] = two({"2026-12-11": 61.0}, {"2026-12-11": 61.0})
            FEED["yahoo"]["S00"][col] = pd.Series([cell, 51], dtype=object); r = ingest(at)         # không được coi là trùng y hệt với số 51
            assert disk() == before and blocked(r, "S00", "2026-12-11", "hai dòng khác nhau") == 1 == len(r["errors"]), f"{cell!r} và 51 ở {col}: {r}"
    for cells, text in (([None, float("nan")], None), ([np.timedelta64("NaT")] * 2, None), ([decimal.Decimal("NaN")] * 2, None), (["x", "y"], "khong co gia dong cua"), (["x", None], "khong co gia dong cua")):
        before = seed("2026-12-10"); FEED["yahoo"]["S00"] = bars({"2026-12-11": 61.0, "2026-12-14": 62.0})
        FEED["yahoo"]["S00"]["close"] = pd.Series(cells, dtype=object); r = ingest(at)         # cả cột không có số: trống thì như không có dòng, có chữ thì là lỗi
        assert disk() == before and [text in e["error"] for e in r["errors"]] == [True] * (text is not None), f"close {cells}: {r['errors']}"

NEW = "mã mới cần lệnh nạp riêng"

def c18(seeds=range(50)):                              # nguồn hỏng ngẫu nhiên nhiều đêm liền: năm tính chất luôn đúng
    T, days = pd.Timestamp, [d for d in pd.date_range("2026-12-01", "2026-12-18")]
    row = lambda t, d, v: {"date": d, "ticker": t, "open": 50.0, "high": 50.0, "low": 50.0, "close": 50.0 + (v > 0), "volume": float(v)}
    junk = [None, pd.NA, float("nan"), float("inf"), -1, True, "x", "7", [1]]
    for sd in seeds:
        rnd = random.Random(sd); seed("2026-12-01")
        off = {d for d in days[1:] if d.weekday() < 5 and rnd.random() < 0.15}
        calendar({str(d.date()): (0, "hose-gia") for d in off})
        ses = [d for d in days if d.weekday() < 5 and d not in off]
        truth = {(t, d): 0 if t != "S00" and rnd.random() < 0.15 else rnd.randint(1, 9) for t in TICKERS for d in days}
        born = rnd.choice(ses) if sd % 2 else ses[0]   # hạt lẻ: S02 chưa có dòng nào trong kho (trừ khi born là phiên đầu): không bao giờ tự nạp
        store = pd.DataFrame([row(t, ses[0], 5) for t in TICKERS if t != "S02" or born == ses[0]]).assign(
            observed_at=T("2026-12-01"), source="yahoo")[data.COLS]
        mark = {t: ses[0] for t in store["ticker"]}
        for night in ses[1:] + [ses[-1]]:
            last, clean, tables, dirty, src = store.groupby("ticker")["date"].max(), night == ses[-1], [], set(), {}
            for t in TICKERS:
                rows = []
                for d in [d for d in days if last.get(t, born - pd.Timedelta(days=1)) < d <= night]:
                    x, v, n = rnd.random(), truth[t, d], len(rows)
                    if d not in ses:
                        rows += [row(t, d, 0)] * (x < 0.3)
                    elif clean or x < 0.55:
                        rows.append(row(t, d, v))
                    elif x < 0.7 or (x < 0.8 and d == night):
                        rows.append(row(t, d, 0))
                    elif x < 0.8:
                        rows += [row(t, d, v), row(t, d, v)]
                    elif x < 0.86:
                        rows += rnd.sample([row(t, d, 0), row(t, d, v + 1)], 2); dirty.add((t, d))
                    elif x < 0.9:                      # trùng ngày, một dòng thiếu giá đóng cửa
                        rows += rnd.sample([{**row(t, d, 0), "close": None}, row(t, d, v + 1)], 2); dirty.add((t, d))
                    elif x < 0.96:
                        rows.append({**row(t, d, v + 1), rnd.choice(["open", "high", "low", "close", "volume"]): rnd.choice(junk)}); dirty.add((t, d))
                    if len(rows) > n:
                        src[t, d] = rows[n:]
                q = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"])
                try: q = data._norm(q.convert_dtypes(convert_integer=False) if rnd.random() < 0.5 else q, t)
                except RuntimeError: q = None          # cả bảng không có giá đóng cửa là số: ingest ghi lỗi của riêng mã
                if q is None:
                    src = {k: g for k, g in src.items() if k[0] != t}
                else:
                    tables.append(q)
            if not tables:
                continue
            new = pd.concat(tables, ignore_index=True).assign(observed_at=night + pd.Timedelta(hours=26), source="yahoo")
            out, errs = data._accept_sessions(new, store); after = data.append_rows(store, out)
            tag, keys = f"hạt {sd}, đêm {night.date()}", list(zip(out["ticker"], out["date"]))
            fresh = set(new["ticker"]) - set(last.index)                   # mã mới: không ghi dòng nào, đúng một lỗi, không vào các tính chất dưới
            assert not fresh & set(out["ticker"]) and [e["ticker"] for e in errs if NEW in e["error"]] == sorted(fresh), f"{tag}: {errs}"
            src = {k: g for k, g in src.items() if k[0] not in fresh}
            assert len(set(keys)) == len(keys) and not set(keys) & dirty, f"{tag}: khóa trùng hay dòng hỏng đi tiếp"
            assert out[["open", "high", "low", "close", "volume"]].dtypes.map(lambda x: x.kind in "if").all(), f"{tag}: {out.dtypes}"
            pos = after[after["volume"] > 0]
            for t in mark:
                have = [d for d in sorted(after.loc[after["ticker"] == t, "date"]) if d > mark[t]]
                assert not have or have == [d for d in ses if mark[t] < d <= have[-1]], f"{tag}: {t} không nối liền {have}"
                got = [k[1] for k in src if k[0] == t]
                due = [d for d in ses if last[t] < d <= max(got, default=days[0])]
                if due and all((t, d) in src and (t, d) not in dirty and all(g["volume"] > 0 for g in src[t, d]) for d in due):
                    assert (t, due[-1]) in keys, f"{tag}: {t} đủ phiên, đủ giao dịch mà không được ghi hết"
            for t, d in keys:
                if any(g["volume"] == 0 for g in src[t, d]):
                    assert (pos["date"] == d).any(), f"{tag}: {t} {d.date()} khối lượng 0, kho không có giao dịch ngày đó"
                    assert any(k[0] == t and k[1] > d and k not in dirty and g[0]["volume"] > 0 for k, g in src.items()), f"{tag}: {t} chưa giao dịch lại"
            for t, d in set(src) - set(keys):
                assert any((e["ticker"] == "*" or t in e["ticker"].split(",")) and
                           e["error"][:10] <= str(d.date()) <= (e["error"].split("tới ")[-1][:10] if "tới " in e["error"] else e["error"][:10])
                           for e in errs), f"{tag}: {t} {d.date()} bị chặn mà lỗi không nêu: {errs}"
            store = after
        for t in TICKERS:                              # đêm cuối nguồn trả đúng hết: mọi mã tới phiên giao dịch cuối của nó
            want = max((d for d in ses if t in mark and (d == mark[t] or truth[t, d] > 0)), default=None)
            got = store.loc[store["ticker"] == t, "date"].max()
            assert got == want or (want is None and pd.isna(got)), f"hạt {sd}: nguồn đã trả đúng mà {t} dừng ở {got}, đáng lẽ {want}"

def c19():                                             # dữ liệu hỏng của một mã: mã đó chờ và báo lỗi, mã khác vẫn được ghi
    at, inf, px = "2026-12-15 02:39:29", float("inf"), {"2026-12-11": 61.0, "2026-12-14": 64.0}
    rest, one = [x for x in lines(at, *px.items()) if ",S00," not in x], bars({"2026-12-11": 61.0})
    def broken(col, value):
        q = bars(px); q[col] = pd.Series([value, q[col][1]], dtype=object)
        return q
    cases = [(f"{c}={str(v)[:9]}", broken(c, v), "2026-12-11") for c, v in (
        ("volume", None), ("volume", "x"), ("volume", "100"), ("volume", -1), ("volume", inf), ("volume", True), ("volume", 10 ** 400),
        ("volume", [1]), ("close", 0), ("close", inf), ("close", "x"), ("close", None), ("close", 61 + 0j), ("open", -5), ("open", pd.NA),
        ("low", float("nan")), ("high", None))]
    cases += [("volume Int64 có NA", bars(px).assign(volume=pd.array([pd.NA, 110], dtype="Int64")), "2026-12-11"),
              ("open Float64 có NA", bars(px).assign(open=pd.array([pd.NA, 51], dtype="Float64")), "2026-12-11"),
              ("volume toàn None", bars(px).assign(volume=None), "2026-12-11"), ("volume toàn bool", bars(px).assign(volume=True), "2026-12-11"),
              ("close toàn chữ", bars(px).assign(close="x"), "gia dong cua"),
              ("không có ngày", one.drop(columns="date"), "1/1 dòng không đọc được ngày"),       # chỉ mục 0 từng thành 1970-01-01
              ("ngày dạng số nguyên", one.assign(date=20261211), "1/1 dòng không đọc được ngày"), ("ngày 1677", one.assign(date=pd.Timestamp("1677-09-22")), "1677-09-22"),
              ("ngày trống", bars(px).assign(date=[pd.NaT, pd.Timestamp("2026-12-14")]), "1/2 dòng không đọc được ngày")]
    for name, q, day in cases:
        before = seed("2026-12-10"); feed(px); FEED["yahoo"]["S00"] = q
        r = ingest(at)
        assert added(before) == rest and r["new_rows"] == len(rest) and r["tickers_no_new_data"] == ["S00"], f"{name}: {added(before)}, {r}"
        assert blocked(r, "S00", day) == 1 and {e["ticker"] for e in r["errors"]} == {"S00"}, f"{name}: lỗi {r['errors']}"
        mid = disk(); feed(px); r = ingest(at)         # nguồn trả đúng: mã đó được ghi đủ
        assert len(added(mid)) == 2 and r["errors"] == [], f"{name}: {added(mid)}, {r['errors']}"
        before = seed("2026-12-10"); feed({"2026-12-11": stop()}); FEED["yahoo"]["S00"] = q
        ingest(at)                                     # dòng hỏng không làm bằng chứng cho dòng khối lượng 0 của mã khác
        assert disk() == before, f"{name}: {added(before)}"
        before = seed("2026-12-10", new=("S00",)); feed(px); FEED["yahoo"]["S00"] = q
        r = ingest(at)                                 # mã mới: không hỏi nguồn nên bảng hỏng không sinh lỗi thứ hai
        assert added(before) == rest and [(e["ticker"], NEW in e["error"]) for e in r["errors"]] == [("S00", True)], f"{name}, mã mới: {r['errors']}"

def c20():                                             # P1: dòng thiếu giá đóng cửa vẫn làm khóa trùng; cả bảng thiếu thì hỏi nguồn sau
    at, gap = "2026-12-15 02:39:29", lambda px, v: bars({"2026-12-11": (px, v)}).assign(close=None)
    for pair in ([gap(50.0, 0), bars({"2026-12-11": (54.0, 300)})], [bars({"2026-12-11": (54.0, 300)}), gap(50.0, 0)]):
        before = seed("2026-12-10"); feed({"2026-12-11": stop(), "2026-12-14": (55.0, 300)})
        FEED["yahoo"]["S00"] = pd.concat([x.astype({"close": object}) for x in pair], ignore_index=True)
        r = ingest(at)
        assert disk() == before, f"khóa trùng biến mất trước cổng: {added(before)}"
        assert blocked(r, "S00", "2026-12-11", "hai dòng khác nhau") == 1 == blocked(r, "S01,S02", "2026-12-11", "2026-12-14"), r["errors"]
    before = seed("2026-12-10"); feed({"2026-12-11": 61.0}); FEED["yahoo"]["S00"] = gap(50.0, 0); FEED["vnstock"]["S00"] = bars({"2026-12-11": 61.0})
    r = ingest(at)
    assert [x.rsplit(",", 1)[1] for x in added(before)] == ["vnstock", "yahoo", "yahoo"] and r["errors"] == [], f"kết quả {r}"

def dates(t): return [str(d.date()) for d in sorted(data.load_store().query("ticker == @t and source != 'seed'")["date"])]

def c21():                                             # C1: kho đang chạy không tự nạp mã chưa có dòng nào; kho rỗng thì nạp như cũ
    def refused(r, *ts):                               # mỗi mã đúng một lỗi, không hỏi nguồn nào, nằm trong danh sách không có dữ liệu mới
        assert [(e["ticker"], e["error"].startswith(e["ticker"] + ": " + NEW)) for e in r["errors"]] == [(t, True) for t in ts], r["errors"]
        assert all(r["tickers_no_new_data"].count(t) == 1 for t in ts) and not {c[1] for c in CALLS} & set(ts) and not set(ts) & set(r["last_date_by_ticker"]), f"{r}, {CALLS}"
    old = {"2016-01-04": 40.0, "2026-12-08": 58.0, "2026-12-11": stop(), "2026-12-14": 64.0}
    seed("2026-12-10", new=("S00",)); FEED["yahoo"]["S00"] = bars(old)          # phản ví dụ của bản chấm 8188024162: ba lượt, mã khác không bị kéo theo
    refused(ingest("2026-12-15 02:39:29"), "S00")
    px = {"2026-12-11": 61.0, "2026-12-14": 64.0, "2026-12-15": 65.0, "2026-12-16": 66.0}
    for at in ("2026-12-17 02:39:29", "2026-12-17 20:39:29"):
        feed(px); refused(ingest(at), "S00")
        assert dates("S00") == [] and dates("S01") == dates("S02") == list(px), f"{dates('S00')}, {dates('S01')}"
    before = seed("2026-12-10", new=("S00", "S01")); feed({"2026-12-11": stop(), "2026-12-14": 64.0}); FEED["yahoo"]["S00"] = bars({"2026-12-11": 61.0})
    r = ingest("2026-12-15 02:39:29")                  # mã mới có giao dịch 11/12 không làm chứng cho dòng khối lượng 0 của S02
    assert disk() == before and [e["ticker"] for e in r["errors"]] == ["S00", "S01", "S02"], r["errors"]
    new = pd.concat([bars({"2026-12-11": p}).assign(ticker=t) for t, p in (("S00", 61.0), ("S02", stop()))] + [bars({"2026-12-14": 64.0}).assign(ticker="S02")])
    out, errs = data._accept_sessions(new.assign(observed_at=pd.Timestamp("2026-12-15"), source="yahoo"), data.load_store())
    assert out.empty and [e["ticker"] for e in errs] == ["S00", "S02"] and NEW in errs[0]["error"], f"gọi thẳng cổng: {out}, {errs}"
    asked = []                                         # sự kiện quyền: hàm THẬT, yfinance giả; mã mới không được hỏi, không sinh lỗi thứ hai
    def ticker(sym): asked.append(sym); raise RuntimeError("timeout")
    with mock.patch.dict(sys.modules, yfinance=types.SimpleNamespace(Ticker=ticker)):
        errs = real_actions()
        assert asked == ["S02.VN"] and [e["ticker"] for e in errs] == ["S02"], f"{asked}, {errs}"
        shutil.rmtree(home / "data"); asked.clear(); real_actions()
        assert asked == ["S00.VN", "S01.VN", "S02.VN"], f"kho rỗng: hỏi mọi mã, được {asked}"
    seed("2026-12-10", new=("S00",))                   # mã cũ vắng lâu: nối từ phiên thiếu đầu tiên của chính nó
    data.save_store(bars({"2026-12-04": 50.0}).assign(ticker="S00", observed_at=pd.Timestamp("2026-12-05 02:00"), source="seed"))
    late = {f"2026-12-{d:02d}": 60.0 for d in (7, 8, 9, 10, 11)}
    feed({"2026-12-11": 60.0}); FEED["yahoo"]["S00"] = bars({k: v for k, v in late.items() if k != "2026-12-08"})
    r = ingest("2026-12-12 02:39:29")
    assert dates("S00") == ["2026-12-07"] and blocked(r, "S00", "2026-12-08", "2026-12-11") == 1, f"{dates('S00')}, {r['errors']}"
    FEED["yahoo"]["S00"] = bars(late); r = ingest("2026-12-12 20:39:29")
    assert dates("S00") == list(late) and r["errors"] == [], f"{dates('S00')}, {r['errors']}"
    seed("2026-12-10"); shutil.rmtree(home / "data"); (home / "data").mkdir(); calendar({}); feed({"2026-12-08": 58.0, "2026-12-09": stop(), "2026-12-10": 60.0})
    r = ingest("2026-12-11 02:39:29")                  # kho rỗng mà có lịch: nạp, và không vượt qua phiên bị chặn
    assert dates("S00") == ["2026-12-08"] and blocked(r, "*", "2026-12-09", "2026-12-10") == 1, f"{dates('S00')}, {r['errors']}"

class KindM(pd.api.extensions.ExtensionDtype):         # như cột ngày của Arrow: khai kind «M» mà không phải datetime64 của pandas
    name, type, kind, na_value = "gia[M]", object, "M", pd.NaT
    construct_array_type = classmethod(lambda cls: CellsM)

class CellsM(pd.api.extensions.ExtensionArray):
    dtype, nbytes = KindM(), 0
    def __init__(self, v): self.v = np.empty(len(v), dtype=object); self.v[:] = list(v)
    def __len__(self): return len(self.v)
    def __getitem__(self, i): return self.v[i] if isinstance(i, (int, np.integer)) else CellsM(self.v[i])
    def isna(self): return np.array([x is None or x != x for x in self.v], dtype=bool)
    def copy(self): return CellsM(self.v)
    def take(self, ix, allow_fill=False, fill_value=None): return CellsM([None if allow_fill and i < 0 else self.v[i] for i in ix])
    _from_sequence = classmethod(lambda cls, v, dtype=None, copy=False: cls(v))
    _concat_same_type = classmethod(lambda cls, parts: cls([x for p in parts for x in p.v]))

def c22():                                             # một ô ngày không đọc được: từ chối cả bảng của mã đó, không làm chứng, mã khác vẫn ghi
    at, sec, D, T = "2026-12-15 02:39:29", lambda *d: np.array(d, dtype="datetime64[s]"), "2026-12-11", pd.Timestamp
    two = lambda when, close=(61.0, 61.0), vol=(300, 300): pd.DataFrame({"date": when, "open": 61.0, "high": 61.0, "low": 61.0, "close": list(close), "volume": list(vol)})
    objs = lambda *v: pd.Series(v, dtype=object)
    unread = [("1677 kiểu giây", sec("1677-09-21", D)), ("2262 kiểu giây", sec("2262-04-12", D)), ("năm 9999 kiểu giây", sec("9999-12-31", D)),
              ("sát biên dưới kiểu ns", [T.min, T(D)]), ("datetime của Python", [datetime.datetime(1600, 1, 1), datetime.datetime(2026, 12, 11)])]
    unread += [(f"ô {v!r}", objs(v, D)) for v in ("1677-09-21", "x", "", None, "11/12/2026", "2026/12/11", "2026-12", "20261211", 20261211, 2026.0,
                                                  True, "2026-1-5", "2026-02-30", "2026-12-11x", "2026-12-10T17:00:00Z", "2026-12-11T00:00:00+07:00")]
    unread += [("lẫn múi giờ, chữ", objs(D, T("2026-12-10 17:00", tz="UTC"))), ("lẫn múi giờ, ngày giờ", objs(T("2026-12-10 17:00", tz="UTC"), T(D))),
               ("trống, ô kia có múi giờ", objs(pd.NaT, T(D, tz="Asia/Ho_Chi_Minh"))),
               ("np.datetime64 lẻ", objs(np.datetime64(D), D)), ("np.datetime64 lẻ đơn vị 2 ngày", objs(np.datetime64("2026-12-14", "2D"), D)),
               ("2262-04-11 23:59:59 kiểu giây", sec("2262-04-11T23:59:59", D))]
    edge = lambda unit, *d: [str(x)[:10] for x in data._days(pd.Series(np.array(d, dtype=f"datetime64[{unit}]")))]
    for unit in ("s", "ms", "us"):                     # miền đọc được: trọn các ngày 1677-09-22..2262-04-10, xét theo ngày
        got = edge(unit, "1677-09-21T23:59:59", "1677-09-22T00:00:00", "2262-04-10T23:59:59", "2262-04-11T00:00:00", "2262-04-11T23:59:59")
        assert got == ["NaT", "1677-09-22", "2262-04-10", "NaT", "NaT"], f"{unit}: {got}"
    assert edge("ns", T.min.asm8, T.max.asm8, "2262-04-10T23:59:59") == ["NaT", "NaT", "2262-04-10"]
    for empty in (False, True):                        # mã đã có dòng trong kho, rồi kho rỗng
        def start(px=61.0):
            before = seed("2026-12-10")
            if empty: shutil.rmtree(home / "data"); (home / "data").mkdir(); calendar({}); before = {}
            feed({D: px, "2026-12-14": 64.0}); return before
        for name, when in unread:
            for flip in (1, -1):                       # ô hỏng đứng trước, rồi đứng sau
                for close in ((61.0, 61.0), (None, 61.0)[::flip], (None, None)):
                    start(); FEED["yahoo"]["S00"] = two(when, close[::flip]).iloc[::flip]
                    r = ingest(at); tag = f"{name}, {'kho rỗng' if empty else 'mã cũ'}, close {close}, chiều {flip}"
                    assert [dates(t) for t in TICKERS] == [[], [D, "2026-12-14"], [D, "2026-12-14"]], f"{tag}: {[dates(t) for t in TICKERS]}"
                    n = 1 if not name.startswith("lẫn") else None
                    assert blocked(r, "S00", f"{n}/2 dòng" if n else "/2 dòng", "không đọc được ngày") == 1 == len(r["errors"]), f"{tag}: {r['errors']}"
                    assert [e["source"] for e in r["errors"]] == ["yahoo"] and [c[0] for c in CALLS if c[1] == "S00"] == ["yahoo", "vnstock"], f"{tag}: {CALLS}"
                    assert r["tickers_no_new_data"] == ["S00"], f"{tag}: {r}"
            before = start(stop()); FEED["yahoo"]["S00"] = two(when)            # dòng tốt của bảng bị từ chối không làm chứng cho 11/12 của mã khác
            for t in ("S01", "S02"): FEED["yahoo"][t] = bars({D: stop(), "2026-12-14": stop()})
            try: ingest(at)
            except RuntimeError: assert empty, name
            assert disk() == before, f"{name}: bảng bị từ chối vẫn làm chứng"
            start(); FEED["yahoo"]["S00"] = two(when); FEED["vnstock"]["S00"] = bars({D: 65.0, "2026-12-14": 66.0})
            r = ingest(at)                             # nguồn kế tiếp đọc được: ghi theo nguồn đó, lỗi của nguồn trước vẫn nêu
            assert dates("S00") == [D, "2026-12-14"] and r["rows_by_source"] == {"yahoo": 4, "vnstock": 2} and len(r["errors"]) == 1, f"{name}: {r}"
        # cùng phiên viết hai cách mà đều đọc được: trùng khóa. Khác số: chặn phiên đó và phiên sau, không hỏi nguồn dự phòng; giống hệt: một dòng
        for second in (D + "T00:00:00", D + " 15:00", T(D), datetime.date(2026, 12, 11)):
            for closes in ((54.0, 53.0), (54.0, None), (None, 53.0), (54.0, 54.0)):
                for flip in (1, -1):
                    start(); FEED["yahoo"]["S00"] = pd.concat([two(objs(D, second), closes).iloc[::flip], bars({"2026-12-14": 64.0})])
                    FEED["vnstock"]["S00"] = bars({D: 65.0, "2026-12-14": 66.0}); r = ingest(at); same = closes[0] == closes[1]
                    tag = f"{second!r}, close {closes}, chiều {flip}, kho rỗng {empty}"
                    assert dates("S00") == ([D, "2026-12-14"] if same else []) and [c[0] for c in CALLS if c[1] == "S00"] == ["yahoo"], f"{tag}: {dates('S00')}, {CALLS}"
                    assert r["new_rows"] == (6 if same else 4), f"{tag}: {r}"
                    assert r["errors"] == [] if same else blocked(r, "S00", D, "hai dòng khác nhau", "tới 2026-12-14") == 1 == len(r["errors"]), f"{tag}: {r['errors']}"
        # phản ví dụ L2 của bản chấm 8192989949: thêm ô không đọc được, và dòng đó không làm chứng cho mã khác; cả hai thứ tự
        for second in (D + "T00:00:00", D + " 15:00", T(D), datetime.date(2026, 12, 11), T(D, tz="Asia/Ho_Chi_Minh"), D + "T00:00:00+07:00", "11/12/2026",
                       np.datetime64(D), np.datetime64(D, "2D")):               # np.datetime64 lẻ: đơn vị 2 ngày từng đọc 29/12/2026 thành 01/07/1998
            for closes in ((54.0, 53.0), (54.0, None), (None, 53.0)):
                for flip in (1, -1):
                    before = start(); FEED["yahoo"]["S00"] = two(objs(D, second), closes, (300, 400)).iloc[::flip]
                    for t in ("S01", "S02"): FEED["yahoo"][t] = bars({D: stop(), "2026-12-14": 64.0})
                    try: r = ingest(at)
                    except RuntimeError: r = None
                    tag = f"{second!r}, close {closes}, chiều {flip}, kho rỗng {empty}"
                    assert dates("S00") == [] and D not in dates("S01") + dates("S02"), f"{tag}: {[dates(t) for t in TICKERS]}"
                    assert empty or disk() == before and blocked(r, "S00") == 1, f"{tag}: {r}"
        # ngày nằm trong chỉ mục (C2 của bản chấm vòng 1): xét đúng ô gốc, trước khi reset_index tự suy lại kiểu
        def indexed(q, name="Date", deep=None):
            ix = pd.Index(list(q.pop("date")), dtype=object, name=name)
            q.index = ix if deep is None else pd.MultiIndex.from_arrays([ix, ["S00"] * len(q)][::deep], names=[name, "Ticker"][::deep]); return q
        odd = np.datetime64("2083-11-20", "2D")        # pandas tự suy thành 11/12/2026
        for when in ((np.datetime64(D, "2D"), T(D)), (T(D), np.datetime64(D, "2D")), (odd, "2026-12-14"), (20261211, D), ("11/12/2026", D), (None, D)):
            for shape in ({}, {"name": None}, {"name": "time"}, {"deep": 1}, {"deep": -1}):
                before = start(); FEED["yahoo"]["S00"] = indexed(two(objs(*when), (53.0, 54.0), (200, 300)), **shape)
                for t in ("S01", "S02"): FEED["yahoo"][t] = bars({D: stop(), "2026-12-14": 64.0})
                try: r = ingest(at)
                except RuntimeError: r = None
                tag = f"chỉ mục {when!r}, {shape}, kho rỗng {empty}"
                assert dates("S00") == [] and D not in dates("S01") + dates("S02"), f"{tag}: {[dates(t) for t in TICKERS]}"
                assert empty or disk() == before and blocked(r, "S00", "không đọc được ngày") == 1, f"{tag}: {r}"
        for when in ((D, "2026-12-14"), (T(D), T("2026-12-14")), (datetime.date(2026, 12, 11), D.replace("11", "14") + " 15:00")):
            for shape in ({}, {"name": None}, {"name": "time"}, {"deep": 1}, {"deep": -1}):
                start(); FEED["yahoo"]["S00"] = indexed(two(objs(*when)), **shape); r = ingest(at)
                assert dates("S00") == [D, "2026-12-14"] and r["errors"] == [], f"chỉ mục {when!r}, {shape}: {dates('S00')}, {r['errors']}"
        class Unnamed(datetime.tzinfo):                # múi giờ tự đặt tên "None": không được coi là ô không có múi giờ
            utcoffset = dst = lambda self, d: datetime.timedelta(0)
            __str__ = lambda self: "None"
        clock = lambda tz, *d: [datetime.datetime(2026, 12, x, tzinfo=tz) for x in d]
        for cells, ok in ((clock(None, 11) + clock(Unnamed(), 14), 0), (clock(Unnamed(), 11) + clock(None, 14), 0), (clock(Unnamed(), 11, 14), 1), (clock(None, 11, 14), 1)):
            for shape in (None, {}, {"name": None}):
                start(); q = two(objs(*cells)); FEED["yahoo"]["S00"] = q if shape is None else indexed(q, **shape); r = ingest(at); tag = f"múi giờ tên None {cells!r}, {shape}"
                assert dates("S00") == ([D, "2026-12-14"] if ok else []) and blocked(r, "S00", "2/2 dòng không đọc được ngày") == 1 - ok == len(r["errors"]), f"{tag}: {dates('S00')}, {r['errors']}"
        VN, table = "Asia/Ho_Chi_Minh", lambda cells: pd.DataFrame({"date": objs(*cells), "open": 61.0, "high": 61.0, "low": 61.0, "close": 61.0, "volume": 300})
        utc, vn = (lambda x: T(x, tz="UTC")), (lambda x: T(x, tz=VN))
        # hai ô cùng thời điểm, khác ngày ghi trên ô; bộ nhớ đệm của to_datetime (từ 51 ô) từng gộp chúng (B2 của bản chấm vòng 2)
        for lot, ok in (([utc("2262-04-10 17:00"), vn("2262-04-11"), utc(D)], 0), ([utc("2026-12-10 17:00"), vn(D), utc("2026-12-14")], 0), ([vn(D), vn("2262-04-11"), vn("2026-12-14")], 0),
                        ([vn(D), T(D, tz=zoneinfo.ZoneInfo(VN)), vn("2026-12-14")], 1), ([T(D), datetime.date(2026, 12, 11), D, "2026-12-14 15:00"], 1)):
            for n in (3, 50, 51, 52):
                for as_index in (False, True):
                    start(); cells = lot[:1] * (n - len(lot) + 1) + lot[1:]; q = table(cells)
                    FEED["yahoo"]["S00"] = q.drop(columns="date").set_axis(pd.Index(cells, dtype=object, name="Date")) if as_index else q
                    r = ingest(at); tag = f"{lot!r}, {n} dòng, chỉ mục {as_index}"
                    assert dates("S00") == ([D, "2026-12-14"] if ok else []) and blocked(r, "S00", "không đọc được ngày") == 1 - ok == len(r["errors"]), f"{tag}: {dates('S00')}, {r['errors']}"
        s = np.str_
        for cells, ok in (([s(D), s("2026-12-14")], 1), ([s(D), "2026-12-14 07:00:00"], 1), ([s(D), T("2026-12-14")], 1), ([s("11/12/2026"), s("2026-12-14")], 0)):
            for as_index in (False, True):             # chữ của numpy đọc như chữ thường
                start(); q = two(pd.Series(cells, dtype=object))
                FEED["yahoo"]["S00"] = q.drop(columns="date").set_axis(pd.Index(cells, dtype=object, name="Date")) if as_index else q
                r = ingest(at); tag = f"np.str_ {cells!r}, chỉ mục {as_index}"
                assert dates("S00") == ([D, "2026-12-14"] if ok else []) and len(r["errors"]) == 1 - ok, f"{tag}: {dates('S00')}, {r['errors']}"
        vn = lambda *d: [T(x, tz="Asia/Ho_Chi_Minh") for x in d]
        for cells, ok in ((vn(D, "2026-12-14"), 1), ([T(D), T("2026-12-14")], 1), ([datetime.date(2026, 12, 11), datetime.date(2026, 12, 14)], 1), ([None, T("2026-12-14")], 0)):
            for as_index in (False, True):             # kiểu mở rộng khai kind «M»: xét từng ô, không lùi ngày, không từ chối cột đọc được
                start(); q = two(pd.Series(CellsM(cells)))
                FEED["yahoo"]["S00"] = q.drop(columns="date").set_axis(pd.Index(CellsM(cells), name="Date")) if as_index else q
                r = ingest(at); tag = f"kind M {cells!r}, chỉ mục {as_index}"
                assert dates("S00") == ([D, "2026-12-14"] if ok else []) and len(r["errors"]) == 1 - ok, f"{tag}: {dates('S00')}, {r['errors']}"
        for ix in (pd.DatetimeIndex([D, "2026-12-14"], name="Date"), pd.DatetimeIndex([D, "2026-12-14"], tz="Asia/Ho_Chi_Minh"), pd.DatetimeIndex([D, "2026-12-14"]).as_unit("s")):
            start(); FEED["yahoo"]["S00"] = two([D, D]).drop(columns="date").set_axis(ix); r = ingest(at)
            assert dates("S00") == [D, "2026-12-14"] and r["errors"] == [], f"{ix!r}: {dates('S00')}, {r['errors']}"
        for v in (D, D + "T00:00:00", D + " 15:00", D + "T09", D + "T14:45:00.123456", T(D), T(D + " 15:00"), datetime.date(2026, 12, 11), datetime.datetime(2026, 12, 11, 15),
                  T(D, tz="Asia/Ho_Chi_Minh")):               # đọc được: ghi đúng ngày, kho giữ kiểu ns
            start(); FEED["yahoo"]["S00"] = two(objs(v, "2026-12-14" if getattr(v, "tzinfo", None) is None else T("2026-12-14", tz="Asia/Ho_Chi_Minh")))
            r = ingest(at)
            assert dates("S00") == [D, "2026-12-14"] and r["errors"] == [], f"{v!r}: {dates('S00')}, {r['errors']}"
            assert data.load_store()["date"].dtype == "datetime64[ns]", repr(v)
    seed("2026-12-10"); shutil.rmtree(home / "data"); feed({D: 61.0}); FEED["yahoo"]["S00"] = two(objs("x", D))
    ingest("2026-12-12 02:39:29"); feed({"2026-12-14": 64.0}); r = ingest(at)
    assert dates("S00") == [] and blocked(r, "S00", NEW) == 1 == len(r["errors"]), f"giới hạn đã công bố: mã bị từ chối khi kho rỗng thành mã mới: {r['errors']}"
    many = [f"X{i:02d}" for i in range(30)]            # kho rỗng, không ghi được dòng nào: dừng và nêu đủ mọi lỗi, không cắt danh sách
    seed("2026-12-10"); shutil.rmtree(home / "data"); FEED["yahoo"].update({t: two(objs("x", D)) for t in many})
    with mock.patch.dict(data.CFG["data"], ingest_extra=many):
        try: ingest(at); told = ""
        except RuntimeError as e: told = str(e)
    assert disk() == {} and [t for t in many if f"'ticker': '{t}'" not in told] == [], f"lỗi bị cắt: {told[-300:]}"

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
                     ("9 một mã ngừng giao dịch: chờ tới khi giao dịch lại rồi ghi đủ; mã bị nguồn bỏ dòng thì riêng mã đó chờ", c9),
                     ("10 ngày nghỉ có thông báo không làm kho đứng; lịch hỏng thì dừng", c10),
                     ("11 kho rỗng: chặn ngày giữ chỗ, không đòi nối liền", c11),
                     ("12 ngày CHUA_CO_THONG_BAO mà thiếu: dừng, lỗi đòi cập nhật lịch; sửa lịch thì đi tiếp", c12),
                     ("13 lịch thật 29/12/2026–04/01/2027: không mất phiên nào, không quên giao dịch từng bị chặn", c13),
                     ("14 dòng bị chặn hay dòng khối lượng 0 không làm bằng chứng giao dịch cho mã khác", c14),
                     ("15 nguồn cập nhật dở dang (như 23/11/2026): chỉ ghi mã có số thật, lượt sau ghi nốt", c15),
                     ("16 dòng ngày nghỉ của mã này không chặn phiên của mã khác", c16),
                     ("17 hai dòng khác nhau cho cùng (ngày, mã): không ghi, không làm bằng chứng", c17),
                     ("18 nguồn hỏng ngẫu nhiên nhiều đêm: năm tính chất của hai cổng", c18),
                     ("19 dữ liệu hỏng của một mã: mã đó chờ và báo lỗi, mã khác vẫn được ghi", c19),
                     ("20 dòng thiếu giá đóng cửa vẫn làm khóa trùng; cả bảng thiếu thì hỏi nguồn dự phòng", c20),
                     ("21 mã chưa có dòng nào trong kho đang chạy: không hỏi nguồn, không làm chứng, một lỗi; kho rỗng nạp như cũ", c21),
                     ("22 một ô ngày không đọc được: từ chối cả bảng của mã đó, không làm chứng, vẫn hỏi nguồn dự phòng, mã khác vẫn ghi", c22)):
        try:
            fn(); print(f"OK {name}")
        except AssertionError as e:
            failed.append(name.split()[0]); print(f"FAIL {name} — {e}")
        except Exception as e:
            failed.append(name.split()[0]); print(f"FAIL {name} — {type(e).__name__}: {e}")
finally:
    shutil.rmtree(home, ignore_errors=True)
assert not failed, f"biên tiếp nhận giá theo ngày đã qua: không đạt ca {failed}"
