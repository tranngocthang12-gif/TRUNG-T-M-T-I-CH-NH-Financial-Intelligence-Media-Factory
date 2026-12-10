"""Q06 v3: same confuser library and same constraints as v2, plus two context inputs that default
to the v2 behaviour (so ablation and unanchored callers are unchanged):
* `lineage` (view.LineageIndex, R1): COMPARATIVE finds the target of a REPEAT as the head of the
  target's lineage IN THE FRAME BEING EVALUATED (base or transformed alternative), like the
  store, the desk and falsifiers do; without it the v2 lookup by id is used.
* `links` (R2): cross-report CASH_LINK pairs (B03.70 of an amended filing <-> the effective
  B01.110 of the same report cohort) that the desk established FROM AS-OF EVIDENCE. Each pair is
  re-checked on the evaluated (possibly transformed) frame; an incompatible pair is UNKNOWN.
Q06 v2 (unchanged algorithm; Interp now feeds the shared kernel). v1 docstring follows.
Q06 v1 identifiability by confuser elimination (PROPOSED, NOT_VALIDATED; diagnostic tool).

v1 changes (arbitration of 2026-12-02):
* Constraints only within the same entity, regime, currency and compatible scope/period/doc
  (D3 of the order of work, A08). Tolerance from DECLARED rounding; missing rounding => UNKNOWN,
  and UNKNOWN never eliminates a confuser nor counts as satisfied (D-Q06-5).
* COMPARATIVE applies only to explicit REPEAT relations; RESTATEMENT pairs are exempt; an
  UNCLASSIFIED difference is a resolution conflict (AMBIGUOUS), not a numeric error (A09, D-Q06-7).
* PAR anchor uses a par-value FACT per issuer/date; no hardcoded 10,000 (D-Q06-8).
* Independent filing-index anchor (DocMeta) for period and scope (D-Q06-4).
* Confuser library is versioned, includes GLOBAL, JOINT and TAINTED-ANCHOR variants, and a
  resource limit that yields UNKNOWN, never IDENTIFIED (D-Q06-9).
Row codes/identities follow TT200 shapes on SYNTHETIC data only; real mapping NOT_VALIDATED.

Q06 SR1 (ADR-0042, quarantine slot; legacy frames evaluate exactly as before):
* `Interp.presentation` carries a declared B03 method. Groups, PERIOD_AGG legs and COMPARATIVE
  readings are separated by (dimension, method); same-group confuser swaps never cross methods.
* `interp_from` refuses a method-bearing fact (ReaderNotAdopted) unless the caller opts in with
  exactly True; no production reader opts in.
* `required_constraints`: a roster of constraint instance ids declared before evaluation. A
  required id that is not applicable is returned as (None, ()) (UNKNOWN), never dropped.
"""
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations

from .registry import check_presentation

CONFUSER_LIBRARY_VERSION = "q06-confusers-v1"

B02_IDENTITIES = {
    "B02_10": ("10", [(1, "01"), (-1, "02")]),
    "B02_20": ("20", [(1, "10"), (-1, "11")]),
    "B02_30": ("30", [(1, "20"), (1, "21"), (-1, "22"), (-1, "25"), (-1, "26")]),
    "B02_40": ("40", [(1, "31"), (-1, "32")]),
    "B02_50": ("50", [(1, "30"), (1, "40")]),
    "B02_60": ("60", [(1, "50"), (-1, "51"), (-1, "52")]),
    "B02_60_SPLIT": ("60", [(1, "61"), (1, "62")]),
}
B01_IDENTITIES = {"B01_BAL": ("270", [(1, "440")])}
B03_IDENTITIES = {"B03_50": ("50", [(1, "20"), (1, "30"), (1, "40")]),
                  "B03_70": ("70", [(1, "50"), (1, "60")])}
FLOW_ROWS = frozenset({"01", "02", "10", "11", "20", "21", "22", "25", "26", "30", "31", "32",
                       "40", "50", "51", "52", "60", "61", "62"})
