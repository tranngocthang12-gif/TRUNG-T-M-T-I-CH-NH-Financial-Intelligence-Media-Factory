"""Lỗi nguồn dữ liệu (từng mã, từng nguồn) phải vào báo cáo chu kỳ và state/ENGINE_STATE.json, không chỉ in ra log.
Nguồn mạng được thay bằng hàm giả. Chạy trong thư mục tạm. Chạy: python -m tests.test_ingest_errors"""
import os, sys, json, shutil, pathlib, yaml
home = pathlib.Path("/tmp/ttc_ingest_test")
if home.exists(): shutil.rmtree(home)
home.mkdir(parents=True)
repo = pathlib.Path(__file__).resolve().parents[1]
cfg = yaml.safe_load((repo / "config.yaml").read_text(encoding="utf-8"))
cfg["universe"] = [f"S{i:02d}" for i in range(30)]
cfg["data"]["ingest_extra"] = []                       # E2b: rổ giả S00–S29, không tải thêm mã ngoài rổ (fixture)
cfg["data"]["sources"] = ["vnstock", "yahoo"]          # thử cả chuỗi dự phòng
(home / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
os.environ["TTC_HOME"] = str(home)
import pandas as pd
from engine.synthetic import make_store
from engine import data, run_cycle, facts
facts.ingest_news = lambda as_of: {"new_items": 0, "errors": ["https://rss.gia-lap: HTTP 403"]}   # không gọi mạng thật

dates = make_store(n_days=700)
store = data.load_store()
nxt = dates[-1] + pd.offsets.BDay(1)

def fake_vnstock(t, s, e): raise ModuleNotFoundError("No module named 'vnstock'")
def fake_yahoo(t, s, e):
    if t in ("S03", "S07"): raise RuntimeError(f"HTTP 404 {t}.VN not found")
    last = store[store.ticker == t].close.iloc[-1]
    return pd.DataFrame({"date": [nxt], "open": last, "high": last, "low": last, "close": last, "volume": 1e5})
data.FETCHERS.update(vnstock=fake_vnstock, yahoo=fake_yahoo)
data.fetch_yahoo_actions = lambda: [{"ticker": "S05", "source": "yahoo_actions", "error": "timeout"}]

ing = data.ingest(end=nxt.date())
errs = {(e["ticker"], e["source"]) for e in ing["errors"]}
assert len([e for e in ing["errors"] if e["source"] == "vnstock"]) == 30          # KHÔNG bị cắt còn 20 như trước
assert ("S03", "yahoo") in errs and ("S07", "yahoo") in errs and ("S05", "yahoo_actions") in errs
assert ing["rows_by_source"] == {"yahoo": 28} and set(ing["tickers_no_new_data"]) == {"S03", "S07"}
print(f"OK 1: ingest ghi đủ {len(ing['errors'])} lỗi theo từng mã/nguồn; 28 mã lấy từ yahoo, 2 mã không có dữ liệu mới")

# Chạy vòng học qua main() đúng như GitHub Actions
data.ingest = lambda end=None: ing
sys.argv = ["run_cycle", "--source", "live", "--trials", "0", "--no-llm"]
run_cycle.main()
st = json.loads((home / "state/ENGINE_STATE.json").read_text(encoding="utf-8"))
assert len(st["data_ingest"]["errors"]) == len(ing["errors"])
rep = (home / f"reports/cycle_{nxt.date()}.md").read_text(encoding="utf-8")
assert "## Nguồn dữ liệu" in rep and "| S03 | yahoo | HTTP 404 S03.VN not found |" in rep and "| S05 | yahoo_actions | timeout |" in rep
assert "https://rss.gia-lap: HTTP 403" in rep and st["news_errors"] == ["https://rss.gia-lap: HTTP 403"]
print("OK 2: lỗi nguồn có trong báo cáo chu kỳ và state/ENGINE_STATE.json")

# Ngày đã xử lý → không chạy vòng học nhưng VẪN lưu nhật ký tải
ing2 = {**ing, "errors": [{"ticker": "S09", "source": "yahoo", "error": "rate limited"}]}
data.ingest = lambda end=None: ing2
run_cycle.main()
st = json.loads((home / "state/ENGINE_STATE.json").read_text(encoding="utf-8"))
assert st["data_ingest"]["errors"][0]["error"] == "rate limited" and st["as_of"] == str(nxt.date())
print("OK 3: ngày đã xử lý (bỏ qua vòng học) vẫn lưu lỗi nguồn vào ENGINE_STATE")

# ======================================================================================================================
# Biên tiếp nhận RSS (#148/7622806371, nghĩa vụ M01–M09): ingest_news THẬT với RSS bịa, gốc tạm `home`, đồng hồ cố định,
# không mạng. Dữ liệu thử ghép từ khóa nhãn của chính máy kiểm L-03 với chữ số 0 lúc chạy; không dòng nào của tệp này
# khớp máy kiểm. Dòng 17 đã thay facts.ingest_news bằng hàm giả cho ba kiểm cũ ở trên: nạp lại mô-đun để lấy hàm thật.
import contextlib, hashlib, importlib, io, tempfile, types, unicodedata, xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from engine import report
from tools import laws_checks
facts = importlib.reload(facts)
PII, nfc = laws_checks.PII_RE, laws_checks.nfc
FEEDS = [f"https://synthetic.invalid/feed-{x}.rss" for x in "abc"]
facts.CFG["news"]["feeds"] = FEEDS
CLOCK = pd.Timestamp("2026-01-02T03:04:05", tz="UTC")
facts.pd = types.SimpleNamespace(Timestamp=types.SimpleNamespace(now=lambda tz=None: CLOCK))     # đồng hồ cố định
PUB, PUB_ISO = "Fri, 02 Jan 2026 01:00:00 +0000", "2026-01-02T01:00:00+00:00"
NEWS, FEED = home / facts.NEWS, {}
KEYS = ["id", "source", "link", "title", "summary", "published_at", "retrieved_at", "status"]
L03, CUT = "NEWS_ROW_REJECTED_L03 count=", "NEWS_ROW_REJECTED_JSONL_BOUNDARY count="
LBL_A, LBL_B, LBL_C = "so tai khoan", "CCCD", "STK"          # từ khóa nhãn theo mẫu của máy kiểm, dạng không dấu
LBL_NFD = unicodedata.normalize("NFD", "số tài khoản")        # dạng tổ hợp: chỉ khớp máy kiểm sau khi chuẩn hóa NFC
Z7, Z10, Z12 = "000.000", "0" * 10, "0" * 12
SEPS = [chr(0x2028), chr(0x2029), chr(0x85)]                 # ký tự ngắt dòng Unicode mà str.splitlines tách

class _Resp:
    def __init__(self, body): self.body = body
    def read(self): return self.body

def _urlopen(req, timeout=None):
    body = FEED[req.full_url]
    if isinstance(body, Exception): raise body
    return _Resp(body)
facts.urllib.request.urlopen = _urlopen                      # điểm gọi mạng duy nhất của ingest_news

def item(tag, title=None, desc=None, link=None):
    return {"title": f"SYNTH tieu de {tag}" if title is None else title,
            "desc": f"SYNTH noi dung {tag}" if desc is None else desc, "link": link or f"https://synthetic.invalid/tin/{tag}"}

def neutral(prefix, n): return [item(f"{prefix}{k:02d}") for k in range(n)]

def rss(items):
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>' + "".join(
        f"<item><title>{escape(i['title'])}</title><link>{escape(i['link'])}</link><description>{escape(i['desc'])}"
        f"</description><pubDate>{PUB}</pubDate></item>" for i in items) + "</channel></rss>").encode("utf-8")

