"""Deterministic synthetic issuer generator v2 (SYNTHETIC ONLY).

v2 (G1/G2): mapping entries carry the template dimension and a fixture known-at time; the filing
index (DocMeta, role ISSUER) of each document is registered in the store LOG at the document's
recording time by `populate`, so authority/period/scope evidence is read as of the query time.

v1 additions: explicit relations (current columns ORIGINAL, comparative column REPEAT of the
earlier report), issuer authority, declared rounding, registry-backed canonical metrics marked
SYNTHETIC_FIXTURE, par value and issued shares as FACTS, and an independent filing index.
"""
from decimal import Decimal
import hashlib
import random

from .facts_v2 import FactVersion, LineItem, Locator, Period, Times, ts
from .registry import DocMeta, MappingEntry, MappingRegistry
from .units import Quantity, Rounding, Unit

MONEY_M = Unit("money", "VND", 6)
SHARES = Unit("shares", None, 0)
VND_PER_SHARE = Unit("money_per_share", "VND", 0)
PRINTED = Rounding("HALF_UP", 0)
EXACT = Rounding("EXACT", 0)
FIXTURE_TEXT_SHA = hashlib.sha256(b"SYNTHETIC mapping fixture; not an official form text").hexdigest()
MAPPING_KNOWN_AT = "2015-01-01T00:00:00+00:00"     # fixture claim, disclosed; not an official date
ROW_DIM = {"SHARES_OUT": "shares", "SHARES_ISSUED": "shares", "PAR_VALUE": "money_per_share"}


def _doc(name):
    return hashlib.sha256(name.encode()).hexdigest()


def fixture_mapping() -> MappingRegistry:
    reg = MappingRegistry()
    codes = {"B02": ["01", "02", "10", "11", "20", "21", "22", "25", "26", "30", "31", "32", "40", "50", "51", "52", "60", "61", "62"],
             "B01": ["110", "270", "440", "411a"], "B03": ["20", "30", "40", "50", "60", "70"],
             "NOTE_SHARES": ["SHARES_OUT", "SHARES_ISSUED", "PAR_VALUE"]}
    for st, rows in codes.items():
        for r in rows:
            reg.add(MappingEntry("TT200", st, r, f"SYN.{st}.{r}", "2015-01-01", None, FIXTURE_TEXT_SHA, "SYNTHETIC_FIXTURE",
                                 dim=ROW_DIM.get(r, "money")), known_at=MAPPING_KNOWN_AT)
    return reg


def income(rng, scale=1.0, consolidated=True):
    r01 = Decimal(int(rng.uniform(800_000, 1_500_000) * scale))
    r02 = Decimal(int(r01 * Decimal(str(rng.uniform(0.0, 0.03)))))
    r10 = r01 - r02
    r11 = Decimal(int(r10 * Decimal(str(rng.uniform(0.55, 0.8)))))
    r20 = r10 - r11
    r21 = Decimal(int(r10 * Decimal(str(rng.uniform(0.005, 0.02)))))
    r22 = Decimal(int(r10 * Decimal(str(rng.uniform(0.01, 0.04)))))
    r25 = Decimal(int(r10 * Decimal(str(rng.uniform(0.03, 0.08)))))
    r26 = Decimal(int(r10 * Decimal(str(rng.uniform(0.02, 0.05)))))
    r30 = r20 + r21 - r22 - r25 - r26
    r31 = Decimal(int(rng.uniform(1_000, 9_000)))
    r32 = Decimal(int(rng.uniform(500, 6_000)))
    r40 = r31 - r32
    r50 = r30 + r40
    r51 = Decimal(int(r50 * Decimal("0.2"))) if r50 > 0 else Decimal(0)
    r52 = Decimal(int(rng.uniform(-800, 800)))
    r60 = r50 - r51 - r52
    rows = {"01": r01, "02": r02, "10": r10, "11": r11, "20": r20, "21": r21, "22": r22, "25": r25,
            "26": r26, "30": r30, "31": r31, "32": r32, "40": r40, "50": r50, "51": r51, "52": r52, "60": r60}
    if consolidated:
        r62 = Decimal(int(r60 * Decimal(str(rng.uniform(0.02, 0.1)))))
        rows.update({"61": r60 - r62, "62": r62})
    return rows


