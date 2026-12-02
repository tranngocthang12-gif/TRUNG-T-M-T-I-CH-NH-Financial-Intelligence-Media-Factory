"""Fixture TỔNG HỢP cho lát cắt Q05 -> Q06 -> Q07 (SYNTHETIC ONLY, không phải dữ liệu thật, không production).

INTEGRATION: declaration() là khai báo v2 (D1); declaration_v1() giữ nguyên khai báo cũ để chứng minh nó bị chặn.

K5: lịch, revision K3 (`seal_revision`), receipt catalog, checkpoint và context dựng bằng đúng API của main.
V3: issuer/populate/verify/hypothesis/future facts dựng bằng API công khai của gói V3 đóng băng; các helper này
mô phỏng helper trong tests/test_q0607_v3.py (World, hypothesis, future_fact), không sửa V3.
Mọi giá, volume, ADV tiền, NAV, tiền mặt là SỐ KHAI BÁO của fixture, không phải bằng chứng thị trường.
"""
from dataclasses import asdict
from decimal import Decimal
import hashlib

from decision_support.market_custody import CHECKPOINT_KIND, seal_catalog_checkpoint
from decision_support.market_evidence import _canonical, seal_revision, sha256
from decision_support.market_window import KIND
from decision_support.q0607.facts_v2 import FactStore, FactVersion, LineItem, Locator, Period, Times, VerificationEvent, sha
from decision_support.q0607.hypothesis import Assumption, Falsifier, HypothesisVersion
from decision_support.q0607.registry import ArtifactBinding, TrustRegistry, TrustedVerifier
from decision_support.q0607.synth import MONEY_M, PRINTED, issuer, populate
from decision_support.q0607.units import Quantity, Unit

SEED = 3
ENTITY = "SYNTH_ISS3"            # namespace của evaluator/V3 (SYNTH_...)
K5_TICKER = "SYNTHISS3"          # namespace của K5 (SYNTH[A-Z0-9]{1,11}); KHÔNG suy đồng nhất, chỉ qua mapping khai báo
VENUE = "HOSE"
DECISION_AT = "2026-04-15T03:00:00+00:00"
VALID_UNTIL = "2026-04-17T03:00:00+00:00"
REVIEW_AT = "2027-05-01T00:00:00+00:00"
FY = ("2025-01-01", "2025-12-31")
ENTRY_DAYS = ["2026-04-08", "2026-04-09", "2026-04-10", "2026-04-11", "2026-04-12", "2026-04-13", "2026-04-14"]
ENTRY_SESSIONS = ["2026-04-08", "2026-04-09", "2026-04-10", "2026-04-13", "2026-04-14"]
ENTRY_CUTOFF = "2026-04-14T12:00:00Z"
EXIT_DAYS = ["2027-04-12", "2027-04-13", "2027-04-14", "2027-04-15"]
EXIT_SESSIONS = list(EXIT_DAYS)
EXIT_CUTOFF = "2027-04-15T12:00:00Z"
VERIFIER = "SYNTH_VERIFIER_OPENAI"
TRUST_KNOWN_AT = "2025-01-01T00:00:00+00:00"
FULL = frozenset({"IDENTITY", "CROSS_STATEMENT", "PERIOD_AGG", "COMPARATIVE", "ANCHORS", "HEADERS", "FILING", "DOMAIN"})
VND = Unit("money", "VND", 0)


