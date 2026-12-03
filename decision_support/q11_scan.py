"""Q11 — quét cơ hội nghiên cứu trên universe synthetic khóa trước và đo tranh tiên bằng chính sách cố định. SYNTHETIC ONLY.

Hàm thuần, `Fraction` chính xác, không I/O, không gọi upstream. Hợp đồng: docs/Q11_INTEGRATION.md §2–5 (lệnh C1
#148/7384117989; thiết kế khóa #148/7373833730). Đầu ra là thứ tự ưu tiên NGHIÊN CỨU/chẩn đoán, không phải lệnh, không dự
báo lợi nhuận, không xác suất, không hành động/khối lượng. Fail closed trước dữ kiện sai; thiếu/không chắc ⇒ NEEDS_REVIEW.

  gap_s = (V_s − P)/P;  score = min_s gap_s − c;  RESEARCH_PRIORITY nếu score > 0, NO_ROBUST_GAP nếu ≤ 0.
  BLOCKED > NEEDS_REVIEW > điểm. Baseline một kịch bản và comparator không ưu tiên dùng đúng tập eligible, cùng cutoff/kịch bản/phí.
  Tranh tiên: EARLY / LATE_FORCED / NO_TRADE cố định; giá thoát chỉ chấm ex-post; không max(net_late, 0); không nhìn trước.
"""
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import re

from .valuation_constrained import Refuse, exact

SCHEMA_MANIFEST = "Q11_SCAN_MANIFEST_v1"
SCHEMA_RESULT = "Q11_SCAN_RESULT_v1"
SCANNER_VERSION = "q11-scan-1"
MAX_ISSUERS = 4
ISSUER_ID = re.compile(r"SYNTH_[A-Z0-9_]+")
MANIFEST_KEYS = frozenset({"schema", "namespace", "universe_id", "issuers", "cutoff", "valuation_date", "horizon", "scenarios",
                           "baseline_scenario", "cost_rule", "liquidity_rule", "max_price_age_days", "risk_rule", "baseline",
                           "price_unit", "currency", "provenance", "registered_at"})
LABELS = frozenset({"TEST_FIXTURE_ONLY", "UPSTREAM_SYNTH_STEEL_CARD"})
EVIDENCE_KINDS = frozenset({"SYNTHETIC_FIXTURE", "SYNTHETIC_ASSUMPTION", "SCENARIO_ASSUMPTION", "UPSTREAM_CARD_FORWARD",
                            "UPSTREAM_CARD_PRICE", "Q06_RESOLVED_SYNTHETIC", "DERIVED_FROM_BRIDGE", "DERIVED_FROM_Q06"})
REVERSE_INPUT_ERRORS = frozenset({"INVALID_INPUT", "METADATA_INVALID", "UNIT_MISMATCH", "PERIOD_SCOPE_MISMATCH", "AS_OF_VIOLATION",
                                  "CLAIM_NOT_ACCEPTED", "BASIS_MISMATCH", "MISSING_INPUT", "INTERNAL_INCONSISTENCY"})
BASELINE_VERSION = "single-scenario-gap-minus-cost-1"
COMPARATOR_VERSION = "fixed-no-priority-1"
RANKING_RULE = "SCORE_DESC_THEN_ISSUER_ID_TECHNICAL_TIE_NO_ECONOMIC_MEANING"
RAW_LABEL = "RAW_DIAGNOSTIC_NOT_FOR_RANKING"
UTILITY_LABEL = "SIMULATED_UTILITY_NOT_ALPHA"
POLICIES = ("EARLY", "LATE_FORCED", "NO_TRADE")
LIMITS = {"economic_edge": "NOT_VALIDATED", "real_case_authorized": False, "decision_authorized": False,
          "execution_available": False, "causal_attribution": "NOT_IDENTIFIED", "diagnostic_only": True,
          "market_gate": "NOT_INVOKED", "q05_k5_e2e": "NOT_ACCEPTED", "multi_issuer_upstream_e2e": "NOT_ACCEPTED",
          "output_meaning": "RESEARCH_PRIORITY_ORDER_NOT_ORDERS_NOT_RETURN_FORECAST", "namespace": "SYNTHETIC"}


class ScanInvalid(Exception):
    """Manifest hoặc tập bản ghi sai phạm vi: toàn scan không chạy (không có hàng nào được chấm)."""

    def __init__(self, reason, status="MANIFEST_INVALID"):
        super().__init__(f"{status}: {reason}")
        self.status, self.reason = status, reason


# ----------------------------------------------------------------------------- tiện ích
def exact_str(x):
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


