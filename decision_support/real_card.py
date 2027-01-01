"""Phát lại phiếu A1 và thử quy tắc theo ADR-0070, #148/8285125520 và #148/8286062134.

Chỉ đọc các giá trị và xác nhận được giao. Bí danh chỉ khoanh phạm vi,
không thay việc đối chiếu phiếu, trang gốc hay danh tính người kiểm.
Không nối với danh mục, Q07, dữ liệu ngoài hay lệnh giao dịch.
"""
import re
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

MA_A1 = "A1_dc73ace2a1840ed17ec43e5d4f2c359e73d1eb7af52963ecf30ea0dba1c31e09"
MA_THU = "SYNTH_THEP_MAY_TIM"

_NUMBER = re.compile(r"-?(0|[1-9][0-9]*)([.][0-9]+|/[1-9][0-9]*)?")
_SCENARIOS = ("xau", "co_so", "tot")
_RULE = ("a", "b", "c", "phi", "tham_do")
_BALANCE = ("vay_ngan", "vay_dai", "tien", "dau_tu_ngan", "no_rong", "von_chu", "lien_ket", "cdts", "cp")
_COSTS = ("bh", "ql", "doanh_thu")


def _require(condition):
    if not condition:
        raise ValueError("SCHEMA")


def _object(obj, required, optional=()):
    _require(type(obj) is dict and all(type(k) is str for k in obj))
    _require(set(required) <= obj.keys() <= set(required).union(optional))


def _array(items):
    _require(type(items) is list)
    return items


def _text(value, *, nonempty=True):
    _require(type(value) is str and (not nonempty or value.strip()))


def _metadata(obj, keys):
    for key in keys:
        if obj.get(key) is not None:
            _text(obj[key], nonempty=False)


def _day(s):
    _require(type(s) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s))
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise ValueError("SCHEMA") from None


def _time(s):
    # Sau khi kiểm đúng khuôn, mọi mốc đều cùng múi giờ và so được theo chuỗi.
    _require(type(s) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+]07:00", s))
    try:
        datetime.fromisoformat(s)
    except ValueError:
        raise ValueError("SCHEMA") from None


def _number(s):
    _require(type(s) is str and _NUMBER.fullmatch(s))
    # Decimal chỉ chuyển chữ số chính xác ở biên vào/ra. Tính trên Fraction,
    # không phụ thuộc độ chính xác Decimal hay giới hạn int ↔ str của tiến trình.
    numerator, slash, denominator = s.partition("/")
    if slash:
        return Fraction(int(Decimal(numerator)), int(Decimal(denominator)))
    return Fraction(Decimal(numerator))


def _rules(obj, partial=False):
    _object(obj, () if partial else _RULE, _RULE)
    if "tham_do" in obj:
        _require(type(obj["tham_do"]) is bool)
    return {k: (v if k == "tham_do" else _number(v)) for k, v in obj.items()}


def _check_refutation(bac):
    if bac is None:
        return
    _object(bac, ("su_kien", "yeu_cau", "du", "can_cu", "dieu_kien", "doc_lap"), ("nguon", "trang", "hang", "luc"))
    for k in ("su_kien", "yeu_cau"):
        _text(bac[k], nonempty=False)
    _metadata(bac, ("nguon", "trang", "hang"))
    if bac.get("luc") is not None:
        _time(bac["luc"])
    _require(type(bac["du"]) is bool)
    for k in ("can_cu", "dieu_kien"):
        deps = _array(bac[k])
        _require(all(type(v) is str and v in ("gia", "gia_tri") for v in deps) and len(set(deps)) == len(deps))
    _object(bac["doc_lap"], ("2", "3", "4", "5"))
    _metadata(bac["doc_lap"], bac["doc_lap"])


