"""Lát cắt Q06 → Q08 → Q09 → Q10: consumer READ-ONLY duy nhất, SYNTHETIC ONLY, diagnostic_only. Không phải engine mới.

Nối đúng API công khai, không sửa bên nào:
  * Q06 V3 đóng băng: `FactStore.known_observations`, `constraints.interp_from`, `paper.resolve_key` (khóa kinh tế đầy đủ),
    `FactStore.status` (chiều bằng chứng as-of), `paper.running_code_pins`;
  * Q08 `macro_bridge` (cơ chế FX/lãi suất hai kỳ, cầu theo kỳ, baseline `scenarios.propagate` theo kỳ);
  * Q09 `valuation_constrained` (TWO_STAGE_LEAD từ NOPAT_1 dẫn xuất từ cầu đã kiểm; xuôi/ngược/đối soát);
  * Q10 `experience.evaluate_application` với BH-21/25/48 của sổ hiện hành (cấp NHỚ, không nâng).

Không ghi store, không gọi evaluator/PaperDesk/cổng Q07, không khóa giả thuyết, không ghi Ledger, không hành động hay khối
lượng. Thiếu/mơ hồ/tương lai/sai đơn vị ⇒ BLOCKED có lý do. Hợp đồng: docs/Q08Q10_INTEGRATION.md.
"""
import argparse
from datetime import date
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
import pathlib
import sys

from . import macro_bridge as M
from . import valuation_constrained as V
from .valuation import dcf, expectation_surface, implied_growth
from .experience import (ApplicabilityContext, ExceptionCheck, ExceptionCondition,
                         ExperienceApplication, ExperienceRule, SourceAttribution, evaluate_application)
from .q0607.constraints import interp_from
from .q0607.facts_v2 import FactStore, FactVersion, LineItem, Locator, Period, Times, ts
from .q0607.paper import resolve_key, running_code_pins
from .q0607.registry import DocMeta
from .q0607.synth import populate
from .q0607.units import Quantity, Rounding, Unit

ADAPTER_VERSION = "q08q10-slice-2"           # lệnh 12: miền 1+p/1+v, truyền lý do Q08→Q09, ngữ nghĩa g, đối soát lãi
CARD_SCHEMA = "Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2"
SUPERSEDED_SCHEMAS = ("Q08Q10_SYNTHETIC_ANALYSIS_CARD_v1",)
BLOCKED_NOTES = {"UNKNOWN": "thiếu tham số cơ chế: không tính, không gán 0",
                 "OUTSIDE_DOMAIN": "ngoài miền mô hình tuyến tính (1+p > 0, 1+v > 0 mọi kỳ): không tính kịch bản, không clamp",
                 "UNSUPPORTED": "cơ chế không xác định cho exposure này: fail closed, không phải dữ liệu thiếu"}
ROOT = pathlib.Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "library/kinh_nghiem/SO_KINH_NGHIEM.md"
ENTITY, SCOPE, NAMESPACE = "SYNTH_STEEL", "CONSOLIDATED", "SYNTHETIC"
BASE_START, BASE_END = "2025-01-01", "2025-12-31"
DEMO_CUTOFF = "2026-04-15T09:00:00+07:00"
SCENARIO_IDS = ("BASELINE", "S1_IMPORT_PARITY", "S2_DOMESTIC_COMPETITION")
PERIODS = M.PERIOD_LABELS
LESSONS = ("BH-21", "BH-25", "BH-48")
MACRO_IDS = ("A_FX_BASE", "A_FX_SHOCK", "A_RATE_REF_BASE", "A_RATE_SHOCK")
LIMITS = {"economic_edge": "NOT_VALIDATED", "real_case": "REAL_CASE_PIT_ADAPTER_NOT_READY", "real_case_authorized": False,
          "causal_attribution": "NOT_IDENTIFIED", "decision_authorized": False, "diagnostic_only": True,
          "q07_gate": "NOT_INVOKED_UNCHANGED", "namespace": NAMESPACE, "evidence": "SYNTHETIC_UNVERIFIED",
          "ledger_written": False, "money_or_api": "CLOSED"}
UNIT_DEFS = {"VND_BN": ("money", "VND", 9), "USD_MN": ("money", "USD", 6), "RATIO": ("ratio", None, 0),
             "MN_SHARES": ("shares", None, 6)}
# tên -> (báo cáo, dòng, cơ sở kỳ, đơn vị, giá trị fixture)
FACT_SPECS = {
    "revenue": ("B02", "10", "FY", "VND_BN", "60000"),
    "revenue_domestic": ("NOTE_SEGMENT", "REV_DOM", "FY", "VND_BN", "42000"),
    "revenue_export": ("NOTE_SEGMENT", "REV_EXP", "FY", "VND_BN", "18000"),
    "revenue_export_usd": ("NOTE_SEGMENT", "REV_EXP_USD", "FY", "USD_MN", "720"),
    "import_cost": ("NOTE_COST", "IMPORT_MATERIALS", "FY", "VND_BN", "30000"),
    "import_cost_usd": ("NOTE_COST", "IMPORT_MATERIALS_USD", "FY", "USD_MN", "1200"),
    "other_cash_opex": ("NOTE_COST", "OTHER_CASH_OPEX", "FY", "VND_BN", "15000"),
    "da": ("B03", "02", "FY", "VND_BN", "5000"),
    "capex_cash": ("B03", "21", "FY", "VND_BN", "-9000"),
    "chg_receivables": ("B03", "09", "FY", "VND_BN", "-1000"),
    "chg_inventory": ("B03", "10", "FY", "VND_BN", "-1500"),
    "chg_payables": ("B03", "11", "FY", "VND_BN", "1000"),
    "interest_expense": ("B02", "23", "FY", "VND_BN", "1750"),
    "cit_rate": ("NOTE_TAX", "CIT_RATE", "FY", "RATIO", "0.2"),
    "cash": ("B01", "110", "INSTANT", "VND_BN", "5000"),
    "receivables": ("B01", "130", "INSTANT", "VND_BN", "7000"),
    "inventory": ("B01", "140", "INSTANT", "VND_BN", "8000"),
    "payables": ("B01", "311", "INSTANT", "VND_BN", "5000"),
    "debt_fixed": ("NOTE_DEBT", "FIXED_PRINCIPAL", "INSTANT", "VND_BN", "15000"),
    "debt_floating": ("NOTE_DEBT", "FLOATING_PRINCIPAL", "INSTANT", "VND_BN", "10000"),
    "debt_fixed_rate": ("NOTE_DEBT", "FIXED_RATE", "INSTANT", "RATIO", "0.07"),
    "debt_floating_spread": ("NOTE_DEBT", "FLOATING_SPREAD", "INSTANT", "RATIO", "0.02"),
    "shares_out": ("NOTE_SHARES", "SHARES_OUT", "INSTANT", "MN_SHARES", "6000"),
    "dilutive_shares": ("NOTE_SHARES", "DILUTIVE_POTENTIAL", "INSTANT", "MN_SHARES", "150"),
}
ASSUMPTION_UNITS = {"A_FX_BASE": "VND_PER_USD", "A_FX_SHOCK": "FRACTION", "A_RATE_REF_BASE": "RATE_PER_YEAR",
                    "A_RATE_SHOCK": "RATE_PER_YEAR", "A_HEDGE_RATIO": "FRACTION", "A_RHO": "RATIO",
                    "A_WACC": "RATE_PER_YEAR", "A_ROIC_NEW": "RATE_PER_YEAR", "A_GT": "RATE_PER_YEAR",
                    "A_RT": "RATE_PER_YEAR", "A_G_FORWARD": "RATE_PER_YEAR", "A_DA_SHOCK": "VND_BN",
                    "A_CAPEX_SHOCK": "VND_BN"}