def _ser(o, strict=True):
    """Đầu ra (strict): không float. Đầu vào băm (strict=False): float/kiểu lạ ghi dạng chuỗi có tiền tố để vẫn băm được."""
    if isinstance(o, bool) or o is None or isinstance(o, (str, int)):
        return o
    if isinstance(o, (Fraction, Decimal)):
        return exact_str(o)
    if isinstance(o, float):
        if strict:
            raise TypeError("float không được phép trong đầu ra Q11")
        return f"float:{o!r}"
    if isinstance(o, dict):
        return {str(k): _ser(v, strict) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_ser(v, strict) for v in o]
    if strict:
        raise TypeError(type(o).__name__)
    return f"{type(o).__name__}:{o!r}"


def canon(obj, strict=True) -> bytes:
    return json.dumps(_ser(obj, strict), sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def jsha(obj, strict=True) -> str:
    return hashlib.sha256(canon(obj, strict)).hexdigest()


def _ts(value):
    """datetime có múi giờ hoặc None nếu không hợp lệ."""
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None and dt.utcoffset() is not None else None


def _date(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) and date.fromisoformat(value).isoformat() == value else None
    except ValueError:
        return None


def _num(value):
    """(Fraction | None, mã lỗi | None). UNKNOWN ⇒ (None, 'UNKNOWN')."""
    if value == "UNKNOWN":
        return None, "UNKNOWN"
    try:
        return exact(value, "x"), None
    except Refuse as exc:
        return None, exc.status


def _label(v):
    return isinstance(v, str) and v.strip() == v and bool(v)


def _plain(o):
    """Cây JSON chính xác: dict khóa chuỗi, list/tuple, str, int, bool, None. Float/Decimal/Fraction/kiểu lạ ⇒ False.
    Kiểm TRƯỚC khi băm/serialize để lỗi cấu trúc thành phản hồi hợp đồng, không thành TypeError (C1-R1 D3)."""
    if o is None or isinstance(o, (str, int)):             # bool là int
        return True
    if isinstance(o, dict):
        return all(isinstance(k, str) and _plain(v) for k, v in o.items())
    if isinstance(o, (list, tuple)):
        return all(_plain(v) for v in o)
    return False


def _obs_date(dt, cutoff):
    """Ngày quan sát của một mốc có múi giờ: ngày lịch theo UTC offset của cutoff manifest — một quy ước công khai cho
    cả scan (như STALE_PRICE và valuation_date ≤ ngày cutoff). Không lấy ngày UTC hay offset tự viết của từng mốc, nên
    cùng một thời điểm viết ở offset nào cũng cho cùng phán quyết (C1-R1 D4)."""
    return dt.astimezone(cutoff.tzinfo).date()


def _provenance(entry, name, blocked):
    """Một quy tắc nguồn gốc cho giá, kịch bản và ADV: {kind, ref} là nhãn không rỗng, không khoảng trắng ngoài; kind thuộc
    tập chấp nhận (không tự khai VERIFIED). Thiếu/rỗng ⇒ METADATA_INVALID; kind ngoài tập ⇒ CLAIM_NOT_ACCEPTED (C1-R1 D2)."""
    prov = entry.get("provenance")
    if not isinstance(prov, dict) or not _label(prov.get("kind")) or not _label(prov.get("ref")):
        blocked.append(f"METADATA_INVALID:{name}:provenance")
    elif prov["kind"] not in EVIDENCE_KINDS:
        blocked.append(f"CLAIM_NOT_ACCEPTED:{name}")


def _scalar(v):
    """Vô hướng JSON chính xác (str, int, bool, None): chỉ loại này được chuyển nguyên (echo) vào đầu ra."""
    return v is None or isinstance(v, (str, int))


def _echo(v):
    return v if _scalar(v) else None


# ----------------------------------------------------------------------------- manifest
def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ScanInvalid("manifest phải là dict")
    if set(manifest) != MANIFEST_KEYS:
        raise ScanInvalid(f"tập trường manifest sai: thiếu {sorted(MANIFEST_KEYS - set(manifest), key=str)}, "
                          f"thừa {sorted(set(manifest) - MANIFEST_KEYS, key=str)}")
    if not _plain(manifest):
        raise ScanInvalid("manifest phải là cây JSON chính xác (khóa chuỗi; không float/Decimal/Fraction/kiểu lạ)")
    if manifest["schema"] != SCHEMA_MANIFEST:
        raise ScanInvalid("schema không phải Q11_SCAN_MANIFEST_v1")
    if manifest["namespace"] != "SYNTHETIC":
        raise ScanInvalid("namespace phải là SYNTHETIC")
    if not _label(manifest["universe_id"]):
        raise ScanInvalid("universe_id rỗng")
    issuers = manifest["issuers"]
    # kiểu/định dạng TRƯỚC set(): id không băm được không được thành TypeError (C1-R1 D3)
    if (not isinstance(issuers, list) or not all(isinstance(i, str) and ISSUER_ID.fullmatch(i) for i in issuers)
            or not 1 <= len(issuers) <= MAX_ISSUERS or len(set(issuers)) != len(issuers)):
        raise ScanInvalid(f"issuers phải là 1..{MAX_ISSUERS} id duy nhất dạng SYNTH_*")
    cutoff = _ts(manifest["cutoff"])
    if cutoff is None:
        raise ScanInvalid("cutoff phải là ISO có múi giờ")
    vdate = _date(manifest["valuation_date"])
    if vdate is None or vdate > cutoff.date():
        raise ScanInvalid("valuation_date phải là YYYY-MM-DD và không sau ngày cutoff")
    reg = _ts(manifest["registered_at"])
    if reg is None or reg > cutoff:
        raise ScanInvalid("registered_at phải có múi giờ và không sau cutoff (universe khóa trước)")
    h = manifest["horizon"]
    if not isinstance(h, dict) or type(h.get("years")) is not int or h["years"] < 1 or not _label(h.get("label")):
        raise ScanInvalid("horizon {years, label} không hợp lệ")
    sc = manifest["scenarios"]
    if not isinstance(sc, dict) or not sc or not all(
            _label(k) and isinstance(v, dict) and all(_label(v.get(f)) for f in ("label", "rationale", "refutation_condition"))
            for k, v in sc.items()):
        raise ScanInvalid("scenarios phải có ≥ 1 kịch bản với label, rationale, refutation_condition")
    if not _label(manifest["baseline_scenario"]) or manifest["baseline_scenario"] not in sc:
        raise ScanInvalid("baseline_scenario phải thuộc tập kịch bản khóa")
    if manifest["cost_rule"] != {"kind": "PROPORTIONAL_ROUND_TRIP", "unit": "FRACTION_OF_PRICE"}:
        raise ScanInvalid("cost_rule phải là PROPORTIONAL_ROUND_TRIP / FRACTION_OF_PRICE")
    liq = manifest["liquidity_rule"]
    if (not isinstance(liq, dict) or set(liq) != {"adv_window_days", "basis"} or type(liq["adv_window_days"]) is not int
            or liq["adv_window_days"] < 1 or liq["basis"] != "DECLARED_SYNTHETIC_FIXTURE"):
        raise ScanInvalid("liquidity_rule {adv_window_days > 0, basis = DECLARED_SYNTHETIC_FIXTURE}")
    if type(manifest["max_price_age_days"]) is not int or manifest["max_price_age_days"] < 0:
        raise ScanInvalid("max_price_age_days phải là int ≥ 0")
    if manifest["risk_rule"] != {"kind": "DECLARED_SYNTHETIC_VETO_FLAG"}:
        raise ScanInvalid("risk_rule phải là DECLARED_SYNTHETIC_VETO_FLAG")
    if manifest["baseline"] != {"version": BASELINE_VERSION, "comparator": COMPARATOR_VERSION}:
        raise ScanInvalid("baseline {version, comparator} không đúng phiên bản khóa")
    if manifest["price_unit"] != "VND_PER_SHARE" or manifest["currency"] != "VND":
        raise ScanInvalid("price_unit VND_PER_SHARE và currency VND")
    prov = manifest["provenance"]
    if not isinstance(prov, dict) or not _label(prov.get("kind")) or not _label(prov.get("ref")):
        raise ScanInvalid("provenance {kind, ref}")
    out = {k: manifest[k] for k in sorted(MANIFEST_KEYS)}
    out["issuers"] = sorted(issuers)
    out["scenarios"] = {k: dict(v) for k, v in sc.items()}
    return out


# ----------------------------------------------------------------------------- một dòng issuer
def _measure(entry, name, m, cutoff, *, want_unit, want_date_key, blocked, review):
    """Kiểm một đại lượng có đơn vị/tiền tệ/kỳ/as-of/nguồn gốc. Trả (Fraction | None, available_at | None, data_ok)."""
    if not isinstance(entry, dict):
        blocked.append(f"VALUE_INVALID:{name}:NOT_A_RECORD")
        return None, None, False
    val, err = _num(entry.get("value"))
    data_ok = err is None
    if err == "UNKNOWN":
        review.append(f"VALUE_UNKNOWN:{name}")
    elif err is not None:
        blocked.append(f"VALUE_INVALID:{name}:{err}")
    if entry.get("unit") != want_unit or entry.get("currency") != m["currency"]:
        blocked.append(f"UNIT_MISMATCH:{name}")
    if entry.get(want_date_key) != m["valuation_date"]:
        blocked.append(f"PERIOD_MISMATCH:{name}")
    avail = _ts(entry.get("available_at"))
    if avail is None:
        blocked.append(f"METADATA_INVALID:{name}:available_at")
    elif avail > cutoff:
        blocked.append(f"FUTURE_{'PRICE' if name == 'price' else 'VALUE'}" + ("" if name == "price" else f":{name}"))
    _provenance(entry, name, blocked)
    return val, avail, data_ok


def _pick_revision(entry, cutoff):
    """Entry đơn hoặc {revisions: [...]}: bản mới nhất có available_at ≤ cutoff; không có ⇒ (None, True)."""
    if isinstance(entry, dict) and "revisions" in entry:
        revs = entry["revisions"]
        if not isinstance(revs, list) or not revs or not all(isinstance(r, dict) for r in revs):
            return None, False
        known = [r for r in revs if _ts(r.get("available_at")) is not None and _ts(r["available_at"]) <= cutoff]
        if not known:
            return None, True
        return max(known, key=lambda r: _ts(r["available_at"])), False
    return entry, False


def _row(issuer, rec, m, cutoff):
    blocked, review = [], []
    sids = list(m["scenarios"])
    lab = rec.get("label") if isinstance(rec, dict) else None
    row = {"issuer_id": issuer, "label": lab if isinstance(lab, str) else None, "status": None, "reasons": [],
           "data_complete": False, "eligible": False, "gaps": {s: None for s in sids}, "gap_min": None, "gap_max": None,
           "cost": None, "score": None, "baseline_score": None, "baseline_status": None, "baseline_rank": None, "rank": None,
           "tie": False, "raw_diagnostic": {"gap_min_minus_cost": None, "label": RAW_LABEL},
           "upstream": {"reverse": {s: None for s in sids}}, "timing": {"price_available_at": None, "cutoff": m["cutoff"]}}
    if rec is None:
        row.update(status="BLOCKED", reasons=["MISSING_RECORD"])
        return row
    if not isinstance(rec, dict):
        row.update(status="BLOCKED", reasons=["RECORD_INVALID"])
        return row
    if isinstance(rec.get("upstream"), dict):                 # passthrough định danh thẻ upstream (không phải điểm)
        row["upstream"].update({k: v for k, v in rec["upstream"].items()
                                if isinstance(k, str) and k != "reverse" and _scalar(v)})
    if isinstance(rec.get("block"), dict) and rec["block"].get("reasons"):
        # Boundary đã quyết fail closed (ví dụ Refuse upstream, replay không khớp): giữ nguyên lý do, không chấm thêm.
        reasons = rec["block"]["reasons"]
        row.update(status="BLOCKED", reasons=sorted({str(r) for r in reasons})
                   if isinstance(reasons, (list, tuple)) else ["BLOCK_INVALID"])
        return row
    if not isinstance(rec.get("label"), str) or rec["label"] not in LABELS:
        blocked.append("LABEL_INVALID")
    if rec.get("entity") != issuer:
        blocked.append("ENTITY_MISMATCH")
    # giá
    price = rec.get("price")
    p = None
    price_ok = False
    if not isinstance(price, dict):
        blocked.append("PRICE_INVALID:NOT_A_RECORD")
    else:
        p, err = _num(price.get("value"))
        if err is not None:
            blocked.append("PRICE_INVALID" if err != "UNKNOWN" else "PRICE_INVALID:UNKNOWN")
        elif p <= 0:
            blocked.append("PRICE_NONPOSITIVE")
        else:
            price_ok = True
        if price.get("unit") != m["price_unit"] or price.get("currency") != m["currency"]:
            blocked.append("UNIT_MISMATCH:price")
        pdate = _date(price.get("price_date"))
        if price.get("price_date") != m["valuation_date"]:
            blocked.append("PERIOD_MISMATCH:price")
        elif pdate is not None and (cutoff.date() - pdate).days > m["max_price_age_days"]:
            blocked.append("STALE_PRICE")
        avail = _ts(price.get("available_at"))
        if avail is None:
            blocked.append("METADATA_INVALID:price:available_at")
        elif avail > cutoff:
            blocked.append("FUTURE_PRICE")
        else:
            row["timing"]["price_available_at"] = price["available_at"]
        # price_date là NGÀY QUAN SÁT; giá không thể dùng được trước ngày đó (C1-R1 D4). So theo ngày quan sát chung.
        if avail is not None and pdate is not None and _obs_date(avail, cutoff) < pdate:
            blocked.append("PRICE_AVAILABLE_BEFORE_PRICE_DATE")
        _provenance(price, "price", blocked)
    # kịch bản
    values = rec.get("values")
    vals, vals_ok, reverse_ok = {}, True, True
    if not isinstance(values, dict):
        blocked.append("VALUES_INVALID")
        vals_ok = False
    else:
        for extra in sorted(str(k) for k in set(values) - set(sids)):
            blocked.append(f"SCENARIO_NOT_REGISTERED:{extra}")
        for sid in sids:
            if sid not in values:
                blocked.append(f"SCENARIO_OMITTED:{sid}")
                vals_ok = False
                continue
            entry, only_future = _pick_revision(values[sid], cutoff)
            if only_future:
                blocked.append(f"FUTURE_VALUE:{sid}")
                vals_ok = False
                continue
            if entry is None:
                blocked.append(f"VALUE_INVALID:{sid}:REVISIONS_INVALID")
                vals_ok = False
                continue
            v, _, ok = _measure(entry, sid, m, cutoff, want_unit=m["price_unit"], want_date_key="valuation_date",
                                blocked=blocked, review=review)
            vals_ok = vals_ok and ok
            if v is not None and v <= 0:
                review.append(f"VALUE_NONPOSITIVE:{sid}")
            vals[sid] = v
            rev = entry.get("reverse") if isinstance(entry, dict) else None
            # trạng thái không phải chuỗi ⇒ coi như thiếu (NEEDS_REVIEW), không đưa vào membership/serialize (C1-R1 D3)
            rs = rev.get("status") if isinstance(rev, dict) and isinstance(rev.get("status"), str) else None
            el = rev.get("eligibility") if isinstance(rev, dict) and isinstance(rev.get("eligibility"), str) else None
            row["upstream"]["reverse"][sid] = {"status": rs, "eligibility": el}
            if rs in REVERSE_INPUT_ERRORS:
                blocked.append(f"REVERSE_INPUT_ERROR:{sid}")
                reverse_ok = False
            elif rs != "UNIQUE_ROOT" or el != "ALL_ROOTS_STABLE":
                review.append(f"REVERSE_NOT_UNIQUE_OR_UNSTABLE:{sid}")
                reverse_ok = False
    # chi phí
    cost = rec.get("cost")
    c, cost_ok = None, False
    if not isinstance(cost, dict) or cost.get("unit") != "FRACTION_OF_PRICE":
        blocked.append("COST_INVALID")
    else:
        c, err = _num(cost.get("value"))
        if err == "UNKNOWN":
            review.append("COST_UNKNOWN")
        elif err is not None or not 0 <= c <= 1:
            blocked.append("COST_INVALID")
            c = None
        else:
            cost_ok = True
    # ADV
    adv = rec.get("adv")
    adv_known = False
    if not isinstance(adv, dict):
        blocked.append("ADV_INVALID")
    else:
        a, err = _num(adv.get("value"))
        unknown = err == "UNKNOWN"
        if unknown:
            review.append("ADV_UNKNOWN")
        elif err is not None or a < 0:
            blocked.append("ADV_INVALID")
        else:
            adv_known = True
        # Metadata kiểm ĐỘC LẬP với UNKNOWN (C1-R1 D1): đã khai mà sai ⇒ BLOCKED, ưu tiên hơn NEEDS_REVIEW.
        # Giá trị đã khai (số, kể cả số sai): mọi trường bắt buộc. UNKNOWN: trường nào khai phải đúng; không khai = chưa biết.
        def claimed(*fields):
            return not unknown or any(f in adv for f in fields)
        if claimed("unit") and adv.get("unit") != "VND_PER_DAY":
            blocked.append("UNIT_MISMATCH:adv")
        we = None
        if claimed("window_start", "window_end"):
            ws, we = _date(adv.get("window_start")), _date(adv.get("window_end"))
            if ws is None or we is None or adv.get("window_end") != m["valuation_date"] or ws > we \
                    or (we - ws).days + 1 != m["liquidity_rule"]["adv_window_days"]:
                blocked.append("ADV_WINDOW_INVALID")
        if claimed("available_at"):
            aa = _ts(adv.get("available_at"))
            if aa is None:
                blocked.append("METADATA_INVALID:adv:available_at")
            else:
                if aa > cutoff:
                    blocked.append("ADV_FUTURE")
                if we is not None and _obs_date(aa, cutoff) < we:      # cùng quy ước ngày quan sát với giá (D4)
                    blocked.append("ADV_AVAILABLE_BEFORE_WINDOW_END")
        if claimed("provenance"):
            _provenance(adv, "adv", blocked)                            # cùng quy tắc với giá/kịch bản (D2)
    # risk
    risk = rec.get("risk")
    risk_known = False
    rs_ = risk.get("status") if isinstance(risk, dict) else None
    if rs_ == "PASS":
        risk_known = True
    elif rs_ == "VETO":
        risk_known = True
        blocked.append("RISK_VETO")
    elif rs_ == "UNKNOWN":
        review.append("RISK_UNKNOWN")
    else:
        blocked.append("RISK_INVALID")
    # tổng hợp
    row["data_complete"] = bool(price_ok and vals_ok and len(vals) == len(sids) and all(v is not None for v in vals.values())
                                and cost_ok and adv_known and risk_known)
    row["cost"] = c
    if price_ok and vals and all(v is not None for v in vals.values()) and len(vals) == len(sids):
        row["gaps"] = {s: vals[s] / p - 1 for s in sids}
        row["gap_min"], row["gap_max"] = min(row["gaps"].values()), max(row["gaps"].values())
    elif price_ok:
        row["gaps"] = {s: (vals[s] / p - 1 if vals.get(s) is not None else None) for s in sids}
    if blocked:
        row["status"] = "BLOCKED"
    elif review:
        row["status"] = "NEEDS_REVIEW"
        if row["gap_min"] is not None and cost_ok and all(v > 0 for v in vals.values()):
            row["raw_diagnostic"]["gap_min_minus_cost"] = row["gap_min"] - c
    else:
        score = row["gap_min"] - c
        row.update(score=score, status="RESEARCH_PRIORITY" if score > 0 else "NO_ROBUST_GAP", eligible=True)
        row["raw_diagnostic"]["gap_min_minus_cost"] = score
        b = row["gaps"][m["baseline_scenario"]] - c
        row["baseline_score"], row["baseline_status"] = b, "RESEARCH_PRIORITY" if b > 0 else "NO_ROBUST_GAP"
    row["reasons"] = sorted(set(blocked + review))
    row["reverse_all_unique_stable"] = reverse_ok if vals else None
    return row


def _rank(rows, score_key, status_key, rank_key, tie_key=None):
    ranked = sorted((r for r in rows if r[status_key] == "RESEARCH_PRIORITY"), key=lambda r: (-r[score_key], r["issuer_id"]))
    for i, r in enumerate(ranked, 1):
        r[rank_key] = i
        if tie_key:
            r[tie_key] = sum(1 for x in ranked if x[score_key] == r[score_key]) > 1
    return [r["issuer_id"] for r in ranked]


def scan(manifest, records):
    """Quét universe khóa trước: một dòng mỗi issuer đã đăng ký (kể cả thiếu), coverage theo universe, đối chứng cùng điều kiện."""
    m = validate_manifest(manifest)
    cutoff = _ts(m["cutoff"])
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise ScanInvalid("records phải là danh sách dict")
    ids = [r.get("issuer_id") for r in records]
    if not all(isinstance(i, str) and ISSUER_ID.fullmatch(i) for i in ids):     # trước set()/membership (C1-R1 D3)
        raise ScanInvalid("issuer_id của bản ghi phải là chuỗi dạng SYNTH_*")
    if len(set(ids)) != len(ids):
        raise ScanInvalid("bản ghi issuer trùng id")
    outside = sorted(set(ids) - set(m["issuers"]), key=str)
    if outside:
        raise ScanInvalid(f"bản ghi ngoài universe khóa: {outside}")
    by_id = {r["issuer_id"]: r for r in records}
    rows = [_row(i, by_id.get(i), m, cutoff) for i in sorted(m["issuers"])]
    method_ids = _rank(rows, "score", "status", "rank", "tie")
    baseline_ids = _rank(rows, "baseline_score", "baseline_status", "baseline_rank")
    eligible_ids = [r["issuer_id"] for r in rows if r["eligible"]]
    harmful = sum(1 for r in rows if not r["eligible"] and (r["score"] is not None or r["rank"] is not None
                                                             or r["baseline_score"] is not None or r["baseline_rank"] is not None))
    disagreements = sorted(r["issuer_id"] for r in rows if r["eligible"] and (r["status"] != r["baseline_status"]
                                                                               or r["rank"] != r["baseline_rank"]))
    same = method_ids == baseline_ids
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("BLOCKED", "NEEDS_REVIEW", "NO_ROBUST_GAP", "RESEARCH_PRIORITY")}
    coverage = {"registered": len(m["issuers"]), "processed": len(rows), "coverage": Fraction(len(rows), len(m["issuers"])),
                "data_complete": sum(r["data_complete"] for r in rows), "eligible": len(eligible_ids),
                "blocked": counts["BLOCKED"], "needs_review": counts["NEEDS_REVIEW"], "no_robust_gap": counts["NO_ROBUST_GAP"],
                "research_priority": counts["RESEARCH_PRIORITY"]}
    comparison = {"method": "MIN_SCENARIO_GAP_MINUS_COST", "baseline": BASELINE_VERSION, "comparator": COMPARATOR_VERSION,
                  "method_priority_ids": method_ids, "baseline_priority_ids": baseline_ids, "no_priority_ids": eligible_ids,
                  "same_sequence": same, "disagreements": disagreements, "harmful_false_eligibility": harmful,
                  "verdict": "NO_ADDITIONAL_VALUE_IN_FIXTURE" if same else "ORDER_DIFFERS_NOT_EVIDENCE_OF_ADVANTAGE",
                  "note": "Cùng tập eligible, cutoff, kịch bản và phí. Khác thứ tự chỉ là khác phương pháp, không phải bằng chứng "
                          "ưu thế; cùng thứ tự ⇒ giữ baseline. Không xác suất, không expected return, không hành động."}
    rows_ser = _ser(rows)
    result = {"schema": SCHEMA_RESULT, "scanner_version": SCANNER_VERSION, "limits": dict(LIMITS), "manifest": m,
              "manifest_sha256": jsha(m), "records_sha256": jsha(sorted(records, key=lambda r: r["issuer_id"]), strict=False),
              "rows": rows_ser, "coverage": _ser(coverage), "comparison": _ser(comparison), "ranking_rule": RANKING_RULE,
              "as_of_sha256": jsha(rows_ser)}
    result["result_sha256"] = jsha(result)
    return result


