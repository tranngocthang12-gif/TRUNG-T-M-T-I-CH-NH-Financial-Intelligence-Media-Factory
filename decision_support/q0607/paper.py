"""Q07 v3 decision step (round 3: R1-R4 on top of v2 G1-G3).

R1: every lookup (base inputs, alternatives, `resolve_key`) reads through view.LineageIndex, the
    as-of context shared with FactStore.resolve, falsifiers and constraints; targets are read in
    the frame being evaluated (transformed or not).
R2: (a) a cross-report CASH_LINK is built only from AS-OF filing-index evidence of the report
    cohort (`DocMeta.amends`) and the kernel-resolved effective B01.110 of that cohort; missing,
    conflicting or outside-cohort evidence is recorded as UNKNOWN (no link).
    (b) an alternative reading (tainted OR untainted) is set aside only when trusted, bound,
    as-of evidence VERIFIES every dimension it changes on every affected fact of the closure;
    the hypothesis inputs use the adjudicated state; everything else keeps v2's vetoes.
R3: the record locks `decision_context`, `running_code_pins` and `evaluator_pin` so that the
    post-mortem can REPLAY from the record itself (`replay_from_record`), not from caller kwargs.
v2 docstring follows.
Q07 v2 decision step (round 2: G1-G3).

G2: the desk lookup resolves through kernel.resolve_observations, exactly like FactStore and
    falsifiers; the key carries an explicit dimension and a real period window.
G3: the hypothesis dependencies are checked BEFORE anything else (support/assumption/falsifier
    ids, namespace/entity, as-of, created<=decision<expiry, typed, deadlines, already-known
    falsifiers, live VALIDITY). Missing ids are reported, never dropped. Confuser coverage must
    be complete: skipped/unknown/missing coverage is never "robust"; "no applicable confuser"
    is reported separately. Base and alternatives pass through the same qualification test.
    Outcome terms (horizon, entry, cost, quantity) are LOCKED into the record.
G1: the record carries the as-of snapshot of every registry; replay reads registries as of the
    decision time, so later registrations cannot change a locked decision.
"""
from dataclasses import asdict, dataclass
from datetime import timedelta
from decimal import Decimal
import copy
import hashlib
import inspect
import pathlib

from .constraints import CONFUSER_LIBRARY_VERSION, _xreport_compatible, analyze, apply, confusers, interp_from
from .facts_v2 import AmbiguousFact, FactStore, sha, ts
from .hypothesis import validate_for_decision
from .kernel import resolve_observations
from .view import LineageIndex

def lineage_index(store, at):
    """One LineageIndex per (store, cut, log state): the context is the same object for every path.
    The cache lives ON the store (never keyed by id(), which Python may reuse after collection) and
    is keyed by the cut and the log's chain head, so any append yields a fresh index."""
    cache = store.__dict__.setdefault("_lineage_index_cache", {})
    k = (at, len(store.log), store.chain_head())
    if k not in cache:
        if len(cache) > 64:
            cache.clear()
        cache[k] = LineageIndex(store, at)
    return cache[k]


def running_code_pins():
    """SHA-256 of every module of THIS package as loaded (what a replay would actually run)."""
    here = pathlib.Path(__file__).resolve().parent
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(here.glob("*.py"))}


def evaluator_pin(fn):
    try:
        path = inspect.getsourcefile(fn)
        return None if path is None else hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    except (TypeError, OSError):
        return None

SCOPE_MAP = {"CONSOLIDATED": "consolidated", "SEPARATE": "separate"}
MONEY_DIMS = {"money", "money_per_share"}


@dataclass(frozen=True)
class Market:
    period: str
    available_at: str
    price: float
    adv: float
    nav: float
    cash: float
    quantity: int
    sector_value: float
    tradable: int


@dataclass(frozen=True)
class RobustnessSpec:
    value_rel_tol: str = "0"
    quantity_abs_tol: int = 0
    fields: tuple = ("action", "risk_gate", "eligible_quantity", "valid_until", "value_range", "gap_after_cost")