# ------------------------------------------------------------------ K5 (Q05)
def k5_window(*, days, sessions, closes, volumes, cutoff, ticker=K5_TICKER, venue=VENUE, action="NONE_DECLARED",
              drop=(), corrections=(), claim_overrides=None, omit_claims=(), late_claim=False):
    """Bundle byte gốc cho `audit_checkpointed_window`. corrections: dict(session, close, recorded_at[, volume])."""
    claim_overrides = claim_overrides or {}
    cal = ("date,is_session,source_id,session_end_at\n" + "".join(
        f"{d},{int(d in sessions)},SYNTHETIC_CAL,{d + 'T08:00:00Z' if d in sessions else ''}\n" for d in days)).encode()
    obs = [{"session": d, "close": closes[d], "volume": volumes[d], "recorded_at": d + "T09:00:00Z"}
           for d in sessions if d not in drop]
    obs += [dict(c) for c in corrections]
    obs.sort(key=lambda o: o["recorded_at"])
    revisions, previous, claims = [], {}, []
    for o in obs:
        d = o["session"]
        k = (venue, ticker, d)
        p = o["close"]
        row = seal_revision({"venue": venue, "ticker": ticker, "session": d, "session_end_at": d + "T08:00:00Z",
                             "source_available_at": d + "T08:30:00Z", "received_at": d + "T08:45:00Z",
                             "recorded_at": o["recorded_at"], "source_id": "SYNTHETIC_PRICE",
                             "source_locator": "synthetic:" + d, "source_sha256": sha256(_canonical(o)),
                             "rights_ref": "synthetic-only", "reason": "fixture", "parent_id": previous.get(k),
                             "ohlcv": {"open": p, "high": p, "low": p, "close": p, "volume": o.get("volume", volumes.get(d, 1000))}})
        previous[k] = row["revision_id"]
        revisions.append(row)
        if o["recorded_at"] <= cutoff and d not in omit_claims:
            claim = {"revision_id": row["revision_id"], "known_at": o["recorded_at"], "source_phase": "FINAL",
                     "payload_as_of": d + "T08:00:00Z", "price_unit": "VND_PER_SHARE", "price_basis": "RAW_UNADJUSTED",
                     "volume_unit": "SHARES", "volume_scope": "NORMAL_MATCHED", "volume_basis": "AS_TRADED"}
            claim.update(claim_overrides.get(d, {}))
            claims.append(claim)
    raw = b"".join(_canonical(r) + b"\n" for r in revisions)
    known = [r for r in revisions if r["recorded_at"] <= cutoff]
    prefix = b"".join(_canonical(r) + b"\n" for r in known)
    if not late_claim:
        receipts = [[{"receipt_id": "r1", "witness_id": "fixture-witness", "witnessed_at": cutoff,
                      "receipt_ref": "synthetic-receipt", "log_id": "synthetic-log", "byte_count": len(prefix),
                      "prefix_sha256": sha256(prefix)}]]
        stamps = [cutoff]
    else:   # r2 (toàn prefix) khai witnessed_at TRƯỚC checkpoint cp1 nhưng chỉ xuất hiện ở cp2 -> late claim của K3b
        p1 = b"".join(_canonical(r) + b"\n" for r in known[:-1])
        day = cutoff[:10]
        r1 = {"receipt_id": "r1", "witness_id": "fixture-witness", "witnessed_at": day + "T10:00:00Z",
              "receipt_ref": "synthetic-receipt", "log_id": "synthetic-log", "byte_count": len(p1), "prefix_sha256": sha256(p1)}
        r2 = {"receipt_id": "r2", "witness_id": "fixture-witness", "witnessed_at": day + "T10:30:00Z",
              "receipt_ref": "synthetic-receipt", "log_id": "synthetic-log", "byte_count": len(prefix),
              "prefix_sha256": sha256(prefix)}
        receipts = [[r1], [r1, r2]]
        stamps = [day + "T11:00:00Z", cutoff]
    catalogs, chain, parent = {}, b"", None
    for recs, stamp in zip(receipts, stamps):
        cat = _canonical({"schema_version": 1, "log_id": "synthetic-log", "receipts": recs})
        catalogs[sha256(cat)] = cat
        cp = seal_catalog_checkpoint({"kind": CHECKPOINT_KIND, "log_id": "synthetic-log", "custodian_id": "fixture-custodian",
                                      "observed_at": stamp, "catalog_sha256": sha256(cat), "parent_id": parent,
                                      "evidence_ref": "synthetic-checkpoint"})
        chain += _canonical(cp) + b"\n"
        parent = cp["checkpoint_id"]
    ctx = {"kind": KIND, "log_id": "synthetic-log", "custodian_id": "fixture-custodian", "retained_tip_id": parent,
           "venue": venue, "ticker": ticker, "start": days[0], "end": days[-1], "as_of": cutoff, "basis_observed_at": cutoff,
           "calendar": {"sha256": sha256(cal), "byte_count": len(cal)}, "action_coverage": action, "observation_claims": claims}
    ctx_bytes = _canonical(ctx)
    bundle = {"raw": raw, "calendar_bytes": cal, "checkpoint_journal_bytes": chain, "catalog_versions": catalogs,
              "context_bytes": ctx_bytes, "expected_context_sha256": sha256(ctx_bytes)}
    latest = {}
    for r in known:
        latest[r["session"]] = r
    return bundle, {"revisions": revisions, "latest_known": latest}


def entry_window(price, **kw):
    closes = {d: int(price) - 10 * (len(ENTRY_SESSIONS) - 1 - i) for i, d in enumerate(ENTRY_SESSIONS)}
    closes[ENTRY_SESSIONS[-1]] = int(price)
    volumes = {d: 300_000 + 1000 * i for i, d in enumerate(ENTRY_SESSIONS)}
    for k in ("closes", "volumes"):
        if k in kw:
            (closes if k == "closes" else volumes).update(kw.pop(k))
    kw.setdefault("cutoff", ENTRY_CUTOFF)     # sửa lỗi fixture lượt 1: không truyền trùng cutoff
    return k5_window(days=ENTRY_DAYS, sessions=ENTRY_SESSIONS, closes=closes, volumes=volumes, **kw)