def verify_result(result):
    if not isinstance(result, dict) or result.get("schema") != SCHEMA_RESULT:
        return {"status": "NOT_A_RESULT"}
    body = {k: v for k, v in result.items() if k != "result_sha256"}
    if jsha(body) != result.get("result_sha256"):
        return {"status": "RESULT_HASH_MISMATCH"}
    if jsha(result["rows"]) != result.get("as_of_sha256"):
        return {"status": "RESULT_HASH_MISMATCH"}
    return {"status": "RESULT_OK"}


# ----------------------------------------------------------------------------- tranh tiên
def _policy(leg, name, errors):
    """Đọc một chân chính sách cố định: fill_price UNKNOWN/None ⇒ không có khớp (không phải lỗi)."""
    if not isinstance(leg, dict):
        errors.append(f"{name}: thiếu")
        return None
    dec = _ts(leg.get("decision_at"))
    if dec is None:
        errors.append(f"{name}.decision_at")
    fp = leg.get("fill_price")
    fa = _ts(leg.get("fill_at"))
    if fp is None or fp == "UNKNOWN":
        # fill_at đã khai vẫn phải hợp lệ và đi qua kiểm nhìn trước: UNKNOWN không che lỗi thời điểm (cùng nguyên nhân D1)
        if leg.get("fill_at") is not None and fa is None:
            errors.append(f"{name}.fill_at")
        return {"decision_at": dec, "fill_at": fa, "fill_price": None}
    v, err = _num(fp)
    if err is not None or v <= 0:
        errors.append(f"{name}.fill_price")
        return None
    if fa is None:
        errors.append(f"{name}.fill_at")
    return {"decision_at": dec, "fill_at": fa, "fill_price": v}


