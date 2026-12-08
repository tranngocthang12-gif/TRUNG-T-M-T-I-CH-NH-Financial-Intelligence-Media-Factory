"""Chuỗi Q05–Q10 (DELTA DỰ THẢO, SYNTHETIC ONLY): K5 → Q06 FactStore → Q08 → Q09 → Q07 quyết định giấy; Q10 tư vấn.

Tách chức năng:
  * ĐỊNH GIÁ = Q08 `macro_bridge` + Q09 `valuation_constrained`, TÍNH LẠI tại thời điểm quyết định trên đúng khung
    as-of mà bàn Q07 đang xét (cách đọc gốc VÀ từng cách đọc thay thế). Đầu vào Q08/Q09 dựng bằng CÙNG các hàm của
    `q08q10_slice` (bridge_inputs, equity_claims, mechanisms, forward_spec) mà thẻ chẩn đoán dùng: không có engine thứ hai.
    Thẻ chẩn đoán Q08–Q10 không bao giờ được đọc làm đầu vào.
  * THẨM QUYỀN QUYẾT ĐỊNH = `PaperDesk` V3 nguyên vẹn (giả thuyết, cổng Q06: confuser/độ phủ/mâu thuẫn/đối chứng,
    điều khoản hậu kiểm, khóa, sổ) + quy tắc quyết định và rủi ro của evaluator qua case schema v3 (định giá là ĐẦU VÀO
    có kiểm cầu vốn chủ, không phải phép tính của evaluator).
  * Q10 chỉ tư vấn: bài học ở đúng cấp sổ (NHỚ), điều kiện áp dụng, phản ví dụ; decision_effect = NONE và được tính SAU
    khi bản ghi Q07 đã khóa.

Ranh giới (lượt hoàn tất): evaluator schema 3 KHÔNG tin định giá, nhãn provenance, digest hay token do bên gọi khai;
nó gọi `recompute_valuation` để tính lại trên store + khung đang xét (khung phải suy ra được từ store: cách đọc gốc
as-of hoặc một biến đổi của thư viện confuser) và chỉ nhận khi tái lập chính xác. Replay so ở dạng wire (`q07_wire`).

Không đọc CFO/CFI (B03.20/B03.30), không tạo dữ kiện normalized_fcff, không bỏ nợ vay (gross_debt − cash) hay pha loãng
(basic + dilutive), giá trị không bao giờ là đường giá. Thiếu/mơ hồ/sai đơn vị/sai kỳ/sai thực thể ⇒ từ chối có lý do.
Không ghi Ledger, không lệnh, không REAL, không Q11–Q14. Cờ: economic_edge=NOT_VALIDATED, decision_authorized=false.

B1 (ADR-0032), entry point thật = `ChainSlice.decide_chain` (K5 thật → cổng thị trường → FactStore Q06 + giả thuyết/
confuser → Q08 → Q09 forward/đảo/đối soát → Q07 quyết định/rủi ro → Q10 tư vấn), replay = `ChainSlice.replay_b1`:
  * B-01: `valuate` tính thêm, cho MỌI kịch bản, tăng trưởng hàm ý Q09 trên miền khai báo tại giá đã qua cổng K5 và
    đối soát đường tường minh Q08 (`economic_checks`); evaluator tái lập và tự suy lại nhãn từ số (decision.economic_basis).
  * B-02: pin policy hiệu lực tính từ Policy đã validate + template/rules + tập confuser + robustness + giả định; pin do
    bên gọi khai không được tin; pin cũ khi cấu hình đổi ⇒ ERROR; replay đối chiếu pin trước khi quyết định lại.
  * B-03: mỗi quyết định chạy trên TIỀN TỐ sổ tới đầu chuỗi biết được tại mốc (`locked_prefix`); replay ghim đúng tiền tố
    đó nên append/backfill sau khóa (kể cả khai ≤ cutoff, mục không ngày được neo sau) không đổi hồi tố; được báo riêng.
  * Trạng thái B1 tách khỏi intent/fill: ERROR, REFUSED, UNKNOWN, NO_ACTION, ACTION (quyết định + khối lượng mô phỏng
    đủ điều kiện); NO_POLICY thuộc planner nhiều kỳ (chưa mở); fill không mô phỏng (Q13 chưa mở); thực thi thật = 0.
"""
import copy
import hashlib
import math
import pathlib
from dataclasses import asdict, replace
from types import SimpleNamespace
from decimal import Decimal
from fractions import Fraction

from . import macro_bridge as M
from . import q05q07_slice as S5
from . import q07_wire as W
from . import q08q10_slice as A
from . import valuation_constrained as V
from .decision import (B01_VETO, ECONOMIC_CONTRACT, V3_PROVENANCE, V3_UNITS, V3_VALUATION_SCHEMA,
                       risk_reduction_plan)
from .policy import Policy, PolicyError
from .q0607.constraints import apply, confusers, interp_from
from .q0607.facts_v2 import AmbiguousFact, sha, ts
from .q0607.paper import SCOPE_MAP, DecisionLog, PaperDesk, RobustnessSpec, _lookup

CHAIN_VERSION = "q05q10-chain-3"
CHAIN_SCHEMA = "Q05Q10_CHAIN_RECORD_v2"
POLICY_PIN_SCHEMA = "Q05Q10_EFFECTIVE_POLICY_PIN_v1"
B1_CONTRACT = "B1_Q05Q10_STATUS_v1"
B1_STATUSES = ("ERROR", "REFUSED", "UNKNOWN", "NO_ACTION", "ACTION")
PREFIX_RULE = "FACTSTORE_LOG_PREFIX_UP_TO_HEAD_KNOWN_AT_DECISION"
VALUATION_METHOD = "Q09_TWO_STAGE_LEAD_FROM_Q08_NOPAT1"
PIN_MODULES = ("q05q10_chain.py", "decision.py", "q08q10_slice.py", "q05q07_slice.py", "valuation_constrained.py",
               "macro_bridge.py", "experience.py", "facts.py", "valuation.py", "policy.py", "q07_wire.py")
LIMITS = {"economic_edge": "NOT_VALIDATED", "decision_authorized": False, "real_case_authorized": False,
          "execution_available": False, "live_order_authorized": False, "causal_attribution": "NOT_IDENTIFIED",
          "mode": "paper", "namespace": "SYNTHETIC", "evidence": "SYNTHETIC_UNVERIFIED", "ledger_written": False,
          "money_or_api": "CLOSED", "q11_q14": "NOT_OPENED", "independent_acceptance": "NOT_GRANTED"}


class ValuationRefused(LookupError):
    """Định giá không dựng được trên khung đang xét: bàn Q07 ghi lý do (cách đọc gốc) hoặc coi là lật (cách đọc thay thế)."""


class PolicyPinError(ValueError):
    """B-02: pin policy hiệu lực không lập được, do bên gọi khai khác pin tính được, hoặc đã cũ (mã ở `code`)."""

    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail
        super().__init__(f"{code}: {detail}" if detail else code)


class PrefixError(ValueError):
    """B-03: tiền tố đã khóa không có trong sổ (lịch sử khác) hoặc không dựng lại được đúng đầu chuỗi."""

    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail
        super().__init__(f"{code}: {detail}" if detail else code)