def _check_header(p, price, luc):
    _object(p, ("ma", "ten", "ky", "ky_khac", "ngay_bc", "so", "kich_ban", "quy_tac", "nghi",
                "quyen", "han", "bao_cao_moi", "bac", "ghi_chu"), ("nen_vld",))
    _text(p["ma"])
    _require(p["ma"] in (MA_THU, MA_A1))
    _text(p["ten"])
    _day(p["ngay_bc"])
    _time(p["han"])
    _time(luc)
    if p["bao_cao_moi"] is not None:
        _time(p["bao_cao_moi"])
    _check_refutation(p["bac"])

    note = p["ghi_chu"]
    texts = ("chua_biet", "kinh_doanh", "phan_xu", "dot_pha", "bat_loi", "bac_bo", "muc")
    _object(note, (*texts, "truyen_dan", "kinh_nghiem"))
    for k in texts:
        _text(note[k])
    for k, limit in (("truyen_dan", 3), ("kinh_nghiem", 5)):
        _require(len(_array(note[k])) <= limit)
        for item in note[k]:
            _text(item)

    _require(type(p["nghi"]) is dict)
    for year, holidays in p["nghi"].items():
        _require(type(year) is str and re.fullmatch("[0-9]{4}", year) and year != "0000")
        for day in _array(holidays):
            _day(day)
            _require(day[:4] == year)
        _require(len(set(holidays)) == len(holidays))
    for right in _array(p["quyen"]):
        _object(right, ("ngay", "loai", "cung_nen"))
        _day(right["ngay"])
        _text(right["loai"])
        _require(type(right["cung_nen"]) is bool)

    _object(price, ("dong", "phien"), ("nguon", "doc", "hang", "kiem_den", "nguon_kiem"))
    _metadata(price, ("nguon", "hang", "nguon_kiem"))
    _day(price["phien"])
    if price.get("doc") is not None:
        _time(price["doc"])
    if price.get("kiem_den") is not None:
        _day(price["kiem_den"])


def _reviewed(ma, row):
    name = (row.get("hang") or "").strip().casefold()
    return name == "synth_kiem" if ma == MA_THU else name in ("openai", "google", "xai")


def _present(row, key):
    return bool((row.get(key) or "").strip())


def _ledger(p):
    periods = [p["ky"], *_array(p["ky_khac"])]
    for period in periods:
        _text(period)
    _require(len({s.strip() for s in periods}) == len(periods))
    expected = {k: (p["ngay_bc"], "CP" if k == "cp" else "VND") for k in _BALANCE}
    expected.update({k: (p["ky"], "VND") for k in _COSTS})
    for i, period in enumerate(periods):
        expected[f"q{i}"] = period, "TON"
        expected[f"lg{i}"] = period, "VND"

    rows, amounts = p["so"], {}
    if type(rows) is dict and "dau_tu_dai_duoc_tru" in rows:
        expected["dau_tu_dai_duoc_tru"] = (p["ngay_bc"], "VND")
    _object(rows, expected)
    meta = ("nguon", "trang", "ky", "dv", "pv", "hang")
    for k, row in rows.items():
        _object(row, ("v",), meta)
        _metadata(row, meta)
        amounts[k] = _number(row["v"])

    # Xét một loại lỗi trên toàn bộ sổ trước khi xét loại sau.
    checks = (
        ("SOURCE", lambda k: _present(rows[k], "nguon")),
        ("PAGE", lambda k: _present(rows[k], "trang")),
        ("REVIEW", lambda k: _reviewed(p["ma"], rows[k])),
        ("PERIOD", lambda k: rows[k].get("ky") == expected[k][0]),
        ("UNIT", lambda k: rows[k].get("dv") == expected[k][1]),
        ("SCOPE", lambda k: rows[k].get("pv") == "HN"),
    )
    for reason, ok in checks:
        if not all(ok(k) for k in expected):
            return amounts, reason
    debt = amounts["vay_ngan"] + amounts["vay_dai"] - amounts["tien"] - amounts["dau_tu_ngan"]
    debt -= amounts.get("dau_tu_dai_duoc_tru", 0)
    return amounts, "NET_DEBT" if abs(debt - amounts["no_rong"]) > 1 else "OK"


