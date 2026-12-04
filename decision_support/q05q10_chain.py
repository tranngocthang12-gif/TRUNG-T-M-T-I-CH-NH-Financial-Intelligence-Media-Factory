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
"""
import copy
import hashlib
import pathlib
from dataclasses import replace
from types import SimpleNamespace
from decimal import Decimal
from fractions import Fraction

from . import macro_bridge as M
from . import q05q07_slice as S5
from . import q07_wire as W
from . import q08q10_slice as A
from . import valuation_constrained as V
from .decision import V3_PROVENANCE, V3_UNITS, V3_VALUATION_SCHEMA
from .q0607.constraints import apply, confusers, interp_from
from .q0607.facts_v2 import AmbiguousFact, sha
from .q0607.paper import SCOPE_MAP, DecisionLog, PaperDesk, _lookup

CHAIN_VERSION = "q05q10-chain-2"
CHAIN_SCHEMA = "Q05Q10_CHAIN_RECORD_v1"
VALUATION_METHOD = "Q09_TWO_STAGE_LEAD_FROM_Q08_NOPAT1"
PIN_MODULES = ("q05q10_chain.py", "decision.py", "q08q10_slice.py", "q05q07_slice.py", "valuation_constrained.py",
               "macro_bridge.py", "experience.py", "facts.py", "valuation.py", "policy.py", "q07_wire.py")
LIMITS = {"economic_edge": "NOT_VALIDATED", "decision_authorized": False, "real_case_authorized": False,
          "execution_available": False, "live_order_authorized": False, "causal_attribution": "NOT_IDENTIFIED",
          "mode": "paper", "namespace": "SYNTHETIC", "evidence": "SYNTHETIC_UNVERIFIED", "ledger_written": False,
          "money_or_api": "CLOSED", "q11_q14": "NOT_OPENED", "independent_acceptance": "NOT_GRANTED"}


class ValuationRefused(LookupError):
    """Định giá không dựng được trên khung đang xét: bàn Q07 ghi lý do (cách đọc gốc) hoặc coi là lật (cách đọc thay thế)."""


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
def valuate(frame, store, assumptions, *, entity, market, decision_at, fy, scope):
    facts = q06_facts(frame, store, decision_at, entity=entity, scope=scope, fy=fy)
    a, blocked = A._assumptions(assumptions)
    if blocked:
        raise ValuationRefused("ASSUMPTIONS_INVALID:" + ",".join(sorted(set(blocked))))
    d = A._derive(facts)
    ctx = A.valuation_context(market.period, decision_at)
    try:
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
            fwd = V.forward(A.forward_spec(a, n1), claims, ctx, a["A_G_FORWARD"])
            if fwd["status"] != "OK" or fwd["reasons"]:
                why = fwd.get("reason") or ",".join(fwd.get("reasons") or [])
                raise ValuationRefused(f"Q09_NOT_DECISION_GRADE:{sid}:{fwd['status']}:{why}")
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
                          "diluted_shares_mn": A.exact_str(fwd["diluted_shares"]), "input_digest": fwd["input_digest"]}
    except V.Refuse as exc:
        raise ValuationRefused(f"Q08Q09_REFUSED:{exc.status}:{exc.reason}") from exc
    ids = sorted(f["version_id"] for f in facts.values())
    vi = {"schema": V3_VALUATION_SCHEMA, "entity": entity, "currency": "VND", "units": dict(V3_UNITS),
          "base_period_end": fy[1], "balance_date": fy[1], "valuation_date": market.period,
          "value_is_price_forecast": False, "other_claims": "0", "base_scenario": A.SCENARIO_IDS[0],
          "scenarios": scenarios,
          "model": {"valuation_model": V.MODEL_VERSION, "mechanism": M.MECHANISM_VERSION, "method": VALUATION_METHOD,
                    "growth_assumption": A.exact_str(a["A_G_FORWARD"]), "timing": V.TIMING},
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
    reading = frame_reading(frame, store, evaluated_at)
    val = valuate(frame, store, basis["assumptions"], entity=entity, market=SimpleNamespace(period=mp),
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


# ----------------------------------------------------------------------------- bàn Q07 kế thừa, chỉ thay nguồn định giá
class ChainDesk(PaperDesk):
    """PaperDesk V3 nguyên vẹn; chỉ `_card` đổi: định giá Q08/Q09 tính lại trên khung được đưa vào (gốc hoặc thay thế)."""

    def __init__(self, evaluate_case, policy, template, store, enabled, *, assumptions, code_pins=None, **kw):
        a = copy.deepcopy(assumptions)
        pins = dict(code_pins or {})
        pins["q05q10_chain"] = {"version": CHAIN_VERSION, "modules": chain_code_pins(),
                                "assumptions_sha256": A.jsha(A.ser(a))}
        super().__init__(evaluate_case, policy, template, store, enabled, code_pins=pins, **kw)
        self.assumptions = a
        self.valuations = []

    def decide(self, **kw):
        self.valuations = []
        return super().decide(**kw)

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
            "card_action": card["action"], "card_risk_gate": card["risk_gate"],
            "card_reasons": list(card["reasons"])})
        return card, case, val["derived"]

    def replay_from_record(self, record, hypothesis):
        """Hợp đồng wire Q07_RECORD_WIRE_v1: bản ghi phải đủ trường và khớp khóa; pin chuỗi/giả định, rồi pin V3
        (mã chạy, evaluator) khác ⇒ INCONCLUSIVE như cũ; tính lại từ ngữ cảnh khóa; so ở dạng wire."""
        bad = W.wire_violations(record)
        if bad:
            return bad
        locked = (record.get("code_pins") or {}).get("q05q10_chain")
        now = {"version": CHAIN_VERSION, "modules": chain_code_pins(), "assumptions_sha256": A.jsha(A.ser(self.assumptions))}
        if W.to_wire(locked) != W.to_wire(now):
            return "INCONCLUSIVE", "CHAIN_CODE_OR_ASSUMPTIONS_DIFFER_FROM_LOCKED_PINS"
        return W.replay_wire(self, record, hypothesis, native=super().replay_from_record)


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


class ChainSlice(S5.Slice):
    """Lát cắt Q05–Q07 nguyên vẹn (K5, cổng thị trường, sổ giả thuyết, hậu kiểm) với bàn ChainDesk."""

    def __init__(self, *, store, template, policy, evaluate_case, enabled, assumptions, ledger=None, policy_pin=None,
                 code_pins=None):
        super().__init__(store=store, template=template, policy=policy, evaluate_case=evaluate_case, enabled=enabled,
                         policy_pin=policy_pin, code_pins=code_pins)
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
        rec, v3rec = self.decide(**kw)
        vals = list(self.desk.valuations)
        base = vals[0] if vals and vals[0].get("call") == 0 else None
        names = sorted(base["fact_values"]) if base and base["status"] == "OK" else []
        chain = {"schema": CHAIN_SCHEMA, "chain_version": CHAIN_VERSION, "chain_sha256": chain_sha256(),
                 "entity": kw.get("entity"), "decision_at": kw.get("decision_at"),
                 "slice_lock_sha256": rec.get("lock_sha256"), "slice_status": rec.get("status"),
                 "slice_status_reasons": rec.get("status_reasons"),
                 "v3_lock_sha256": None if v3rec is None else v3rec["lock_sha256"],
                 "intent": None if v3rec is None else v3rec["intent"],
                 "qualified": bool(v3rec is not None and v3rec["qualified"]),
                 "q06_gate": None if v3rec is None else {"status": v3rec["q06_gate"]["status"],
                                                         "reasons": list(v3rec["q06_gate"]["reasons"]),
                                                         "notes": list(v3rec["q06_gate"]["notes"]),
                                                         "alternatives_considered": v3rec["q06_gate"]["alternatives_considered"]},
                 "valuation_trace": vals,
                 "valuation_recomputed_per_reading": len([v for v in vals if v.get("reading") == "ALTERNATIVE"]),
                 "q10": q10_advisory(self.q10_ledger, self.assumptions, names, kw.get("decision_at") or ""),
                 "separation": {"valuation": "q08q10_slice builders + macro_bridge + valuation_constrained (recomputed)",
                                "decision_authority": "q0607.paper.PaperDesk gate + decision.evaluate_case rules (schema v3)",
                                "q10": "advisory after lock; decision_effect NONE"},
                 "limits": dict(LIMITS)}
        chain["lock_sha256"] = S5.jsha(chain)
        self.chain_log.append(chain)
        return chain, rec, v3rec