def first_mover(spec):
    """Ba chính sách cố định (EARLY, LATE_FORCED, NO_TRADE) trên một thế giới giá fixture. Giá thoát chỉ chấm ex-post."""
    out = {"schema": "Q11_FIRST_MOVER_v1", "label": UTILITY_LABEL, "policy_set": list(POLICIES), "status": None,
           "world_id": _echo(spec.get("world_id")) if isinstance(spec, dict) else None, "policies": {}, "delta_early_vs_late": None,
           "delta_early_vs_no_trade": None, "exit_used_for": "EX_POST_UTILITY_ONLY_NOT_A_FEATURE",
           "rule": "fixed policies locked before outcomes; no max(net_late, 0); no probability; one share; fee round trip absolute",
           "reasons": []}
    errors = []
    if not isinstance(spec, dict):
        out.update(status="INVALID_INPUT", reasons=["spec"])
        return out
    news = _ts(spec.get("news_usable_at"))
    if news is None:
        errors.append("news_usable_at")
    fee, err = _num(spec.get("fee_round_trip"))
    if err is not None or fee < 0:
        errors.append("fee_round_trip")
    ex = spec.get("exit") if isinstance(spec.get("exit"), dict) else {}
    exit_price, err = _num(ex.get("price"))
    if err is not None or exit_price <= 0:
        errors.append("exit.price")
    exit_at = _ts(ex.get("observed_at"))
    if exit_at is None:
        errors.append("exit.observed_at")
    early, late = _policy(spec.get("early"), "early", errors), _policy(spec.get("late"), "late", errors)
    if errors:
        out.update(status="INVALID_INPUT", reasons=sorted(errors))
        return out
    look = []
    for name, leg in (("early", early), ("late", late)):
        if leg["decision_at"] < news:
            look.append(f"{name}.decision_at before news_usable_at")
        if leg["fill_at"] is not None and leg["fill_at"] < leg["decision_at"]:
            look.append(f"{name}.fill_at before decision_at")
        if leg["fill_at"] is not None and exit_at <= leg["fill_at"]:
            look.append(f"exit.observed_at not after {name}.fill_at")
    if exit_at <= news:
        look.append("exit.observed_at not after news_usable_at")
    if look:
        out.update(status="INVALID_LOOKAHEAD", reasons=sorted(set(look)))
        return out

    def net(leg):
        return None if leg["fill_price"] is None else (exit_price - leg["fill_price"] - fee) / leg["fill_price"]
    e, l = net(early), net(late)
    out["policies"] = {"EARLY": {"decision_at": spec["early"].get("decision_at"), "fill_at": spec["early"].get("fill_at"),
                                 "fill_price": early["fill_price"], "net_return": e},
                       "LATE_FORCED": {"decision_at": spec["late"].get("decision_at"), "fill_at": spec["late"].get("fill_at"),
                                       "fill_price": late["fill_price"], "net_return": l},
                       "NO_TRADE": {"net_return": Fraction(0)}}
    out["exit_price"], out["fee_round_trip"], out["news_usable_at"] = exit_price, fee, spec["news_usable_at"]
    if e is None or l is None:
        out.update(status="UNKNOWN_MISSING_FILL", reasons=[f"{n}.fill_price UNKNOWN" for n, v in (("early", e), ("late", l)) if v is None])
    else:
        out.update(status="COMPUTED", delta_early_vs_late=e - l, delta_early_vs_no_trade=e)
    return _ser(out)