def nid(i): return "N-" + hashlib.sha1(i["link"].encode()).hexdigest()[:12]

def line(url, i):                                            # dòng hợp đồng cũ ghi cho một mục: khóa, thứ tự, id, RAW
    return json.dumps({"id": nid(i), "source": url, "link": i["link"], "title": facts._clean(i["title"]),
                       "summary": facts._clean(i["desc"])[:600], "published_at": PUB_ISO, "retrieved_at": CLOCK.isoformat(),
                       "status": "RAW"}, ensure_ascii=False)

def ingest(*feeds):                                          # một lượt ingest_news thật; không được in gì ra log
    FEED.clear()
    FEED.update(zip(FEEDS, [f if isinstance(f, (Exception, bytes)) else rss(f) for f in feeds] + [rss([])] * 3))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        r = facts.ingest_news("2026-01-02")
    assert buf.getvalue() == "", "ingest_news in ra log"
    return r

def stored(): return NEWS.read_text(encoding="utf-8") if NEWS.exists() else ""

def leaks(r, *items):                                        # số mục bị loại còn dấu vết trong tệp hoặc trong kết quả trả về
    hay = stored() + json.dumps(r, ensure_ascii=False)
    return sum(any(s in hay for s in (nid(i), i["link"], i["title"], i["desc"][:40])) for i in items)