def chain_code_pins():
    here = pathlib.Path(__file__).resolve().parent
    return {m: hashlib.sha256((here / m).read_bytes()).hexdigest() for m in PIN_MODULES}


def chain_sha256():
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


def _base_int(x):
    """Đơn vị gốc (VND, cổ phiếu) chính xác; không nguyên thì float và evaluator sẽ fail-closed ở đối soát cầu."""
    x = Fraction(x)
    return int(x) if x.denominator == 1 else float(x)


# ----------------------------------------------------------------------------- Q06: đọc trên KHUNG đang xét
def q06_facts(frame, store, decision_at, *, entity, scope, fy):
    """24 dữ kiện FACT_SPECS đọc qua `paper._lookup` (cùng resolver/khung với cổng Q07). Không đọc thẻ, không đọc store
    ngoài khung. Trả {tên: {value (đơn vị hiển thị), unit, version_id, available_at}}."""
    if tuple(fy) != (A.BASE_START, A.BASE_END):
        raise ValuationRefused(f"Q08_BASE_PERIOD_UNSUPPORTED:{fy[0]}..{fy[1]}:mechanism_periods={','.join(M.PERIOD_LABELS)}")
    if (entity, scope) != (A.ENTITY, A.SCOPE):
        raise ValuationRefused(f"Q08_MECHANISM_NOT_DECLARED_FOR:{entity}:{scope}")
    facts = {}
    for name, (st, row, basis, unit, _) in A.FACT_SPECS.items():
        dim, ccy, scale = A.UNIT_DEFS[unit]
        start = fy[0] if basis == "FY" else fy[1]
        try:
            value, fid = _lookup(frame, (st, row, basis), (start, fy[1]), decision_at, store, entity, scope,
                                 ccy or "NONE", dim=dim)
        except AmbiguousFact:
            raise
        except LookupError as exc:
            raise ValuationRefused(f"Q06_FACT:{name}:{exc}") from exc
        v = store.versions.get(fid)
        if v is None:
            raise ValuationRefused(f"Q06_FACT_NOT_IN_STORE:{name}")
        status = store.status(fid, at=decision_at)
        if any(s in ("CONTRADICTED", "CONFLICTED") for s in status.values()):
            raise ValuationRefused(f"Q06_EVIDENCE_CONTRADICTED:{name}")
        facts[name] = {"value": Fraction(Decimal(value)) / 10 ** scale, "unit": unit, "version_id": fid,
                       "available_at": v.times.available_at}
    return facts


# ----------------------------------------------------------------------------- Q08 → Q09 (chỉ gọi primitive hiện có)
def _sign(x):
    return (x > 0) - (x < 0)


def gated_price(market, entity):
    """Giá đã qua cổng thị trường (K5 hoặc dữ kiện giá của case) ở dạng chính xác + đo lường giá typed cho Q09 đảo.
    Nguồn gốc dùng nhãn Q09 sẵn có SYNTHETIC_FIXTURE (thị trường B1 là fixture tổng hợp); tập nhãn Q09 không nới."""
    p = getattr(market, "price", None)
    if type(p) not in (int, float) or not math.isfinite(p) or p <= 0:
        raise ValuationRefused("PRICE_NOT_USABLE_FOR_IMPLIED_GROWTH")
    px = Fraction(str(p))
    measure = {"value": A.exact_str(px), "unit": "VND_PER_SHARE", "currency": "VND", "entity": entity,
               "price_date": market.period, "available_at": market.available_at,
               "provenance": {"kind": "SYNTHETIC_FIXTURE", "ref": f"market_gated:{entity}:{market.period}"}}
    return px, measure


def economic_check(sid, px, g_fwd, fwd, rv, rc, domain):
    """B-01, một kịch bản: tăng trưởng hàm ý (đảo Q09) trên miền khai báo tại giá cổng + đối soát Q08. Nhãn quan hệ
    forward/đảo được suy từ số theo đúng quy tắc mà evaluator kiểm lại (decision.economic_basis)."""
    roots = rv.get("roots") or []
    elig = rv.get("eligibility") or {}
    ig = {"status": rv["status"],
          "eligibility": elig.get("status", "NOT_APPLICABLE") if roots else "NOT_APPLICABLE",
          "eligibility_reasons": sorted(str(x) for x in elig.get("reasons") or []) if roots else [],
          "domain": [A.exact_str(V.exact(domain["g_lo"], "g_lo")), A.exact_str(V.exact(domain["g_hi"], "g_hi"))],
          "intervals": [[A.exact_str(r["g_lo"]), A.exact_str(r["g_hi"])] for r in roots],
          "value_slope_signs": [int(r["value_slope_sign"]) for r in roots],
          "target_enterprise_value": None if rv.get("target_enterprise_value") is None
          else A.exact_str(rv["target_enterprise_value"] * 10 ** 9)}
    relation = "NOT_APPLICABLE"
    if rv["status"] == "UNIQUE_ROOT":
        lo, hi, slope = roots[0]["g_lo"], roots[0]["g_hi"], int(roots[0]["value_slope_sign"])
        dv = _sign(fwd["value_per_share"] - px)
        dg = 1 if g_fwd > hi else -1 if g_fwd < lo else 0
        relation = "NOT_DETERMINED" if slope == 0 or dg == 0 else ("CONSISTENT" if dv == slope * dg else "INCONSISTENT")
    if rc.get("status") == "OK":
        ev = rc["reconciliation_enterprise_value"]
        rcb = {"status": "OK", "role": rc["role"], "enterprise_value": A.exact_str(ev * 10 ** 9),
               "difference": A.exact_str(rc["difference"] * 10 ** 9),
               "value_per_share": A.exact_str((ev - fwd["net_debt"]) * 1000 / fwd["diluted_shares"])}
    else:
        rcb = {"status": rc.get("status") or "NOT_COMPUTED", "role": rc.get("role"), "enterprise_value": None,
               "difference": None, "value_per_share": None}
    return {"name": sid, "price": A.exact_str(px), "forward_growth": A.exact_str(g_fwd), "implied_growth": ig,
            "forward_reverse": relation, "reconciliation": rcb}