INDEPENDENCE = {"B0": "SAME_DOC", "CASH_LINK_XREPORT": "CROSS_DOC_INDEX_COHORT", "CASH_LINK": "SAME_DOC", "SCOPE_SIGNATURE": "SAME_DOC",
                "PERIOD_AGG": "CROSS_DOC", "COMPARATIVE": "CROSS_DOC", "PAR": "CROSS_DOC",
                "TEMPORAL": "TIME", "ROW_CODE": "SAME_PASS", "PERIOD_HEADER": "SAME_PASS",
                "SCOPE_HEADER": "SAME_PASS", "FILING_PERIOD": "INDEPENDENT_INDEX", "DOMAIN": "DOMAIN_RULE",
                "FILING_SCOPE": "INDEPENDENT_INDEX"}


def independence(cid: str) -> str:
    for prefix, cls in INDEPENDENCE.items():
        if cid.startswith(prefix):
            return cls
    return "UNCLASSIFIED"


# SR1: the enabling switch of every native constraint family (grammar of `required_constraints`).
FAMILY_SWITCH = {**{cid: "IDENTITY" for lib in (B02_IDENTITIES, B01_IDENTITIES, B03_IDENTITIES) for cid in lib},
                 "CASH_LINK": "CROSS_STATEMENT", "CASH_LINK_XREPORT": "CROSS_STATEMENT", "PERIOD_AGG": "PERIOD_AGG",
                 "COMPARATIVE": "COMPARATIVE", "ROW_CODE": "ANCHORS", "TEMPORAL": "ANCHORS", "PAR": "ANCHORS",
                 "SCOPE_SIGNATURE": "ANCHORS", "DOMAIN_NONNEG": "DOMAIN", "DOMAIN_PAR_POSITIVE": "DOMAIN",
                 "DOMAIN_OUT_LE_ISSUED": "DOMAIN", "PERIOD_HEADER": "HEADERS", "SCOPE_HEADER": "HEADERS",
                 "FILING_PERIOD": "FILING", "FILING_SCOPE": "FILING"}
PAIR_FAMILIES = frozenset({"CASH_LINK", "CASH_LINK_XREPORT", "COMPARATIVE"})


class ReaderNotAdopted(RuntimeError):
    """SR1 (ADR-0042 C-KHUNG): a legacy reader met a method-bearing B03 input it has not adopted.
    Raised before any downstream evaluation; deliberately not a LookupError/ValueError so that no
    existing 'not available' or 'invalid input' handler can swallow it."""


@dataclass(frozen=True)
class Interp:
    fid: str
    entity: str
    regime: str
    statement: str
    row_code: str
    p_start: str
    p_end: str
    basis: str
    scope: str
    value_written: Decimal
    scale_exp: int
    dim: str
    currency: str | None
    sign: int
    doc: str
    table_id: str
    page_row_code: str | None
    available_date: str
    period_header: str | None
    scope_header: str | None
    rounding: object
    relation: str
    relates_to: str | None
    authority: str = "UNKNOWN"
    available_at: str = ""
    recorded_at: str = ""
    presentation: str | None = None     # SR1: declared B03 method (test-side opt-in only)

    def __post_init__(self):
        check_presentation(self.statement, self.presentation)

    # kernel adapter (G2): an interpretation is resolved by the same kernel as stored facts
    @property
    def oid(self):
        return self.fid

    def value_base(self):
        return self.base()

    def econ_key(self):
        return (self.entity, self.regime, self.statement, self.row_code, self.p_start, self.p_end, self.basis,
                self.scope, self.dim, self.currency) + (() if self.presentation is None else (self.presentation,))

    def base(self) -> Decimal:
        return self.sign * self.value_written.scaleb(self.scale_exp)

    def half(self):
        return None if self.rounding is None else self.rounding.half_width_base(self.scale_exp)


def interp_from(fid, v, *, presentation_aware=False) -> Interp:
    """Project a stored fact for the V3 readers. SR1: a method-bearing fact is refused before any Interp
    is built unless `presentation_aware` is exactly True (test-side diagnostics only); legacy facts
    project exactly as before."""
    if type(presentation_aware) is not bool:
        raise TypeError("presentation_aware must be exactly True or False")
    if v.line.presentation is not None and not presentation_aware:
        raise ReaderNotAdopted(f"METHOD_BEARING_B03_READER_NOT_ADOPTED:interp_from:{fid}")
    return Interp(fid, v.entity, v.line.form_version, v.line.statement, v.line.row_code, v.period.start,
                  v.period.end, v.period.basis, v.scope, v.quantity.value, v.quantity.unit.scale_exp,
                  v.quantity.unit.dim, v.quantity.unit.currency, 1, v.locator.doc_sha256, v.locator.table_id,
                  v.locator.row_code_on_page, v.times.available_at[:10], v.locator.period_header,
                  v.locator.scope_header, v.rounding, v.relation, v.relates_to, v.authority,
                  v.times.available_at, v.times.recorded_at, v.line.presentation)


