"""Q09 — định giá có ràng buộc kinh tế và tập kỳ vọng hàm ý từ giá. SYNTHETIC / diagnostic_only.

Port hai lớp STEADY_STATE và TWO_STAGE_LEAD từ gói chuẩn bị Claude Q09 (ZIP 9fb287da…01f9, #148/7345500418), sửa
D01–D06 theo docs/Q08Q10_INTEGRATION.md §3. Không port FIXED_RR: `valuation.dcf`/`implied_growth` của main đủ cho FCFF
tăng trưởng cố định và giữ nguyên. Guardrail giấy của main (MIN_DECISION_SPREAD, MAX_TERMINAL_FRACTION) được import và
đổi sang chính sách thập phân/hữu tỷ chính xác, cùng nghĩa, không nới cổng.

  STEADY_STATE    EV(g) = NOPAT_1 (1 - g/ROIC) / (W - g)
  TWO_STAGE_LEAD  NOPAT_t = NOPAT_1 (1+g)^(t-1), t=1..N; FCFF_t = NOPAT_t (1 - g/ROIC_new) (t<N),
                  FCFF_N = NOPAT_N (1 - g_T/ROIC_T); TV_N = NOPAT_N (1+g_T)(1 - g_T/ROIC_T)/(W - g_T)
                  (vốn mới năm t tạo NOPAT năm t+1)

Miền tự tài trợ (g/ROIC_new ≤ 1) và sàn g ≥ -0,10 là miền KHAI BÁO của mô hình, không phải luật kinh tế. Mọi đầu ra:
diagnostic_only, decision_authorized=false; không giá mục tiêu, không trung bình nghiệm, không gọi nghiệm là niềm tin
thị trường. Đầu vào phải có metadata typed (thực thể, kỳ đầy đủ, phạm vi, đơn vị, tiền tệ, as-of, nguồn gốc); nhãn
nguồn gốc tự khai không bao giờ thành chứng cứ đã xác minh.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import re

from .valuation import MAX_TERMINAL_FRACTION, MIN_DECISION_SPREAD

MODEL_VERSION = "q09-constrained-1"
KINDS = frozenset({"STEADY_STATE", "TWO_STAGE_LEAD"})
G_FLOOR = Fraction(-1, 10)
RR_MAX = Fraction(1)
SPREAD_FLOOR = Fraction(str(MIN_DECISION_SPREAD))            # 1/100: chính sách thập phân chính xác của guardrail main
TERMINAL_CAP = Fraction(str(MAX_TERMINAL_FRACTION))          # 99/100
MAX_ABS = Fraction(10) ** 15                                  # VND_BN; chặn độ lớn vô lý trước khi tính
MAX_YEARS = 30
MAX_DEGREE = 30
MAX_COEFF_BITS = 20000
MAX_STEPS = 400
TOL = Fraction(1, 10 ** 15)
SCOPES = frozenset({"CONSOLIDATED", "SEPARATE"})
EVIDENCE_KINDS = frozenset({"Q06_RESOLVED_SYNTHETIC", "DERIVED_FROM_Q06", "DERIVED_FROM_BRIDGE", "SYNTHETIC_ASSUMPTION",
                            "SCENARIO_ASSUMPTION", "SYNTHETIC_FIXTURE"})
ASSUMPTION_KINDS = frozenset({"SYNTHETIC_ASSUMPTION", "SCENARIO_ASSUMPTION"})
FORECAST_KINDS = frozenset({"DERIVED_FROM_BRIDGE", "SYNTHETIC_ASSUMPTION"})
UNIT_CURRENCY = {"VND_BN": "VND", "VND_PER_SHARE": "VND", "MN_SHARES": "NONE", "RATIO": "NONE", "RATE_PER_YEAR": "NONE"}
PERIOD_DAYS = {"FY": (350, 380), "INSTANT": (0, 0)}
REVIEW_CODES = ("SPREAD_BELOW_FLOOR", "TERMINAL_FRACTION_ABOVE_CAP", "EV_NONPOSITIVE")
COMMON = {"diagnostic_only": True, "decision_authorized": False, "real_case_authorized": False,
          "economic_edge": "NOT_VALIDATED", "model_version": MODEL_VERSION,
          "interpretation": "Tập g nhất quán với giá dưới giả định khai báo; không phải niềm tin thị trường duy nhất, "
                            "không phải dự báo, không phải khuyến nghị"}
DOMAIN_RULE = {"status": "DECLARED_MODEL_DOMAIN_NOT_ECONOMIC_LAW", "g_floor": "-1/10",
               "self_financing_rr_max": "1", "spread_floor": "1/100", "terminal_cap": "99/100",
               "roic_range": "(0, 1]", "terminal_reinvestment_range": "[0, 1]"}
UNITS = {"amount": "VND_BN", "shares": "MN_SHARES", "price": "VND_PER_SHARE", "rate": "RATE_PER_YEAR"}
TIMING = "Dòng tiền cuối năm t=1..N tính từ ngày định giá; không mid-year, không stub kỳ"

_DEC = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]{1,3})?", re.ASCII)
_FRAC = re.compile(r"-?[0-9]{1,40}/[0-9]{1,40}", re.ASCII)
_LABEL = re.compile(r"\S(.*\S)?", re.DOTALL)


class Refuse(Exception):
    """Từ chối có cấu trúc: mã trạng thái + lý do. Không bao giờ là lỗi Python chung."""

    def __init__(self, status, reason):
        super().__init__(f"{status}: {reason}")
        self.status, self.reason = status, reason


# ----------------------------------------------------------------------------- số và metadata typed
def exact(value, name):
    """Số chính xác: int, chuỗi thập phân/phân số chuẩn, Decimal hữu hạn, Fraction. Từ chối float/bool/NaN/Inf."""
    if value is None:
        raise Refuse("MISSING_INPUT", f"{name} thiếu")
    if isinstance(value, bool) or isinstance(value, float):
        raise Refuse("INVALID_INPUT", f"{name}: cần số chính xác (int/chuỗi/Decimal/Fraction), không float hay bool")
    if type(value) is int or isinstance(value, Fraction):
        out = Fraction(value)
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise Refuse("INVALID_INPUT", f"{name}: Decimal không hữu hạn")
        out = Fraction(value)
    elif isinstance(value, str) and len(value) <= 100 and _FRAC.fullmatch(value):
        num, den = value.split("/")
        if int(den) == 0:
            raise Refuse("INVALID_INPUT", f"{name}: mẫu số 0")
        out = Fraction(int(num), int(den))
    elif isinstance(value, str) and len(value) <= 100 and _DEC.fullmatch(value):
        m = _DEC.fullmatch(value)
        if m.group(3) and abs(int(m.group(3)[1:])) > 30:
            raise Refuse("INVALID_INPUT", f"{name}: số mũ ngoài phạm vi hỗ trợ")
        out = Fraction(value)
    else:
        raise Refuse("INVALID_INPUT", f"{name}: cần số chính xác hữu hạn dạng chuẩn (không khoảng trắng, NaN, Inf)")
    if abs(out) > MAX_ABS:
        raise Refuse("INVALID_INPUT", f"{name}: độ lớn vượt phạm vi hỗ trợ")
    return out


def _label(value, name):
    if not isinstance(value, str) or not _LABEL.fullmatch(value):
        raise Refuse("METADATA_INVALID", f"{name}: cần nhãn chuỗi không rỗng, không khoảng trắng ngoài")
    return value


def _date(value, name):
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError
        return date.fromisoformat(value)
    except ValueError:
        raise Refuse("METADATA_INVALID", f"{name}: cần ngày YYYY-MM-DD") from None


def _ts(value, name):
    try:
        if not isinstance(value, str):
            raise ValueError
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise Refuse("METADATA_INVALID", f"{name}: cần dấu thời gian ISO có múi giờ") from None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise Refuse("METADATA_INVALID", f"{name}: thiếu múi giờ")
    return dt


def _period(value, name):
    if not isinstance(value, dict) or set(value) != {"start", "end", "basis"}:
        raise Refuse("METADATA_INVALID", f"{name}: kỳ phải là {{start, end, basis}} đầy đủ")
    start, end = _date(value["start"], f"{name}.start"), _date(value["end"], f"{name}.end")
    basis = value["basis"]
    if basis not in PERIOD_DAYS:
        raise Refuse("METADATA_INVALID", f"{name}: cơ sở kỳ {basis!r} không hỗ trợ")
    lo, hi = PERIOD_DAYS[basis]
    if not lo <= (end - start).days <= hi:
        raise Refuse("METADATA_INVALID", f"{name}: khung {(end - start).days} ngày không hợp cơ sở {basis}")
    return (start.isoformat(), end.isoformat(), basis)


def _next_period(base):
    start = date.fromisoformat(base[1]) + timedelta(days=1)
    end = date.fromisoformat(base[1])
    try:
        end = end.replace(year=end.year + 1)
    except ValueError:                                         # 29/2
        end = end.replace(year=end.year + 1, day=28)
    return (start.isoformat(), end.isoformat(), "FY")


def context(ctx):
    """Ngữ cảnh định giá typed (D04): thiếu/rỗng/sai kiểu ⇒ METADATA_INVALID, không so sánh None với None."""
    if not isinstance(ctx, dict):
        raise Refuse("METADATA_INVALID", "ngữ cảnh phải là dict typed")
    entity, scope = _label(ctx.get("entity"), "ctx.entity"), _label(ctx.get("scope"), "ctx.scope")
    if scope not in SCOPES:
        raise Refuse("METADATA_INVALID", f"ctx.scope {scope!r} không hỗ trợ")
    if _label(ctx.get("currency"), "ctx.currency") != "VND":
        raise Refuse("UNIT_MISMATCH", "module chỉ định giá bằng VND")
    base = _period(ctx.get("base_period"), "ctx.base_period")
    if base[2] != "FY":
        raise Refuse("METADATA_INVALID", "ctx.base_period phải là năm tài chính")
    balance = _date(ctx.get("balance_date"), "ctx.balance_date")
    valuation = _date(ctx.get("valuation_date"), "ctx.valuation_date")
    cutoff = _ts(ctx.get("cutoff"), "ctx.cutoff")
    if balance.isoformat() != base[1]:
        raise Refuse("METADATA_INVALID", "ctx.balance_date phải là ngày cuối kỳ gốc")
    if valuation < balance or valuation > cutoff.date():
        raise Refuse("METADATA_INVALID", "ctx.valuation_date phải nằm giữa ngày số dư và cutoff")
    return {"entity": entity, "scope": scope, "currency": "VND", "base_period": base, "balance_date": balance.isoformat(),
            "valuation_date": valuation.isoformat(), "cutoff": cutoff, "cutoff_text": ctx["cutoff"],
            "next_period": _next_period(base)}


def _ctx(ctx):
    """Ngữ cảnh đã kiểm (do `context` trả) dùng lại; mọi dạng khác đi qua `context`."""
    if isinstance(ctx, dict) and isinstance(ctx.get("cutoff"), datetime) and "next_period" in ctx:
        return ctx
    return context(ctx)


def _provenance(value, name):
    if not isinstance(value, dict):
        raise Refuse("METADATA_INVALID", f"{name}: thiếu provenance {{kind, ref}}")
    kind, ref = _label(value.get("kind"), f"{name}.provenance.kind"), _label(value.get("ref"), f"{name}.provenance.ref")
    if kind not in EVIDENCE_KINDS:
        raise Refuse("CLAIM_NOT_ACCEPTED", f"{name}: nhãn nguồn gốc {kind!r} không thuộc tập hỗ trợ; lời khai không là chứng cứ")
    return kind, ref


def measure(obj, name, c, *, unit, period, refs=None, kinds=EVIDENCE_KINDS):
    """Một đại lượng typed. period ∈ {FLOW (kỳ gốc), BALANCE (INSTANT ngày số dư), NEXT_FLOW (kỳ dự báo đầu)}."""
    if obj is None:
        raise Refuse("MISSING_INPUT", f"{name} thiếu")
    if not isinstance(obj, dict):
        raise Refuse("METADATA_INVALID", f"{name}: phải là đại lượng typed")
    if "value" not in obj:
        raise Refuse("MISSING_INPUT", f"{name}: thiếu value")
    got_unit, got_ccy = _label(obj.get("unit"), f"{name}.unit"), _label(obj.get("currency"), f"{name}.currency")
    entity, scope = _label(obj.get("entity"), f"{name}.entity"), _label(obj.get("scope"), f"{name}.scope")
    per = _period(obj.get("period"), f"{name}.period")
    avail = _ts(obj.get("available_at"), f"{name}.available_at")
    kind, ref = _provenance(obj.get("provenance"), name)
    if got_unit != unit or got_ccy != UNIT_CURRENCY[unit]:
        raise Refuse("UNIT_MISMATCH", f"{name}: {got_unit}/{got_ccy} khác {unit}/{UNIT_CURRENCY[unit]}")
    want = {"FLOW": c["base_period"], "NEXT_FLOW": c["next_period"],
            "BALANCE": (c["balance_date"], c["balance_date"], "INSTANT")}[period]
    if (entity, scope, per) != (c["entity"], c["scope"], want):
        raise Refuse("PERIOD_SCOPE_MISMATCH", f"{name}: {entity}/{scope}/{per} khác {c['entity']}/{c['scope']}/{want}")
    if avail > c["cutoff"]:
        raise Refuse("AS_OF_VIOLATION", f"{name}: available_at sau cutoff")
    if kind not in kinds:
        raise Refuse("CLAIM_NOT_ACCEPTED", f"{name}: nguồn gốc {kind} không dùng được cho đại lượng này")
    value = exact(obj["value"], name)
    if refs is not None:
        refs.append({"name": name, "kind": kind, "ref": ref, "available_at": obj["available_at"]})
    return value


def assumption(obj, name, unit):
    """Giả định khai báo (tham số mô hình): {value, unit, assumption_id, kind ∈ ASSUMPTION_KINDS}."""
    if obj is None:
        raise Refuse("MISSING_INPUT", f"{name} thiếu")
    if not isinstance(obj, dict):
        raise Refuse("METADATA_INVALID", f"{name}: giả định phải typed {{value, unit, assumption_id, kind}}")
    aid = _label(obj.get("assumption_id"), f"{name}.assumption_id")
    kind = _label(obj.get("kind"), f"{name}.kind")
    if kind not in ASSUMPTION_KINDS:
        raise Refuse("CLAIM_NOT_ACCEPTED", f"{name}: tham số mô hình phải là giả định, không phải {kind}")
    if obj.get("unit") != unit or obj.get("currency", UNIT_CURRENCY[unit]) != UNIT_CURRENCY[unit]:
        raise Refuse("UNIT_MISMATCH", f"{name}: đơn vị {obj.get('unit')!r} khác {unit}")
    return exact(obj.get("value"), name), aid


def price_measure(obj, c, refs=None):
    if obj is None:
        raise Refuse("MISSING_INPUT", "price thiếu")
    if not isinstance(obj, dict):
        raise Refuse("METADATA_INVALID", "price phải typed")
    unit, ccy = _label(obj.get("unit"), "price.unit"), _label(obj.get("currency"), "price.currency")
    entity = _label(obj.get("entity"), "price.entity")
    pdate = _date(obj.get("price_date"), "price.price_date").isoformat()
    avail = _ts(obj.get("available_at"), "price.available_at")
    kind, ref = _provenance(obj.get("provenance"), "price")
    if (unit, ccy) != ("VND_PER_SHARE", "VND"):
        raise Refuse("UNIT_MISMATCH", "price phải là VND_PER_SHARE, VND")
    if entity != c["entity"] or pdate != c["valuation_date"]:
        raise Refuse("PERIOD_SCOPE_MISMATCH", "price phải đúng thực thể và ngày định giá")
    if avail > c["cutoff"]:
        raise Refuse("AS_OF_VIOLATION", "price được biết sau cutoff")
    value = exact(obj.get("value"), "price")
    if value <= 0:
        raise Refuse("INVALID_INPUT", "giá phải dương")
    if refs is not None:
        refs.append({"name": "price", "kind": kind, "ref": ref, "available_at": obj["available_at"]})
    return value


def _ser(o):
    if isinstance(o, Fraction):
        return f"{o.numerator}/{o.denominator}"
    if isinstance(o, datetime):
        return o.isoformat()
    if isinstance(o, dict):
        return {str(k): _ser(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_ser(v) for v in o]
    return o


def _digest(obj):
    return hashlib.sha256(json.dumps(_ser(obj), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- cầu FCFF (D02) và cầu vốn chủ
def fcff_identity(ebit, tax_rate, da, capex, delta_nwc):
    """Công thức DUY NHẤT: NOPAT = EBIT(1-t); FCFF = NOPAT + D&A - Capex - ΔNWC; tái đầu tư ròng = Capex - D&A + ΔNWC."""
    ebit, t = exact(ebit, "ebit"), exact(tax_rate, "tax_rate")
    da, capex, dnwc = exact(da, "da"), exact(capex, "capex"), exact(delta_nwc, "delta_nwc")
    if not 0 <= t < 1:
        raise Refuse("INVALID_INPUT", "tax_rate ngoài [0, 1)")
    nopat = ebit * (1 - t)
    return {"nopat": nopat, "fcff": nopat + da - capex - dnwc, "net_reinvestment": capex - da + dnwc}


def fcff_bridge(b, ctx):
    """Đối soát FCFF kỳ gốc từ đại lượng typed. Lãi vay không vào FCFF; chỉ chặn trừ lãi khi thực sự có trừ (lãi > 0)."""
    c = context(ctx)
    if not isinstance(b, dict):
        raise Refuse("METADATA_INVALID", "cầu phải là dict typed")
    refs = []

    def m(name, unit="VND_BN"):
        return measure(b.get(name), name, c, unit=unit, period="FLOW", refs=refs)
    ebit, tax = m("ebit"), m("tax_rate", "RATIO")
    nopat_decl = m("nopat") if "nopat" in b else None
    da, capex, dnwc = m("da"), m("capex"), m("delta_nwc")
    if da < 0 or capex < 0:
        raise Refuse("INVALID_INPUT", "D&A/Capex khai dương (dấu chi tiêu nằm trong công thức)")
    ident = fcff_identity(ebit, tax, da, capex, dnwc)
    nopat, fcff = ident["nopat"], ident["fcff"]
    if nopat_decl is not None and nopat_decl != nopat:
        raise Refuse("BRIDGE_INCONSISTENT", "NOPAT phải bằng EBIT × (1 - thuế); không dùng lợi nhuận sau lãi vay")
    interest = m("interest_expense") if "interest_expense" in b else None
    if interest is not None and interest < 0:
        raise Refuse("INVALID_INPUT", "interest_expense không âm")
    if "fcff_reported" in b:
        rep = m("fcff_reported")
        if interest is not None and interest > 0 and rep == fcff - interest * (1 - tax):
            raise Refuse("INTEREST_DOUBLE_COUNT", "FCFF báo cáo đã trừ lãi vay sau thuế; WACC đã phản ánh nợ")
        if rep != fcff:
            raise Refuse("BRIDGE_INCONSISTENT", "FCFF báo cáo không khớp NOPAT + D&A - Capex - ΔNWC")
    flags = []
    if dnwc < 0:
        flags.append("NWC_RELEASE_IN_BASE_YEAR: FCFF kỳ gốc gồm hoàn nhập vốn lưu động; không ngoại suy như FCFF chuẩn hóa")
    if fcff <= 0:
        flags.append("BASE_FCFF_NONPOSITIVE: dcf() của main không nhận; mô hình ràng buộc dùng NOPAT/ROIC")
    out = {"entity": c["entity"], "scope": c["scope"], "period": c["base_period"], "unit": "VND_BN", "currency": "VND",
           "ebit": ebit, "tax_rate": tax, "nopat": nopat, "da": da, "capex": capex, "delta_nwc": dnwc, "fcff": fcff,
           "net_reinvestment": ident["net_reinvestment"], "interest_expense_excluded": interest, "flags": flags,
           "available_at": max(refs, key=lambda r: _ts(r["available_at"], "ref"))["available_at"], "input_refs": refs}
    if nopat > 0:
        out["reinvestment_rate"] = ident["net_reinvestment"] / nopat
    out["bridge_digest"] = _digest({k: v for k, v in out.items() if k != "input_refs"} | {"refs": refs})
    return out


EQUITY_KEYS = {"net_debt", "gross_debt", "cash", "diluted_shares", "basic_shares", "dilutive_shares",
               "minority_interest", "preferred"}


def equity_bridge(claims, ctx):
    """EV → vốn chủ. Đúng MỘT cách biểu diễn nợ/tiền và pha loãng; mỗi khoản một lần, cùng phạm vi, INSTANT ngày số dư."""
    c = _ctx(ctx)
    if not isinstance(claims, dict):
        raise Refuse("METADATA_INVALID", "claims phải là dict typed")
    unknown = set(claims) - EQUITY_KEYS
    if unknown:
        raise Refuse("METADATA_INVALID", f"khoản không hỗ trợ: {sorted(unknown)}")
    refs = []

    def m(name, unit="VND_BN"):
        return measure(claims.get(name), name, c, unit=unit, period="BALANCE", refs=refs)
    if "net_debt" in claims and ("gross_debt" in claims or "cash" in claims):
        raise Refuse("CASH_DOUBLE_COUNT_RISK", "khai cả net_debt và gross_debt/cash; tiền mặt có thể bị tính hai lần")
    if "diluted_shares" in claims and ("basic_shares" in claims or "dilutive_shares" in claims):
        raise Refuse("DILUTION_DOUBLE_COUNT_RISK", "khai cả diluted_shares và basic/dilutive; pha loãng có thể tính hai lần")
    if "net_debt" in claims:
        net_debt, rep_debt = m("net_debt"), "NET_DEBT"
    else:
        gross, cash = m("gross_debt"), m("cash")
        if gross < 0 or cash < 0:
            raise Refuse("INVALID_INPUT", "nợ gộp/tiền mặt không âm")
        net_debt, rep_debt = gross - cash, "GROSS_DEBT_MINUS_CASH"
    if "diluted_shares" in claims:
        shares, rep_sh = m("diluted_shares", "MN_SHARES"), "DILUTED_DECLARED"
    else:
        basic, dil = m("basic_shares", "MN_SHARES"), m("dilutive_shares", "MN_SHARES")
        if dil < 0:
            raise Refuse("INVALID_INPUT", "dilutive_shares không âm")
        shares, rep_sh = basic + dil, "BASIC_PLUS_DECLARED_DILUTIVE"
    if shares <= 0:
        raise Refuse("INVALID_INPUT", "số cổ phiếu pha loãng phải dương")
    other = Fraction(0)
    for k in ("minority_interest", "preferred"):
        if k in claims:
            v = m(k)
            if v < 0:
                raise Refuse("INVALID_INPUT", f"{k} không âm")
            other += v
    return {"net_debt": net_debt, "other_claims": other, "diluted_shares": shares,
            "representation": {"debt": rep_debt, "shares": rep_sh, "dilution_method": "DECLARED_NO_TREASURY_METHOD"},
            "input_refs": refs}


# ----------------------------------------------------------------------------- cầu -> dự báo (D06)
def nopat_next_from_bridge(bridge_out, rho, delta_nopat, next_period, ctx):
    """NOPAT_1 = NOPAT_0 + ρ × tái đầu tư ròng_0 + ΔNOPAT_1(Q08). ρ là giả định chuyển kỳ khai rõ; Δ = 0 phải khai rõ."""
    c = context(ctx)
    if not isinstance(bridge_out, dict) or not {"nopat", "net_reinvestment", "bridge_digest", "available_at"} <= set(bridge_out):
        raise Refuse("METADATA_INVALID", "cần kết quả fcff_bridge đã kiểm")
    rho_v, rho_id = assumption(rho, "rho", "RATIO")
    dn = exact(delta_nopat, "delta_nopat_1")
    if _period(next_period, "next_period") != c["next_period"]:
        raise Refuse("PERIOD_SCOPE_MISMATCH", "kỳ dự báo đầu phải liền sau kỳ gốc")
    if bridge_out["nopat"] <= 0:
        raise Refuse("UNSUPPORTED", "NOPAT kỳ gốc không dương: ngoài miền value-driver")
    if not 0 < rho_v <= 1:
        raise Refuse("UNSUPPORTED", "ρ ngoài (0, 1]")
    value = bridge_out["nopat"] + rho_v * bridge_out["net_reinvestment"] + dn
    if value <= 0:
        raise Refuse("UNSUPPORTED", "NOPAT_1 không dương")
    return {"value": value, "unit": "VND_BN", "currency": "VND", "entity": c["entity"], "scope": c["scope"],
            "period": dict(next_period), "available_at": bridge_out["available_at"],
            "provenance": {"kind": "DERIVED_FROM_BRIDGE", "ref": bridge_out["bridge_digest"],
                           "formula": "NOPAT_1 = NOPAT_0 + rho * NR_0 + dNOPAT_1(Q08)",
                           "inputs": {"nopat_0": bridge_out["nopat"], "net_reinvestment_0": bridge_out["net_reinvestment"],
                                      "rho": rho_v, "rho_assumption_id": rho_id, "delta_nopat_1": dn}}}


# ----------------------------------------------------------------------------- mô hình và miền (D01, D03)
def parse_model(spec, ctx):
    c = _ctx(ctx)
    if not isinstance(spec, dict) or spec.get("kind") not in KINDS:
        raise Refuse("INCOMPLETE_UNCERTIFIED_MODEL",
                     "mô hình ngoài lớp đã chứng nhận (STEADY_STATE, TWO_STAGE_LEAD); FIXED_RR dùng dcf() của main")
    if spec.get("discount_basis") != "WACC":
        raise Refuse("BASIS_MISMATCH", "FCFF phải chiết khấu bằng WACC; chi phí vốn chủ chỉ dùng cho dòng tiền vốn chủ")
    m = {"kind": spec["kind"]}
    m["W"], m["W_id"] = assumption(spec.get("wacc"), "wacc", "RATE_PER_YEAR")
    if not 0 < m["W"] <= Fraction(1, 2):
        raise Refuse("UNSUPPORTED", "wacc ngoài (0, 0.5]")
    m["R"], m["R_id"] = assumption(spec.get("roic_new"), "roic_new", "RATE_PER_YEAR")
    if not 0 < m["R"] <= 1:
        raise Refuse("UNSUPPORTED", "roic_new ngoài (0, 1]")
    if spec["kind"] == "TWO_STAGE_LEAD":
        n = spec.get("years")
        if type(n) is not int or not 1 <= n <= MAX_YEARS:
            raise Refuse("INVALID_INPUT", "years phải là int 1..30")
        m["N"] = n
        m["gT"], m["gT_id"] = assumption(spec.get("terminal_growth"), "terminal_growth", "RATE_PER_YEAR")
        if not -Fraction(1, 2) <= m["gT"] <= Fraction(1, 2):
            raise Refuse("UNSUPPORTED", "terminal_growth ngoài [-0.5, 0.5]")
        m["RT"], m["RT_id"] = assumption(spec.get("roic_terminal"), "roic_terminal", "RATE_PER_YEAR")
        if not 0 < m["RT"] <= 1:
            raise Refuse("UNSUPPORTED", "roic_terminal ngoài (0, 1]")
        if m["W"] <= m["gT"]:
            raise Refuse("INVALID_INPUT", "WACC phải lớn hơn tăng trưởng dài hạn")
        if not 0 <= m["gT"] / m["RT"] <= RR_MAX:
            raise Refuse("OUTSIDE_DOMAIN", "tỷ lệ tái đầu tư dài hạn g_T/ROIC_T ngoài [0, 1] (miền khai báo)")
    nop = spec.get("nopat_next")
    m["N1"] = measure(nop, "nopat_next", c, unit="VND_BN", period="NEXT_FLOW", kinds=FORECAST_KINDS)
    m["nopat_provenance"] = dict(nop["provenance"])
    if m["N1"] <= 0:
        raise Refuse("UNSUPPORTED", "NOPAT_1 không dương: ngoài miền value-driver; cần phương pháp khác")
    return m


def domain_check(m, g_lo, g_hi):
    """D01: MỘT hàm cho xuôi (g_lo = g_hi = g) và ngược. Vi phạm cứng ⇒ Refuse; trả lý do cần xem xét (sàn chênh lệch)."""
    if g_lo < G_FLOOR:
        raise Refuse("OUTSIDE_DOMAIN", "G_FLOOR: g < -0,10, dưới sàn miền khai báo")
    if g_hi / m["R"] > RR_MAX:
        raise Refuse("OUTSIDE_DOMAIN", "SELF_FINANCING: g/ROIC_new > 1, tái đầu tư ròng vượt NOPAT (miền khai báo)")
    if m["kind"] == "STEADY_STATE" and m["W"] - g_hi <= 0:
        raise Refuse("OUTSIDE_DOMAIN", "STEADY_STATE: W - g <= 0")
    spread = m["W"] - (g_hi if m["kind"] == "STEADY_STATE" else m["gT"])
    return ["SPREAD_BELOW_FLOOR"] if spread < SPREAD_FLOOR else []


def ev_direct(m, g):
    """EV(g) bằng tổng dòng tiền trực tiếp (Fraction): xuôi, residual, đối chiếu đa thức."""
    W = m["W"]
    if m["kind"] == "STEADY_STATE":
        return m["N1"] * (1 - g / m["R"]) / (W - g), None
    N, gT = m["N"], m["gT"]
    disc = [Fraction(1)]
    for _ in range(N):
        disc.append(disc[-1] / (1 + W))
    nop = [m["N1"] * (1 + g) ** (t - 1) for t in range(1, N + 1)]
    flows = [nop[t - 1] * (1 - g / m["R"]) for t in range(1, N)] + [nop[-1] * (1 - gT / m["RT"])]
    tv = nop[-1] * (1 + gT) * (1 - gT / m["RT"]) / (W - gT)
    pv_flows = sum((f * disc[t] for t, f in enumerate(flows, 1)), Fraction(0))
    return pv_flows + tv * disc[N], {"flows": flows, "pv_terminal": tv * disc[N], "pv_flows": pv_flows}


def stability(m, g):
    """D03: một hàm, cùng nghĩa ở xuôi và ở từng nghiệm ngược. Không cấp quyền quyết định."""
    ev, parts = ev_direct(m, g)
    reasons = []
    spread = m["W"] - (g if m["kind"] == "STEADY_STATE" else m["gT"])
    if spread < SPREAD_FLOOR:
        reasons.append("SPREAD_BELOW_FLOOR")
    frac = parts["pv_terminal"] / ev if parts is not None and ev > 0 else None
    if frac is not None and frac > TERMINAL_CAP:
        reasons.append("TERMINAL_FRACTION_ABOVE_CAP")
    if ev <= 0:
        reasons.append("EV_NONPOSITIVE")
    return {"g": g, "enterprise_value": ev, "pv_terminal_fraction": frac, "spread": spread,
            "reinvestment_rate": g / m["R"], "reasons": reasons}


def _input_digest(m, eq, c):
    return _digest({"model": {k: v for k, v in m.items()}, "equity": {k: eq[k] for k in ("net_debt", "other_claims",
                                                                                       "diluted_shares")},
                    "ctx": {k: v for k, v in c.items() if k != "cutoff"}})


def forward(spec, claims, ctx, g):
    """Giá trị theo một g giả định. Từ chối có cấu trúc; NEEDS_REVIEW vẫn kèm số để xem xét."""
    try:
        c = context(ctx)
        m = parse_model(spec, c)
        g = exact(g, "growth")
        eq = equity_bridge(claims, c)
        domain_check(m, g, g)
        st = stability(m, g)
        ev = st["enterprise_value"]
        parts = ev_direct(m, g)[1]
        equity = ev - eq["net_debt"] - eq["other_claims"]
        reasons = list(st["reasons"])
        if equity <= 0:
            reasons.append("EQUITY_NONPOSITIVE: không kẹp về 0, không dùng cho quyết định")
        return {**COMMON, "status": "NEEDS_REVIEW" if any(r in REVIEW_CODES for r in reasons) else "OK",
                "reasons": reasons, "kind": m["kind"], "growth": g, "enterprise_value": ev, "equity_value": equity,
                "value_per_share": equity * 1000 / eq["diluted_shares"], "net_debt": eq["net_debt"],
                "other_claims": eq["other_claims"], "diluted_shares": eq["diluted_shares"],
                "pv_terminal_fraction": st["pv_terminal_fraction"],
                "fcff_path": None if parts is None else parts["flows"], "stability": st, "domain_rule": DOMAIN_RULE,
                "nopat_next_provenance": m["nopat_provenance"], "input_digest": _input_digest(m, eq, c),
                "units": dict(UNITS), "timing": TIMING}
    except Refuse as exc:
        return {**COMMON, "status": exc.status, "reason": exc.reason, "domain_rule": DOMAIN_RULE}


# ----------------------------------------------------------------------------- đa thức hữu tỷ, Sturm, Yun (D05)
def _trim(p):
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def _add(a, b):
    n = max(len(a), len(b))
    return _trim([(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(n)])


def _scale(a, k):
    return _trim([k * x for x in a])


def _mul(a, b):
    if not a or not b:
        return []
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return _trim(out)


def _deriv(a):
    return _trim([i * a[i] for i in range(1, len(a))])


def _divmod(a, b):
    a, b = _trim(a), _trim(b)
    if not b:
        raise ZeroDivisionError
    quo = [Fraction(0)] * max(len(a) - len(b) + 1, 1)
    rem = list(a)
    while len(rem) >= len(b) and rem:
        k = len(rem) - len(b)
        q = rem[-1] / b[-1]
        quo[k] = q
        rem = _trim([rem[i] - (q * b[i - k] if 0 <= i - k < len(b) else 0) for i in range(len(rem))])
    return _trim(quo), rem


def _divexact(a, b):
    quo, rem = _divmod(a, b)
    if rem:
        raise Refuse("INTERNAL_INCONSISTENCY", "phép chia đa thức không chính xác trong phân rã square-free")
    return quo


def _monic(a):
    return _scale(a, 1 / a[-1]) if a else []


def _gcd(a, b):
    a, b = _trim(a), _trim(b)
    while b:
        a, b = b, _divmod(a, b)[1]
    return _monic(a)


def _eval(a, x):
    v = Fraction(0)
    for k in reversed(a):
        v = v * x + k
    return v


def _sign(x):
    return (x > 0) - (x < 0)


def _sturm(p):
    seq = [p, _deriv(p)]
    while seq[-1]:
        r = _divmod(seq[-2], seq[-1])[1]
        if not r:
            break
        seq.append(_scale(r, -1))
    return [s for s in seq if s]


def _var(seq, x):
    signs = [s for s in (_sign(_eval(p, x)) for p in seq) if s]
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def _count(seq, a, b):
    """Số nghiệm phân biệt trong (a, b] của đa thức square-free sinh ra dãy Sturm seq."""
    return _var(seq, a) - _var(seq, b)


def _check_size(p):
    if len(p) - 1 > MAX_DEGREE:
        raise Refuse("INCOMPLETE_UNCERTIFIED_MODEL", f"bậc {len(p) - 1} vượt giới hạn {MAX_DEGREE}; không chứng nhận")
    if any(k.numerator.bit_length() > MAX_COEFF_BITS or k.denominator.bit_length() > MAX_COEFF_BITS for k in p):
        raise Refuse("INCOMPLETE_UNCERTIFIED_MODEL", "hệ số vượt giới hạn độ dài số; không chứng nhận")


def squarefree_decomposition(p):
    """Yun: p = c · Π f_k^k, f_k square-free, monic, đôi một nguyên tố cùng nhau. Trả [(k, f_k)] với bậc f_k ≥ 1."""
    p = _trim([Fraction(x) for x in p])
    _check_size(p)
    if len(p) <= 1:
        return []
    p = _monic(p)
    dp = _deriv(p)
    a0 = _gcd(p, dp)
    b, c = _divexact(p, a0), _divexact(dp, a0)
    d = _add(c, _scale(_deriv(b), -1))
    out, k = [], 1
    while len(b) > 1:
        a = _gcd(b, d)
        if len(a) > 1:
            out.append((k, a))
        b, c = _divexact(b, a), _divexact(d, a)
        d = _add(c, _scale(_deriv(b), -1))
        k += 1
        if k > MAX_DEGREE + 1:
            raise Refuse("INCOMPLETE_UNCERTIFIED_MODEL", "phân rã square-free vượt ngân sách")
    if sum(j * (len(f) - 1) for j, f in out) != len(p) - 1:
        raise Refuse("INTERNAL_INCONSISTENCY", "phân rã square-free không đủ bậc")
    return out


def certify_roots(p, a, b):
    """Mọi nghiệm phân biệt của p trong [a, b], cô lập bằng Sturm, bội theo nhân tử Yun đúng điểm/khoảng.

    p ≡ 0 ⇒ continuum; p hằng khác 0 ⇒ không nghiệm có chứng minh; vượt giới hạn ⇒ INCOMPLETE_UNCERTIFIED_MODEL.
    """
    p = _trim([Fraction(x) for x in p])
    _check_size(p)
    if not p:
        return {"continuum": True, "roots": [], "proof": "ZERO_POLYNOMIAL", "degree": None}
    if len(p) == 1:
        return {"continuum": False, "roots": [], "proof": "CONSTANT_NONZERO", "degree": 0}
    parts = squarefree_decomposition(p)
    sf = [Fraction(1)]
    for _, f in parts:
        sf = _mul(sf, f)
    found = []
    if len(sf) == 2:                                          # nhân tử bậc 1: nghiệm hữu tỷ chính xác
        r = -sf[0] / sf[1]
        found = [(r, r)] if a <= r <= b else []
        seq = _sturm(sf)
    else:
        seq = _sturm(sf)
        if _eval(sf, a) == 0:
            found.append((a, a))
        stack, steps = [(a, b, _count(seq, a, b))], 0
        while stack:
            lo, hi, cnt = stack.pop()
            steps += 1
            if steps > MAX_STEPS:
                raise Refuse("INCOMPLETE_UNCERTIFIED_MODEL", "vượt ngân sách cô lập nghiệm; không kết luận đủ nghiệm")
            if cnt == 0:
                continue
            if cnt == 1:
                inner = 0
                while hi - lo > TOL and _eval(sf, hi) != 0:
                    mid = (lo + hi) / 2
                    inner += 1
                    if inner > 100 * MAX_STEPS:
                        raise Refuse("INCOMPLETE_UNCERTIFIED_MODEL", "vượt ngân sách tinh chỉnh")
                    if _count(seq, lo, mid) == 1:
                        hi = mid
                    else:
                        lo = mid
                found.append((hi, hi) if _eval(sf, hi) == 0 else (lo, hi))
                continue
            mid = (lo + hi) / 2
            stack.append((mid, hi, _count(seq, mid, hi)))
            stack.append((lo, mid, _count(seq, lo, mid)))
    found.sort()
    out = []
    for lo, hi in found:
        is_exact = lo == hi
        if is_exact:
            ks = [k for k, f in parts if _eval(f, lo) == 0]
        else:
            ks = [k for k, f in parts if _count(_sturm(f), lo, hi) == 1]
        if len(ks) != 1:
            raise Refuse("INTERNAL_INCONSISTENCY", "bội nghiệm không xác định duy nhất trên khoảng cô lập")
        out.append({"lo": lo, "hi": hi, "exact": is_exact, "multiplicity": ks[0],
                    "at_boundary": is_exact and (lo == a or lo == b)})
    return {"continuum": False, "roots": out, "sturm_length": len(seq), "degree": len(p) - 1,
            "squarefree_factors": [(k, len(f) - 1) for k, f in parts]}


def ev_poly(m):
    """Đa thức EV(g) (TWO_STAGE_LEAD), hệ số hữu tỷ; dựng độc lập với ev_direct và được đối chiếu."""
    W, N, gT = m["W"], m["N"], m["gT"]
    x = [Fraction(1), Fraction(1)]
    xp = [[Fraction(1)]]
    for _ in range(N):
        xp.append(_mul(xp[-1], x))
    qd = [Fraction(1)]
    for _ in range(N):
        qd.append(qd[-1] / (1 + W))
    lin = [Fraction(1), -1 / m["R"]]
    p = []
    for t in range(1, N):
        p = _add(p, _scale(_mul(lin, xp[t - 1]), m["N1"] * qd[t]))
    tail = m["N1"] * (1 - gT / m["RT"]) * qd[N] * (1 + (1 + gT) / (W - gT))
    return _add(p, _scale(xp[N - 1], tail))


def monotone_theorem(m, a):
    """TWO_STAGE_LEAD: sign(ROIC_new - W) và sign(g_T (ROIC_T - W)) cùng dấu (hoặc một bằng 0) và a > -1/(N-1)
    ⇒ EV đơn điệu. N = 1 hoặc A = B = 0 ⇒ EV hằng theo g (CONSTANT_IN_G), tách khỏi MONOTONE (P07)."""
    if m["kind"] == "STEADY_STATE":
        s = _sign(1 - m["W"] / m["R"])
        return {"basis": "dEV/dg = NOPAT_1 (1 - W/ROIC)/(W - g)^2", "slope_sign": s, "holds": True,
                "shape": "CONSTANT_IN_G" if s == 0 else "MONOTONE"}
    if m["N"] == 1:
        return {"basis": "N = 1: EV không phụ thuộc g", "holds": True, "domain_ok": True, "shape": "CONSTANT_IN_G",
                "value_creation_sign_explicit": None, "value_creation_sign_terminal": None}
    sa = _sign(m["R"] - m["W"])
    sb = _sign(m["gT"]) * _sign(m["RT"] - m["W"])
    domain_ok = m["N"] <= 2 or a > Fraction(-1, m["N"] - 1)
    same = sa * sb >= 0
    return {"value_creation_sign_explicit": sa, "value_creation_sign_terminal": sb, "domain_ok": domain_ok,
            "holds": same and domain_ok, "shape": ("CONSTANT_IN_G" if sa == 0 and sb == 0 else
                                                  "MONOTONE" if same and domain_ok else "NOT_GUARANTEED")}


def _target(target, c, eq, refs):
    if not isinstance(target, dict) or len(set(target) & {"price", "enterprise_value"}) != 1 or len(target) != 1:
        raise Refuse("METADATA_INVALID", "target phải là đúng một trong {price, enterprise_value}")
    if "price" in target:
        price = price_measure(target["price"], c, refs)
        return price * eq["diluted_shares"] / 1000 + eq["net_debt"] + eq["other_claims"], price
    ev_t, _ = assumption(target["enterprise_value"], "enterprise_value", "VND_BN")
    if ev_t <= 0:
        raise Refuse("INVALID_INPUT", "EV mục tiêu phải dương")
    return ev_t, None


def reverse(spec, claims, ctx, target, domain):
    """Mọi g trong [g_lo, g_hi] làm EV(g) = EV từ giá; chứng nhận toán học tách khỏi tính ổn định từng nghiệm."""
    try:
        c = context(ctx)
        m = parse_model(spec, c)
        if not isinstance(domain, dict) or set(domain) != {"g_lo", "g_hi"}:
            raise Refuse("METADATA_INVALID", "domain phải là {g_lo, g_hi}")
        a, b = exact(domain["g_lo"], "g_lo"), exact(domain["g_hi"], "g_hi")
        if not a < b:
            raise Refuse("INVALID_INPUT", "miền g phải có g_lo < g_hi")
        eq = equity_bridge(claims, c)
        ev_t, price = _target(target, c, eq, [])
        review = domain_check(m, a, b)
        if review:
            raise Refuse("NEEDS_REVIEW", "SPREAD_BELOW_FLOOR: chênh lệch W - g dưới sàn giấy 1/100 của main")
        if m["kind"] == "STEADY_STATE":
            p = _trim([m["N1"] - ev_t * m["W"], -m["N1"] / m["R"] + ev_t])     # tử số; W - g > 0 trên miền
        else:
            p = _add(ev_poly(m), [-ev_t])
            for g_chk in (a, b, (a + b) / 2):
                if _eval(p, g_chk) + ev_t != ev_direct(m, g_chk)[0]:
                    raise Refuse("INTERNAL_INCONSISTENCY", "đa thức và tổng trực tiếp lệch nhau")
        proof = monotone_theorem(m, a)
        cert = certify_roots(p, a, b)
        if proof.get("holds") and proof["shape"] == "MONOTONE" and not cert["continuum"] and len(p) > 2:
            if certify_roots(_deriv(p), a, b)["roots"]:
                raise Refuse("INTERNAL_INCONSISTENCY", "định lý đơn điệu và đếm nghiệm đạo hàm mâu thuẫn")
        dp = _deriv(p)
        roots = []
        for r in cert["roots"]:
            mid = (r["lo"] + r["hi"]) / 2
            st = stability(m, mid)
            flags = (["BOUNDARY_ROOT"] if r["at_boundary"] else []) + \
                    (["TANGENT_ROOT"] if r["multiplicity"] % 2 == 0 else []) + \
                    (["ROOT_WITH_MULTIPLICITY"] if r["multiplicity"] > 1 else [])
            roots.append({"g_lo": r["lo"], "g_hi": r["hi"], "g_mid": mid, "exact": r["exact"],
                          "multiplicity": r["multiplicity"], "at_boundary": r["at_boundary"],
                          "residual_ev_vnd_bn_at_mid": ev_direct(m, mid)[0] - ev_t,
                          "value_slope_sign": _sign(_eval(dp, mid)) if r["multiplicity"] == 1 and dp else 0,
                          "reinvestment_rate_at_root": mid / m["R"], "stability": st, "root_flags": flags,
                          "eligibility": "NEEDS_REVIEW" if st["reasons"] or flags else "STABLE_FOR_DIAGNOSTIC"})
        if cert["continuum"]:
            status = "ROOT_CONTINUUM"
        elif not roots:
            status = "NO_ROOT_PROVEN"
        else:
            status = "UNIQUE_ROOT" if len(roots) == 1 else "MULTIPLE_ROOTS"
        if not roots:
            elig = {"status": "NOT_APPLICABLE", "reasons": ["giá không mang thông tin về g trong mô hình này"
                                                            if cert["continuum"] else "không có nghiệm trong miền"]}
        elif all(r["eligibility"] == "STABLE_FOR_DIAGNOSTIC" for r in roots):
            elig = {"status": "ALL_ROOTS_STABLE", "reasons": []}
        else:
            elig = {"status": "ROOTS_NEED_REVIEW",
                    "reasons": sorted({x for r in roots for x in r["stability"]["reasons"] + r["root_flags"]})}
        flags = sorted({x for r in roots for x in r["root_flags"]})
        return {**COMMON, "status": status, "eligibility": elig, "flags": flags, "kind": m["kind"], "domain": [a, b],
                "target_enterprise_value": ev_t, "target_price": price, "roots": roots,
                "distinct_root_count": len(roots), "proof": proof,
                "certificate": {"method": "Sturm trên phần square-free, bội theo phân rã Yun đúng điểm/khoảng, hệ số hữu tỷ",
                                "degree": cert.get("degree"), "tolerance": TOL,
                                "sturm_length": cert.get("sturm_length")},
                "domain_rule": DOMAIN_RULE, "nopat_next_provenance": m["nopat_provenance"],
                "input_digest": _input_digest(m, eq, c), "reasons": []}
    except Refuse as exc:
        return {**COMMON, "status": exc.status, "reason": exc.reason, "roots": None, "flags": [], "domain_rule": DOMAIN_RULE}


# ----------------------------------------------------------------------------- đối soát đường tường minh (D06)
def reconcile_explicit_path(spec, claims, ctx, g, *, deltas):
    """Thay hai kỳ đầu bằng ΔFCFF/ΔNOPAT tường minh (Q08) rồi tiếp nối cùng mô hình. Chỉ đối soát: KHÔNG cộng vào EV chính.

    deltas = [{nopat, fcff} kỳ 1, {nopat, fcff} kỳ 2]; NOPAT_1 của spec đã gồm ΔNOPAT_1, nên mức cơ sở B1 = NOPAT_1 - ΔNOPAT_1.
    """
    try:
        c = context(ctx)
        m = parse_model(spec, c)
        if m["kind"] != "TWO_STAGE_LEAD" or m["N"] < 3:
            raise Refuse("UNSUPPORTED", "đối soát hai kỳ cần TWO_STAGE_LEAD với N >= 3")
        g = exact(g, "growth")
        equity_bridge(claims, c)
        domain_check(m, g, g)
        if not isinstance(deltas, (list, tuple)) or len(deltas) != 2 or not all(isinstance(d, dict) for d in deltas):
            raise Refuse("METADATA_INVALID", "deltas phải là hai kỳ {nopat, fcff}")
        d = [{k: exact(x.get(k), f"delta_{k}_{i}") for k in ("nopat", "fcff")} for i, x in enumerate(deltas, 1)]
        W, R, N, gT, RT = m["W"], m["R"], m["N"], m["gT"], m["RT"]
        b1 = m["N1"] - d[0]["nopat"]
        if b1 <= 0:
            raise Refuse("UNSUPPORTED", "NOPAT_1 cơ sở không dương")
        primary, parts = ev_direct(m, g)
        base = dict(m, N1=b1)
        flows_b = ev_direct(base, g)[1]["flows"]
        flows = [flows_b[0] + d[0]["fcff"], flows_b[1] + d[1]["fcff"]]
        nop = b1 * (1 + g) + d[1]["nopat"]
        for t in range(3, N + 1):
            nop *= 1 + g
            flows.append(nop * (1 - (g / R if t < N else gT / RT)))
        disc = [Fraction(1)]
        for _ in range(N):
            disc.append(disc[-1] / (1 + W))
        tv = nop * (1 + gT) * (1 - gT / RT) / (W - gT)
        recon = sum((f * disc[t] for t, f in enumerate(flows, 1)), Fraction(0)) + tv * disc[N]
        explicit = sum((flows[t - 1] - parts["flows"][t - 1]) * disc[t] for t in (1, 2))
        return {**COMMON, "status": "OK", "role": "RECONCILIATION_ONLY_NOT_ADDED",
                "method": "Q08_EXPLICIT_TWO_PERIODS_PLUS_SAME_MODEL_CONTINUATION", "growth": g, "base_nopat_1": b1,
                "primary_enterprise_value": primary, "reconciliation_enterprise_value": recon,
                "difference": recon - primary,
                "components": {"explicit_periods_pv_difference": explicit,
                               "continuation_pv_difference": recon - primary - explicit},
                "note": "Chênh lệch là phần phương pháp chính một NOPAT_1 không biểu diễn (trễ, phòng hộ hết hạn, ΔNWC "
                        "một lần); không chọn phương pháp đúng, không trung bình"}
    except Refuse as exc:
        return {**COMMON, "status": exc.status, "reason": exc.reason, "role": "RECONCILIATION_ONLY_NOT_ADDED"}