def _key_filter(key, period, entity, scope, currency, dim):
    if entity is None or scope is None or currency is None:
        raise ValueError("FULL_ECONOMIC_KEY_REQUIRED: entity, scope and currency ('NONE' for non-money)")
    if dim is None:
        if currency == "NONE":
            raise ValueError("DIMENSION_REQUIRED: shares/ratio/flag must be named explicitly")
        dim = "money"
    if (dim in MONEY_DIMS) == (currency == "NONE"):
        raise ValueError("currency must be given exactly for money dimensions")
    start, end = (period if isinstance(period, tuple) else (None, period))
    st, code, basis = key
    ccy = None if currency == "NONE" else currency

    def select(i):
        return ((i.statement, i.row_code, i.basis, i.p_end, i.entity, i.scope, i.dim, i.currency) ==
                (st, code, basis, end, entity, scope, dim, ccy) and (start is None or i.p_start == start))
    return select, dim, (st, code, basis, end, entity, scope)


def resolve_key(frame, key, period, decision_at, store, entity=None, scope=None, currency=None, *, dim=None):
    """R1: the full kernel result for one economic key, read in `frame` under the shared as-of
    context (same observations/targets as FactStore.resolve when the frame is the store's view)."""
    select, _, _ = _key_filter(key, period, entity, scope, currency, dim)
    ctx = lineage_index(store, decision_at).context(frame)
    return resolve_observations(ctx.observations(select), backed=lambda o: store.backed(o.doc, o.authority, decision_at),
                                target_of=ctx.target_of)


def _lookup(frame, key, period, decision_at, store, entity=None, scope=None, currency=None, *, dim=None):
    """Resolve (statement,row,basis) for an explicit entity/scope/currency/dimension and window.

    period: 'YYYY-MM-DD' end date (the interpretation's own window must then be valid for its
    basis, which Period guarantees) or (start, end) to pin the full window.
    """
    select, dim, (st, code, basis, end, entity, scope) = _key_filter(key, period, entity, scope, currency, dim)
    r = resolve_key(frame, key, period, decision_at, store, entity, scope, currency, dim=dim)
    if r["status"] == "NONE":
        ctx = lineage_index(store, decision_at).context(frame)
        other = sorted({(i.dim, i.currency) for i in ctx.observations() if (i.statement, i.row_code, i.basis, i.p_end, i.entity, i.scope)
                        == (st, code, basis, end, entity, scope)} - {(dim, None if currency == "NONE" else currency)})
        if other:
            raise LookupError(f"DIMENSION_OR_CURRENCY_MISMATCH:{st}:{code}:{end}:wanted={dim}/{currency}:found={other}")
        raise LookupError(f"NOT_AVAILABLE_AT_DECISION:{st}:{code}:{end}:{dim}")
    if r["status"] == "AMBIGUOUS":
        raise AmbiguousFact(f"AMBIGUOUS_INPUT:{st}:{code}:{end}:" + ",".join(r["reasons"]))
    return r["head"].base(), r["head"].fid


def cross_report_links(frame, store, at):
    """R2(a): cross-report CASH_LINK pairs established from AS-OF evidence only.
    Returns (links [(b03_70_fid, b01_110_fid)], trace [str]). No evidence -> UNKNOWN in trace, no link."""
    ctx = lineage_index(store, at).context(frame)
    heads = ctx.observations()
    links, trace = [], []
    for i in sorted((x for x in heads if (x.statement, x.row_code, x.basis) == ("B03", "70", "FY")), key=lambda x: x.fid):
        same_doc = [j for j in heads if (j.statement, j.row_code) == ("B01", "110") and j.doc == i.doc
                    and (j.entity, j.regime, j.p_end, j.scope, j.currency) == (i.entity, i.regime, i.p_end, i.scope, i.currency)]
        if same_doc:
            continue                                     # the v2 same-document link applies
        cohort, why = store.docmeta.cohort(i.doc, at)
        if cohort is None:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:{why}")
            continue
        cands = [j for j in heads if (j.statement, j.row_code, j.basis) == ("B01", "110", "INSTANT") and j.doc in cohort
                 and j.doc != i.doc and j.p_start == j.p_end and (j.entity, j.regime, j.p_end, j.scope, j.currency, j.dim)
                 == (i.entity, i.regime, i.p_end, i.scope, i.currency, i.dim)]
        if not cands:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:NO_B01_110_IN_COHORT")
            continue
        keys = {j.econ_key() for j in cands}
        if len(keys) != 1:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:MULTIPLE_B01_110_KEYS")
            continue
        k = keys.pop()
        r = resolve_observations(ctx.observations(lambda o: o.econ_key() == k),
                                 backed=lambda o: store.backed(o.doc, o.authority, at), target_of=ctx.target_of)
        if r["status"] != "RESOLVED":
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:EFFECTIVE_B01_110_{r['status']}")
            continue
        if r["head"].doc not in cohort:
            trace.append(f"XREPORT_UNKNOWN:{i.fid[:12]}:EFFECTIVE_B01_110_OUTSIDE_COHORT")
            continue
        links.append((i.fid, r["head"].fid))
        trace.append(f"XREPORT_LINKED:{i.fid[:12]}->{r['head'].fid[:12]}:{why}")
    return links, trace


