"""Technical ablation (unchanged from v1; NOT an economic benchmark). Same 11 injected error types as v0.

Outcome per (config, type): CONTRADICTED / AMBIGUOUS / SAME_PASS_ONLY (eliminated only by
same-pass anchors) / MISSED. Clean frames: false contradictions, ambiguous and same-pass-only shares.
"""
from dataclasses import replace
import json
import sys

from .constraints import analyze, interp_from
from .synth import issuer

BASE = ["IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE"]
CONFIGS = {
    "S0_NO_CONSTRAINTS": frozenset(),
    "S1_IDENTITY": frozenset({"IDENTITY"}),
    "S2_+CROSS": frozenset(BASE),
    "S3_+ANCHORS": frozenset(BASE + ["ANCHORS"]),
    "S4_+HEADERS": frozenset(BASE + ["ANCHORS", "HEADERS"]),
    "S5_+FILING_+DOMAIN": frozenset(BASE + ["ANCHORS", "HEADERS", "FILING", "DOMAIN"]),
}
DIM = {"SWAP_DISTINCT": "LINE_ITEM", "SWAP_EQUAL_NO_CODES": "LINE_ITEM", "SWAP_EQUAL_WITH_CODES": "LINE_ITEM",
       "WRONG_YEAR_CELL": "PERIOD", "WRONG_YEAR_COLUMN": "PERIOD", "QUARTER_AS_YTD_CELL": "PERIOD",
       "SCALE_ONE_TABLE": "SCALE_UNIT", "SCALE_WHOLE_DOC": "SCALE_UNIT", "SCALE_ALL_DOCS": "SCALE_UNIT",
       "SCOPE_SEPARATE_AS_CONSOLIDATED": "SCOPE", "SIGN_FLIP": "SIGN"}


def frame_of(versions):
    names = {v.version_id: n for n, v in versions.items()}
    return {v.version_id: interp_from(v.version_id, v) for v in versions.values()}, {n: v.version_id for n, v in versions.items()}, names


def inject(kind, seed):
    if kind == "SWAP_EQUAL_NO_CODES":
        vs, meta = issuer(seed, equal_rows=True, row_codes_on_page=False)
    elif kind == "SWAP_EQUAL_WITH_CODES":
        vs, meta = issuer(seed, equal_rows=True)
    elif kind == "SCOPE_SEPARATE_AS_CONSOLIDATED":
        vs, meta = issuer(seed, consolidated=False)
    else:
        vs, meta = issuer(seed)
    f, vid, _ = frame_of(vs)
    if kind in {"SWAP_EQUAL_NO_CODES", "SWAP_EQUAL_WITH_CODES"}:
        a, b = vid["B02_FY25_26"], vid["B02_FY25_31"]
        return {**f, a: replace(f[a], row_code="31"), b: replace(f[b], row_code="26")}, (a, b), meta
    if kind == "SCOPE_SEPARATE_AS_CONSOLIDATED":
        return {k: replace(x, scope="CONSOLIDATED", scope_header="CONSOLIDATED") for k, x in f.items()}, tuple(f), meta
    if kind == "SWAP_DISTINCT":
        a, b = vid["B02_FY25_10"], vid["B02_FY25_60"]
        return {**f, a: replace(f[a], row_code="60"), b: replace(f[b], row_code="10")}, (a, b), meta
    if kind == "WRONG_YEAR_CELL":
        a = vid["B02_FY25_60"]
        return {**f, a: replace(f[a], value_written=f[vid["B02_FY24c_60"]].value_written)}, (a,), meta
    if kind == "WRONG_YEAR_COLUMN":
        ids = tuple(vid[n] for n in vid if n.startswith("B02_FY25_"))
        src = {vid[n]: vid["B02_FY24c_" + n.rsplit("_", 1)[1]] for n in vid if n.startswith("B02_FY25_")}
        return {**f, **{k: replace(f[k], value_written=f[src[k]].value_written) for k in ids}}, ids, meta
    if kind == "QUARTER_AS_YTD_CELL":
        a = vid["B02_9M25_60"]
        return {**f, a: replace(f[a], value_written=f[vid["B02_Q425_60"]].value_written)}, (a,), meta
    if kind == "SCALE_ONE_TABLE":
        ids = tuple(vid[n] for n in vid if n.startswith("B03_FY25_"))
        return {**f, **{k: replace(f[k], scale_exp=3) for k in ids}}, ids, meta
    if kind == "SCALE_WHOLE_DOC":
        d = f[vid["B02_FY25_10"]].doc
        ids = tuple(k for k, x in f.items() if x.doc == d and x.dim == "money")
        return {**f, **{k: replace(f[k], scale_exp=3) for k in ids}}, ids, meta
    if kind == "SCALE_ALL_DOCS":
        ids = tuple(k for k, x in f.items() if x.dim == "money" and x.scale_exp == 6)
        return {**f, **{k: replace(f[k], scale_exp=3) for k in ids}}, ids, meta
    if kind == "SIGN_FLIP":
        a = vid["B03_FY25_30"]
        return {**f, a: replace(f[a], sign=-1)}, (a,), meta
    raise ValueError(kind)


def run(seeds=range(1, 21)):
    table = {}
    for cfg_name, cfg in CONFIGS.items():
        row = {}
        for kind, dim in DIM.items():
            c = {"contradicted": 0, "ambiguous": 0, "same_pass_only": 0, "missed": 0}
            for s in seeds:
                frame, ids, meta = inject(kind, s)
                r = analyze(frame, cfg, focus=ids[:6], docmeta=meta["docmeta"])
                st = [r["status"][i] for i in ids]
                if any("CONTRADICTED" in x for x in st):
                    c["contradicted"] += 1
                elif any(dim in x.get("AMBIGUOUS", {}) for x in st):
                    c["ambiguous"] += 1
                elif any(dim in x.get("IDENTIFIED_SAME_PASS_ONLY", {}) for x in st):
                    c["same_pass_only"] += 1
                else:
                    c["missed"] += 1
            row[kind] = c
        fc = amb = spo = n = 0
        for s in seeds:
            vs, meta = issuer(s)
            frame, _, _ = frame_of(vs)
            r = analyze(frame, cfg, docmeta=meta["docmeta"])
            fc += len(r["contradicted"])
            amb += sum(1 for x in r["status"].values() if x.get("AMBIGUOUS"))
            spo += sum(1 for x in r["status"].values() if x.get("IDENTIFIED_SAME_PASS_ONLY") and not x.get("AMBIGUOUS"))
            n += len(frame)
        row["CLEAN"] = {"false_contradictions": fc, "ambiguous_fact_share": round(amb / n, 4),
                        "same_pass_only_fact_share": round(spo / n, 4)}
        table[cfg_name] = row
    return {"n_seeds": len(list(seeds)), "results": table}