def valuate(frame, store, assumptions, *, entity, market, decision_at, fy, scope):
    facts = q06_facts(frame, store, decision_at, entity=entity, scope=scope, fy=fy)
    a, blocked = A._assumptions(assumptions)
    if blocked:
        raise ValuationRefused("ASSUMPTIONS_INVALID:" + ",".join(sorted(set(blocked))))
    d = A._derive(facts)
    ctx = A.valuation_context(market.period, decision_at)
    px, measure = gated_price(market, entity)
    domain = a["A_REVERSE_DOMAIN"]
    checks = []
    try:
        g_fwd = V.exact(a["A_G_FORWARD"], "A_G_FORWARD")
        base_br = V.fcff_bridge(A.bridge_inputs(facts, d), ctx)
        expo = M.exposures({k: facts[k]["value"] for k in M.EXPOSURE_ITEMS}, a["A_FX_BASE"])
        claims = A.equity_claims(facts, d)
        mechs = A.mechanisms(a)
        rho = A._rate("A_RHO", a, "RATIO")
        scenarios, trace = [], {}
        for sid in A.SCENARIO_IDS:
            mo = M.mechanism_deltas(expo, a["A_FX_SHOCK"], mechs[sid])
            if mo["status"] != "OK":
                raise ValuationRefused(f"Q08_SCENARIO_NOT_COMPUTED:{sid}:{mo['status']}")
            path = M.scenario_path({k: base_br[k] for k in M.BRIDGE_ITEMS}, mo, d["nwc_ratio"]["value"], base_br["tax_rate"],
                                   da_shock=a["A_DA_SHOCK"], capex_shock=a["A_CAPEX_SHOCK"])
            n1 = V.nopat_next_from_bridge(base_br, rho, path[M.PERIOD_LABELS[0]]["bridge"]["delta"]["nopat"],
                                          A.next_period(), ctx)
            spec = A.forward_spec(a, n1)
            fwd = V.forward(spec, claims, ctx, a["A_G_FORWARD"])
            if fwd["status"] != "OK" or fwd["reasons"]:
                why = fwd.get("reason") or ",".join(fwd.get("reasons") or [])
                raise ValuationRefused(f"Q09_NOT_DECISION_GRADE:{sid}:{fwd['status']}:{why}")
            d1, d2 = (path[label]["bridge"]["delta"] for label in M.PERIOD_LABELS[:2])
            rv = V.reverse(spec, claims, ctx, {"price": measure}, domain)
            rc = V.reconcile_explicit_path(spec, claims, ctx, a["A_G_FORWARD"], deltas=[
                {"nopat": d1["nopat"], "fcff": d1["fcff"]}, {"nopat": d2["nopat"], "fcff": d2["fcff"]}])
            chk = economic_check(sid, px, g_fwd, fwd, rv, rc, domain)
            checks.append(chk)
            scenarios.append({"name": sid, "status": "OK", "enterprise_value": A.exact_str(fwd["enterprise_value"] * 10 ** 9),
                              "value_per_share": A.exact_str(fwd["value_per_share"]),
                              "discount_rate": A.exact_str(a["A_WACC"]), "terminal_growth": A.exact_str(a["A_GT"]),
                              "pv_terminal_fraction": A.exact_str(fwd["pv_terminal_fraction"]),
                              "input_digest": fwd["input_digest"]})
            trace[sid] = {"nopat_next_vnd_bn": A.exact_str(n1["value"]),
                          "enterprise_value_vnd_bn": A.exact_str(fwd["enterprise_value"]),
                          "equity_value_vnd_bn": A.exact_str(fwd["equity_value"]),
                          "value_per_share": A.exact_str(fwd["value_per_share"]),
                          "value_per_share_decimal": A.decimal12(fwd["value_per_share"]),
                          "net_debt_vnd_bn": A.exact_str(fwd["net_debt"]),
                          "diluted_shares_mn": A.exact_str(fwd["diluted_shares"]), "input_digest": fwd["input_digest"],
                          "implied_growth_status": rv["status"],
                          "implied_growth_eligibility": chk["implied_growth"]["eligibility"],
                          "implied_growth_intervals": chk["implied_growth"]["intervals"],
                          "implied_growth_target_enterprise_value_vnd_bn": None
                          if rv.get("target_enterprise_value") is None else A.exact_str(rv["target_enterprise_value"]),
                          "forward_reverse": chk["forward_reverse"], "reconciliation_status": rc["status"],
                          "reconciliation_enterprise_value_vnd_bn": None if rc["status"] != "OK"
                          else A.exact_str(rc["reconciliation_enterprise_value"]),
                          "reconciliation_difference_vnd_bn": None if rc["status"] != "OK"
                          else A.exact_str(rc["difference"]),
                          "reconciliation_value_per_share": chk["reconciliation"]["value_per_share"]}
    except V.Refuse as exc:
        raise ValuationRefused(f"Q08Q09_REFUSED:{exc.status}:{exc.reason}") from exc
    ids = sorted(f["version_id"] for f in facts.values())
    vi = {"schema": V3_VALUATION_SCHEMA, "entity": entity, "currency": "VND", "units": dict(V3_UNITS),
          "base_period_end": fy[1], "balance_date": fy[1], "valuation_date": market.period,
          "value_is_price_forecast": False, "other_claims": "0", "base_scenario": A.SCENARIO_IDS[0],
          "scenarios": scenarios, "economic_checks": checks,
          "model": {"valuation_model": V.MODEL_VERSION, "mechanism": M.MECHANISM_VERSION, "method": VALUATION_METHOD,
                    "growth_assumption": A.exact_str(a["A_G_FORWARD"]), "timing": V.TIMING,
                    "economic_contract": ECONOMIC_CONTRACT,
                    "implied_growth_domain": checks[0]["implied_growth"]["domain"],
                    "reconciliation_method": "Q08_EXPLICIT_TWO_PERIODS_PLUS_SAME_MODEL_CONTINUATION"},
          "provenance": {"kind": V3_PROVENANCE, "computed_at": decision_at, "q06_version_ids": ids,
                         "bridge_digest": base_br["bridge_digest"], "assumptions_sha256": A.jsha(A.ser(assumptions))}}
    balance = {"gross_debt": _base_int(d["gross_debt"]["value"] * 10 ** 9), "cash": _base_int(facts["cash"]["value"] * 10 ** 9),
               "basic_shares": _base_int(facts["shares_out"]["value"] * 10 ** 6),
               "dilutive_shares": _base_int(facts["dilutive_shares"]["value"] * 10 ** 6)}
    balance_inputs = {"gross_debt": [facts["debt_fixed"]["version_id"], facts["debt_floating"]["version_id"]],
                      "cash": [facts["cash"]["version_id"]], "basic_shares": [facts["shares_out"]["version_id"]],
                      "dilutive_shares": [facts["dilutive_shares"]["version_id"]]}
    derived = {n: {"formula": "Q06_FACT_FOR_Q08_Q09", "inputs": [f["version_id"]], "value": A.exact_str(f["value"])}
               for n, f in facts.items()}
    fact_values = {n: [f["version_id"], A.exact_str(f["value"]), f["unit"]] for n, f in facts.items()}
    return {"valuation_input": vi, "assumptions": A.ser(assumptions), "balance": balance, "balance_inputs": balance_inputs, "derived": derived,
            "facts": facts, "fact_values": fact_values, "base_bridge": {k: A.exact_str(base_br[k]) for k in
                                                                        ("ebit", "nopat", "fcff", "net_reinvestment")},
            "scenarios": trace, "available_at": max((f["available_at"] for f in facts.values()), key=A.ts)}