def _xreport_identity(i):
    """ADR-0046 §2.2: the economic identity a B03 anchor and its closing row must share (not the
    metric id, value, scale, table or prefix)."""
    return (i.entity, i.regime, i.scope, i.basis, i.p_start, i.p_end, i.dim, i.currency)


def _xreport_obligations(frame, store, at, inputs, hyp_ids, closure):
    """ADR-0046 §§2.2-2.4: one entry per existing R2(a) cross-document obligation, i.e. per selected
    B01.110 input `f110` and per B03 document of the closure other than the document of `f110`
    (the same roster as before; nothing is added for documents outside it).

    The closing row of a document is found from the DIRECT B03 anchors in that document (selected
    inputs, then hypothesis.supporting_fact_ids), never from a row that is merely in the closure:
    exactly one B03.70 lineage head of the anchors' identity (FY, money, same window/entity/regime/
    scope/currency). The pair (that row, f110) is established only from as-of evidence: the report
    cohort of the document (DocMeta.cohort) and the kernel resolution of f110's own economic key over
    every observation of that key at the cut (same backing/target_of as FactStore.resolve), whose
    RESOLVED head must be f110 itself, in the cohort. A local B01.110 never exempts the document.
    Returns [{"f110", "doc", "anchors", "pair" | None, "why", "trace"}] in deterministic order."""
    ctx = lineage_index(store, at).context(frame)
    heads = ctx.observations()
    out = []
    for f110 in [f for f in inputs if (frame[f].statement, frame[f].row_code) == ("B01", "110")]:
        j = frame[f110]
        for d in sorted({frame[f].doc for f in closure if frame[f].statement == "B03"} - {j.doc}):
            anchors = sorted({f for f in list(inputs) + list(hyp_ids) if frame[f].statement == "B03" and frame[f].doc == d})
            pair, why, rows = None, None, []
            idents = {_xreport_identity(frame[f]) for f in anchors}
            ident = next(iter(idents)) if len(idents) == 1 else None
            if not anchors:
                why = "B03_ANCHOR_MISSING"
            elif ident is None:
                why = "B03_ANCHOR_IDENTITY_CONFLICT"
            else:
                ent, reg, scope, basis, p_start, p_end, dim, ccy = ident
                if basis != "FY" or dim != "money" or ccy is None:
                    why = "B03_ANCHOR_NOT_FY_MONEY"
                elif not ((j.basis, j.dim, j.p_start, j.p_end) == ("INSTANT", "money", p_end, p_end)
                          and (j.entity, j.regime, j.scope, j.currency) == (ent, reg, scope, ccy)):
                    why = "B03_ANCHOR_INCOMPATIBLE_WITH_SELECTED_CASH"
            if why is None:
                rows = sorted((h for h in heads if (h.statement, h.row_code) == ("B03", "70") and h.doc == d
                               and _xreport_identity(h) == ident), key=lambda h: h.fid)
                if not rows:
                    why = "NO_B03_70_IN_DOCUMENT"
                elif len(rows) > 1:
                    why = "MULTIPLE_B03_70_HEADS_FOR_ANCHOR_IDENTITY"
            if why is None:
                b70 = rows[0]
                cohort, cwhy = store.docmeta.cohort(d, at)
                if cohort is None:
                    why = cwhy
                else:
                    k = j.econ_key()
                    r = resolve_observations(ctx.observations(lambda o: o.econ_key() == k),
                                             backed=lambda o: store.backed(o.doc, o.authority, at), target_of=ctx.target_of)
                    if r["status"] != "RESOLVED":
                        why = f"EFFECTIVE_B01_110_{r['status']}"
                    elif r["head"].fid != f110:
                        why = "EFFECTIVE_B01_110_IS_NOT_SELECTED_CASH"
                    elif r["head"].doc not in cohort:
                        why = "EFFECTIVE_B01_110_OUTSIDE_COHORT"
                    elif not _xreport_compatible(b70, j):
                        why = "PAIR_NOT_XREPORT_COMPATIBLE"
                    else:
                        pair, why = (b70.fid, f110), cwhy
            if pair is not None:
                trace = f"XREPORT_OBLIGATION_LINKED:{d[:12]}:{pair[0][:12]}->{f110[:12]}:{why}"
            else:
                trace = f"XREPORT_OBLIGATION_UNKNOWN:{d[:12]}:{f110[:12]}:{why}"
            out.append({"f110": f110, "doc": d, "anchors": anchors, "pair": pair, "why": why, "trace": trace})
    return out