def _scenario(raw, ledger, periods, valid, name):
    """Kiểm khuôn cả khi dữ liệu chung hỏng. None chỉ lỗi lập mô hình."""
    _object(raw, ("q", "kh", "dt", "lg", "thue", "vl", "r", "g"))
    s = {k: _number(raw[k]) for k in ("thue", "vl", "r", "g")}
    for k in ("q", "kh", "dt"):
        s[k] = [_number(x) for x in _array(raw[k])]
        if len(s[k]) != 5 or any(x < 0 for x in s[k]):
            valid = False
    margin = raw["lg"]
    if type(margin) is dict:
        # Danh sách nhãn kỳ vẫn là phép gộp, không hiểu thành dãy năm.
        _require(name == "xau")
        _object(margin, ("theo_nam",))
        s["lg"] = [_number(x) for x in _array(margin["theo_nam"])]
        if len(s["lg"]) != 5:
            valid = False
    elif type(margin) is str and _NUMBER.fullmatch(margin):
        s["lg"] = _number(margin)
    else:
        labels = [margin] if type(margin) is str else _array(margin)
        for label in labels:
            _text(label)
        if not valid or not labels or len(set(labels)) != len(labels) or not set(labels) <= periods.keys():
            return None
        ids = [periods[label] for label in labels]
        s["lg"] = sum(ledger[f"lg{i}"] for i in ids) / sum(ledger[f"q{i}"] for i in ids)
    if valid and 0 <= s["thue"] <= 1 and 0 <= s["vl"] <= 1 and s["r"] > 0 and s["g"] > -1:
        return s
    return None


def _forecast(s, ledger, cost, last, sales):
    """Dòng tiền của một nhánh trước phép chia cho cổ phần."""
    margins = s["lg"] if isinstance(s["lg"], list) else [s["lg"]] * 5
    capital = [ledger["no_rong"] + ledger["von_chu"] - ledger["lien_ket"]]
    ebit, nopat, delta, fcff = [], [], [], []
    for q, dep, capex, margin in zip(s["q"], s["kh"], s["dt"], margins, strict=True):
        ebit.append(q * (margin - cost))
        nopat.append(ebit[-1] * (1 - s["thue"]))
        delta.append((q - last) * sales * s["vl"])
        investment = capex - dep + delta[-1]
        capital.append(capital[-1] + investment)
        fcff.append(nopat[-1] - investment)
        last = q
    rate, growth = s["r"], s["g"]
    fcff6 = nopat[-1] * (1 + growth) - growth * capital[-1]
    tv = fcff6 / (rate - growth)
    pv5 = sum(flow / (1 + rate)**t for t, flow in enumerate(fcff, 1))
    pv_tv = tv / (1 + rate)**5
    ev = pv5 + pv_tv
    equity = ev - ledger["no_rong"] + ledger["lien_ket"] - ledger["cdts"]
    return dict(lg=s["lg"], ebit=ebit, nopat=nopat, delta=delta, fcff=fcff, von=capital,
                fcff6=fcff6, tv=tv, pv5=pv5, pv_tv=pv_tv, ev=ev, vcs=equity)