def scan(text):                                              # máy kiểm L-03 nguyên trạng trên gốc tạm chỉ có tệp tin
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / facts.NEWS
        p.parent.mkdir(parents=True); p.write_text(text, encoding="utf-8")
        return laws_checks.check_personal_data(d)

def family():                                                # họ 51 mục của chẩn đoán #148/7622320214: C1–C4 khớp, C5 bị cắt
    c1 = item("c-mot", desc=f"SYNTH {LBL_A} mo moi dat {Z7} SYNTH het")
    c2 = item("c-hai", desc=f"SYNTH {LBL_B} {Z12} SYNTH het")
    c3 = item("c-ba", desc=f"SYNTH khong co chu so; cau ket thuc bang nhan {LBL_A}")
    c4 = item("c-bon", title=f"SYNTH {LBL_C} {Z10}")
    c5 = item("c-nam", desc="SYNTH dem " + "x " * 320 + f"{LBL_B} {Z12}")
    feeds = (neutral("a", 20), neutral("b", 23) + [c1] + neutral("c", 2) + [c2], neutral("d", 1) + [c3, c4, c5])
    return feeds, [c1, c2, c3, c4], c5

def m01():
    old = item("da-co")
    NEWS.parent.mkdir(parents=True, exist_ok=True); NEWS.write_text(line(FEEDS[0], old) + "\n", encoding="utf-8")
    a = item("an-toan", title="  SYNTH <b>dam</b> tieu de  ", desc="SYNTH <i>nghieng</i> noi dung " + "y" * 700)
    f1, f2 = [old, a] + neutral("m", 3), neutral("n", 2) + [item("trung-link", link=a["link"])]
    want = "".join(line(u, i) + "\n" for u, i in [(FEEDS[0], old)] + [(FEEDS[0], i) for i in f1[1:]] + [(FEEDS[1], i) for i in f2[:2]])
    r = ingest(f1, f2)
    assert r == {"new_items": 6, "errors": []}, f"kết quả {r}"
    assert stored() == want, "tệp khác byte hợp đồng cũ"
    rows = facts.load_news()
    assert all(list(x) == KEYS and x["status"] == "RAW" for x in rows) and [x["id"] for x in rows].count(nid(a)) == 1
    assert len(rows[1]["summary"]) == 600 and "<" not in rows[1]["title"] + rows[1]["summary"]
    assert ingest(f1, f2) == {"new_items": 0, "errors": []} and stored() == want, "lượt lặp phải không ghi thêm"

def m02():
    feeds, bad, c5 = family()
    keep = [(u, i) for u, f in zip(FEEDS, feeds) for i in f if i not in bad]
    r = ingest(*feeds)
    assert r == {"new_items": 47, "errors": [L03 + "4"]}, f"kết quả {r}"
    assert stored() == "".join(line(u, i) + "\n" for u, i in keep), "hàng được giữ khác byte/thứ tự kỳ vọng"
    rows = facts.load_news()
    assert [x["id"] for x in rows] == [nid(i) for _, i in keep] and all(list(x) == KEYS for x in rows)
    assert len(rows[-1]["summary"]) == 600 and rows[-1]["id"] == nid(c5) and PII.search(nfc(c5["desc"]))
    assert all(PII.search(nfc(line(FEEDS[1], i))) for i in bad) and not any(PII.search(nfc(l)) for l in stored().split("\n"))
    assert leaks(r, *bad) == 0, "mục bị loại còn dấu vết"
    assert scan(stored()) == [], "máy kiểm L-03 không qua trên hàng được giữ"

def m03():
    bad = item("nhan-to-hop", desc=f"SYNTH {LBL_NFD} mo moi dat {Z7} SYNTH het")
    ok = item("roi-an-toan", title=unicodedata.normalize("NFD", "SYNTH tin tức trung tính"))
    l, want = line(FEEDS[0], bad), line(FEEDS[0], ok)
    assert PII.search(l) is None and PII.search(nfc(l)) is not None, "mẫu thử phải chỉ khớp sau NFC"
    r = ingest([bad, ok])
    assert r == {"new_items": 1, "errors": [L03 + "1"]}, f"kết quả {r}"
    assert stored() == want + "\n" and nfc(want) != want, "byte của hàng được giữ đã bị chuẩn hóa hoặc đổi"
    assert leaks(r, bad) == 0, "mục bị loại còn dấu vết"