def _xreport_merge_links(links, trace, obligations):
    """ADR-0046 §2.1: the historical (no-roster) pairs and trace are kept as they are, in their order;
    the pairs established for obligations are appended once each (full ordered ids, sorted), then
    their trace entries in obligation order."""
    seen = set(links)
    added = sorted({o["pair"] for o in obligations if o["pair"] is not None} - seen)
    return list(links) + added, list(trace) + [o["trace"] for o in obligations]


def derive_inputs(frame, store, decision_at, fy, entity, scope):
    cfo, f1 = _lookup(frame, ("B03", "20", "FY"), fy, decision_at, store, entity, scope, "VND", dim="money")
    cfi, f2 = _lookup(frame, ("B03", "30", "FY"), fy, decision_at, store, entity, scope, "VND", dim="money")
    cash, f3 = _lookup(frame, ("B01", "110", "INSTANT"), (fy[1], fy[1]), decision_at, store, entity, scope, "VND", dim="money")
    shares, f4 = _lookup(frame, ("NOTE_SHARES", "SHARES_OUT", "INSTANT"), (fy[1], fy[1]), decision_at, store, entity, scope, "NONE", dim="shares")
    return {"fcff_proxy": {"formula": "B03.20 + B03.30 (CFO + CFI; proxy, not normalized FCFF)", "inputs": [f1, f2], "value": cfo + cfi},
            "net_debt": {"formula": "0 - B01.110 (no interest-bearing debt in synthetic issuer)", "inputs": [f3], "value": -cash},
            "shares": {"formula": "NOTE.SHARES_OUT", "inputs": [f4], "value": shares}}


def build_case(template, entity, derived, market, decision_at, valid_until, fy, scope, src_sha, avail_fin):
    case = copy.deepcopy(template)
    case.update(case_id=f"SYNTH_Q07_{entity[6:]}", ticker=entity, as_of=decision_at, valid_until=valid_until,
                market_period=market.period, scope=SCOPE_MAP[scope],
                financial_periods={"base_fcff": fy[1], "net_debt": fy[1], "shares": fy[1]})

    def fact(fid, ent, metric, start, end, basis, unit, ccy, value, avail, fscope=None):
        return {"fact_id": fid, "entity": ent, "metric": metric, "period_start": start, "period_end": end,
                "period_basis": basis, "scope": fscope or SCOPE_MAP[scope], "unit": unit, "currency": ccy,
                "value": value, "available_at": avail, "source_id": "SYNTHETIC_Q06_PROJECTION",
                "source_sha256": src_sha, "source_locator": f"synthetic:q06:{fid}", "review_status": "SYNTHETIC"}
    p = "SYNTH_PORTFOLIO"
    case["facts"] = [
        fact("fcff", entity, "normalized_fcff", fy[0], fy[1], "ANNUAL_NORMALIZED", "currency", "VND", float(derived["fcff_proxy"]["value"]), avail_fin),
        fact("debt", entity, "net_debt", fy[1], fy[1], "INSTANT", "currency", "VND", float(derived["net_debt"]["value"]), avail_fin),
        fact("shares", entity, "diluted_shares", fy[1], fy[1], "INSTANT", "shares", "NONE", float(derived["shares"]["value"]), avail_fin),
        fact("price", entity, "last_price", market.period, market.period, "INSTANT", "currency_per_share", "VND", market.price, market.available_at),
        fact("adv", entity, "average_daily_traded_value", market.period, market.period, "TRAILING_AVERAGE", "currency", "VND", market.adv, market.available_at),
        fact("nav", p, "portfolio_nav", market.period, market.period, "INSTANT", "currency", "VND", market.nav, market.available_at, p),
        fact("available_cash", p, "available_cash", market.period, market.period, "INSTANT", "currency", "VND", market.cash, market.available_at, p),
        fact("current_quantity", entity, "position_quantity", market.period, market.period, "INSTANT", "shares", "NONE", market.quantity, market.available_at, p),
        fact("sector_exposure_value", "SYNTH_SECTOR", "sector_exposure_value", market.period, market.period, "INSTANT", "currency", "VND", market.sector_value, market.available_at, p),
        fact("market_tradable", entity, "market_tradable", market.period, market.period, "INSTANT", "flag", "NONE", market.tradable, market.available_at),
    ]
    return case