def _valuation(p, ledger):
    """Cổng 2 và 3 độc lập. Kiểm mọi nhánh dựng được, ngay cả khi thiếu nhánh xấu."""
    _object(p["kich_ban"], (), _SCENARIOS)
    periods = {f"Y{i}": i for i in range(1 + len(p["ky_khac"]))}
    valid = all(ledger[f"q{i}"] > 0 for i in periods.values())
    valid &= all(ledger[k] >= 0 for k in (*_COSTS, "vay_ngan", "vay_dai", "tien", "dau_tu_ngan"))
    valid &= ledger.get("dau_tu_dai_duoc_tru", 0) >= 0
    # Kỳ báo cáo có thể ngắn hơn một năm. Không tự năm hóa hay thay số báo cáo.
    last, sales_vld = ledger["q0"], None
    if "nen_vld" in p:
        assumption = p["nen_vld"]
        _object(assumption, ("q", "dt_tan"))
        last, sales_vld = _number(assumption["q"]), _number(assumption["dt_tan"])
        valid &= last > 0 and sales_vld > 0
    scenarios = {}
    for name, raw in p["kich_ban"].items():
        scenario = _scenario(raw, ledger, periods, valid, name)
        if scenario is not None:
            scenarios[name] = scenario

    shares = ledger["cp"]
    model = "OK"
    if "xau" not in p["kich_ban"]:
        model = "NO_BEAR"
    elif len(scenarios) != 3 or shares <= 0 or shares.denominator != 1:
        model = "MODEL"
    elif scenarios["co_so"]["thue"] == 1 or not any(scenarios["co_so"]["q"]):
        model = "NO_SLOPE"

    if not scenarios:
        return model, "UNTESTED", None
    if any(s["r"] - s["g"] < Fraction(1, 100) for s in scenarios.values()):
        return model, "SPREAD", None
    cost = (ledger["bh"] + ledger["ql"]) / ledger["q0"]
    sales = ledger["doanh_thu"] / ledger["q0"]
    if sales_vld is None:
        sales_vld = sales
    forecasts = {name: _forecast(s, ledger, cost, last, sales_vld) for name, s in scenarios.items()}
    if any(v["ev"] <= 0 for v in forecasts.values()):
        return model, "EV", None
    if any(100 * v["pv_tv"] > 99 * v["ev"] for v in forecasts.values()):
        return model, "TERMINAL", None
    if model != "OK":
        return model, "OK", None
    for v in forecasts.values():
        v.update(ty_le=v["pv_tv"] / v["ev"], gtri=v["vcs"] / shares)
    return model, "OK", dict(chi_phi=cost, dt_tan=sales, **forecasts)


def _implied(p, ledger, base, price):
    # P(L) là hàm bậc nhất. Tính hệ số trực tiếp, không phải định giá
    # hay kiểm ổn định lại ở hai mức lãi gộp phụ 0 và 1.
    s = p["kich_ban"]["co_so"]
    r, g = _number(s["r"]), _number(s["g"])
    q = [_number(item) for item in s["q"]]
    pv = sum(qty / (1 + r)**year for year, qty in enumerate(q, 1))
    pv += q[-1] * (1 + g) / ((r - g) * (1 + r)**5)
    slope = pv * (1 - _number(s["thue"])) / ledger["cp"]
    return base["lg"] + (price - base["gtri"]) / slope


def _rights(p, gia, luc):
    if not gia.get("kiem_den") or not gia["phien"] <= gia["kiem_den"] <= luc[:10]:
        return "RIGHTS_UNCHECKED"
    if any(p["ngay_bc"] < r["ngay"] <= gia["phien"] and not r["cung_nen"] for r in p["quyen"]):
        return "RIGHTS_OPEN"
    return "OK"


def _price(p, gia, price, luc):
    day = gia["phien"]
    if p["ma"] == MA_A1 and gia.get("nguon_kiem") != gia.get("nguon"):
        return "PRICE", None
    if (price <= 0 or not _present(gia, "nguon") or not _reviewed(p["ma"], gia) or day < p["ngay_bc"]
            or not gia.get("doc") or not day + "T15:00:00+07:00" <= gia["doc"] <= luc):
        return "PRICE", None
    start, end = _day(day), _day(luc[:10])
    years = range(start.year, end.year + 1)
    if any(f"{year:04d}" not in p["nghi"] for year in years):
        return "CALENDAR", None
    if start.weekday() >= 5 or day in p["nghi"][day[:4]]:
        return "NON_SESSION", None

    # Đếm trong (đóng phiên giá, luc]. Những ngày nghỉ cuối tuần không trừ hai lần.
    span = (end - start).days - (luc[11:19] < "15:00:00")
    weeks, days = divmod(span, 7)
    count = weeks * 5 + sum((start.weekday() + i) % 7 < 5 for i in range(1, days + 1))
    for year in years:
        for holiday in p["nghi"][f"{year:04d}"]:
            if day < holiday and holiday + "T15:00:00+07:00" <= luc and _day(holiday).weekday() < 5:
                count -= 1
    return "STALE" if count > 5 else "OK", count