# ----------------------------------------------------------------------------- ranh giới: tính lại cho evaluator
def _reading_index(store, at):
    """Khung as-of của store tại `at` và chỉ mục các cách đọc của thư viện confuser (cùng `confusers` mà V3 dùng),
    theo tập dữ kiện thật sự đổi. Cache trên store, khóa bằng mốc + độ dài sổ + đầu chuỗi (mọi append ⇒ chỉ mục mới)."""
    cache = store.__dict__.setdefault("_q05q10_reading_index", {})
    k = (at, len(store.log), store.chain_head())
    if k not in cache:
        cache.clear()
        base = {v.version_id: interp_from(v.version_id, v) for v in store.known_observations(at)}
        index = {}
        for cid, _dim, _ids, changes, _tainted in confusers(base):
            eff = frozenset(f for f, ch in changes.items() if replace(base[f], **ch) != base[f])
            index.setdefault(eff, []).append((cid, changes))
        cache[k] = (base, index)
    return cache[k]


def frame_reading(frame, store, at):
    """'BASE' nếu khung đúng là khung as-of của store; id confuser nếu khung là đúng một biến đổi thư viện của nó.
    Khung không suy ra được từ store (dữ kiện sửa tay, thêm/bớt bản ghi) ⇒ từ chối."""
    if not isinstance(frame, dict):
        raise ValuationRefused("Q06_FRAME_NOT_DERIVED_FROM_STORE:NOT_A_MAPPING")
    base, index = _reading_index(store, at)
    if frame == base:
        return "BASE"
    if set(frame) != set(base):
        raise ValuationRefused("Q06_FRAME_NOT_DERIVED_FROM_STORE:VERSION_SET_DIFFERS")
    diff = frozenset(f for f in base if frame[f] != base[f])
    for cid, changes in index.get(diff, ()):
        if apply(base, changes) == frame:
            return cid
    raise ValuationRefused("Q06_FRAME_NOT_DERIVED_FROM_STORE:NOT_A_LIBRARY_READING")


BASIS_KEYS = frozenset({"entity", "scope", "fy", "market_period", "assumptions"})


def _case_price_fact(case, entity, market_period):
    """Giá mà evaluator dùng để quyết định (dữ kiện `price` được ràng buộc của case) — cũng là giá của đảo Q09."""
    bindings = case.get("fact_bindings")
    fid = bindings.get("price") if isinstance(bindings, dict) else None
    hits = [f for f in case.get("facts") or [] if isinstance(f, dict) and f.get("fact_id") == fid]
    if len(hits) != 1:
        raise ValuationRefused("PRICE_FACT_NOT_BOUND")
    f = hits[0]
    if (f.get("entity"), f.get("metric"), f.get("period_end"), f.get("period_basis"), f.get("unit"), f.get("currency")) \
            != (entity, "last_price", market_period, "INSTANT", "currency_per_share", "VND"):
        raise ValuationRefused("PRICE_FACT_DIFFERS_FROM_VALUATION_BASIS")
    return f


def recompute_valuation(store, frame, case, evaluated_at):
    """Gọi bởi evaluator (schema 3). Tính lại Q06 → Q08 → Q09 trên khung đang xét bằng đúng `valuate`; chỉ đọc
    cơ sở định giá công khai của case (thực thể, phạm vi, kỳ, phiên thị trường, giả định) và đối chiếu nó với case."""
    if getattr(store, "namespace", None) != "SYNTHETIC":
        raise ValuationRefused("REAL_CASE_PIT_ADAPTER_NOT_READY: only the synthetic namespace is recomputable")
    basis = case.get("valuation_basis")
    if not isinstance(basis, dict) or set(basis) != BASIS_KEYS:
        raise ValuationRefused("VALUATION_BASIS_MISSING_OR_MALFORMED")
    entity, scope, fy, mp = basis["entity"], basis["scope"], tuple(basis["fy"]), basis["market_period"]
    periods = case.get("financial_periods") or {}
    if (entity != case.get("ticker") or SCOPE_MAP.get(scope) != case.get("scope") or len(fy) != 2
            or fy[1] != periods.get("base_flow") or fy[1] != periods.get("balance") or mp != case.get("market_period")):
        raise ValuationRefused("VALUATION_BASIS_DIFFERS_FROM_CASE")
    pf = _case_price_fact(case, entity, mp)
    reading = frame_reading(frame, store, evaluated_at)
    val = valuate(frame, store, basis["assumptions"], entity=entity,
                  market=SimpleNamespace(period=mp, price=pf["value"], available_at=pf["available_at"]),
                  decision_at=evaluated_at, fy=fy, scope=scope)
    return {"valuation_input": val["valuation_input"], "balance": val["balance"],
            "balance_sources": {k: sha(v) for k, v in val["balance_inputs"].items()}, "reading": reading,
            "store_namespace": store.namespace, "store_head": store.head_at(evaluated_at),
            "q06_version_ids_sha256": sha(val["valuation_input"]["provenance"]["q06_version_ids"]),
            "assumptions_sha256": val["valuation_input"]["provenance"]["assumptions_sha256"]}


# ----------------------------------------------------------------------------- case schema v3
def build_case_v3(template, entity, val, market, decision_at, valid_until, fy, scope):
    """Case v3: dữ kiện số dư từ khung Q06 + định giá ngoài; dữ kiện thị trường/danh mục giống `paper.build_case` từng
    trường (cùng id, metric, cơ sở, phạm vi; có test đối chiếu). Không có normalized_fcff, không có kịch bản DCF."""
    case = copy.deepcopy(template)
    case.pop("valuation_scenarios", None)
    case.update(schema_version=3, case_id=f"SYNTH_Q07_{entity[6:]}", ticker=entity, as_of=decision_at,
                valid_until=valid_until, market_period=market.period, scope=SCOPE_MAP[scope],
                financial_periods={"base_flow": fy[1], "balance": fy[1]}, valuation_input=val["valuation_input"],
                valuation_basis={"entity": entity, "scope": scope, "fy": list(fy), "market_period": market.period,
                                 "assumptions": val["assumptions"]})
    bindings = {k: v for k, v in case["fact_bindings"].items() if k not in ("base_fcff", "net_debt", "shares")}
    bindings.update(gross_debt="gross_debt", cash="cash", basic_shares="basic_shares", dilutive_shares="dilutive_shares")
    case["fact_bindings"] = bindings

    def fact(fid, ent, metric, start, end, basis, unit, ccy, value, avail, src_sha, fscope=None):
        return {"fact_id": fid, "entity": ent, "metric": metric, "period_start": start, "period_end": end,
                "period_basis": basis, "scope": fscope or SCOPE_MAP[scope], "unit": unit, "currency": ccy,
                "value": value, "available_at": avail, "source_id": "SYNTHETIC_Q06_PROJECTION",
                "source_sha256": src_sha, "source_locator": f"synthetic:q06:{fid}", "review_status": "SYNTHETIC"}
    p, b, src, av = "SYNTH_PORTFOLIO", val["balance"], val["balance_inputs"], val["available_at"]
    mk = market.period, market.period
    case["facts"] = [
        fact("gross_debt", entity, "gross_debt", fy[1], fy[1], "INSTANT", "currency", "VND", b["gross_debt"], av, sha(src["gross_debt"])),
        fact("cash", entity, "cash_and_equivalents", fy[1], fy[1], "INSTANT", "currency", "VND", b["cash"], av, sha(src["cash"])),
        fact("basic_shares", entity, "basic_shares", fy[1], fy[1], "INSTANT", "shares", "NONE", b["basic_shares"], av, sha(src["basic_shares"])),
        fact("dilutive_shares", entity, "dilutive_potential_shares", fy[1], fy[1], "INSTANT", "shares", "NONE",
             b["dilutive_shares"], av, sha(src["dilutive_shares"])),
    ]
    msrc = sha(val["valuation_input"]["provenance"]["q06_version_ids"])
    case["facts"] += [
        fact("price", entity, "last_price", *mk, "INSTANT", "currency_per_share", "VND", market.price, market.available_at, msrc),
        fact("adv", entity, "average_daily_traded_value", *mk, "TRAILING_AVERAGE", "currency", "VND", market.adv, market.available_at, msrc),
        fact("nav", p, "portfolio_nav", *mk, "INSTANT", "currency", "VND", market.nav, market.available_at, msrc, p),
        fact("available_cash", p, "available_cash", *mk, "INSTANT", "currency", "VND", market.cash, market.available_at, msrc, p),
        fact("current_quantity", entity, "position_quantity", *mk, "INSTANT", "shares", "NONE", market.quantity, market.available_at, msrc, p),
        fact("sector_exposure_value", "SYNTH_SECTOR", "sector_exposure_value", *mk, "INSTANT", "currency", "VND",
             market.sector_value, market.available_at, msrc, p),
        fact("market_tradable", entity, "market_tradable", *mk, "INSTANT", "flag", "NONE", market.tradable, market.available_at, msrc),
    ]
    case["thesis"] = dict(case["thesis"], reasons=[
        "Conditional Q09 valuation from Q08 scenarios " + ", ".join(A.SCENARIO_IDS) + "; not a return or price forecast"],
        invalidation_conditions=["A Q06 fact correction changes the valuation inputs (recomputed at every decision)",
                                 "The paper hypothesis is falsified, expires or loses its supporting fact",
                                 "Input period or quote becomes stale"],
        evidence_ids=[f["fact_id"] for f in case["facts"]])
    return case