def _close(lhs, terms, value):
    """True/False within declared rounding; None (UNKNOWN) if any rounding is undeclared."""
    halves = [lhs.half()] + [t.half() for _, t in terms]
    if any(h is None for h in halves):
        return None
    return abs(lhs.base() - value) <= sum(halves)


def _method(i):
    """SR1: a declared method separates instances together with its dimension; legacy adds nothing."""
    return () if i.presentation is None else (i.dim, i.presentation)


def _group(i):
    return (i.entity, i.regime, i.doc, i.statement, i.p_start, i.p_end, i.basis, i.scope, i.currency) + _method(i)


def _required(roster, enabled):
    """SR1 coverage roster: a tuple of distinct ids FAMILY@anchor of enabled native families."""
    if type(roster) is not tuple:
        raise TypeError("required_constraints must be a tuple of constraint instance ids")
    for cid in roster:
        if type(cid) is not str:
            raise TypeError(f"required constraint id must be a str: {cid!r}")
        family, at, anchor = cid.partition("@")
        if not at or not anchor or FAMILY_SWITCH.get(family) not in enabled or (
                family in PAIR_FAMILIES and (anchor.count("|") != 1 or "" in anchor.split("|"))):
            raise ValueError(f"REQUIRED_CONSTRAINT_MALFORMED: {cid!r}")
    if len(set(roster)) != len(roster):
        raise ValueError("REQUIRED_CONSTRAINT_DUPLICATE: the roster lists an id twice")
    return roster


def _xreport_compatible(i, j):
    """B03.70 (FY closing cash) and B01.110 (INSTANT at the same end): same entity, regime, period
    end, scope, currency and dimension, as READ in the evaluated frame."""
    return (i.statement, i.row_code, i.basis, j.statement, j.row_code, j.basis) == ("B03", "70", "FY", "B01", "110", "INSTANT") \
        and j.p_start == j.p_end and (i.entity, i.regime, i.p_end, i.scope, i.currency, i.dim) == \
        (j.entity, j.regime, j.p_end, j.scope, j.currency, j.dim)