def exit_window(price, **kw):
    closes = {d: int(price) for d in EXIT_SESSIONS}
    volumes = {d: 250_000 for d in EXIT_SESSIONS}
    kw.setdefault("cutoff", EXIT_CUTOFF)
    return k5_window(days=EXIT_DAYS, sessions=EXIT_SESSIONS, closes=closes, volumes=volumes, **kw)


def mapping(entries=((VENUE, K5_TICKER, ENTITY),), status="DECLARED_SYNTHETIC_MAPPING"):
    return {"schema": "Q05Q07_SYMBOL_MAPPING_v1", "status": status, "declared_by": "SYNTHETIC_FIXTURE",
            "entries": [{"venue": v, "k5_ticker": t, "entity": e} for v, t, e in entries]}


def declaration_v1(revision, *, price=None, purpose="ENTRY", entity=ENTITY, k5_ticker=K5_TICKER, venue=VENUE,
                period=None, adv=("50000000000", "VND_PER_DAY"), evidence="SYNTHETIC_FIXTURE", available_at=None,
                revision_id=None, unit="VND_PER_SHARE", portfolio_evidence="SYNTHETIC_FIXTURE"):
    period = period or revision["session"]
    d = {"schema": "Q05Q07_MARKET_DECLARATION_v1", "purpose": purpose, "entity": entity, "venue": venue,
         "k5_ticker": k5_ticker, "period": period,
         "price": {"value": str(price if price is not None else revision["ohlcv"]["close"]), "unit": unit,
                   "revision_id": revision_id or revision["revision_id"],
                   "available_at": available_at or revision["source_available_at"], "evidence": evidence}}
    if purpose == "ENTRY":
        d["adv_value"] = None if adv is None else {"value": adv[0], "unit": adv[1], "window_start": "2026-03-16",
                                                   "window_end": period, "basis": "DECLARED_SYNTHETIC_FIXTURE",
                                                   "evidence": "SYNTHETIC_FIXTURE"}
        d["portfolio"] = {"nav": "10000000000", "cash": "5000000000", "quantity": 0, "sector_value": "0",
                          "tradable": 1, "evidence": portfolio_evidence}
    return d


def _iso(value):
    from decision_support.facts import instant
    return instant(value).isoformat()


def declaration(revision, *, price=None, purpose="ENTRY", entity=ENTITY, k5_ticker=K5_TICKER, venue=VENUE,
                period=None, adv=("50000000000", "VND_PER_DAY"), evidence="SYNTHETIC_FIXTURE", known_at=None,
                revision_id=None, unit="VND_PER_SHARE", portfolio_evidence="SYNTHETIC_FIXTURE", adv_kw=None,
                portfolio_kw=None, price_extra=None):
    """Khai báo v2 (D1): mỗi thành phần mang mốc và nguồn gốc RIÊNG. Mặc định:
    giá biết lúc revision được GHI (recorded_at, không phải giờ nguồn); ADV tiền khai báo có cửa sổ, available_at sau
    khi phiên cuối đóng; danh mục là ảnh chụp cùng kỳ thị trường, có available_at riêng. Mọi số là chuỗi thập phân."""
    period = period or revision["session"]
    d = {"schema": "Q05Q07_MARKET_DECLARATION_v2", "purpose": purpose, "entity": entity, "venue": venue,
         "k5_ticker": k5_ticker, "period": period,
         "price": {"value": str(price if price is not None else revision["ohlcv"]["close"]), "unit": unit,
                   "revision_id": revision_id or revision["revision_id"],
                   "known_at": known_at or revision["recorded_at"], "evidence": evidence}}
    d["price"].update(price_extra or {})
    if purpose == "ENTRY":
        if adv is None:
            d["adv_value"] = None
        else:
            d["adv_value"] = {"value": adv[0], "unit": adv[1], "window_start": "2026-03-16", "window_end": period,
                              "available_at": period + "T10:00:00Z", "basis": "DECLARED_SYNTHETIC_FIXTURE",
                              "evidence": "SYNTHETIC_FIXTURE", "provenance": "synthetic-fixture:adv-money-declared"}
            d["adv_value"].update(adv_kw or {})
        d["portfolio"] = {"nav": "10000000000", "cash": "5000000000", "quantity": 0, "sector_value": "0",
                          "tradable": 1, "period": period, "available_at": period + "T12:00:00Z",
                          "evidence": portfolio_evidence, "provenance": "synthetic-fixture:portfolio-snapshot"}
        d["portfolio"].update(portfolio_kw or {})
    return d