# ----------------------------------------------------------------------------- B-02: pin policy hiệu lực
def effective_policy_pin(policy, template, enabled, robustness, assumptions):
    """Pin của policy ĐANG HIỆU LỰC: Policy đã validate lại (không tin đối tượng truyền vào), template/rules của case,
    tập confuser bật, đặc tả robustness, giả định Q08/Q09 và phiên bản hợp đồng căn cứ kinh tế. Không bao giờ null."""
    if not isinstance(policy, Policy):
        raise PolicyPinError("POLICY_NOT_VALIDATED", "a decision_support.policy.Policy is required")
    try:
        caps = dict(policy.capabilities)
        Policy(policy.version, policy.mode, caps)
        policy.require("conditional_decisions")
    except (PolicyError, TypeError) as exc:
        raise PolicyPinError("POLICY_NOT_VALID", str(exc)) from None
    if not isinstance(template, dict) or not isinstance(template.get("rules"), dict):
        raise PolicyPinError("POLICY_TEMPLATE_RULES_MISSING")
    if not isinstance(robustness, RobustnessSpec):
        raise PolicyPinError("ROBUSTNESS_SPEC_NOT_VALIDATED")
    try:
        body = {"schema": POLICY_PIN_SCHEMA, "policy": {"version": policy.version, "mode": policy.mode,
                                                        "capabilities": caps},
                "template_sha256": S5.jsha(template), "enabled": sorted(enabled), "robustness": asdict(robustness),
                "assumptions_sha256": A.jsha(A.ser(assumptions)), "economic_contract": ECONOMIC_CONTRACT}
        return S5.jsha(body)
    except (TypeError, ValueError) as exc:
        raise PolicyPinError("POLICY_PIN_NOT_COMPUTABLE", type(exc).__name__) from None


# ----------------------------------------------------------------------------- B-03: tiền tố sổ đã khóa
def prefix_length(store, head):
    if head == "0" * 64:
        return 0
    for i, e in enumerate(store.log):
        if e["chain"] == head:
            return i + 1
    raise PrefixError("LOCKED_PREFIX_NOT_IN_STORE_LOG", head[:16])


def locked_prefix(store, head):
    """Store chỉ đọc gồm đúng tiền tố sổ tới `head` (thứ tự, phiên bản, sự kiện, đăng ký như lúc khóa). Mục append sau
    (kể cả khai thời điểm ≤ mốc, hay mục không ngày được neo sau) không có trong tiền tố. Kiểm lại đầu chuỗi."""
    n = prefix_length(store, head)
    if n == len(store.log):
        return store
    view = object.__new__(type(store))
    view.namespace = store.namespace
    view.log = [dict(e) for e in store.log[:n]]
    view.versions, view.heads, view.doc_ids, view.events, view.nl09 = {}, {}, {}, [], []
    events, nl09 = iter(store.events), iter(store.nl09)
    for e in view.log:
        if e["kind"] == "FACT":
            v = store.versions[e["id"]]
            view.versions[e["id"]] = v
            view.heads[v.lineage] = e["id"]
            view.doc_ids[v.locator.doc_sha256] = v.source_doc_id
        elif e["kind"] in ("EVENT", "NL09"):
            x = next(events if e["kind"] == "EVENT" else nl09)
            if sha(asdict(x)) != e["id"]:
                raise PrefixError("LOCKED_PREFIX_NOT_REBUILDABLE", e["kind"])
            (view.events if e["kind"] == "EVENT" else view.nl09).append(x)
    for name in ("mapping", "trust", "acceptance", "docmeta", "artifact_registry"):
        reg = copy.copy(getattr(store, name))
        reg._rows = [dict(r) for r in reg._rows if r["seq"] is not None and r["seq"] < n]
        reg._store = view
        setattr(view, name, reg)
    if view.chain_head() != head:
        raise PrefixError("LOCKED_PREFIX_NOT_REBUILDABLE", "chain head")
    return view


def backfill_after_lock(store, head, decided_at):
    """Mục append SAU tiền tố đã khóa nhưng biết được (theo sổ hiện tại) tại mốc đã khóa: backfill, không hồi tố."""
    n, cut = prefix_length(store, head), ts(decided_at)
    out = []
    for j in range(n, len(store.log)):
        b = store._known_bound(j)
        if b is not None and b <= cut:
            e = store.log[j]
            out.append({"seq": j, "kind": e["kind"], "recorded_at": e["recorded_at"], "known_bound": b.isoformat()})
    return out


