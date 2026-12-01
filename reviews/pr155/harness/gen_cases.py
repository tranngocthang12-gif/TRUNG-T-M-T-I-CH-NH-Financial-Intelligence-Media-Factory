"""Generate a deterministic battery of adversarial case inputs (JSON list) from the synthetic example.

Usage: python gen_cases.py <repo_root> <out.json> [n_random]
Each entry: {"id", "family", "case", "evaluated_at"}.
"""
import json
import random
import sys
from copy import deepcopy
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
N = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
base = json.loads((root / "examples/decision_case.synthetic.json").read_text(encoding="utf-8"))
rng = random.Random(20261201)
cases = []


def add(family, case, evaluated_at=None, cid=None):
    cases.append({"id": cid or f"{family}-{len(cases)}", "family": family, "case": case,
                  "evaluated_at": evaluated_at or case.get("as_of") if isinstance(case, dict) else None})


def fact(case, fid):
    return next(f for f in case["facts"] if f["fact_id"] == fid)


def variant(price, quantity, thesis, tradable=1, cash=None):
    c = deepcopy(base)
    c["thesis"]["status"] = thesis
    vals = {"price": price, "current_quantity": quantity, "sector_exposure_value": quantity * price,
            "market_tradable": tradable}
    if cash is not None:
        vals["available_cash"] = cash
    for f in c["facts"]:
        if f["fact_id"] in vals:
            f["value"] = vals[f["fact_id"]]
    return c


# --- 1. Seeds that reach every action state ---
SEEDS = {
    "BUY": variant(5000, 0, "VALID"),
    "WAIT_price": variant(10000, 0, "VALID"),
    "HOLD": variant(10000, 1000, "VALID"),
    "REDUCE_gap": variant(20000, 1000, "VALID"),
    "EXIT": variant(10000, 1000, "INVALID"),
    "WAIT_invalid_flat": variant(10000, 0, "INVALID"),
    "NEEDS_REVIEW_uncertain": variant(5000, 0, "UNCERTAIN"),
    "REDUCE_limit": variant(5000, 30000, "VALID"),
    "REDUCE_limit_uncertain": variant(5000, 30000, "UNCERTAIN"),
    "WAIT_not_tradable": variant(5000, 0, "VALID", tradable=0),
    "EXIT_not_tradable": variant(10000, 1000, "INVALID", tradable=0),
    "REDUCE_not_tradable": variant(20000, 1000, "VALID", tradable=0),
    "WAIT_no_cash": variant(5000, 0, "VALID", cash=0),
}
for name, c in SEEDS.items():
    add("seed", c, cid=f"seed-{name}")

# --- 2. Directed namespace / relabel attacks ---
NS_FIELDS = ["entity", "source_id", "source_locator", "review_status"]
REAL_VALUES = {"entity": ["REALCO", "FPT", "synth_demo", "SYNTH", "SYNTH_", "SYNTH_DEMO ", "SYNTH_DÉMO", "ＳＹＮＴＨ_DEMO"],
               "source_id": ["HOSE", "SYNTHETIC", "SYNTHETIC_", "synthetic_FIXTURE", "SYNTHETIC_FIX TURE", "SYNTHETIC_FIX\n"],
               "source_locator": ["https://example-exchange.invalid/eod.csv", "synthetic:", "SYNTHETIC:row",
                                  "synthetic:https://www.hsx.vn/eod/2026-11-30.csv", "synthetic:​",
                                  "synthetic:row\n", "synthetic:row x"],
               "review_status": ["REVIEWED", "synthetic", "SYNTHETIC ", None, 1]}
for seed_name in ("BUY", "EXIT", "REDUCE_limit"):
    for f_index in range(len(base["facts"])):
        for key in NS_FIELDS:
            for val in REAL_VALUES[key]:
                c = deepcopy(SEEDS[seed_name])
                c["facts"][f_index][key] = val
                add("ns_fact", c, cid=f"ns_fact-{seed_name}-{c['facts'][f_index]['fact_id']}-{key}-{val!r}")