def evaluate(frame: dict, enabled: frozenset, docmeta=None, *, lineage=None, links=None, required_constraints=()) -> dict:
    """{constraint_instance_id: (True|False|None, fact_ids)} for APPLICABLE instances only, plus
    (None, ()) for each required id that is not applicable (SR1)."""
    required = _required(required_constraints, enabled)
    out, idx = {}, {}
    ctx = lineage.context(frame) if lineage is not None else None
    for i in frame.values():
        idx.setdefault(_group(i) + (i.row_code,), []).append(i)
    groups = {_group(i) for i in frame.values()}
    lib = {"B02": B02_IDENTITIES, "B01": B01_IDENTITIES, "B03": B03_IDENTITIES}
    if "IDENTITY" in enabled:
        for g in sorted(groups, key=str):
            for cid, (lhs_row, rhs) in lib.get(g[3], {}).items():
                lhs = idx.get(g + (lhs_row,))
                terms = [(c, idx.get(g + (r,))) for c, r in rhs]
                if not lhs or any(t is None for _, t in terms):
                    continue
                if len(lhs) > 1 or any(len(t) > 1 for _, t in terms):
                    out[f"{cid}@{g}"] = (False, tuple(sorted({x.fid for x in lhs} | {x.fid for _, t in terms for x in t})))
                    continue
                pairs = [(c, t[0]) for c, t in terms]
                if not all(lhs[0].dim == t.dim for _, t in pairs):
                    out[f"{cid}@{g}"] = (False, (lhs[0].fid, *[t.fid for _, t in pairs]))
                    continue
                value = sum(Decimal(c) * t.base() for c, t in pairs)
                out[f"{cid}@{g}"] = (_close(lhs[0], pairs, value), (lhs[0].fid, *[t.fid for _, t in pairs]))
    if "CROSS_STATEMENT" in enabled:
        for i in frame.values():
            if i.statement == "B03" and i.row_code == "70":
                for j in frame.values():
                    if (j.statement == "B01" and j.row_code == "110" and (j.entity, j.regime, j.doc, j.p_end, j.scope, j.currency)
                            == (i.entity, i.regime, i.doc, i.p_end, i.scope, i.currency)):
                        out[f"CASH_LINK@{i.fid}|{j.fid}"] = (_close(i, [(1, j)], j.base()), (i.fid, j.fid))
        for li, lj in links or ():           # V3 (R2): evidence-established cross-report pairs only
            if li in frame and lj in frame:
                i, j = frame[li], frame[lj]
                out[f"CASH_LINK_XREPORT@{li}|{lj}"] = ((_close(i, [(1, j)], j.base()) if _xreport_compatible(i, j) else None),
                                                       (li, lj))
    if "PERIOD_AGG" in enabled:
        flows = [i for i in frame.values() if i.row_code in FLOW_ROWS]
        for fy in flows:
            if fy.basis != "FY":
                continue
            same = [i for i in flows if (i.entity, i.regime, i.statement, i.row_code, i.scope, i.currency) + _method(i)
                    == (fy.entity, fy.regime, fy.statement, fy.row_code, fy.scope, fy.currency) + _method(fy)]
            ytd = [i for i in same if i.basis == "YTD" and i.p_start == fy.p_start and i.p_end < fy.p_end]
            q4 = [i for i in same if i.basis == "Q" and i.p_end == fy.p_end]
            if len(ytd) == 1 and len(q4) == 1:
                contiguous = (date.fromisoformat(ytd[0].p_end) + timedelta(days=1)).isoformat() == q4[0].p_start
                if contiguous:
                    out[f"PERIOD_AGG@{fy.fid}"] = (_close(fy, [(1, ytd[0]), (1, q4[0])], ytd[0].base() + q4[0].base()),
                                                   (fy.fid, ytd[0].fid, q4[0].fid))
    if "COMPARATIVE" in enabled:
        for b in frame.values():
            a = (ctx.target_of(b.relates_to) if ctx is not None else frame.get(b.relates_to)) \
                if b.relation == "REPEAT" and b.relates_to is not None else None
            if a is not None:
                same_reading = ((a.entity, a.regime, a.statement, a.row_code, a.p_start, a.p_end, a.basis, a.scope,
                                 a.dim, a.currency, a.presentation) == (b.entity, b.regime, b.statement, b.row_code,
                                                                       b.p_start, b.p_end, b.basis, b.scope, b.dim,
                                                                       b.currency, b.presentation))
                # a declared REPEAT between two different readings is itself inconsistent
                out[f"COMPARATIVE@{a.fid}|{b.fid}"] = ((_close(a, [(1, b)], b.base()) if same_reading else False),
                                                       (a.fid, b.fid))
    if "ANCHORS" in enabled:
        for i in frame.values():
            if i.page_row_code is not None:
                out[f"ROW_CODE@{i.fid}"] = (i.page_row_code == i.row_code, (i.fid,))
            out[f"TEMPORAL@{i.fid}"] = (i.p_end <= i.available_date, (i.fid,))
        for cap in frame.values():
            if cap.statement != "B01" or cap.row_code != "411a":
                continue
            sh = [i for i in frame.values() if i.statement == "NOTE_SHARES" and i.row_code == "SHARES_ISSUED"
                  and i.entity == cap.entity and i.p_end == cap.p_end]
            par = [i for i in frame.values() if i.statement == "NOTE_SHARES" and i.row_code == "PAR_VALUE"
                   and i.entity == cap.entity and i.p_end == cap.p_end and i.currency == cap.currency]
            if len(sh) == 1 and len(par) == 1:
                hs, hp = sh[0].half(), par[0].half()
                tol = None if None in (cap.half(), hs, hp) else cap.half() + hs * abs(par[0].base()) + hp * abs(sh[0].base())
                ok = None if tol is None else abs(cap.base() - sh[0].base() * par[0].base()) <= tol
                out[f"PAR@{cap.fid}"] = (ok, (cap.fid, sh[0].fid, par[0].fid))
        tables = {}
        for i in frame.values():
            if i.statement == "B02":
                tables.setdefault((i.entity, i.doc, i.table_id, i.p_start, i.p_end, i.basis), []).append(i)
        for k, items in tables.items():
            has_split = any(i.row_code in {"61", "62"} for i in items)
            scopes = {i.scope for i in items}
            out[f"SCOPE_SIGNATURE@{k}"] = (len(scopes) == 1 and (("CONSOLIDATED" in scopes) == has_split),
                                           tuple(i.fid for i in items))
    if "DOMAIN" in enabled:   # semantic domain rules, independent of the extraction pass
        for i in frame.values():
            if i.dim == "shares":
                out[f"DOMAIN_NONNEG@{i.fid}"] = (i.base() >= 0, (i.fid,))
            if i.statement == "NOTE_SHARES" and i.row_code == "PAR_VALUE":
                out[f"DOMAIN_PAR_POSITIVE@{i.fid}"] = (i.base() > 0, (i.fid,))
            if i.statement == "B01" and i.row_code in {"110", "270", "440"}:
                out[f"DOMAIN_NONNEG@{i.fid}"] = (i.base() >= 0, (i.fid,))
        outs = [i for i in frame.values() if i.statement == "NOTE_SHARES" and i.row_code == "SHARES_OUT"]
        for o in outs:
            iss = [i for i in frame.values() if i.statement == "NOTE_SHARES" and i.row_code == "SHARES_ISSUED"
                   and i.entity == o.entity and i.p_end == o.p_end]
            if len(iss) == 1:
                out[f"DOMAIN_OUT_LE_ISSUED@{o.fid}"] = (o.base() <= iss[0].base(), (o.fid, iss[0].fid))
    if "HEADERS" in enabled:
        for i in frame.values():
            if i.period_header is not None:
                out[f"PERIOD_HEADER@{i.fid}"] = (i.period_header == f"{i.p_start}..{i.p_end}|{i.basis}", (i.fid,))
            if i.scope_header is not None:
                out[f"SCOPE_HEADER@{i.fid}"] = (i.scope_header == i.scope, (i.fid,))
    if "FILING" in enabled and docmeta:
        meta = {m.doc_sha256: m for m in docmeta if m.independent}
        for i in frame.values():
            m = meta.get(i.doc)
            if m is None:
                continue
            if i.relation in {"ORIGINAL", "UNCLASSIFIED"}:
                out[f"FILING_PERIOD@{i.fid}"] = (i.p_end == m.period_end, (i.fid,))
            elif i.relation == "RESTATEMENT":
                # v2 (G2, keep valid reports): an amended filing may restate its OWN period; a later
                # report may restate an earlier one. A document never restates a period after its own.
                out[f"FILING_PERIOD@{i.fid}"] = (i.p_end <= m.period_end, (i.fid,))
            else:   # REPEAT = comparative column of a later report
                out[f"FILING_PERIOD@{i.fid}"] = (i.p_end < m.period_end, (i.fid,))
            out[f"FILING_SCOPE@{i.fid}"] = (i.scope == m.scope, (i.fid,))
    for cid in required:
        out.setdefault(cid, (None, ()))
    return out