# ----------------------------------------------------------------------------- bàn Q07 kế thừa, chỉ thay nguồn định giá
class ChainDesk(PaperDesk):
    """PaperDesk V3 nguyên vẹn; `_card` đổi nguồn định giá (Q08/Q09 tính lại trên khung đưa vào), `decide` chạy trên
    tiền tố sổ đã khóa và dưới pin policy hiệu lực, `replay_from_record` theo hợp đồng wire v2 + pin + tiền tố."""

    def __init__(self, evaluate_case, policy, template, store, enabled, *, assumptions, code_pins=None,
                 policy_pin=None, robustness=RobustnessSpec(), **kw):
        a = copy.deepcopy(assumptions)
        effective = effective_policy_pin(policy, template, enabled, robustness, a)
        if policy_pin is not None and policy_pin != effective:
            raise PolicyPinError("POLICY_PIN_NOT_EFFECTIVE",
                                 "a caller-declared pin is never trusted; it must equal the pin of the validated policy")
        pins = dict(code_pins or {})
        pins["q05q10_chain"] = {"version": CHAIN_VERSION, "modules": chain_code_pins(),
                                "assumptions_sha256": A.jsha(A.ser(a))}
        super().__init__(evaluate_case, policy, template, store, enabled, code_pins=pins, policy_pin=effective,
                         robustness=robustness, **kw)
        self.assumptions = a
        self.valuations = []
        self._replay_head = None

    def current_policy_pin(self):
        return effective_policy_pin(self.policy, self.template, self.enabled, self.robustness, self.assumptions)

    def decide(self, **kw):
        self.valuations = []
        if self.current_policy_pin() != self.policy_pin:
            raise PolicyPinError("EFFECTIVE_POLICY_PIN_STALE",
                                 "policy or decision configuration changed after the pin was computed")
        full = self.store
        head = self._replay_head if self._replay_head is not None else full.head_at(kw["decision_at"])
        self.store = locked_prefix(full, head)
        try:
            return super().decide(**kw)
        finally:
            self.store = full

    def _card(self, frame, entity, market, decision_at, valid_until, fy, scope):
        n = len(self.valuations)
        try:
            val = valuate(frame, self.store, self.assumptions, entity=entity, market=market, decision_at=decision_at,
                          fy=fy, scope=scope)
        except (LookupError, AmbiguousFact) as exc:
            self.valuations.append({"call": n, "reading": "BASE" if n == 0 else "ALTERNATIVE", "status": "REFUSED",
                                    "reason": str(exc)})
            raise
        case = build_case_v3(self.template, entity, val, market, decision_at, valid_until, fy, scope)
        card = self.evaluate_case(case, self.policy, evaluated_at=decision_at, q06_store=self.store, q06_frame=frame)
        base = next((t for t in self.valuations if t.get("call") == 0 and t["status"] == "OK"), None)
        self.valuations.append({
            "call": n, "reading": "BASE" if n == 0 else "ALTERNATIVE", "status": "OK",
            "fact_values_sha256": A.jsha(val["fact_values"]),
            "facts_changed_vs_base": None if base is None else sorted(
                k for k, v in val["fact_values"].items() if base["fact_values"].get(k) != v),
            "fact_values": val["fact_values"], "base_bridge": val["base_bridge"], "scenarios": val["scenarios"],
            "valuation_input_sha256": A.jsha(val["valuation_input"]), "case_sha256": sha(case),
            "verification_reading": ((card.get("valuation") or {}).get("verification") or {}).get("reading"),
            "economic_basis": ((card.get("valuation") or {}).get("economic_basis") or {}).get("status"),
            "card_action": card["action"], "card_risk_gate": card["risk_gate"],
            "card_reasons": list(card["reasons"])})
        return card, case, val["derived"]

    def replay_from_record(self, record, hypothesis):
        """Hợp đồng wire Q07_RECORD_WIRE_v2: hợp đồng sai ⇒ ERROR có mã (kiểm trước mọi truy cập lồng); pin chuỗi/
        giả định khác ⇒ INCONCLUSIVE; pin policy thiếu ⇒ INCONCLUSIVE, khác pin hiệu lực hiện tại ⇒ INCONCLUSIVE;
        tiền tố đã khóa không có trong sổ ⇒ MISMATCH; rồi pin V3 (mã chạy, evaluator) như cũ; tính lại trên đúng tiền
        tố đã khóa; so ở dạng wire. Backfill sau khóa không đổi kết quả, chỉ được ghi chú."""
        bad = W.wire_violations(record)
        if bad:
            return bad
        locked = record["code_pins"].get("q05q10_chain")
        now = {"version": CHAIN_VERSION, "modules": chain_code_pins(), "assumptions_sha256": A.jsha(A.ser(self.assumptions))}
        if locked is None or W.to_wire(locked) != W.to_wire(now):
            return "INCONCLUSIVE", "CHAIN_CODE_OR_ASSUMPTIONS_DIFFER_FROM_LOCKED_PINS"
        if record["policy_pin"] is None:
            return "INCONCLUSIVE", "POLICY_PIN_MISSING"
        try:
            current = self.current_policy_pin()
        except PolicyPinError as exc:
            return "ERROR", f"POLICY_PIN_NOT_COMPUTABLE:{exc.code}"
        if record["policy_pin"] != current:
            return "INCONCLUSIVE", "POLICY_DIFFERS_FROM_LOCKED_PIN"
        head = record["store_chain_head_at_lock"]
        try:
            prefix_length(self.store, head)
        except PrefixError:
            return "MISMATCH", ["store_chain_head_at_lock"]
        self._replay_head = head
        try:
            status, detail = W.replay_wire(self, record, hypothesis, native=super().replay_from_record)
        finally:
            self._replay_head = None
        if status == "VERIFIED":
            late = backfill_after_lock(self.store, head, record["decided_at"])
            if late:
                detail = f"{detail}:BACKFILL_AFTER_LOCK_IGNORED:{len(late)}"
        return status, detail


# ----------------------------------------------------------------------------- Q10 tư vấn (sau khóa, không ảnh hưởng)
def q10_advisory(ledger, assumptions, fact_names, decision_at):
    base = {"decision_effect": "NONE", "probability_adjustment": "NONE", "computed_after_q07_lock": True}
    if ledger is None:
        return dict(base, status="NOT_PROVIDED")
    if not isinstance(ledger, dict) or set(ledger.get("rows", {})) != set(A.LESSONS) or any(
            r.get("tier") != "NHỚ" for r in ledger["rows"].values()):
        return dict(base, status="SOURCE_TIER_OR_ROWS_INVALID",
                    reason="BH-21/25/48 phải có trong sổ hiện hành ở cấp NHỚ; không nâng, không hạ cấp nguồn")
    a, blocked = A._assumptions(assumptions)
    if blocked:
        return dict(base, status="ASSUMPTIONS_INVALID", reasons=sorted(set(blocked)))
    out = A._q10(ledger, fact_names, [k for k in A.ASSUMPTION_UNITS if a.get(k) is not None], decision_at[:10],
                 roic_new=a["A_ROIC_NEW"], rate_shock=a["A_RATE_SHOCK"])
    specs = A.q10_specs(roic_new=a["A_ROIC_NEW"], rate_shock=a["A_RATE_SHOCK"])
    for lid, e in out["lessons"].items():
        e["counterexample"] = specs[lid]["counterexample"]
        e["observable_test"] = specs[lid]["observable_test"]
        e["applicability"] = specs[lid]["applicability"]
    return A.ser(dict(out, **base, status="ADVISORY_ONLY"))


# ----------------------------------------------------------------------------- B1: trạng thái tách khỏi intent/fill
VALUATION_REFUSAL_PREFIXES = ("Q06_FACT", "Q06_EVIDENCE", "Q06_FRAME", "Q08", "Q09", "ASSUMPTIONS", "PRICE_")
AS_OF_WORDS = ("stale", "expired", "future-dated", "REAL_CASE_PIT_ADAPTER_NOT_READY")