def _limits(rules, values):
    if values is None:
        return None, None
    a, b, c, fee = (rules[k] for k in ("a", "b", "c", "phi"))
    if not (0 < a <= 1 and b >= c >= 0 and fee >= 0):
        return "RULE", None
    x, base = values["xau"]["gtri"], values["co_so"]["gtri"]
    buy = min(a * x, base / (1 + b + fee))
    sell = base / (1 + c + fee)
    probe = (base + 2 * x) / 3 if rules["tham_do"] else None
    if buy > sell or (probe is not None and not buy < probe <= sell):
        return "OVERLAP", None
    return None, dict(mua=buy, ban=sell, tham_do=probe)


def _decision(p, luc, price, gates, rule_error, limits):
    failed = [i for i, code in enumerate(gates, 1) if code != "OK"]
    if p["bao_cao_moi"] is not None and p["bao_cao_moi"] <= luc:
        return None, None, "NEW_REPORT", []
    if luc > p["han"]:
        return None, None, "EXPIRED", []
    bac = p["bac"]
    if bac is not None:
        if (not bac["du"] or not _reviewed(p["ma"], bac)
                or not all(_present(bac, k) for k in ("su_kien", "yeu_cau", "nguon", "trang"))
                or not bac.get("luc") or bac["luc"] > luc):
            return None, None, "REFUTE_UNPROVED", []
        deps = set(bac["can_cu"]).union(bac["dieu_kien"])
        for gate in failed:
            if (gate == 1 or not _present(bac["doc_lap"], str(gate))
                    or (gate in (2, 3) and "gia_tri" in deps) or (gate in (4, 5) and "gia" in deps)):
                return None, None, "REFUTE_BLOCKED", []
        return "CHO", "BAN", "REFUTED", failed
    if failed:
        return "CHO", "CHO", "GATE", []
    if rule_error:
        return "CHO", "CHO", rule_error, []
    if price in limits.values():
        return "CHO", "GIU", "BOUNDARY", []
    if price < limits["mua"]:
        return "MUA", "MUA_THEM", "BUY", []
    if price > limits["ban"]:
        return "CHO", "BAN_BOT", "SELL", []
    if limits["tham_do"] is not None and price < limits["tham_do"]:
        return "MUA_THAM_DO", "GIU", "PROBE", []
    return "CHO", "GIU", "MIDDLE", []


def _encode(value):
    if isinstance(value, Fraction):
        numerator = format(Decimal(value.numerator), "f")
        if value.denominator == 1:
            return numerator
        return f"{numerator}/{Decimal(value.denominator):f}"
    if isinstance(value, dict):
        return {k: _encode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_encode(v) for v in value]
    return value


def card(phieu, gia, luc, quy_tac=None):
    """Tính lại ô 7, 8 trên dữ liệu đã đối chiếu. Sai khuôn báo ValueError('SCHEMA').

    luc là mốc xét của lần phát lại. Bên giữ phiếu bảo toàn mốc gốc, kiểm
    các chứng cứ vẫn còn hiệu lực, và cập nhật xác nhận khi đổi đầu vào.
    """
    _check_header(phieu, gia, luc)
    rules = _rules(phieu["quy_tac"])
    if quy_tac is not None:
        rules.update(_rules(quy_tac, partial=True))
    price = _number(gia["dong"])
    ledger, sources = _ledger(phieu)
    model, stability, values = _valuation(phieu, ledger)
    rights = _rights(phieu, gia, luc)
    quote, count = _price(phieu, gia, price, luc)
    gates = (sources, model, stability, rights, quote)
    if sources != "OK":
        values = None
    if values is not None:
        values["ham_y"] = _implied(phieu, ledger, values["co_so"], price) if rights == quote == "OK" else None
    error, limits = _limits(rules, values)
    first, held, reason, exempt = _decision(phieu, luc, price, gates, error, limits)
    return dict(cong=[dict(dat=code == "OK", ma=code) for code in gates], phien=count,
                chua_co=first, dang_co=held, ly_do=reason, mien=exempt, o7=_encode(values), nguong=_encode(limits))