def chain_of(entries):
    chain = "0" * 64
    for e in entries:
        chain = hashlib.sha256((chain + e).encode()).hexdigest()
    return chain


class DecisionLog:
    def __init__(self):
        self.entries, self.chain = [], "0" * 64

    def append(self, record):
        self.chain = hashlib.sha256((self.chain + record["lock_sha256"]).encode()).hexdigest()
        self.entries.append(record["lock_sha256"])

    def export_pin(self):
        return {"count": len(self.entries), "chain": self.chain, "note": "hash is not a timestamp"}

    def retained_status(self, lock_sha256, pin=None):
        """R3: is `lock_sha256` in this retained log, is the log internally consistent, and (if an
        independently held pin is given) is the log an extension of the pinned prefix with the lock
        inside that prefix? Not a trust root and not a clock: it only binds to retention."""
        if chain_of(self.entries) != self.chain:
            return "RETAINED_LOG_INCONSISTENT"
        entries = self.entries
        if pin is not None:
            n = pin.get("count")
            if not isinstance(n, int) or n > len(self.entries) or chain_of(self.entries[:n]) != pin.get("chain"):
                return "RETAINED_PIN_MISMATCH"
            entries = self.entries[:n]
        return "VERIFIED" if lock_sha256 in entries else "LOCK_NOT_IN_RETAINED_LOG"


def signature(card, spec: RobustnessSpec):
    if card is None:
        return None
    val = card.get("valuation") or {}
    vr, gap = val.get("value_range"), val.get("valuation_gap_after_cost")
    return {"action": card["action"], "risk_gate": card["risk_gate"],
            "eligible_quantity": card["simulated_daily_eligible_quantity"], "valid_until": card["valid_until"],
            "value_range": None if vr is None else [Decimal(str(x)) for x in vr],
            "gap_after_cost": None if gap is None else Decimal(str(gap))}


def qualifies(sig) -> bool:
    """The SAME qualification test for the base reading and every alternative (G3)."""
    return sig is not None and sig["risk_gate"] == "PASS"


def robust(base, alt, spec: RobustnessSpec) -> bool:
    if base is None or alt is None or qualifies(base) != qualifies(alt):
        return False
    for f in ("action", "risk_gate", "valid_until"):
        if base[f] != alt[f]:
            return False
    if abs(base["eligible_quantity"] - alt["eligible_quantity"]) > spec.quantity_abs_tol:
        return False
    tol, pairs = Decimal(spec.value_rel_tol), []
    for f in ("value_range", "gap_after_cost"):
        if (base[f] is None) != (alt[f] is None):
            return False
        if base[f] is not None:
            pairs += list(zip(base[f], alt[f])) if isinstance(base[f], list) else [(base[f], alt[f])]
    return all(abs(a - b) <= tol * abs(a) for a, b in pairs)