def b1_outcome(rec, v3rec, rules, *, error=None):
    """Trạng thái B1 (ADR-0032) từ bản ghi lát cắt (cổng K5) và bản ghi V3 đã khóa. Thuần, tái lập được khi replay.

    ERROR: lỗi đầu vào/wire/mô hình/runtime. REFUSED: cổng cứng (thị trường, ngữ nghĩa Q06, as-of) hoặc không khả thi
    — ý định (kể cả giảm rủi ro) được giữ, không fill. UNKNOWN: thiếu căn cứ kinh tế (phủ quyết B-01 hạ BUY xuống
    WAIT/HOLD, định giá bị từ chối, luận đề bất định) — không tăng phơi nhiễm. NO_ACTION: WAIT/HOLD do chính định giá
    forward đã tái tính, đủ cổng phù hợp hành động (không bắt buộc qualified). ACTION: quyết định + khối lượng mô
    phỏng đủ điều kiện > 0. Giảm rủi ro vượt trần không bị cấm vì luận đề/định giá bất định (cổng K5 đủ cho giảm).
    Không fill (Q13 chưa mở); thực thi thật luôn 0; NO_POLICY thuộc planner nhiều kỳ (chưa mở)."""
    out = {"contract": B1_CONTRACT, "status": None, "reasons": [], "intent": None, "basis": None,
           "proposed_quantity": 0, "simulated_daily_eligible_quantity": 0, "actual_executable_quantity": 0,
           "fill": "NOT_SIMULATED_Q13_NOT_OPENED", "qualified_v3": False, "market_gate": None, "q06_gate": None,
           "economic_basis": None, "exposure_increase": None, "residual_risk": None,
           "no_policy": "NOT_EVALUATED_MULTI_PERIOD_PLANNER_NOT_OPENED"}

    def done(status, *reasons, **kw):
        if status not in B1_STATUSES:
            raise ValueError(f"B1_STATUS_NOT_IN_CONTRACT:{status}")
        out.update(kw, status=status)
        out["reasons"] = [str(x) for x in reasons]
        return out
    if error is not None:
        return done("ERROR", *error)
    if not isinstance(rec, dict) or rec.get("schema") != S5.SLICE_SCHEMA:
        return done("ERROR", *((rec or {}).get("reasons") or ["SLICE_RECORD_MISSING"]))
    gate = rec["market_gate"]
    out["market_gate"] = gate["status"]
    if gate["status"] != S5.GATE_OK:
        if gate.get("k5_error"):
            return done("ERROR", "K5_INPUT_ERROR", gate["k5_error"])
        return done("REFUSED", "MARKET_GATE_BLOCKED", *gate.get("reasons") or [])
    if not isinstance(v3rec, dict):
        return done("ERROR", "V3_RECORD_MISSING_AFTER_GATE_OK")
    q, card = v3rec["q06_gate"], v3rec["card"]
    out.update(q06_gate=q["status"], qualified_v3=v3rec["qualified"])
    eb = ((card or {}).get("valuation") or {}).get("economic_basis")
    if eb:
        out.update(economic_basis=eb["status"], exposure_increase=eb["exposure_increase"])
    try:
        plan = risk_reduction_plan(v3rec["decision_context"]["market"], rules)
    except (ValueError, TypeError, KeyError) as exc:
        return done("ERROR", "RISK_INPUT_ERROR", str(exc))
    residual = None if not plan["required"] else {k: plan[k] for k in (
        "position_value", "max_position_value", "sector_value", "max_sector_value",
        "residual_position_value_after_simulation", "daily_capacity")}
    action = card["action"] if card is not None else None
    if q["status"] == "PASS" and card is not None and action != "NEEDS_REVIEW":
        if action in ("BUY", "REDUCE", "EXIT"):
            if action == "BUY" and out["exposure_increase"] != "SUPPORTED":
                return done("ERROR", "B01_INVARIANT_BROKEN_BUY_WITHOUT_ECONOMIC_SUPPORT", intent=action)
            kw = dict(intent=action, basis="Q07_GATED_DECISION", proposed_quantity=card["proposed_quantity"],
                      residual_risk=residual if action != "BUY" else None)
            if v3rec["qualified"] and v3rec["eligible_quantity"] > 0:
                return done("ACTION", *card["reasons"], simulated_daily_eligible_quantity=v3rec["eligible_quantity"], **kw)
            return done("REFUSED", "NO_FEASIBLE_SIMULATED_QUANTITY_INTENT_KEPT", *card["reasons"], **kw)
        if card["reasons"][:1] == [B01_VETO]:
            return done("UNKNOWN", *card["reasons"], intent=action, basis="B01_ECONOMIC_VETO")
        if eb is None:
            return done("UNKNOWN", "ECONOMIC_BASIS_NOT_COMPUTED", intent=action, basis="B01_ECONOMIC_BASIS")
        # B-01 đòi reverse-eligibility cho hành động TĂNG phơi nhiễm; WAIT/HOLD do chính định giá forward (không phải
        # phủ quyết) là lựa chọn vốn 0 hợp lệ với cổng phù hợp hành động (K5, Q06 PASS, Q09 tái tính, đối soát).
        return done("NO_ACTION", *card["reasons"], intent=action, basis="VALID_ZERO_CAPITAL_CHOICE")
    if plan["required"]:
        kw = dict(intent="REDUCE", basis="RISK_REDUCTION_INDEPENDENT_OF_THESIS",
                  proposed_quantity=plan["proposed_quantity"], residual_risk=residual)
        if plan["simulated_daily_eligible_quantity"] > 0:
            return done("ACTION", "PORTFOLIO_LIMIT_EXCEEDED", "THESIS_OR_VALUATION_NOT_RELIED_ON",
                        simulated_daily_eligible_quantity=plan["simulated_daily_eligible_quantity"], **kw)
        return done("REFUSED", "PORTFOLIO_LIMIT_EXCEEDED", "NO_FEASIBLE_SIMULATED_QUANTITY_INTENT_KEPT", **kw)
    if card is None and q["reasons"] and all(r.startswith(VALUATION_REFUSAL_PREFIXES) for r in q["reasons"]):
        return done("UNKNOWN", *q["reasons"], intent="NEEDS_REVIEW", basis="ECONOMIC_BASIS_MISSING")
    if q["status"] == "PASS" and card is not None:
        first = card["reasons"][0] if card["reasons"] else ""
        if first == "THESIS_UNCERTAIN_NO_ADDITIONAL_RISK":
            return done("UNKNOWN", first, intent="NEEDS_REVIEW", basis="THESIS_UNCERTAIN")
        if any(w in first for w in AS_OF_WORDS):
            return done("REFUSED", first, intent="NEEDS_REVIEW", basis="AS_OF_OR_AUTHORITY")
        return done("ERROR", first, intent="NEEDS_REVIEW", basis="EVALUATOR_INPUT_OR_MODEL")
    return done("REFUSED", "Q06_GATE_BLOCKED", *q["reasons"], intent="NEEDS_REVIEW", basis="Q06_GATE")