def first_mover_sweep(spec, *, fees, early_fills):
    """Dải tham số khóa trước: phí × giá khớp sớm (hấp thụ/latency); late và exit giữ nguyên theo spec."""
    cells, counts, unknown = [], {"positive": 0, "zero": 0, "negative": 0}, 0
    for fee in fees:
        for ef in early_fills:
            s = {**spec, "fee_round_trip": fee, "early": {**spec["early"], "fill_price": ef}}
            r = first_mover(s)
            d = r["delta_early_vs_late"]
            if d is None:
                unknown += 1
            else:
                dv = Fraction(d)
                counts["positive" if dv > 0 else "zero" if dv == 0 else "negative"] += 1
            cells.append({"fee": exact_str(exact(fee, "fee")), "early_fill": exact_str(exact(ef, "early_fill")),
                          "status": r["status"], "delta_early_vs_late": d,
                          "early_net_return": r["policies"].get("EARLY", {}).get("net_return"),
                          "late_net_return": r["policies"].get("LATE_FORCED", {}).get("net_return")})
    return {"schema": "Q11_FIRST_MOVER_SWEEP_v1", "label": UTILITY_LABEL, "policy_set": list(POLICIES), "cells": cells,
            "counts": counts, "unknown_or_invalid_cells": unknown, "grid": {"fees": [exact_str(exact(f, "fee")) for f in fees],
                                       "early_fills": [exact_str(exact(x, "early_fill")) for x in early_fills]},
            "note": "Dải khóa trước; gồm ô lợi thế 0 và âm. Không backtester, không đo alpha; Q13/Q15–Q17 mới đo phí/khớp thật."}