class PaperDesk:
    def __init__(self, evaluate_case, policy, template, store: FactStore, enabled: frozenset, *,
                 docmeta=None, robustness: RobustnessSpec = RobustnessSpec(), policy_pin=None,
                 code_pins=None, record_log: DecisionLog | None = None):
        self.evaluate_case, self.policy, self.template = evaluate_case, policy, template
        self.store, self.enabled = store, enabled
        for m in docmeta or ():      # caller-supplied index: logged UNDATED (known only once bounded)
            store.docmeta.add(m)
        self.robustness, self.policy_pin, self.code_pins = robustness, policy_pin, code_pins or {}
        self.record_log = record_log if record_log is not None else DecisionLog()

    def frame(self, at: str):
        return {v.version_id: interp_from(v.version_id, v) for v in self.store.known_observations(at)}

    def _card(self, frame, entity, market, decision_at, valid_until, fy, scope):
        derived = derive_inputs(frame, self.store, decision_at, fy, entity, scope)
        ids = sorted(f for d in derived.values() for f in d["inputs"])
        avail = max(self.store.versions[f].times.available_at for f in ids)
        case = build_case(self.template, entity, derived, market, decision_at, valid_until, fy, scope, sha(ids), avail)
        return self.evaluate_case(case, self.policy, evaluated_at=decision_at), case, derived

    def _closure(self, frame, ids):
        groups = {(frame[f].doc, frame[f].statement, frame[f].p_end) for f in ids if f in frame}
        return sorted({i.fid for i in frame.values() if (i.doc, i.statement, i.p_end) in groups} | set(ids))

    def _outcome_terms(self, card, case, market, decision_at, qualified):
        """G3: the terms a post-mortem may use are fixed HERE, from the case that was evaluated."""
        try:
            horizon = int(card["horizon_days"])
            cost = Decimal(str(case["rules"]["round_trip_cost"]))
        except (KeyError, TypeError, ValueError) as exc:
            return None, f"OUTCOME_TERMS_NOT_LOCKABLE:{type(exc).__name__}:{exc}"
        if ts(market.available_at) > ts(decision_at):
            return None, "ENTRY_PRICE_NOT_KNOWN_AT_DECISION"
        return {"horizon_end": (ts(decision_at) + timedelta(days=horizon)).isoformat(),
                "entry_price": str(market.price), "entry_price_observed_for": market.period,
                "entry_price_known_at": market.available_at, "round_trip_cost": str(cost),
                "quantity": card["simulated_daily_eligible_quantity"] if qualified else 0,
                "namespace": self.store.namespace,
                "entry_price_evidence": "SYNTHETIC_FIXTURE" if self.store.namespace == "SYNTHETIC" else "UNVERIFIED"}, None

    def decide(self, *, entity, market: Market, decision_at, valid_until, fy, scope, hypothesis, code_identity, log=True):
        """Every veto is collected (no short-circuit) so the trace shows all independent reasons."""
        frame = self.frame(decision_at)
        reasons, notes = [], []
        gate = {"status": "PASS", "reasons": reasons, "notes": notes, "alternatives_considered": 0,
                "confuser_library": CONFUSER_LIBRARY_VERSION, "robustness_spec": asdict(self.robustness),
                "coverage": None, "hypothesis_issues": [], "cross_report": None, "evidence_refuted_alternatives": []}
        card = case = derived = None
        issues = validate_for_decision(hypothesis, self.store, decision_at, entity)
        gate["hypothesis_issues"] = issues
        reasons += ["HYPOTHESIS_DEPENDENCY:" + i for i in issues]
        if self.store.namespace == "REAL":
            reasons.insert(0, "REAL_CASE_PIT_ADAPTER_NOT_READY")
        else:
            try:
                card, case, derived = self._card(frame, entity, market, decision_at, valid_until, fy, scope)
            except (LookupError, AmbiguousFact) as exc:
                reasons.append(str(exc))
        values, closure = [], []
        if card is not None:
            inputs = sorted({f for d in derived.values() for f in d["inputs"]})
            hyp_ids = [f for f in hypothesis.supporting_fact_ids if f in frame]
            closure = self._closure(frame, inputs + hyp_ids)
            links, xtrace = cross_report_links(frame, self.store, decision_at)
            # ADR-0046 §2.1: the no-roster pairs stay; only pairs proven for an existing obligation are added
            obligations = _xreport_obligations(frame, self.store, decision_at, inputs, hyp_ids, closure)
            links, xtrace = _xreport_merge_links(links, xtrace, obligations)
            gate["cross_report"] = {"links": [[a, b] for a, b in links], "trace": xtrace}
            report = analyze(frame, self.enabled, focus=closure, docmeta=self.store.docmeta.as_of(decision_at),
                             lineage=lineage_index(self.store, decision_at), links=links)
            considered, skipped = report.get("considered"), report.get("skipped_resource_limit")
            fstat = report.get("status") or {}
            limited = sorted(f for f in closure if fstat.get(f, {}).get("UNKNOWN_RESOURCE_LIMIT"))
            gate["coverage"] = {"considered": considered, "skipped": skipped, "facts_with_unexamined_confusers": len(limited),
                                "library": report.get("library")}
            coverage_ok = False
            if considered is None or skipped is None:
                reasons.append("CONFUSER_COVERAGE_UNKNOWN")
            elif skipped or limited:
                reasons.append(f"CONFUSER_COVERAGE_INCOMPLETE:skipped={skipped}:facts={len(limited)}")
            else:
                coverage_ok = True
            bad = sorted(c for c, ids in (report.get("contradicted") or {}).items() if set(ids) & set(closure))
            if bad:
                reasons.extend("DATA_CONTRADICTED:" + b for b in bad[:5])
            # R2(a): cash-flow rows of the closure that come from another document than the B01.110
            # input must stay checkable against it (cross-report link established AND evaluable).
            # ADR-0046 §2.6: an obligation is met only by ITS pair (exact identity-matched B03.70 head,
            # exact f110), and only when that pair was evaluated (CROSS_STATEMENT enabled, ids in the
            # frame) to TRUE or FALSE; a FALSE is already a DATA_CONTRADICTED veto above.
            unknown_c = set(report.get("unknown_constraints") or [])
            for ob in obligations:
                if ob["pair"] is None:
                    reasons.append(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{ob['doc'][:12]}:{ob['why']}")
                elif "CROSS_STATEMENT" not in self.enabled or not all(f in frame for f in ob["pair"]):
                    reasons.append(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{ob['doc'][:12]}:LINK_NOT_EVALUATED")
                elif "CASH_LINK_XREPORT@{}|{}".format(*ob["pair"]) in unknown_c:
                    reasons.append(f"CROSS_REPORT_CONSISTENCY_UNKNOWN:{ob['doc'][:12]}:LINK_NOT_EVALUABLE")
            # R2(b): evidence adjudication of surviving alternatives, tainted AND untainted
            status_at = {f: self.store.status(f, at=decision_at) for f in closure if f in self.store.versions}

            def refuted(ids, dims):
                affected = [f for f in ids if f in status_at]
                return bool(affected) and all(status_at[f].get(dd, "").startswith("VERIFIED")
                                              for f in affected for dd in dims.split("+"))
            relevant = [(c, d, ids, False) for c, d, ids in report.get("survivors", []) if set(ids) & set(closure)] + \
                       [(c, d, ids, True) for c, d, ids in report.get("tainted_survivors", []) if set(ids) & set(closure)]
            refuted_cids, alts = set(), []
            for c, d, ids, tainted in relevant:
                if refuted(ids, d):
                    refuted_cids.add(c)
                    gate["evidence_refuted_alternatives"].append(c)
                    tag = "SAME_PASS_ONLY_COVERED_BY_TRUSTED_VERIFICATION" if tainted else "ALTERNATIVE_REFUTED_BY_TRUSTED_EVIDENCE"
                    notes.append(f"{tag}:{c.split(':')[0]}:{d}:{len([f for f in ids if f in status_at])}facts")
                else:
                    alts.append((c, d, ids, tainted))
            hyp_bad = []
            for f in hyp_ids:
                st_f = fstat.get(f, {})
                open_amb = {dd: [c for c in cs if c not in refuted_cids] for dd, cs in st_f.get("AMBIGUOUS", {}).items()}
                if st_f.get("CONTRADICTED") or any(open_amb.values()):
                    hyp_bad.append(f)
            if hyp_bad:
                reasons.append("HYPOTHESIS_INPUT_NOT_IDENTIFIED")
            terms, why = self._outcome_terms(card, case, market, decision_at, True)
            if why:
                reasons.append(why)
            if coverage_ok and not bad:
                lib = {c[0]: c[3] for c in confusers(frame)}
                base_sig = signature(card, self.robustness)
                values.append(base_sig["value_range"])
                flips = []
                for c, d, ids, tainted in alts:
                    gate["alternatives_considered"] += 1
                    try:
                        alt_sig = signature(self._card(apply(frame, lib[c]), entity, market, decision_at, valid_until, fy, scope)[0], self.robustness)
                    except (LookupError, AmbiguousFact, KeyError):
                        alt_sig = None
                    if robust(base_sig, alt_sig, self.robustness):
                        values.append(alt_sig["value_range"])
                    else:
                        flips.append(f"{d}:{c.split(':')[0]}{'(same-pass anchor only)' if tainted else ''}")
                if flips:
                    reasons.extend("SEMANTIC_AMBIGUITY_DECISION_RELEVANT:" + f for f in sorted(set(flips))[:6])
                elif considered == 0:
                    notes.append(f"NO_APPLICABLE_CONFUSER_IN_LIBRARY:{CONFUSER_LIBRARY_VERSION}")
                else:
                    notes.append(f"ROBUST_WITHIN_CONSIDERED_CONFUSERS:{CONFUSER_LIBRARY_VERSION}:{gate['alternatives_considered']}of{considered}")
                    notes.append("ROBUSTNESS_IS_NOT_VERIFICATION")
            tokens = [self.store.status(f, at=decision_at)["VALUE_TOKEN"] for f in inputs if f in self.store.versions]
            gate["value_token"] = "VERIFIED_ALL_INPUTS" if tokens and all(t.startswith("VERIFIED") for t in tokens) else "GAP_NL09_NOT_ACCEPTED"
        if reasons:
            gate["status"] = "BLOCKED"
        intent = card["action"] if card is not None and gate["status"] == "PASS" else "NEEDS_REVIEW"
        qualified = gate["status"] == "PASS" and card is not None and card["risk_gate"] == "PASS"
        outcome_spec = None
        if card is not None:
            outcome_spec, _ = self._outcome_terms(card, case, market, decision_at, qualified)
        flat = [x for vr in values if vr for x in vr]
        record = {
            "schema": "Q07_PAPER_DECISION_v3", "decided_at": decision_at, "entity": entity,
            "decision_context": {"entity": entity, "market": asdict(market), "decision_at": decision_at,
                                 "valid_until": valid_until, "fy": list(fy), "scope": scope, "code_identity": code_identity},
            "running_code_pins": running_code_pins(), "evaluator_pin": evaluator_pin(self.evaluate_case),
            "hypothesis_id": hypothesis.id, "hypothesis_payload_sha256": sha(asdict(hypothesis)),
            "fact_version_ids": closure, "store_chain_head_at_lock": self.store.head_at(decision_at),
            "registry_snapshot_at_lock": self.store.registry_snapshot(decision_at),
            "policy_pin": self.policy_pin, "code_pins": self.code_pins, "code_identity": code_identity,
            "case_sha256": None if case is None else sha(case), "card": card, "q06_gate": gate,
            "outcome_spec": outcome_spec,
            "display": {"value_range_conditional": [str(min(flat)), str(max(flat))] if flat else None,
                        "point_estimate_certain": False,
                        "basis": "conditional on scenarios and on the considered readings only"},
            "intent": intent, "qualified": qualified,
            "vetoes": [v for v, hit in (("DATA_QUALITY", gate["status"] != "PASS"),
                                        ("RISK", card is not None and card["risk_gate"] != "PASS"),
                                        ("POLICY_PAPER_ONLY", True)) if hit],
            "authority": {"mode": "paper", "execution_available": False, "live_order_authorized": False},
            "eligible_quantity": card["simulated_daily_eligible_quantity"] if qualified else 0,
        }
        record["lock_sha256"] = sha(record)
        if log:
            self.record_log.append(record)
        return record

    def verify_lock(self, record, **kwargs) -> bool:
        """v2 API kept: content hash + replay with CALLER-supplied kwargs (see replay_from_record)."""
        body = {k: v for k, v in record.items() if k != "lock_sha256"}
        if sha(body) != record.get("lock_sha256"):
            return False
        return self.decide(**kwargs, log=False) == record

    def replay_from_record(self, record, hypothesis):
        """R3: replay from the context LOCKED IN THE RECORD (not from caller kwargs) with the
        running code and evaluator that the record pins. Returns (status, detail):
        VERIFIED | MISMATCH | ERROR | INCONCLUSIVE."""
        ctx = record.get("decision_context")
        if not isinstance(ctx, dict):
            return "INCONCLUSIVE", "NO_LOCKED_DECISION_CONTEXT"
        if record.get("running_code_pins") != running_code_pins():
            return "INCONCLUSIVE", "RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS"
        if record.get("evaluator_pin") != evaluator_pin(self.evaluate_case):
            return "INCONCLUSIVE", "EVALUATOR_DIFFERS_FROM_LOCKED_PIN"
        try:
            kw = dict(entity=ctx["entity"], market=Market(**ctx["market"]), decision_at=ctx["decision_at"],
                      valid_until=ctx["valid_until"], fy=tuple(ctx["fy"]), scope=ctx["scope"],
                      code_identity=ctx["code_identity"])
            replayed = self.decide(**kw, hypothesis=hypothesis, log=False)
        except Exception as exc:                      # noqa: BLE001 - any failure is reported, never passed
            return "ERROR", f"{type(exc).__name__}:{exc}"
        if replayed == record:
            return "VERIFIED", "REPRODUCED_EXACTLY_FROM_LOCKED_CONTEXT"
        return "MISMATCH", sorted(k for k in set(record) | set(replayed) if record.get(k) != replayed.get(k))