for seed_name in ("BUY", "EXIT"):
    for key, vals in {"ticker": ["REALCO", "SYNTH_", "SYNTH", "SYNTH_DEMO\n", "SYNTH_DE MO"],
                      "case_id": ["REAL-001", "SYNTH_", "", " ", "SYNTH_ok\n", 7],
                      "synthetic": [False, 1, "true", None]}.items():
        for val in vals:
            c = deepcopy(SEEDS[seed_name])
            c[key] = val
            add("ns_case", c, cid=f"ns_case-{seed_name}-{key}-{val!r}")
    for key in ("portfolio_id", "sector_id"):
        for val in ("REAL_PORT", "SYNTH_", "SYNTH_P.X"):
            c = deepcopy(SEEDS[seed_name])
            prev = c["portfolio"][key]
            c["portfolio"][key] = val
            for f in c["facts"]:
                for fld in ("scope", "entity"):
                    if f[fld] == prev:
                        f[fld] = val
            add("ns_portfolio", c, cid=f"ns_portfolio-{seed_name}-{key}-{val}")


def relabel_real(c, *, ticker="REALCO", keep=()):
    """Strip synthetic labels at every layer (simulates a real case)."""
    c = deepcopy(c)
    c["synthetic"] = False
    c["case_id"] = "REAL-CASE-1"
    old_t = c["ticker"]
    c["ticker"] = ticker
    pmap = {"SYNTH_PORTFOLIO": "PORT_A", "SYNTH_SECTOR": "SECTOR_TECH", old_t: ticker}
    c["portfolio"] = {k: pmap.get(v, v) for k, v in c["portfolio"].items()}
    for f in c["facts"]:
        for fld in ("entity", "scope"):
            f[fld] = pmap.get(f[fld], f[fld])
        if "source_id" not in keep:
            f["source_id"] = "EXCHANGE_EOD"
        if "source_locator" not in keep:
            f["source_locator"] = "https://example-exchange.invalid/eod#" + f["fact_id"]
        if "review_status" not in keep:
            f["review_status"] = "REVIEWED"
    return c


def relabel_synth(c, *, ticker="SYNTH_REALCO"):
    """Launder a 'real' case by relabelling every layer as synthetic."""
    c = deepcopy(c)
    c["synthetic"] = True
    c["case_id"] = "SYNTH_REAL_CASE_1"
    old_t = c["ticker"]
    c["ticker"] = ticker
    pmap = {"PORT_A": "SYNTH_PORT_A", "SECTOR_TECH": "SYNTH_SECTOR_TECH", old_t: ticker}
    c["portfolio"] = {k: pmap.get(v, v) for k, v in c["portfolio"].items()}
    for f in c["facts"]:
        for fld in ("entity", "scope"):
            f[fld] = pmap.get(f[fld], f[fld])
        f["source_id"] = "SYNTHETIC_RELABEL"
        f["source_locator"] = "synthetic:" + f["source_locator"].replace(" ", "")
        f["review_status"] = "SYNTHETIC"
    return c


for seed_name in SEEDS:
    real = relabel_real(SEEDS[seed_name])
    add("real", real, cid=f"real-{seed_name}")
    add("launder", relabel_synth(real), cid=f"launder-{seed_name}")
    # Partial relabels: one layer left real
    for keep in ("source_id", "source_locator", "review_status"):
        partial = relabel_synth(real)
        orig = relabel_real(SEEDS[seed_name])
        for f, o in zip(partial["facts"], orig["facts"]):
            f[keep] = o[keep]
        add("partial_launder", partial, cid=f"partial-{seed_name}-keep_{keep}")
    # Real case that self-declares market_evidence / verified flags
    r2 = deepcopy(real)
    r2["market_evidence"] = {"status": "VERIFIED", "real_case_authorized": True}
    add("real_selfclaim", r2, cid=f"real_selfclaim-{seed_name}")