def solvency_signal(base_trace):
    """ADR-0032 §4 (hẹp): fixture không có lịch nghĩa vụ đến hạn, hạn mức, covenant ⇒ solvency UNKNOWN, không chặn.
    ICR = EBIT / lãi vay chỉ là tín hiệu; lãi vay không trừ lần hai trong FCFF (cầu FCFF loại lãi)."""
    icr = None
    if base_trace and base_trace.get("status") == "OK":
        interest = Fraction(base_trace["fact_values"]["interest_expense"][1])
        if interest > 0:
            icr = A.exact_str(Fraction(base_trace["base_bridge"]["ebit"]) / interest)
    return {"status": "UNKNOWN", "reason": "DUE_OBLIGATION_SCHEDULE_NOT_IN_SYNTHETIC_FIXTURE", "gating": False,
            "signals": {"interest_coverage_ebit_over_interest": icr},
            "note": "ICR is a signal only, not a solvency proof; interest is excluded from FCFF (not deducted twice)"}


class ChainSlice(S5.Slice):
    """Lát cắt Q05–Q07 nguyên vẹn (K5, cổng thị trường, sổ giả thuyết, hậu kiểm) với bàn ChainDesk.

    Entry point B1: `decide_chain` (một kỳ quyết định trên một trạng thái dữ kiện); `replay_b1` tái lập từ bản ghi."""

    def __init__(self, *, store, template, policy, evaluate_case, enabled, assumptions, ledger=None, policy_pin=None,
                 code_pins=None):
        super().__init__(store=store, template=template, policy=policy, evaluate_case=evaluate_case, enabled=enabled,
                         policy_pin=None, code_pins=code_pins)
        self.desk = ChainDesk(evaluate_case, policy, template, store, enabled, assumptions=assumptions,
                              policy_pin=policy_pin, code_pins=code_pins or {}, record_log=self.v3_log)
        self.assumptions = copy.deepcopy(assumptions)
        self.q10_ledger = ledger
        self.chain_log = DecisionLog()

    @staticmethod
    def code_identity():
        return f"{CHAIN_VERSION}:{chain_sha256()[:16]}|{S5.Slice.code_identity()}"

    def decide_chain(self, **kw):
        self.desk.valuations = []
        rec = v3rec = error = None
        try:
            rec, v3rec = self.decide(**kw)
        except (PolicyPinError, PrefixError, W.WireError) as exc:
            error = [exc.code, str(exc)]
        except Exception as exc:                      # noqa: BLE001 - system error is reported as ERROR, never passed
            error = ["UNCLASSIFIED_RUNTIME_ERROR", f"{type(exc).__name__}:{exc}"]
        vals = list(self.desk.valuations) if error is None else []
        base = vals[0] if vals and vals[0].get("call") == 0 else None
        names = sorted(base["fact_values"]) if base and base["status"] == "OK" else []
        head = None if v3rec is None else v3rec["store_chain_head_at_lock"]
        chain = {"schema": CHAIN_SCHEMA, "chain_version": CHAIN_VERSION, "chain_sha256": chain_sha256(),
                 "entity": kw.get("entity"), "decision_at": kw.get("decision_at"),
                 "slice_lock_sha256": (rec or {}).get("lock_sha256"), "slice_status": (rec or {}).get("status"),
                 "slice_status_reasons": (rec or {}).get("status_reasons"),
                 "v3_lock_sha256": None if v3rec is None else v3rec["lock_sha256"],
                 "intent": None if v3rec is None else v3rec["intent"],
                 "qualified": bool(v3rec is not None and v3rec["qualified"]),
                 "q06_gate": None if v3rec is None else {"status": v3rec["q06_gate"]["status"],
                                                         "reasons": list(v3rec["q06_gate"]["reasons"]),
                                                         "notes": list(v3rec["q06_gate"]["notes"]),
                                                         "alternatives_considered": v3rec["q06_gate"]["alternatives_considered"]},
                 "valuation_trace": vals,
                 "valuation_recomputed_per_reading": len([v for v in vals if v.get("reading") == "ALTERNATIVE"]),
                 "policy_pin": self.desk.policy_pin,
                 "prefix": {"rule": PREFIX_RULE, "head": head,
                            "log_length": None if head is None else prefix_length(self.store, head)},
                 "b1": b1_outcome(rec, v3rec, self.desk.template["rules"], error=error),
                 "solvency_signal": solvency_signal(base),
                 "q10": q10_advisory(self.q10_ledger, self.assumptions, names, kw.get("decision_at") or ""),
                 "separation": {"valuation": "q08q10_slice builders + macro_bridge + valuation_constrained (recomputed)",
                                "decision_authority": "q0607.paper.PaperDesk gate + decision.evaluate_case rules (schema v3)",
                                "economic_veto": "decision.economic_basis (B-01, re-derived from numbers)",
                                "q10": "advisory after lock; decision_effect NONE"},
                 "limits": dict(LIMITS)}
        W.validate_json_domain(chain)
        chain["lock_sha256"] = S5.jsha(chain)
        self.chain_log.append(chain)
        return chain, rec, v3rec

    def replay_b1(self, chain, v3rec, hypothesis):
        """Tái lập một kỳ B1 từ bản ghi: hợp đồng bản ghi chuỗi, liên kết khóa V3, replay V3 trên tiền tố đã khóa dưới
        pin hiện hành, rồi suy lại trạng thái B1. Backfill sau khóa được liệt kê, không đổi kết quả."""
        out = {"status": None, "detail": None, "b1_reproduced": False, "backfill_after_lock": []}
        try:
            W.validate_json_domain(chain)
        except W.WireError as exc:
            return dict(out, status="ERROR", detail=str(exc))
        if not isinstance(chain, dict) or chain.get("schema") != CHAIN_SCHEMA:
            return dict(out, status="ERROR", detail="CHAIN_RECORD_SCHEMA")
        if S5.jsha({k: v for k, v in chain.items() if k != "lock_sha256"}) != chain.get("lock_sha256"):
            return dict(out, status="MISMATCH", detail=["lock_sha256"])
        if v3rec is None:
            return dict(out, status="INCONCLUSIVE", detail="NO_V3_RECORD_TO_REPLAY")
        if not isinstance(v3rec, dict) or chain.get("v3_lock_sha256") != v3rec.get("lock_sha256"):
            return dict(out, status="MISMATCH", detail=["v3_lock_sha256"])
        status, detail = self.desk.replay_from_record(v3rec, hypothesis)
        out.update(status=status, detail=detail)
        if status != "VERIFIED":
            return out
        gated = {"schema": S5.SLICE_SCHEMA, "market_gate": {"status": S5.GATE_OK, "k5_error": None, "reasons": []}}
        b1 = b1_outcome(gated, v3rec, self.desk.template["rules"])
        out["b1_reproduced"] = W.wire_equal(b1, chain["b1"])
        out["backfill_after_lock"] = backfill_after_lock(self.store, v3rec["store_chain_head_at_lock"], v3rec["decided_at"])
        if not out["b1_reproduced"]:
            out.update(status="MISMATCH", detail=["b1"])
        return out