def m04():
    c3, safe = family()[1][2], neutral("e", 2)
    l = line(FEEDS[0], c3); rec = json.loads(l); m = PII.search(nfc(l))
    assert not any(PII.search(nfc(rec[k])) for k in ("link", "title", "summary")), "mẫu thử: không trường nào được tự khớp"
    assert not any(ch.isdigit() for ch in rec["title"] + rec["summary"]) and m and '"published_at"' in m.group(0)
    r = ingest([safe[0], c3, safe[1]])
    assert r == {"new_items": 2, "errors": [L03 + "1"]}, f"kết quả {r}"
    assert stored() == "".join(line(FEEDS[0], i) + "\n" for i in safe) and leaks(r, c3) == 0

def m05():
    bad = [item(f"ngat-{k}-{f}", **{f: v}) for k, s in enumerate(SEPS) for f, v in
           (("title", f"SYNTH dau{s}cuoi {k}"), ("desc", f"SYNTH than{s}bai {k}"), ("link", f"https://synthetic.invalid/ngat/{k}{s}x"))]
    got = [(e.findtext("title"), e.findtext("description"), e.findtext("link")) for e in ET.fromstring(rss(bad)).iter("item")]
    assert len(got) == 9 and all(SEPS[j // 3] in got[j][j % 3] for j in range(9)), "bộ đọc XML không giữ ký tự ngắt dòng"
    assert all(l.splitlines() != [l] and not PII.search(nfc(l)) for l in (line(FEEDS[0], i) for i in bad))
    nl, vn = item("xuong-dong", desc="SYNTH dong mot\ndong hai\tcot"), item("co-dau", title="SYNTH tin tức trung tính")
    r = ingest(bad[:4] + [nl] + bad[4:], [vn])
    assert r == {"new_items": 2, "errors": [CUT + "9"]}, f"kết quả {r}"
    text = stored()
    assert text == line(FEEDS[0], nl) + "\n" + line(FEEDS[1], vn) + "\n", "hàng được giữ khác byte kỳ vọng"
    assert text.splitlines() == text.split("\n")[:-1] and len(text.splitlines()) == 2
    rows = facts.load_news()
    assert rows[0]["summary"] == "SYNTH dong mot\ndong hai\tcot" and rows[1]["title"] == "SYNTH tin tức trung tính"
    assert "tức" in text and chr(92) + "u" not in text and leaks(r, *bad) == 0

def m06():
    both = item("ca-hai", desc=f"SYNTH{SEPS[0]}{LBL_B} {Z12} SYNTH het")
    only_l03, only_cut, ok = item("chi-nhan", desc=f"SYNTH {LBL_B} {Z12} SYNTH het"), item("chi-ngat", title=f"SYNTH dau{SEPS[0]}cuoi"), item("sau-cung")
    lb = line(FEEDS[0], both)
    assert lb.splitlines() != [lb] and PII.search(nfc(lb)), "mẫu thử phải vướng cả hai lý do"
    r = ingest([both])
    assert r == {"new_items": 0, "errors": [CUT + "1"]} and not NEWS.exists(), f"kết quả {r}"
    r = ingest([both, only_l03, ok], [only_cut])
    assert r == {"new_items": 1, "errors": [CUT + "2", L03 + "1"]}, f"kết quả {r}"
    before = NEWS.read_bytes()
    assert before == (line(FEEDS[0], ok) + "\n").encode("utf-8")
    r = ingest([both, only_l03], [only_cut])
    assert r == {"new_items": 0, "errors": [CUT + "2", L03 + "1"]} and NEWS.read_bytes() == before, f"kết quả {r}"
    assert leaks(r, both, only_l03, only_cut) == 0

def m07():
    bad, ok, more = item("tu-choi", desc=f"SYNTH {LBL_B} {Z12} SYNTH het"), item("giu"), item("them")
    bad_dup = item("tu-choi-ban-hai", link=bad["link"])                      # cùng ID, chữ an toàn: không được thế chỗ
    ok_dup = item("giu-ban-hai", link=ok["link"], desc=f"SYNTH {LBL_B} {Z12} SYNTH het")   # trùng ID đến sau: bỏ, không đếm
    feeds = ([ok, bad], [bad_dup, ok_dup, more])
    r1 = ingest(*feeds); b1 = NEWS.read_bytes()
    assert r1 == {"new_items": 2, "errors": [L03 + "1"]}, f"kết quả {r1}"
    assert b1 == (line(FEEDS[0], ok) + "\n" + line(FEEDS[1], more) + "\n").encode("utf-8"), "hàng được giữ khác kỳ vọng"
    r2 = ingest(*feeds)
    assert r2 == {"new_items": 0, "errors": [L03 + "1"]} and NEWS.read_bytes() == b1, f"kết quả lượt lặp {r2}"
    assert leaks(r2, bad, bad_dup) == 0 and ok_dup["title"] not in stored() and ok_dup["desc"] not in stored()

def m08():
    bad, ok = item("nguon-loi-tu-choi", desc=f"SYNTH {LBL_B} {Z12} SYNTH het"), item("nguon-loi-giu")
    r = ingest(OSError("HTTP 403 gia lap"), [ok, bad], b"<rss><channel><item>")
    assert set(r) == {"new_items", "errors"} and r["new_items"] == 1 and all(type(e) is str for e in r["errors"]), f"kết quả {r}"
    assert len(r["errors"]) == 3 and r["errors"][0] == f"{FEEDS[0]}: HTTP 403 gia lap" and r["errors"][1].startswith(f"{FEEDS[2]}: ")
    assert r["errors"][2] == L03 + "1" and json.loads(json.dumps(r)) == r and leaks(r, bad) == 0
    lines = report._ingest_lines(None, r["errors"])                          # đường báo cáo sẵn có của run_cycle
    assert "**Lỗi nguồn tin tức (3):**" in lines and f"- {L03}1" in lines and f"- {FEEDS[0]}: HTTP 403 gia lap" in lines

def m09():
    feeds, bad, _ = family()
    ingest(*feeds); kept = stored()
    assert kept.count("\n") == 47 and scan(kept) == [], "hàng được giữ phải qua máy kiểm nguyên trạng"
    errs = scan(kept + line(FEEDS[1], bad[1]) + "\n")                        # đối chứng dương: dòng khớp đi vòng qua biên
    assert len(errs) == 1 and errs[0].startswith("L-03: fact/news.jsonl:48 "), f"máy kiểm trả {len(errs)} lỗi"
    def boom(_): raise RuntimeError("phep kiem hong gia lap")
    real, laws_checks.nfc = laws_checks.nfc, boom
    try:
        try: ingest([item("kiem-hong")]); raised = False
        except RuntimeError: raised = True
    finally: laws_checks.nfc = real
    assert raised and stored() == kept, "phép kiểm hỏng thì phải dừng, không nối hàng chưa kiểm"

failed = []
for name, fn in (("M01 toàn mục an toàn: byte, thứ tự, khóa, ID, RAW và khử trùng như hợp đồng cũ", m01),
                 ("M02 họ 51 mục: giữ 47 (gồm C5), loại trọn C1–C4, chỉ một thông báo đếm L03", m02),
                 ("M03 nhãn dạng tổ hợp: loại theo NFC, không chuẩn hóa byte của hàng được giữ", m03),
                 ("M04 khớp chéo trường (C3): loại dù không trường nào tự khớp", m04),
                 ("M05 U+2028/U+2029/U+0085 trong tiêu đề, thân, link: loại theo biên dòng; xuống dòng thường vẫn một dòng", m05),
                 ("M06 vướng cả hai lý do: đếm biên dòng đúng một lần; lô bị loại hết không thêm byte", m06),
                 ("M07 lặp lại đầu vào: ID được giữ khử trùng, ID bị loại không ghi, bản trùng không thế chỗ", m07),
                 ("M08 lỗi nguồn giữ nguyên; thông báo đếm đi cùng danh sách errors sẵn có", m08),
                 ("M09 máy kiểm L-03 nguyên trạng vẫn chặn dòng đi vòng; phép kiểm hỏng thì không nối", m09)):
    if NEWS.exists(): NEWS.unlink()
    try:
        fn(); print(f"OK {name}")
    except AssertionError as e:
        failed.append(name[:3]); print(f"FAIL {name} — {e}")
    except Exception as e:
        failed.append(name[:3]); print(f"FAIL {name} — {type(e).__name__}")
if NEWS.exists(): NEWS.unlink()
facts.pd = pd
assert not failed, f"biên tiếp nhận RSS: không đạt {failed}"