# Extra unbound fact with real provenance inside an otherwise synthetic case
for seed_name in ("BUY", "EXIT"):
    for mutate in ("entity", "source_id", "source_locator", "review_status", "all"):
        c = deepcopy(SEEDS[seed_name])
        extra = deepcopy(fact(c, "price"))
        extra["fact_id"] = "extra_real"
        real = {"entity": "FPT", "source_id": "HOSE", "source_locator": "https://example-exchange.invalid/x",
                "review_status": "REVIEWED"}
        for k in (real if mutate == "all" else [mutate]):
            extra[k] = real[k]
        c["facts"].append(extra)
        c["thesis"]["evidence_ids"].append("extra_real")
        add("extra_fact", c, cid=f"extra_fact-{seed_name}-{mutate}")
        c2 = deepcopy(c)
        c2["thesis"]["evidence_ids"].remove("extra_real")
        add("extra_fact_uncited", c2, cid=f"extra_fact_uncited-{seed_name}-{mutate}")

# --- 3. Random structural/type mutation fuzz ---
JUNK = [None, True, False, 0, -1, 1, 1.5, -1e308, 1e308, 10**400 if False else 10**30, "", "x", " ", [], {}, ["a"], {"a": 1}]


def paths(obj, prefix=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield prefix + (k,)
            yield from paths(v, prefix + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield prefix + (i,)
            yield from paths(v, prefix + (i,))


def get_parent(obj, path):
    for p in path[:-1]:
        obj = obj[p]
    return obj


seed_list = list(SEEDS.values())
for i in range(N):
    c = deepcopy(rng.choice(seed_list))
    for _ in range(rng.choice([1, 1, 1, 2, 3])):
        ps = list(paths(c))
        p = rng.choice(ps)
        parent = get_parent(c, p)
        op = rng.random()
        try:
            if op < 0.15 and isinstance(parent, dict):
                del parent[p[-1]]
            elif op < 0.55:
                parent[p[-1]] = rng.choice(JUNK)
            else:
                cur = parent[p[-1]]
                if isinstance(cur, bool):
                    parent[p[-1]] = not cur
                elif isinstance(cur, (int, float)):
                    parent[p[-1]] = type(cur)(cur * rng.choice([0, 0.5, 0.9, 1.1, 2, 10, -1])) if cur else rng.choice([1, 100, 10**9])
                elif isinstance(cur, str):
                    parent[p[-1]] = rng.choice([cur.replace("SYNTH_", ""), "SYNTH_" + cur, cur + " ", cur.upper(),
                                                cur.lower(), cur.replace("synthetic:", "https://"), cur[:-1]])
        except (KeyError, IndexError, TypeError):
            pass
    add("fuzz", c)

# Numeric-only fuzz that keeps labels valid (to cover action space + quantity arithmetic)
for i in range(N):
    c = variant(rng.choice([1, 100, 2500, 4000, 5000, 6000, 8000, 10000, 15000, 20000, 1e7]),
                rng.choice([0, 0, 1, 50, 100, 1000, 5000, 30000, 10**6]),
                rng.choice(["VALID", "VALID", "INVALID", "UNCERTAIN"]),
                tradable=rng.choice([0, 1, 1, 1]),
                cash=rng.choice([None, 0, 1, 10**6, 5 * 10**8, 10**9]))
    f = fact(c, "adv")
    f["value"] = rng.choice([0, 1, 10**6, 10**9, 10**10, 10**13])
    c["rules"]["lot_size"] = rng.choice([1, 10, 100, 1000])
    c["rules"]["max_adv_participation"] = rng.choice([0, 0.001, 0.01, 0.1, 1])
    q = fact(c, "current_quantity")["value"]
    p = fact(c, "price")["value"]
    sector = fact(c, "sector_exposure_value")
    sector["value"] = rng.choice([q * p, q * p, q * p + 10**8, 3 * 10**8])
    add("numeric", c)

out.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
print(len(cases), "cases;", {fam: sum(1 for x in cases if x["family"] == fam) for fam in dict.fromkeys(x["family"] for x in cases)})