# ------------------------------------------------------------------------ confusers
def _shift(d, years):
    return f"{int(d[:4]) + years:04d}{d[4:]}"


def _shift_header(h, years):
    if h is None:
        return None
    span, basis = h.split("|")
    a, b = span.split("..")
    return f"{_shift(a, years)}..{_shift(b, years)}|{basis}"


def confusers(frame: dict, *, include_equal_swaps=True):
    """(id, dimension, fact_ids, changes, tainted) — versioned library q06-confusers-v1."""
    out = []
    swap_scope = {"CONSOLIDATED": "SEPARATE", "SEPARATE": "CONSOLIDATED"}
    by_group = {}
    for i in frame.values():
        by_group.setdefault(_group(i), []).append(i)
    for g, items in sorted(by_group.items(), key=lambda kv: str(kv[0])):
        for a, b in combinations(sorted(items, key=lambda x: x.fid), 2):
            if not include_equal_swaps and a.base() == b.base():
                continue
            ch = {a.fid: {"row_code": b.row_code}, b.fid: {"row_code": a.row_code}}
            out.append((f"SWAP:{a.fid}<->{b.fid}", "LINE_ITEM", (a.fid, b.fid), ch, False))
            if a.page_row_code is not None or b.page_row_code is not None:
                tch = {a.fid: {"row_code": b.row_code, "page_row_code": b.page_row_code},
                       b.fid: {"row_code": a.row_code, "page_row_code": a.page_row_code}}
                out.append((f"SWAP_TAINTED:{a.fid}<->{b.fid}", "LINE_ITEM", (a.fid, b.fid), tch, True))
    money = [i.fid for i in frame.values() if i.dim == "money"]
    docs = sorted({i.doc for i in frame.values()})
    tables = sorted({(i.doc, i.table_id) for i in frame.values()})
    for k in (-9, -6, -3, 3, 6, 9):
        if money and all(0 <= frame[f].scale_exp + k <= 9 for f in money):
            out.append((f"SCALE_GLOBAL:{k:+d}", "SCALE_UNIT", tuple(money),
                        {f: {"scale_exp": frame[f].scale_exp + k} for f in money}, False))
        for d in docs:
            ids = [i.fid for i in frame.values() if i.doc == d and i.dim == "money"]
            if ids and all(0 <= frame[f].scale_exp + k <= 9 for f in ids):
                out.append((f"SCALE_DOC:{d}:{k:+d}", "SCALE_UNIT", tuple(ids),
                            {f: {"scale_exp": frame[f].scale_exp + k} for f in ids}, False))
        for d, t in tables:
            ids = [i.fid for i in frame.values() if i.doc == d and i.table_id == t and i.dim == "money"]
            if ids and all(0 <= frame[f].scale_exp + k <= 9 for f in ids):
                out.append((f"SCALE_TABLE:{d}:{t}:{k:+d}", "SCALE_UNIT", tuple(ids),
                            {f: {"scale_exp": frame[f].scale_exp + k} for f in ids}, False))
    every = sorted(frame)

    def shift_changes(ids, years, tainted):
        ch = {}
        for f in ids:
            c = {"p_start": _shift(frame[f].p_start, years), "p_end": _shift(frame[f].p_end, years)}
            if tainted:
                c["period_header"] = _shift_header(frame[f].period_header, years)
            ch[f] = c
        return ch

    def scope_changes(ids, tainted):
        ch = {}
        for f in ids:
            c = {"scope": swap_scope[frame[f].scope]}
            if tainted and frame[f].scope_header is not None:
                c["scope_header"] = swap_scope[frame[f].scope_header]
            ch[f] = c
        return ch

    any_ph = any(i.period_header is not None for i in frame.values())
    any_sh = any(i.scope_header is not None for i in frame.values())
    for years in (-1, 1):
        out.append((f"SHIFT_GLOBAL:{years:+d}", "PERIOD", tuple(every), shift_changes(every, years, False), False))
        if any_ph:
            out.append((f"SHIFT_GLOBAL_TAINTED:{years:+d}", "PERIOD", tuple(every), shift_changes(every, years, True), True))
        for d, t in tables:
            ids = [i.fid for i in frame.values() if i.doc == d and i.table_id == t]
            out.append((f"SHIFT_YEAR:{d}:{t}:{years:+d}", "PERIOD", tuple(ids), shift_changes(ids, years, False), False))
            if any(frame[f].period_header is not None for f in ids):
                out.append((f"SHIFT_YEAR_TAINTED:{d}:{t}:{years:+d}", "PERIOD", tuple(ids), shift_changes(ids, years, True), True))
    out.append(("SCOPE_GLOBAL", "SCOPE", tuple(every), scope_changes(every, False), False))
    if any_sh:
        out.append(("SCOPE_GLOBAL_TAINTED", "SCOPE", tuple(every), scope_changes(every, True), True))
    for d, t in tables:
        ids = [i.fid for i in frame.values() if i.doc == d and i.table_id == t]
        out.append((f"SCOPE_SWAP:{d}:{t}", "SCOPE", tuple(ids), scope_changes(ids, False), False))
        if any(frame[f].scope_header is not None for f in ids):
            out.append((f"SCOPE_SWAP_TAINTED:{d}:{t}", "SCOPE", tuple(ids), scope_changes(ids, True), True))
    # joint: a systematic misreading of unit AND year together (headers tainted)
    for k in (-3, 3):
        if money and all(0 <= frame[f].scale_exp + k <= 9 for f in money):
            ch = shift_changes(every, -1, True)
            for f in money:
                ch[f] = {**ch[f], "scale_exp": frame[f].scale_exp + k}
            out.append((f"JOINT_SCALE{k:+d}_SHIFT-1_TAINTED", "SCALE_UNIT+PERIOD", tuple(every), ch, True))
    for i in sorted(frame.values(), key=lambda x: x.fid):
        if i.value_written != 0:
            out.append((f"SIGN:{i.fid}", "SIGN", (i.fid,), {i.fid: {"sign": -i.sign}}, False))
    return out


