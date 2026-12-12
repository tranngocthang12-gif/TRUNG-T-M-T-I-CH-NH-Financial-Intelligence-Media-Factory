"""Biên tiếp nhận giá theo NGÀY ĐÃ QUA (#148/7644960737, bảo trì Q05): data.ingest THẬT chỉ ghi dòng của ngày lịch VN
(UTC+7) đã qua tính theo đồng hồ của lô; dòng của hôm nay (phiên chưa xong) và của ngày tương lai bị bỏ trước khi ghi.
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
    px = list(px_by_day.values())
    return pd.DataFrame({"date": pd.to_datetime(list(px_by_day)), "open": px, "high": px, "low": px, "close": px, "volume": 1e5})

def feed(px_by_day, name="yahoo"):
    FEED[name].update({t: bars(px_by_day) for t in TICKERS})

def disk():                                            # byte thật của mọi tệp dưới gốc tạm, trừ config
    return {p.relative_to(home).as_posix(): p.read_bytes() for p in sorted(home.rglob("*"))
            if p.is_file() and p.name != "config.yaml"}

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

failed = []
try:
    for name, fn in (("1 lô 02:39:29Z 12/12: nhận 11/12, bỏ 12/12 và ngày tương lai", c1),
                     ("2 lô 04:08:56Z 10/12, end 09/12, nguồn trả cả 10/12: chỉ nhận 09/12, byte cũ nguyên", c2),
                     ("3 lô 17:30Z 11/12 (00:30 giờ VN 12/12): nhận 11/12, bỏ 12/12; 16:59:59Z thì 11/12 còn là hôm nay", c3),
                     ("4 khóa cũ giữ giá 50 trước bản trùng giá 77; chỉ nối khóa còn thiếu, byte cũ là tiền tố", c4),
                     ("5 lô chỉ có hôm nay: không ghi, không lỗi, không kéo nguồn dự phòng; sang ngày VN mới thì nhận đúng một lần", c5)):
        try:
            fn(); print(f"OK {name}")
        except AssertionError as e:
            failed.append(name[:1]); print(f"FAIL {name} — {e}")
        except Exception as e:
            failed.append(name[:1]); print(f"FAIL {name} — {type(e).__name__}: {e}")
finally:
    shutil.rmtree(home, ignore_errors=True)
assert not failed, f"biên tiếp nhận giá theo ngày đã qua: không đạt ca {failed}"