def split_quarter(rng, fy):
    share = Decimal(str(round(rng.uniform(0.68, 0.8), 3)))
    ytd = {k: Decimal(int(v * share)) for k, v in fy.items()}
    ytd["10"] = ytd["01"] - ytd["02"]; ytd["20"] = ytd["10"] - ytd["11"]
    ytd["30"] = ytd["20"] + ytd["21"] - ytd["22"] - ytd["25"] - ytd["26"]
    ytd["40"] = ytd["31"] - ytd["32"]; ytd["50"] = ytd["30"] + ytd["40"]
    ytd["60"] = ytd["50"] - ytd["51"] - ytd["52"]
    if "61" in ytd:
        ytd["61"] = ytd["60"] - ytd["62"]
    return ytd, {k: fy[k] - ytd[k] for k in fy}


def issuer(seed, *, consolidated=True, row_codes_on_page=True, equal_rows=False, headers=True):
    """Return (versions: dict name->FactVersion in dependency order, meta incl. docmeta & registry)."""
    rng = random.Random(seed)
    ent, ns = f"SYNTH_ISS{seed}", "SYNTHETIC"
    scope = "CONSOLIDATED" if consolidated else "SEPARATE"
    fy25, fy24 = income(rng, consolidated=consolidated), income(rng, 0.9, consolidated=consolidated)
    if equal_rows:
        fy25["26"] = fy25["31"] = Decimal(4321)
        fy25["30"] = fy25["20"] + fy25["21"] - fy25["22"] - fy25["25"] - fy25["26"]
        fy25["40"] = fy25["31"] - fy25["32"]; fy25["50"] = fy25["30"] + fy25["40"]
        fy25["60"] = fy25["50"] - fy25["51"] - fy25["52"]
        if consolidated:
            fy25["61"] = fy25["60"] - fy25["62"]
    ytd25, q425 = split_quarter(rng, fy25)
    shares = Decimal(int(rng.uniform(50, 400))) * Decimal(1_000_000)
    par = Decimal(10000)                       # fixture value; a per-issuer FACT, not a constant
    capital_m = shares * par / Decimal(1_000_000)
    cash = Decimal(int(rng.uniform(50_000, 200_000)))
    total = capital_m + Decimal(int(rng.uniform(100_000, 900_000)))
    cfo = Decimal(int(fy25["60"] * Decimal(str(rng.uniform(0.6, 1.4)))))
    cfi = -Decimal(int(rng.uniform(20_000, 120_000)))
    cff = Decimal(int(rng.uniform(-50_000, 50_000)))
    beg = cash - (cfo + cfi + cff)
    b03 = {"20": cfo, "30": cfi, "40": cff, "50": cfo + cfi + cff, "60": beg, "70": cash}
    b01 = {"110": cash, "270": total, "440": total, "411a": capital_m}
    docs = {k: _doc(f"SYNTHETIC_{k}_{seed}") for k in ("FY2025", "FY2024", "Q3_2025", "Q4_2025", "NOTES")}
    times = {
        "FY2024": Times("2025-03-28T09:00:00+07:00", "2025-03-30T08:00:00+07:00", "2025-03-30T10:00:00+07:00", "2025-03-30T10:05:00+07:00"),
        "Q3_2025": Times("2025-10-28T09:00:00+07:00", "2025-10-29T08:00:00+07:00", "2025-10-29T10:00:00+07:00", "2025-10-29T10:05:00+07:00"),
        "Q4_2025": Times("2026-01-28T09:00:00+07:00", "2026-01-29T08:00:00+07:00", "2026-01-29T10:00:00+07:00", "2026-01-29T10:05:00+07:00"),
        "FY2025": Times("2026-03-28T09:00:00+07:00", "2026-03-30T08:00:00+07:00", "2026-03-30T10:00:00+07:00", "2026-03-30T10:05:00+07:00"),
        "NOTES": Times("2026-03-28T09:00:00+07:00", "2026-03-30T08:00:00+07:00", "2026-03-30T10:00:00+07:00", "2026-03-30T10:06:00+07:00"),
    }
    out = {}

    def add(name, statement, code, period, value, unit, doc, table, rounding, relation="ORIGINAL", relates_to=None):
        out[name] = FactVersion(
            ns, ent, LineItem(statement, "TT200", code), period, scope, Quantity(Decimal(value), unit),
            Locator(docs[doc], 1, table, f"row {code}", code if row_codes_on_page else None, table,
                    f"{period.start}..{period.end}|{period.basis}" if headers else None, scope if headers else None),
            times[doc], f"SYNTHETIC_{doc}_{seed}", "deterministic_tool",
            canonical_metric=f"SYN.{statement}.{code}", relation=relation, relates_to=relates_to,
            authority="ISSUER", rounding=rounding)
    fyp25, fyp24 = Period("2025-01-01", "2025-12-31", "FY"), Period("2024-01-01", "2024-12-31", "FY")
    for code, v in fy24.items():
        add(f"B02_FY24_{code}", "B02", code, fyp24, v, MONEY_M, "FY2024", "B02_CUR", PRINTED)
    for code, v in ytd25.items():
        add(f"B02_9M25_{code}", "B02", code, Period("2025-01-01", "2025-09-30", "YTD"), v, MONEY_M, "Q3_2025", "B02_YTD", PRINTED)
    for code, v in q425.items():
        add(f"B02_Q425_{code}", "B02", code, Period("2025-10-01", "2025-12-31", "Q"), v, MONEY_M, "Q4_2025", "B02_Q", PRINTED)
    for code, v in fy25.items():
        add(f"B02_FY25_{code}", "B02", code, fyp25, v, MONEY_M, "FY2025", "B02_CUR", PRINTED)
    for code, v in fy24.items():   # comparative column of the FY2025 report: an explicit REPEAT
        add(f"B02_FY24c_{code}", "B02", code, fyp24, v, MONEY_M, "FY2025", "B02_PRIOR", PRINTED,
            relation="REPEAT", relates_to=out[f"B02_FY24_{code}"].version_id)
    inst = Period("2025-12-31", "2025-12-31", "INSTANT")
    for code, v in b01.items():
        add(f"B01_25_{code}", "B01", code, inst, v, MONEY_M, "FY2025", "B01_CUR", PRINTED)
    for code, v in b03.items():
        add(f"B03_FY25_{code}", "B03", code, fyp25, v, MONEY_M, "FY2025", "B03_CUR", PRINTED)
    add("NOTE_SHARES_25", "NOTE_SHARES", "SHARES_OUT", inst, shares, SHARES, "NOTES", "SHARES", EXACT)
    add("NOTE_SHARES_ISSUED_25", "NOTE_SHARES", "SHARES_ISSUED", inst, shares, SHARES, "NOTES", "SHARES", EXACT)
    add("NOTE_PAR_25", "NOTE_SHARES", "PAR_VALUE", inst, par, VND_PER_SHARE, "NOTES", "SHARES", EXACT)
    docmeta = [DocMeta(docs["FY2025"], "2025-12-31", scope, "SYNTHETIC_FILING_INDEX"),
               DocMeta(docs["FY2024"], "2024-12-31", scope, "SYNTHETIC_FILING_INDEX"),
               DocMeta(docs["Q3_2025"], "2025-09-30", scope, "SYNTHETIC_FILING_INDEX"),
               DocMeta(docs["Q4_2025"], "2025-12-31", scope, "SYNTHETIC_FILING_INDEX"),
               DocMeta(docs["NOTES"], "2025-12-31", scope, "SYNTHETIC_FILING_INDEX")]
    known = {docs[k]: t.recorded_at for k, t in times.items()}
    return out, {"seed": seed, "entity": ent, "docs": docs, "docmeta": docmeta, "docmeta_known_at": known,
                 "mapping": fixture_mapping()}


def populate(store, versions, docmeta=(), docmeta_known_at=None):
    """Append facts in recording order; each document's filing-index entry is logged at the
    document's recording time, immediately before its first fact (G1: dated, as-of)."""
    docmeta_known_at = docmeta_known_at or {}
    pending = {m.doc_sha256: m for m in docmeta}
    order = list(versions)
    for name, v in sorted(versions.items(), key=lambda kv: (ts(kv[1].times.recorded_at), order.index(kv[0]))):
        m = pending.pop(v.locator.doc_sha256, None)
        if m is not None:
            store.docmeta.add(m, known_at=docmeta_known_at.get(m.doc_sha256, v.times.recorded_at))
        store.append(v)
    return store