def apply(frame, changes):
    new = dict(frame)
    for fid, ch in changes.items():
        new[fid] = replace(frame[fid], **ch)
    return new


def analyze(frame: dict, enabled: frozenset, *, include_equal_swaps=True, focus=None, docmeta=None,
            max_confusers=20000, lineage=None, links=None, required_constraints=()) -> dict:
    base = evaluate(frame, enabled, docmeta, lineage=lineage, links=links, required_constraints=required_constraints)
    contradicted = {cid: ids for cid, (ok, ids) in base.items() if ok is False}
    unknown = sorted(cid for cid, (ok, _) in base.items() if ok is None)
    status = {fid: {} for fid in frame}
    for cid, ids in contradicted.items():
        for fid in ids:
            if fid in status:
                status[fid].setdefault("CONTRADICTED", []).append(cid)
    lib = confusers(frame, include_equal_swaps=include_equal_swaps)
    if focus is not None:
        lib = [c for c in lib if set(c[2]) & set(focus)]
    considered, skipped = lib[:max_confusers], lib[max_confusers:]
    survivors, eliminated = [], {}
    for cid, dim, ids, changes, tainted in considered:
        alt = evaluate(apply(frame, changes), enabled, docmeta, lineage=lineage, links=links,
                       required_constraints=required_constraints)
        breaking = [c for c, (ok, _) in alt.items() if ok is False and (c not in base or base[c][0] is True)]
        if breaking:
            for fid in ids:
                for d in dim.split("+"):
                    eliminated.setdefault((fid, d), set()).update(breaking)
        else:
            survivors.append((cid, dim, ids, tainted))
    for cid, dim, ids, tainted in survivors:
        for fid in ids:
            for d in dim.split("+"):
                key = "IDENTIFIED_SAME_PASS_ONLY" if tainted else "AMBIGUOUS"
                status[fid].setdefault(key, {}).setdefault(d, []).append(cid)
    for (fid, d), by in eliminated.items():
        if d in status[fid].get("AMBIGUOUS", {}) or d in status[fid].get("IDENTIFIED_SAME_PASS_ONLY", {}):
            continue
        status[fid].setdefault("IDENTIFIED", {})[d] = sorted(by)[:3]
    for cid, dim, ids, changes, tainted in skipped:
        for fid in ids:
            for d in dim.split("+"):
                if d not in status[fid].get("AMBIGUOUS", {}):
                    status[fid].setdefault("UNKNOWN_RESOURCE_LIMIT", {})[d] = CONFUSER_LIBRARY_VERSION
                    status[fid].get("IDENTIFIED", {}).pop(d, None)
    for fid, st in status.items():   # same-pass-only and ambiguity override identification
        for d in list(st.get("IDENTIFIED", {})):
            if d in st.get("IDENTIFIED_SAME_PASS_ONLY", {}) or d in st.get("AMBIGUOUS", {}):
                st["IDENTIFIED"].pop(d)
        for d in list(st.get("IDENTIFIED_SAME_PASS_ONLY", {})):
            if d in st.get("AMBIGUOUS", {}):
                st["IDENTIFIED_SAME_PASS_ONLY"].pop(d)
    return {"contradicted": contradicted, "unknown_constraints": unknown,
            "survivors": [(c, d, i) for c, d, i, t in survivors if not t],
            "tainted_survivors": [(c, d, i) for c, d, i, t in survivors if t],
            "status": status, "constraints_checked": len(base), "library": CONFUSER_LIBRARY_VERSION,
            "considered": len(considered), "skipped_resource_limit": len(skipped)}