# ------------------------------------------------------------------ V3 (Q06/Q07)
def trust():
    t = TrustRegistry()
    t.add(TrustedVerifier(VERIFIER, "openai", frozenset({"INDEPENDENT_REEXTRACT"}), "SYNTHETIC", "synthetic-credential"),
          known_at=TRUST_KNOWN_AT)
    return t


def v3_store(seed=SEED):
    versions, meta = issuer(seed)
    store = FactStore("SYNTHETIC", mapping=meta["mapping"], trust=trust())
    populate(store, versions, meta["docmeta"], meta["docmeta_known_at"])
    return store, versions, meta


def verify(store, versions, names=("B03_FY25_20", "B03_FY25_30", "B03_FY25_40"), at="2026-04-01T00:00:00+00:00",
           dims=("LINE_ITEM",)):
    for n in names:
        v = versions[n]
        art = store.add_artifact(b"synthetic independent re-extraction of " + v.version_id.encode(), recorded_at=at,
                                 binding=ArtifactBinding(v.version_id, sha(asdict(v.locator)), "INDEPENDENT_REEXTRACT",
                                                         tuple(dims), "PASS", VERIFIER))
        store.add_event(VerificationEvent(v.version_id, dims, "INDEPENDENT_REEXTRACT", "openai", art, "PASS", at,
                                          verifier_id=VERIFIER))


def key(meta, statement, code, start, end, basis):
    return ("SYNTHETIC", meta["entity"], f"SYN.{statement}.{code}", start, end, basis, "CONSOLIDATED", "money", "VND")


def hypothesis(meta, versions, *, created=DECISION_AT, entity=None):
    gp25, rev25, np25 = (versions[n].quantity.base() for n in ("B02_FY25_20", "B02_FY25_10", "B02_FY25_60"))
    fy26 = ("2026-01-01", "2026-12-31", "FY")
    return HypothesisVersion(
        "SYNTHETIC", entity or meta["entity"], "Pricing power: gross profit rises faster than revenue (synthetic)",
        ("input cost normalizes", "gross profit FY2026 >= 1.05 x FY2025", "net profit FY2026 >= FY2025"),
        (versions["B02_FY25_20"].version_id, versions["B03_FY25_20"].version_id),
        (Assumption("revenue_fy26", rev25 * Decimal("1.06"), rev25, rev25 * Decimal("1.15"), "JUDGMENT",
                    key(meta, "B02", "10", *fy26)),),
        "implied FCFF growth from expectation_surface (recorded at decision)",
        ("bear: cost shock persists", "competitor price war"),
        (Falsifier("F_MECH_GP", "MECHANISM", key(meta, "B02", "20", *fy26), ">=", gp25 * Decimal("1.05"),
                   "2027-04-30T00:00:00+00:00", "gross profit did not rise", VND),
         Falsifier("F_OUT_NP", "OUTCOME", key(meta, "B02", "60", *fy26), ">=", np25,
                   "2027-04-30T00:00:00+00:00", "net profit fell", VND)),
        ("B02.20 FY2026", "B02.10 FY2026"), created, "2027-04-30T00:00:00+00:00")


def future_fact(meta, code, value_m, pub, doc_tag):
    return FactVersion("SYNTHETIC", meta["entity"], LineItem("B02", "TT200", code), Period("2026-01-01", "2026-12-31", "FY"),
                       "CONSOLIDATED", Quantity(Decimal(value_m), MONEY_M),
                       Locator(hashlib.sha256(f"SYNTHETIC_FY2026_{doc_tag}".encode()).hexdigest(), 1, "B02_CUR",
                               f"row {code}", code, "B02_CUR"),
                       Times(*pub), f"SYNTHETIC_FY2026_{doc_tag}", "deterministic_tool",
                       canonical_metric=f"SYN.B02.{code}", relation="ORIGINAL", authority="ISSUER", rounding=PRINTED)


def publish_fy2026(store, meta, versions, *, gp="1.10", np="1.05", rev="1.06"):
    pub = ("2027-03-28T09:00:00+07:00", "2027-03-30T08:00:00+07:00", "2027-03-30T10:00:00+07:00", "2027-03-30T10:05:00+07:00")
    for code, base, mult in (("10", "B02_FY25_10", rev), ("20", "B02_FY25_20", gp), ("60", "B02_FY25_60", np)):
        store.append(future_fact(meta, code, (versions[base].quantity.value * Decimal(mult)).quantize(Decimal(1)), pub, SEED))