SCENARIO_PARAM_UNITS = {"pass_through": "FRACTION", "pass_through_lag_periods": "PERIODS", "demand_elasticity": "ELASTICITY"}
ALLOWED_EXACT_KEYS = frozenset({"target_enterprise_value", "target_price",   # định danh đại lượng, không phải lệnh/khối lượng
                                "implied_growth_quantity"})                     # tên trường do lệnh 12 chỉ định
FORBIDDEN_KEY_TOKENS = frozenset({"mean", "average", "avg", "point", "recommend", "recommendation", "action", "buy", "sell",
                                  "target", "quantity", "order", "trade"})


# ----------------------------------------------------------------------------- tuần tự hóa tất định
def exact_str(x):
    """Thập phân hữu hạn chính xác nếu mẫu số chỉ có ước 2, 5; ngược lại 'p/q' tối giản."""
    x = Fraction(x)
    d, k = x.denominator, 0
    for p in (2, 5):
        e = 0
        while d % p == 0:
            d //= p
            e += 1
        k = max(k, e)
    if d != 1:
        return f"{x.numerator}/{x.denominator}"
    digits = str(abs(x.numerator) * 10 ** k // x.denominator).rjust(k + 1, "0")
    s = digits if k == 0 else (digits[:-k] + "." + digits[-k:]).rstrip("0").rstrip(".")
    return ("-" + s) if x < 0 else s


def decimal12(x):
    return format(Decimal(Fraction(x).numerator) / Decimal(Fraction(x).denominator), ".12f")


def ser(o):
    """Fraction/Decimal -> chuỗi chính xác; int, bool, str, None giữ nguyên; float không hữu hạn -> repr (không NaN JSON)."""
    if isinstance(o, bool) or o is None or isinstance(o, (str, int)):
        return o
    if isinstance(o, float):
        return o if math.isfinite(o) else repr(o)
    if isinstance(o, (Fraction, Decimal)):
        return exact_str(o)
    if isinstance(o, dict):
        return {str(k): ser(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [ser(v) for v in o]
    if hasattr(o, "isoformat"):
        return o.isoformat()
    raise TypeError(type(o).__name__)


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def jsha(obj) -> str:
    return hashlib.sha256(canon(obj)).hexdigest()


# ----------------------------------------------------------------------------- fixture synthetic SYNTH_STEEL (public API Q06)
def steel_fixture():
    """(versions, docmeta, known_at) cho một báo cáo năm FY2025 hư cấu, ghi 30/03/2026. SYNTHETIC ONLY, không phải số thật."""
    doc = hashlib.sha256(b"SYNTHETIC_STEEL_FY2025_ANNUAL_REPORT").hexdigest()
    times = Times("2026-03-28T09:00:00+07:00", "2026-03-30T08:00:00+07:00", "2026-03-30T10:00:00+07:00",
                  "2026-03-30T10:05:00+07:00")
    versions = {}
    for name, (st, row, basis, unit, value) in FACT_SPECS.items():
        start = BASE_START if basis == "FY" else BASE_END
        dim, ccy, scale = UNIT_DEFS[unit]
        versions[name] = FactVersion(
            NAMESPACE, ENTITY, LineItem(st, "TT200", row), Period(start, BASE_END, basis), SCOPE,
            Quantity(Decimal(value), Unit(dim, ccy, scale)),
            Locator(doc, 1, st, f"row {row}", row, "FY2025", f"{start}..{BASE_END}|{basis}", SCOPE),
            times, "SYNTHETIC_STEEL_FY2025", "deterministic_tool", relation="ORIGINAL", authority="ISSUER",
            rounding=Rounding("EXACT", 0))
    return versions, [DocMeta(doc, BASE_END, SCOPE, "SYNTHETIC_FILING_INDEX")], {doc: times.recorded_at}


def build_store(versions, docmeta, known_at):
    return populate(FactStore(NAMESPACE), versions, docmeta, known_at)


def demo_store():
    return build_store(*steel_fixture())


def _a(value, unit, kind, why, **extra):
    return {"value": value, "unit": unit, "kind": kind, "rationale": why, **extra}


def demo_assumptions():
    """Giả định synthetic có nhãn. Không phải dự báo FX/lãi suất (BH-48), không hiệu chỉnh."""
    sa, sc = "SYNTHETIC_ASSUMPTION", "SCENARIO_ASSUMPTION"
    return {
        "A_FX_BASE": _a("25000", "VND_PER_USD", sa, "tỷ giá bình quân FY2025 giả định; đối chiếu với tỷ giá ngầm định Q06"),
        "A_FX_SHOCK": _a("0.10", "FRACTION", sc, "VND mất giá 10% so với USD từ đầu FY2026; kịch bản, không dự báo"),
        "A_RATE_REF_BASE": _a("0.05", "RATE_PER_YEAR", sa, "lãi tham chiếu gốc giả định"),
        "A_RATE_SHOCK": _a("0.02", "RATE_PER_YEAR", sc, "lãi tham chiếu +2 điểm % từ đầu FY2026; kịch bản"),
        "A_HEDGE_RATIO": _a("0.5", "FRACTION", sa, "phòng hộ kỳ hạn 50% vị thế USD ròng, chỉ FY2026, forward = tỷ giá gốc",
                            periods=["FY2026"]),
        "A_DEBT_FIXED_MATURITY": _a("FY2026", "PERIOD_LABEL", sa, "tranche cố định đáo hạn cuối FY2026, tái tài trợ"),
        "A_DA_SHOCK": _a("0", "VND_BN", sa, "D&A không đổi theo cú sốc (khai rõ, không mặc định)"),
        "A_CAPEX_SHOCK": _a("0", "VND_BN", sa, "Capex không đổi theo cú sốc (khai rõ, không mặc định)"),
        "A_RHO": _a("0.12", "RATIO", sa, "lợi suất trên tái đầu tư ròng FY2025 (chuyển kỳ NOPAT_0 -> NOPAT_1)"),
        "A_WACC": _a("0.10", "RATE_PER_YEAR", sa, "WACC giả định; WACC theo cú sốc lãi là giả định riêng ở lưới nhạy"),
        "A_ROIC_NEW": _a("0.15", "RATE_PER_YEAR", sa, "ROIC trên vốn mới giai đoạn 1"),
        "A_GT": _a("0.03", "RATE_PER_YEAR", sa, "tăng trưởng dài hạn"),
        "A_RT": _a("0.12", "RATE_PER_YEAR", sa, "ROIC dài hạn"),
        "A_YEARS": _a(5, "YEARS", sa, "số năm giai đoạn 1"),
        "A_G_FORWARD": _a("0.05", "RATE_PER_YEAR", sc, "g giả định cho định giá xuôi"),
        "A_REVERSE_DOMAIN": _a({"g_lo": "-0.05", "g_hi": "0.15"}, "RATE_PER_YEAR", sa, "miền g khai báo cho giải ngược"),
        "scenarios": {
            "S1_IMPORT_PARITY": {
                "label": "đối thủ cũng nhập khẩu: giá nội địa theo ngang giá nhập khẩu, trễ một kỳ",
                "pass_through": _a("0.9", "FRACTION", sc, "chuyển 90% chi phí nhập khẩu giao ngay vào giá nội địa"),
                "pass_through_lag_periods": _a(1, "PERIODS", sc, "hợp đồng giá năm: hiệu lực từ FY2027"),
                "demand_elasticity": _a("-0.5", "ELASTICITY", sc, "cầu nội địa ít co giãn")},
            "S2_DOMESTIC_COMPETITION": {
                "label": "cạnh tranh với nhà sản xuất tích hợp trong nước: chuyển giá thấp, ngay",
                "pass_through": _a("0.2", "FRACTION", sc, "chuyển 20% chi phí nhập khẩu giao ngay"),
                "pass_through_lag_periods": _a(0, "PERIODS", sc, "giá điều chỉnh ngay FY2026"),
                "demand_elasticity": _a("-1.5", "ELASTICITY", sc, "cầu nội địa co giãn do có hàng thay thế")},
        },
        "excluded_channels": {
            "RATE_TO_DEMAND": "UNKNOWN: không có độ co giãn cầu theo lãi suất; không gán 0 ngầm",
            "EXPORT_PRICING_TO_MARKET": "UNKNOWN: giá xuất khẩu USD giữ nguyên theo giả định, chưa mô hình hóa phản ứng",
            "FX_ON_DEBT": "NOT_APPLICABLE: dữ kiện Q06 cho nợ bằng VND",
        },
        "sensitivity": {"wacc": ["0.09", "0.10", "0.11"], "roic_new": ["0.12", "0.15", "0.18"],
                        "note": "W = 0,11 đại diện giả định WACC theo cú sốc lãi; không suy từ lãi vay"},
    }


def demo_price():
    return {"value": "12800", "unit": "VND_PER_SHARE", "currency": "VND", "entity": ENTITY, "price_date": "2026-04-14",
            "available_at": "2026-04-14T15:30:00+07:00",
            "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": "synthetic:price:SYNTH_STEEL:2026-04-14"}}


def load_ledger(path=None):
    """Sổ kinh nghiệm hiện hành qua parser đã kiểm toán `tools.experience_audit.parse_lessons`; ghim SHA-256."""
    from tools.experience_audit import parse_lessons      # lớp CLI/đọc sổ; mã phân tích không phụ thuộc tools
    data = pathlib.Path(path or LEDGER_PATH).read_bytes()
    rows = parse_lessons(data.decode("utf-8"))
    return {"sha256": hashlib.sha256(data).hexdigest(), "lesson_ids": sorted(r.id for r in rows),
            "rows": {r.id: {"source": r.source, "lesson": r.lesson, "question": r.question, "tier": r.source_tier,
                            "line_number": r.line_number,
                            "row_sha256": hashlib.sha256(r.original_line.encode("utf-8")).hexdigest()}
                     for r in rows if r.id in LESSONS}}


# ----------------------------------------------------------------------------- Q06 as-of
def read_q06(store, cutoff):
    """Mỗi dữ kiện qua `resolve_key` với khóa đầy đủ; chỉ nhận RESOLVED. Trả (facts, blocked)."""
    frame = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(cutoff)}
    facts, blocked = {}, []
    for name, (st, row, basis, unit, _) in FACT_SPECS.items():
        dim, ccy, scale = UNIT_DEFS[unit]
        start = BASE_START if basis == "FY" else BASE_END
        r = resolve_key(frame, (st, row, basis), (start, BASE_END), cutoff, store, ENTITY, SCOPE, ccy or "NONE", dim=dim)
        if r["status"] == "NONE":
            same_line = [i for i in frame.values() if (i.statement, i.row_code, i.basis, i.p_start, i.p_end, i.entity,
                                                       i.scope) == (st, row, basis, start, BASE_END, ENTITY, SCOPE)]
            blocked.append(f"{'UNIT_MISMATCH' if same_line else 'NOT_AVAILABLE'}:{name}")
            continue
        if r["status"] == "AMBIGUOUS":
            blocked.append(f"AMBIGUOUS:{name}:" + ",".join(r["reasons"][:3]))
            continue
        head = r["head"]
        v = store.versions[head.fid]
        status = store.status(head.fid, at=cutoff)
        if any(s in ("CONTRADICTED", "CONFLICTED") for s in status.values()):
            blocked.append(f"EVIDENCE_CONTRADICTED:{name}")
            continue
        facts[name] = {"value": Fraction(head.base()) / 10 ** scale, "unit": unit, "key": list(v.key),
                       "version_id": head.fid, "doc_sha256": head.doc, "available_at": v.times.available_at,
                       "recorded_at": v.times.recorded_at, "resolution": "RESOLVED", "candidates": r["candidates"],
                       "evidence_status": status, "evidence_label": "SYNTHETIC_UNVERIFIED"}
    return facts, blocked


def _derive(f):
    out = {}

    def put(name, value, unit, formula, inputs):
        out[name] = {"value": value, "unit": unit, "formula": formula, "inputs": list(inputs)}
    put("ebit", f["revenue"]["value"] - f["import_cost"]["value"] - f["other_cash_opex"]["value"] - f["da"]["value"],
        "VND_BN", "revenue - import_cost - other_cash_opex - da (EBIT trước khoản tài chính)",
        ("revenue", "import_cost", "other_cash_opex", "da"))
    put("capex", -f["capex_cash"]["value"], "VND_BN", "-capex_cash (B03.21 in dấu chi)", ("capex_cash",))
    put("delta_nwc", -(f["chg_receivables"]["value"] + f["chg_inventory"]["value"] + f["chg_payables"]["value"]), "VND_BN",
        "-(chg_receivables + chg_inventory + chg_payables)", ("chg_receivables", "chg_inventory", "chg_payables"))
    put("gross_debt", f["debt_fixed"]["value"] + f["debt_floating"]["value"], "VND_BN", "debt_fixed + debt_floating",
        ("debt_fixed", "debt_floating"))
    put("net_debt", out["gross_debt"]["value"] - f["cash"]["value"], "VND_BN", "gross_debt - cash", ("gross_debt", "cash"))
    put("diluted_shares", f["shares_out"]["value"] + f["dilutive_shares"]["value"], "MN_SHARES",
        "shares_out + dilutive_shares (pha loãng do người khai; không treasury method)", ("shares_out", "dilutive_shares"))
    put("nwc_ratio", (f["receivables"]["value"] + f["inventory"]["value"] - f["payables"]["value"]) / f["revenue"]["value"],
        "RATIO", "(receivables + inventory - payables) / revenue; giữ không đổi (giả định)",
        ("receivables", "inventory", "payables", "revenue"))
    put("domestic_allocation", f["revenue_domestic"]["value"] / f["revenue"]["value"], "RATIO",
        "revenue_domestic / revenue (phân bổ chi phí nhập khẩu theo tỷ trọng doanh thu, giả định)",
        ("revenue_domestic", "revenue"))
    return out


# ----------------------------------------------------------------------------- giả định
def _assumptions(a):
    """Kiểm nhãn/đơn vị/số; vĩ mô phải là giả định (BH-48). Trả (giá trị, blocked)."""
    vals, blocked = {}, []
    if not isinstance(a, dict):
        return vals, ["METADATA_INVALID:assumptions"]

    def one(aid, obj, unit, *, macro=False, integer=False):
        if not isinstance(obj, dict) or not {"value", "unit", "kind"} <= set(obj):
            blocked.append(f"MISSING_INPUT:{aid}")
            return None
        if obj["kind"] not in V.ASSUMPTION_KINDS:
            blocked.append(f"{'MACRO_INPUT_NOT_ASSUMPTION' if macro else 'CLAIM_NOT_ACCEPTED'}:{aid}")
            return None
        if obj["unit"] != unit:
            blocked.append(f"UNIT_MISMATCH:{aid}")
            return None
        if integer:
            if type(obj["value"]) is not int or obj["value"] < 0:
                blocked.append(f"INVALID_INPUT:{aid}")
                return None
            return obj["value"]
        try:
            return V.exact(obj["value"], aid)
        except V.Refuse as exc:
            blocked.append(f"{exc.status}:{aid}")
            return None
    for aid, unit in ASSUMPTION_UNITS.items():
        vals[aid] = one(aid, a.get(aid), unit, macro=aid in MACRO_IDS)
    vals["A_YEARS"] = one("A_YEARS", a.get("A_YEARS"), "YEARS", integer=True)
    mat = a.get("A_DEBT_FIXED_MATURITY")
    if not isinstance(mat, dict) or mat.get("kind") not in V.ASSUMPTION_KINDS or mat.get("value") not in PERIODS:
        blocked.append("INVALID_INPUT:A_DEBT_FIXED_MATURITY")
    else:
        vals["A_DEBT_FIXED_MATURITY"] = mat["value"]
    hedge = a.get("A_HEDGE_RATIO")
    vals["hedge_periods"] = hedge.get("periods") if isinstance(hedge, dict) else None
    dom = a.get("A_REVERSE_DOMAIN")
    if not isinstance(dom, dict) or dom.get("kind") not in V.ASSUMPTION_KINDS or not isinstance(dom.get("value"), dict):
        blocked.append("INVALID_INPUT:A_REVERSE_DOMAIN")
    else:
        vals["A_REVERSE_DOMAIN"] = dom["value"]
    scen = a.get("scenarios")
    vals["scenarios"] = {}
    for sid in SCENARIO_IDS[1:]:
        s = scen.get(sid) if isinstance(scen, dict) else None
        if not isinstance(s, dict):
            blocked.append(f"MISSING_INPUT:scenario:{sid}")
            continue
        params = {}
        for k, unit in SCENARIO_PARAM_UNITS.items():
            params[k] = None if k not in s else one(f"{sid}.{k}", s[k], unit, integer=(k == "pass_through_lag_periods"))
        vals["scenarios"][sid] = params
    sens = a.get("sensitivity")
    try:
        vals["sensitivity"] = {k: [V.exact(x, f"sensitivity.{k}") for x in sens[k]] for k in ("wacc", "roic_new")}
    except (V.Refuse, KeyError, TypeError):
        blocked.append("INVALID_INPUT:sensitivity")
    return vals, blocked


def _rate(aid, a, unit="RATE_PER_YEAR"):
    return {"value": exact_str(a[aid]) if not isinstance(a[aid], int) else a[aid], "unit": unit, "assumption_id": aid,
            "kind": "SYNTHETIC_ASSUMPTION"}


# ----------------------------------------------------------------------------- Q10
def q10_specs(*, roic_new, rate_shock):
    """Đặc tả BH-21/25/48: điều kiện, ngoại lệ, phản ví dụ, phép thử quan sát. Tách nguyên văn khỏi `_q10` (delta Q05–Q10)
    để lớp chuỗi đọc phản ví dụ mà không chép đặc tả; nội dung và thứ tự không đổi."""
    macro_refs = tuple(f"ASSUMPTION:{a}" for a in MACRO_IDS)
    return {
        "BH-21": dict(
            rule_id="EXP-Q10-BH21-CREDIT-STATE-v1",
            required=("Q06:debt_fixed", "Q06:debt_floating", "MARKET:CREDIT_CONDITIONS_ASOF"),
            exception=("NO_RATE_SENSITIVE_DEBT_IN_HORIZON", "Toàn bộ nợ cố định quá horizon: trạng thái lãi suất không đổi chi phí lãi"),
            check=(False, ("Q06:debt_floating",)),
            applicability="Doanh nghiệp phi tài chính có nợ thả nổi hoặc đáo hạn trong horizon; trạng thái ghi tại ngày cutoff",
            counterexample="Nợ cố định dài hạn và tiền mặt ròng dương: chu kỳ tín dụng ít tác động trong horizon",
            observable_test="Bộ dữ liệu điều kiện tín dụng/lãi suất được ghim, có quyền dùng, mốc as-of trước cutoff",
            falsifiable="Dữ liệu điều kiện tín dụng ghim as-of có cho thấy thắt chặt tại cutoff không? Nếu cho thấy nới lỏng, "
                        f"tiền đề tái tài trợ với lãi tham chiếu +{exact_str(rate_shock)} của kịch bản bị phản bác.",
            effect="Lịch lãi vay chỉ là số học kịch bản; không kết luận vị trí chu kỳ tín dụng hay hướng lãi suất."),
        "BH-25": dict(
            rule_id="EXP-Q10-BH25-BASE-RATE-v1",
            required=("Q06:revenue", "PEER:ROIC_PERSISTENCE_COHORT_ASOF"),
            exception=("COHORT_NOT_COMPARABLE", "Nhóm so sánh khác ngành, khác chế độ kế toán hoặc chưa trưởng thành"),
            check=(None, ("PEER:ROIC_PERSISTENCE_COHORT_ASOF",)),
            applicability="Ước lượng độ bền ROIC/tăng trưởng của doanh nghiệp thép phi tài chính từ nhóm so sánh có quyền",
            counterexample="Doanh nghiệp có lợi thế chi phí riêng có thể giữ ROIC vượt tỷ lệ nền của ngành",
            observable_test=f"Tỷ lệ doanh nghiệp cùng ngành giữ ROIC trên vốn mới >= {exact_str(roic_new)} trong 5 năm, "
                            "cohort khóa thời điểm",
            falsifiable=f"Trong cohort trưởng thành, khóa thời điểm, bao nhiêu doanh nghiệp thép giữ ROIC trên vốn mới >= "
                        f"{exact_str(roic_new)}? Tỷ lệ thấp làm giả định ROIC_new = {exact_str(roic_new)} kém hợp lý.",
            effect="Không có tỷ lệ nền: các nghiệm g không được xếp hạng theo độ hợp lý; base_rate = UNKNOWN, không tạo prior."),
        "BH-48": dict(
            rule_id="EXP-Q10-BH48-MACRO-AS-ASSUMPTION-v1",
            required=macro_refs,
            exception=("MACRO_INPUT_IS_PINNED_OBSERVATION", "Đầu vào là quan sát as-of đã ghim chứ không phải dự báo"),
            check=(False, macro_refs),
            applicability="Mọi đầu vào FX/lãi suất của thẻ phân tích synthetic",
            counterexample="Tỷ giá đã công bố trước cutoff là dữ kiện, không phải dự báo, nếu có nguồn ghim",
            observable_test="Mỗi đầu vào vĩ mô mang nhãn SYNTHETIC/SCENARIO_ASSUMPTION; gắn nhãn khác thì thẻ bị chặn",
            falsifiable="Có giá trị FX/lãi suất nào trong thẻ là dự báo hay dữ kiện mà không mang nhãn giả định không? "
                        "Nếu có, nhãn BH-48 bị vi phạm và thẻ phải BLOCKED.",
            effect="Kịch bản FX/lãi suất chỉ là giả định có điều kiện; kết quả Q08/Q09 không phải dự báo vĩ mô."),
    }


def _q10(ledger, facts, assumption_ids, cutoff_date, *, roic_new, rate_shock):
    ctx = ApplicabilityContext("VN", "STEEL", "NON_FINANCIAL", "FUNDAMENTAL_RESEARCH", 730, cutoff_date)
    available = sorted({f"Q06:{n}" for n in facts} | {f"ASSUMPTION:{a}" for a in assumption_ids})
    specs = q10_specs(roic_new=roic_new, rate_shock=rate_shock)
    out = {}
    for lid in LESSONS:
        row, sp = ledger["rows"][lid], specs[lid]
        author, title = row["source"].split(", ", 1)
        rule = ExperienceRule(
            id=sp["rule_id"], lesson_ids=(lid,), question=row["question"],
            source=SourceAttribution("NHỚ", author, title), markets=("VN",), sectors=("STEEL",),
            business_types=("NON_FINANCIAL",), strategy_families=("FUNDAMENTAL_RESEARCH",), min_horizon_days=90,
            max_horizon_days=1825, applicability=sp["applicability"],
            exceptions=(ExceptionCondition(*sp["exception"]),), counterexample=sp["counterexample"],
            observable_test=sp["observable_test"], required_fact_ids=sp["required"], conflicting_lesson_ids=(),
            conflict_search_note="Cột 'Ngược với' của sổ ghi '—'; không có bài BH đối lập được khai cho câu hỏi này")
        app = ExperienceApplication(rule.id, ctx, sp["required"],
                                    (ExceptionCheck(sp["exception"][0], sp["check"][0], sp["check"][1]),), ())
        ev = evaluate_application(rule, app, available_fact_ids=available, known_lesson_ids=ledger["lesson_ids"])
        entry = {"lesson_id": lid, "rule_id": rule.id, "source_tier": row["tier"], "ledger_row_sha256": row["row_sha256"],
                 "claimed_author": author, "claimed_title": title, "status": ev.status, "reasons": list(ev.reasons),
                 "question": ev.question, "ledger_question": row["question"], "attribution_status": ev.attribution_status,
                 "profitability_status": ev.profitability_status, "financial_fact_verified": ev.financial_fact_verified,
                 "execution_authorized": ev.execution_authorized,
                 "conditions": [sp["applicability"], f"{sp['exception'][0]}: {sp['exception'][1]}"],
                 "required_evidence": list(sp["required"]),
                 "missing_evidence": sorted(set(sp["required"]) - set(available)),
                 "falsifiable_question": sp["falsifiable"], "effect_on_analysis": sp["effect"],
                 "probability_adjustment": "NONE", "decision_effect": "NONE"}
        if lid == "BH-25":
            entry.update(base_rate="UNKNOWN", prior_created=False)
        out[lid] = entry
    return {"ledger_sha256": ledger["sha256"], "lessons": out, "completeness": "PARTIAL_3_LESSONS_NOT_Q10_COMPLETE",
            "note": "Chỉ áp dụng cho câu hỏi nghiên cứu; không học lại sách, không tăng quota, không nâng cấp nguồn"}


# ----------------------------------------------------------------------------- thẻ
def code_pins():
    here = pathlib.Path(__file__).resolve().parent
    mods = ("valuation_constrained.py", "macro_bridge.py", "q08q10_slice.py", "scenarios.py", "valuation.py",
            "experience.py", "facts.py")
    return {"modules": {m: hashlib.sha256((here / m).read_bytes()).hexdigest() for m in mods},
            "q0607": running_code_pins()}


def input_pins(store, cutoff, assumptions, price, ledger):
    return {"cutoff": cutoff, "store_head_at_cutoff": store.head_at(cutoff), "assumptions_sha256": jsha(ser(assumptions)),
            "price_sha256": jsha(ser(price)), "ledger_sha256": ledger.get("sha256") if isinstance(ledger, dict) else None}


def _finish(card, store, cutoff, assumptions, price, ledger):
    card["trace"] = {"code_pins": code_pins(), "input_pins": input_pins(store, cutoff, assumptions, price, ledger)}
    card = ser(card)
    card["card_sha256"] = jsha(card)
    return card


def _typed(value, unit, period, avail, kind, ref):
    return {"value": value, "unit": unit, "currency": V.UNIT_CURRENCY[unit], "entity": ENTITY, "scope": SCOPE,
            "period": period, "available_at": avail, "provenance": {"kind": kind, "ref": ref}}


# ----------------------------------------------------------------------------- dựng đầu vào Q08/Q09 dùng chung
# Tách nguyên văn từ `analyze` (delta Q05–Q10): thẻ chẩn đoán và lớp quyết định giấy gọi CÙNG mã dựng cầu FCFF, khoản
# vốn chủ, cơ chế kịch bản và đặc tả mô hình; không có bản chép thứ hai.
def valuation_context(valuation_date, cutoff):
    return {"entity": ENTITY, "scope": SCOPE, "currency": "VND",
            "base_period": {"start": BASE_START, "end": BASE_END, "basis": "FY"}, "balance_date": BASE_END,
            "valuation_date": valuation_date, "cutoff": cutoff}


def next_period():
    return {"start": "2026-01-01", "end": "2026-12-31", "basis": "FY"}


def _from_fact(facts, name, unit, period):
    f = facts[name]
    return _typed(f["value"], unit, period, f["available_at"], "Q06_RESOLVED_SYNTHETIC", f["version_id"])


def _from_derived(facts, d, name, unit, period):
    avail = max((facts[i]["available_at"] for i in d[name]["inputs"] if i in facts), key=ts)
    return _typed(d[name]["value"], unit, period, avail, "DERIVED_FROM_Q06", "q06-derived:" + "+".join(d[name]["inputs"]))


def bridge_inputs(facts, d):
    fy = {"start": BASE_START, "end": BASE_END, "basis": "FY"}
    return {"ebit": _from_derived(facts, d, "ebit", "VND_BN", fy), "tax_rate": _from_fact(facts, "cit_rate", "RATIO", fy),
            "da": _from_fact(facts, "da", "VND_BN", fy), "capex": _from_derived(facts, d, "capex", "VND_BN", fy),
            "delta_nwc": _from_derived(facts, d, "delta_nwc", "VND_BN", fy),
            "interest_expense": _from_fact(facts, "interest_expense", "VND_BN", fy)}


def equity_claims(facts, d):
    bal = {"start": BASE_END, "end": BASE_END, "basis": "INSTANT"}
    return {"gross_debt": _from_derived(facts, d, "gross_debt", "VND_BN", bal),
            "cash": _from_fact(facts, "cash", "VND_BN", bal),
            "basic_shares": _from_fact(facts, "shares_out", "MN_SHARES", bal),
            "dilutive_shares": _from_fact(facts, "dilutive_shares", "MN_SHARES", bal)}


def mechanisms(a):
    mechs = {"BASELINE": None}
    for sid in SCENARIO_IDS[1:]:
        p = a["scenarios"][sid]
        mechs[sid] = dict(p, hedge_ratio=a["A_HEDGE_RATIO"], hedge_periods=a["hedge_periods"])
    return mechs


def forward_spec(a, n1, wacc=None, roic=None):
    s = {"kind": "TWO_STAGE_LEAD", "discount_basis": "WACC", "nopat_next": n1, "years": a["A_YEARS"],
         "wacc": _rate("A_WACC", a), "roic_new": _rate("A_ROIC_NEW", a), "terminal_growth": _rate("A_GT", a),
         "roic_terminal": _rate("A_RT", a)}
    if wacc is not None:
        s["wacc"] = dict(s["wacc"], value=exact_str(wacc), assumption_id="SENS_WACC")
    if roic is not None:
        s["roic_new"] = dict(s["roic_new"], value=exact_str(roic), assumption_id="SENS_ROIC_NEW")
    return s


def analyze(store, *, cutoff, assumptions, price, ledger):
    """Thẻ phân tích synthetic có phiên bản. Read-only: không ghi store, không sửa đầu vào."""
    card = {"schema": CARD_SCHEMA, "adapter_version": ADAPTER_VERSION, "limits": dict(LIMITS)}
    blocked = []
    try:
        cut = ts(cutoff)
    except (ValueError, TypeError):
        return _finish(dict(card, status="BLOCKED", blocked_reasons=["METADATA_INVALID:cutoff"]), store, DEMO_CUTOFF,
                       assumptions, price, ledger)
    a, b_a = _assumptions(assumptions)
    blocked += b_a
    if not isinstance(price, dict) or not isinstance(price.get("price_date"), str):
        blocked.append("METADATA_INVALID:price")
        valuation_date = None
    else:
        valuation_date = price["price_date"]
        try:
            if ts(price["available_at"]) > cut:
                blocked.append("AS_OF_VIOLATION:price")
            if date.fromisoformat(valuation_date) > cut.date() or valuation_date < BASE_END:
                blocked.append("AS_OF_VIOLATION:price_date")
        except (ValueError, TypeError, KeyError):
            blocked.append("METADATA_INVALID:price")
    if not isinstance(ledger, dict) or set(ledger.get("rows", {})) != set(LESSONS) or any(
            r.get("tier") != "NHỚ" for r in ledger["rows"].values()):
        blocked.append("LEDGER_ROWS_INVALID:BH-21/25/48 phải có trong sổ hiện hành ở cấp NHỚ")
    facts, b_q6 = read_q06(store, cutoff)
    blocked += b_q6
    stub = None
    if valuation_date and not any(x.startswith(("AS_OF_VIOLATION:price_date", "METADATA_INVALID:price")) for x in blocked):
        stub = (date.fromisoformat(valuation_date) - date.fromisoformat(BASE_END)).days
    card["as_of"] = {"cutoff": cutoff, "valuation_date": valuation_date, "balance_date": BASE_END,
                     "base_period": {"start": BASE_START, "end": BASE_END, "basis": "FY"}, "forecast_periods": list(PERIODS),
                     "store_head_at_cutoff": store.head_at(cutoff), "timing_convention": V.TIMING,
                     "stub_days_not_modeled": stub}
    card["q06"] = {"facts": facts, "api": "FactStore.known_observations + constraints.interp_from + paper.resolve_key",
                   "trust_added": False}
    card["assumptions"] = assumptions
    expo = None
    if not b_q6:
        card["q06"]["derived"] = d = _derive(facts)
        if a.get("A_FX_BASE") is not None:
            try:
                expo = M.exposures({k: facts[k]["value"] for k in M.EXPOSURE_ITEMS}, a["A_FX_BASE"])
            except V.Refuse as exc:
                blocked.append(f"{exc.status}:{exc.reason}")
    if blocked:
        card.update(status="BLOCKED", blocked_reasons=sorted(set(blocked)))
        return _finish(card, store, cutoff, assumptions, price, ledger)

    # ---------------- Q08
    ctx = valuation_context(valuation_date, cutoff)
    bridge_in = bridge_inputs(facts, d)
    try:
        base_br = V.fcff_bridge(bridge_in, ctx)
    except V.Refuse as exc:
        card.update(status="BLOCKED", blocked_reasons=[f"{exc.status}:fcff_bridge:{exc.reason}"])
        return _finish(card, store, cutoff, assumptions, price, ledger)
    tax = base_br["tax_rate"]
    base_levels = {k: base_br[k] for k in M.BRIDGE_ITEMS}
    mechs = mechanisms(a)
    q08 = {"mechanism_version": M.MECHANISM_VERSION, "causal_status": M.CAUSAL_STATUS,
           "base_bridge": {k: base_br[k] for k in ("ebit", "tax_rate", "nopat", "da", "capex", "delta_nwc", "fcff",
                                                   "net_reinvestment", "reinvestment_rate", "flags", "bridge_digest")},
           "level_basis": "FY2025_STRUCTURE_HELD", "exposure_scaling": "NOT_APPLIED",
           "shock": {"fx": a["A_FX_SHOCK"], "fx_base": a["A_FX_BASE"], "rate": a["A_RATE_SHOCK"],
                     "start": "FY2026", "label": "SCENARIO_ASSUMPTION_NOT_FORECAST"},
           "excluded_channels": assumptions.get("excluded_channels", {}), "scenarios": {}}
    paths, comparisons = {}, {}
    for sid in SCENARIO_IDS:
        declared = "NO_SHOCK" if mechs[sid] is None else {
            "label": assumptions["scenarios"][sid].get("label"), **{k: mechs[sid][k] for k in M.MECHANISM_PARAMS},
            "hedge_ratio": mechs[sid]["hedge_ratio"], "hedge_periods": mechs[sid]["hedge_periods"]}
        try:
            mo = M.mechanism_deltas(expo, a["A_FX_SHOCK"], mechs[sid])
            if mo["status"] != "OK":                      # UNKNOWN / OUTSIDE_DOMAIN / UNSUPPORTED: chặn cả kịch bản
                q08["scenarios"][sid] = {
                    "status": mo["status"], "reason": mo.get("reason") or "MISSING_MECHANISM_PARAMETERS: "
                    + ",".join(mo.get("missing", [])), "missing": mo.get("missing", []),
                    "violations": mo.get("violations", []), "mechanism": declared,
                    "note": BLOCKED_NOTES.get(mo["status"], "kịch bản bị chặn")}
                comparisons[sid] = {"status": f"NOT_COMPUTED_Q08_{mo['status']}"}
                continue
            path = M.scenario_path(base_levels, mo, d["nwc_ratio"]["value"], tax, da_shock=a["A_DA_SHOCK"],
                                   capex_shock=a["A_CAPEX_SHOCK"])
            comparisons[sid] = M.propagate_comparison(expo, a["A_FX_SHOCK"], mechs[sid], mo)
        except V.Refuse as exc:
            q08["scenarios"][sid] = {"status": exc.status, "reason": exc.reason, "missing": [], "violations": [],
                                     "mechanism": declared, "note": BLOCKED_NOTES.get(exc.status, "kịch bản bị chặn")}
            comparisons[sid] = {"status": f"NOT_COMPUTED_Q08_{exc.status}"}
            continue
        paths[sid] = path
        per = {}
        for label, row in path.items():
            per[label] = {"contributions": row["contributions"], "delta_revenue": row["delta_revenue"],
                          "domestic_price_change": row["domestic_price_change"],
                          "domestic_volume_change": row["domestic_volume_change"],
                          "bridge": dict(row["bridge"], level_basis="FY2025_STRUCTURE_HELD")}
        entry = {"status": "OK", "mechanism": declared, "periods": per, "refutation_conditions": []}
        if mechs[sid] is not None:
            for label, row in path.items():
                entry["refutation_conditions"].append({
                    "observable": "domestic_realized_price_change_vs_FY2025", "period": label,
                    "scenario_implied_value": row["domestic_price_change"],
                    "refuted_if": "quan sát khác dấu hoặc lệch quá dung sai đã khóa trước khi quan sát",
                    "tolerance": "UNSPECIFIED_REQUIRES_PROTOCOL_BEFORE_OBSERVATION"})
        q08["scenarios"][sid] = entry
    q08["interest_schedule"] = M.interest_schedule(
        {"fixed": facts["debt_fixed"]["value"], "floating": facts["debt_floating"]["value"],
         "fixed_rate": facts["debt_fixed_rate"]["value"], "floating_spread": facts["debt_floating_spread"]["value"]},
        a["A_RATE_REF_BASE"], a["A_RATE_SHOCK"], a["A_DEBT_FIXED_MATURITY"])
    fact = facts["interest_expense"]
    sched = facts["debt_fixed"]["value"] * facts["debt_fixed_rate"]["value"] \
        + facts["debt_floating"]["value"] * (a["A_RATE_REF_BASE"] + facts["debt_floating_spread"]["value"])
    q08["interest_schedule"]["fy2025_fact_check"] = {          # N2: đối soát có trạng thái; không truyền vào FCFF/WACC
        "interest_expense_fact": {"value": fact["value"], "period": {"start": BASE_START, "end": BASE_END, "basis": "FY"},
                                  "version_id": fact["version_id"], "evidence_label": fact["evidence_label"]},
        "schedule_at_base_rates": {"value": sched, "basis": "dư nợ 31/12/2025 × (lãi cố định | A_RATE_REF_BASE + spread)",
                                   "inputs": ["debt_fixed", "debt_fixed_rate", "debt_floating", "debt_floating_spread",
                                              "ASSUMPTION:A_RATE_REF_BASE"]},
        "difference": sched - fact["value"],
        "status": "CONSISTENT_AT_DECLARED_BASIS" if sched == fact["value"] else "MISMATCH_NEEDS_REVIEW",
        "comparability": "dòng chảy FY2025 so với dư nợ cuối kỳ và lãi tham chiếu giả định cho kỳ dự báo: khớp không chứng "
                         "minh lịch đúng, lệch không tự kết luận dữ kiện sai",
        "effect_on_fcff_wacc": "NONE"}
    q08["propagate_comparison"] = {
        "baseline_function": "decision_support.scenarios.propagate", "scenarios": {
            sid: (c["periods"] if c.get("status") == "OK" else c) for sid, c in comparisons.items() if sid != "BASELINE"},
        "value_added_note": "propagate tái tạo thay đổi mức bậc nhất theo kỳ (trễ 1 + 365·L, cạnh âm cho phòng hộ hết hạn); "
                            "macro_bridge chỉ thêm tương tác chính xác, ΔNWC theo kỳ, cầu EBIT→NOPAT→FCFF, tách lãi vay, "
                            "thiếu ⇒ UNKNOWN. propagate không phải tổng FCFF nhiều kỳ."}
    card["q08"] = q08

    # ---------------- Q09
    claims = equity_claims(facts, d)
    nxt = next_period()
    g_fwd = a["A_G_FORWARD"]
    q09 = {"model_version": V.MODEL_VERSION, "primary_method": "Q09_TWO_STAGE_LEAD_FROM_Q08_NOPAT1",
           "reconciliation_method": "Q08_EXPLICIT_TWO_PERIODS_PLUS_SAME_MODEL_CONTINUATION",
           "interpretation_guard": "NO_ROOT_AVERAGING_ROOTS_ARE_NOT_MARKET_BELIEF",
           "transition_formula": "NOPAT_1 = NOPAT_0 + rho * NR_0 + dNOPAT_1(Q08 FY2026)", "scenarios": {},
           "sensitivity": {"rule": "DOMAIN_G_HI_CAPPED_AT_ROIC_NEW_DECLARED_MODEL_DOMAIN",
                           "note": assumptions.get("sensitivity", {}).get("note"), "cells": []}}

    def spec_for(n1, wacc=None, roic=None):
        return forward_spec(a, n1, wacc, roic)
    dom = a["A_REVERSE_DOMAIN"]
    for sid in SCENARIO_IDS:
        if sid not in paths:                         # N1: giữ nguyên lý do Q08; không gọi Q09 cho kịch bản bị chặn
            src = q08["scenarios"][sid]
            q09["scenarios"][sid] = {"status": f"NOT_COMPUTED_Q08_{src['status']}", "source_status": src["status"],
                                     "source_reason": src.get("reason"), "missing": src.get("missing", [])}
            continue
        d1, d2 = paths[sid]["FY2026"]["bridge"]["delta"], paths[sid]["FY2027"]["bridge"]["delta"]
        try:
            n1 = V.nopat_next_from_bridge(base_br, _rate("A_RHO", a, "RATIO"), d1["nopat"], nxt, ctx)
        except V.Refuse as exc:
            q09["scenarios"][sid] = {"status": exc.status, "reason": exc.reason}
            continue
        spec = spec_for(n1)
        target = {"price": price}
        q09["scenarios"][sid] = {
            "status": "COMPUTED", "nopat_next": n1, "forward": V.forward(spec, claims, ctx, g_fwd),
            "reverse": V.reverse(spec, claims, ctx, target, dom),
            "reconciliation": V.reconcile_explicit_path(spec, claims, ctx, g_fwd, deltas=[
                {"nopat": d1["nopat"], "fcff": d1["fcff"]}, {"nopat": d2["nopat"], "fcff": d2["fcff"]}])}
        for w in a["sensitivity"]["wacc"]:
            for r in a["sensitivity"]["roic_new"]:
                g_hi = min(V.exact(dom["g_hi"], "g_hi"), r)
                cell_dom = {"g_lo": dom["g_lo"], "g_hi": exact_str(g_hi)}
                rv = V.reverse(spec_for(n1, w, r), claims, ctx, target, cell_dom)
                q09["sensitivity"]["cells"].append({
                    "scenario": sid, "wacc": w, "roic_new": r, "domain": [V.exact(dom["g_lo"], "g_lo"), g_hi],
                    "status": rv["status"], "eligibility": (rv.get("eligibility") or {}).get("status"),
                    "roots_g_decimal": [decimal12(x["g_mid"]) for x in (rv.get("roots") or [])],
                    "roots_multiplicity": [x["multiplicity"] for x in (rv.get("roots") or [])]})
    for sid, sc in q09["scenarios"].items():
        for x in (sc.get("reverse") or {}).get("roots") or []:
            x["g_mid_decimal"] = decimal12(x["g_mid"])
        if sc.get("status") == "COMPUTED" and sc["forward"]["status"] in ("OK", "NEEDS_REVIEW"):
            f, rc = sc["forward"], sc["reconciliation"]
            sc["readable_decimal"] = {               # chỉ để đọc; số chính xác nằm ở forward/reverse/reconciliation
                "nopat_next": decimal12(sc["nopat_next"]["value"]), "enterprise_value": decimal12(f["enterprise_value"]),
                "equity_value": decimal12(f["equity_value"]), "value_per_share": decimal12(f["value_per_share"]),
                "pv_terminal_fraction": decimal12(f["pv_terminal_fraction"]),
                "reconciliation_enterprise_value": decimal12(rc["reconciliation_enterprise_value"])
                if rc["status"] == "OK" else None,
                "reconciliation_difference": decimal12(rc["difference"]) if rc["status"] == "OK" else None}
    base_sc = q09["scenarios"].get("BASELINE", {})
    q09["baseline_main"] = _baseline_main(base_br, d, price, a, nopat_next_baseline=(
        base_sc["nopat_next"]["value"] if base_sc.get("status") == "COMPUTED" else None))
    card["q09"] = q09

    # ---------------- Q10
    card["q10"] = _q10(ledger, facts, [k for k in ASSUMPTION_UNITS if a.get(k) is not None], cut.date().isoformat(),
                       roic_new=a["A_ROIC_NEW"], rate_shock=a["A_RATE_SHOCK"])
    card["status"] = "DIAGNOSTIC_ONLY"
    out = _finish(card, store, cutoff, assumptions, price, ledger)
    bad = sorted({k for k in _keys(out) if k not in ALLOWED_EXACT_KEYS and FORBIDDEN_KEY_TOKENS & set(k.lower().split("_"))})
    if bad:                                                   # bất biến: không bao giờ phát khóa hành động/khối lượng
        raise AssertionError(f"forbidden output keys: {bad}")
    return out


def _baseline_main(base_br, d, price, a, *, nopat_next_baseline=None):
    """Baseline thực của main (`valuation.dcf`/`implied_growth`/`expectation_surface`, float, FCFF tăng trưởng cố định với
    tái đầu tư ngầm định) trên CÙNG giá, nợ ròng, cổ phiếu, WACC, g_T, số năm. Mô hình khác nên chỉ đối chiếu, không chấm đúng/sai.

    Lệnh 12 (E163-2): nghiệm của main là tăng trưởng FCFF, không phải tăng trưởng NOPAT. Ánh xạ sang RR/ROIC chỉ có nghĩa dưới
    giả định phản thực tế (g_NOPAT = g_FCFF, RR ổn định, ROIC_mới cho tái đầu tư, g = ROIC × RR), không phải yêu cầu của baseline."""
    fcff0, rr0, nopat0 = base_br["fcff"], base_br.get("reinvestment_rate"), base_br.get("nopat")
    kw = {"base_fcff": float(fcff0), "years": a["A_YEARS"], "net_debt": float(d["net_debt"]["value"]),
          "shares": float(d["diluted_shares"]["value"] / 1000)}                       # tỷ cp: VND_BN / tỷ cp = VND/cp
    if nopat_next_baseline is None or nopat0 is None or nopat0 <= 0:
        step = {"value": None, "status": "NOT_AVAILABLE", "note": "không có NOPAT_1 BASELINE hoặc NOPAT_0 không dương"}
    else:
        step = {"value": nopat_next_baseline / nopat0 - 1,
                "from": {"measure": "NOPAT_0", "period": "FY2025", "source": "Q06 -> fcff_bridge"},
                "to": {"measure": "NOPAT_1_BASELINE", "period": "FY2026",
                       "source": "chuyển kỳ NOPAT_0 + rho * NR_0 (giả định A_RHO)"},
                "note": "một bước chuyển kỳ, không phải tăng trưởng dài hạn; không so trực tiếp với g FCFF của baseline"}
    out = {"functions": "decision_support.valuation.dcf / implied_growth / expectation_surface (main, không đổi)",
           "model": "FCFF_0 tăng trưởng cố định g trong N năm, tái đầu tư ngầm định; không ràng buộc ROIC",
           "base_fcff_fy2025": fcff0, "base_reinvestment_rate_fy2025": rr0, "nopat_growth_first_step": step}
    if fcff0 <= 0:
        out["status"] = "BASELINE_REJECTS_NONPOSITIVE_FCFF"
        return out
    try:
        fwd = dcf(growth=float(a["A_G_FORWARD"]), discount_rate=float(a["A_WACC"]), terminal_growth=float(a["A_GT"]), **kw)
        rev = implied_growth(float(V.exact(price["value"], "price")), discount_rate=float(a["A_WACC"]),
                             terminal_growth=float(a["A_GT"]), **kw)
        surface = expectation_surface(float(V.exact(price["value"], "price")),
                                      discount_rates=[float(w) for w in a["sensitivity"]["wacc"]],
                                      terminal_growths=[float(a["A_GT"])], decision_screen=True, **kw)
    except ValueError as exc:
        out["status"] = f"BASELINE_REFUSED:{exc}"
        return out
    g = rev.get("growth")
    # Scope reduction: retain the conceptual conditions, never infer numeric RR/ROIC here.
    if rr0 is None:
        roic_reason = "BASE_REINVESTMENT_RATE_UNDEFINED"
    elif rr0 == 0:
        roic_reason = "BASE_REINVESTMENT_RATE_ZERO"
    else:
        roic_reason = "NUMERIC_MAPPING_OMITTED"
    counterfactual = {
        "label": "COUNTERFACTUAL_ONLY_NOT_A_REQUIREMENT", "is_requirement_of_baseline": False,
        "conditions": ["g_NOPAT = g_FCFF (cùng tốc độ)", "RR ổn định qua các kỳ", "ROIC_mới áp dụng cho tái đầu tư ròng",
                       "g = ROIC × RR"],
        "numeric_mapping_status": "NOT_COMPUTED_SCOPE_REDUCED",
        "rr_if_conditions_hold_at_roic_new": None,
        "rr_if_conditions_hold_at_roic_new_reason": "NUMERIC_MAPPING_OMITTED",
        "roic_if_conditions_hold_at_base_rr": None, "roic_if_conditions_hold_at_base_rr_reason": roic_reason,
        "counterexample_note": "NOPAT 100 -> 100 với RR 0,5 -> 0,36 cho FCFF 50 -> 64 (+28%) dù g_NOPAT = 0: g của FCFF "
                               "không suy ra RR hay ROIC bắt buộc"}
    out.update(status="COMPUTED", forward_value_per_share=fwd["value_per_share"],
               forward_pv_terminal_fraction=fwd["pv_terminal_fraction"], implied_growth_status=rev["status"],
               implied_growth_quantity="FCFF", implied_fcff_growth=g, counterfactual_mapping=counterfactual,
               surface=[{"discount_rate": x.get("discount_rate"), "status": x["status"], "growth": x.get("growth")}
                        for x in surface],
               reading="Baseline cho một g của FCFF (tái đầu tư ngầm định, không ràng buộc ROIC); mô hình ràng buộc cho g của "
                       "NOPAT. Hai đại lượng và hai giả định khác nhau; không kết luận mô hình nào đúng, không suy RR bắt buộc, "
                       "không kết luận lợi thế kinh tế.")
    return out


def _keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _keys(v)
    elif isinstance(o, list):
        for v in o:
            yield from _keys(v)


def replay(card, store, *, assumptions, price, ledger):
    """Phát lại từ đầu vào lưu giữ: hash thẻ, pin mã, pin đầu vào, rồi tính lại trùng SHA."""
    if isinstance(card, dict) and card.get("schema") in SUPERSEDED_SCHEMAS:
        return {"status": "CARD_SCHEMA_SUPERSEDED",
                "reasons": [f"{card['schema']} (adapter {card.get('adapter_version')}) có ngữ nghĩa cũ; {CARD_SCHEMA} thay đổi "
                            "miền Q08, truyền lý do Q08->Q09, nghĩa tăng trưởng và đối soát lãi (lệnh 12). Không repin; "
                            "chạy lại analyze với mã hiện hành."]}
    if not isinstance(card, dict) or card.get("schema") != CARD_SCHEMA:
        return {"status": "NOT_A_CARD", "reasons": ["schema"]}
    body = {k: v for k, v in card.items() if k != "card_sha256"}
    if jsha(body) != card.get("card_sha256"):
        return {"status": "CARD_HASH_MISMATCH", "reasons": ["nội dung thẻ không khớp card_sha256"]}
    if card.get("trace", {}).get("code_pins") != code_pins():
        return {"status": "RUNNING_CODE_DIFFERS", "reasons": ["mã đang chạy khác pin trong thẻ; không repin"]}
    cutoff = card["trace"]["input_pins"]["cutoff"]
    pins = ser(input_pins(store, cutoff, assumptions, price, ledger))
    diff = sorted(k for k in pins if pins[k] != card["trace"]["input_pins"].get(k))
    if diff:
        return {"status": "INPUT_PIN_MISMATCH", "reasons": diff}
    again = analyze(store, cutoff=cutoff, assumptions=assumptions, price=price, ledger=ledger)
    if again["card_sha256"] != card["card_sha256"]:
        return {"status": "RECOMPUTATION_DIFFERS", "reasons": ["tính lại cho SHA khác"]}
    return {"status": "REPLAY_MATCH", "reasons": []}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lát cắt Q06→Q08→Q09→Q10 synthetic (diagnostic_only, không hành động)")
    ap.add_argument("--demo", action="store_true", help="chạy fixture SYNTH_STEEL và in thẻ ra stdout")
    args = ap.parse_args(argv)
    if not args.demo:
        ap.error("chỉ hỗ trợ --demo (synthetic); REAL_CASE_PIT_ADAPTER_NOT_READY")
    card = analyze(demo_store(), cutoff=DEMO_CUTOFF, assumptions=demo_assumptions(), price=demo_price(),
                   ledger=load_ledger())
    sys.stdout.write(json.dumps(card, sort_keys=True, ensure_ascii=False, indent=1) + "\n")
    return 0 if card["status"] == "DIAGNOSTIC_ONLY" else 1


if __name__ == "__main__":
    sys.exit(main())
