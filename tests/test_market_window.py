import copy
import itertools
import unittest
from unittest.mock import patch

from decision_support.facts import instant
from decision_support.market_custody import CHECKPOINT_KIND, seal_catalog_checkpoint
from decision_support.market_evidence import _canonical, seal_revision, sha256
from decision_support.market_window import KIND, audit_checkpointed_window


DAYS = ["2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"]
SESSIONS = [DAYS[i] for i in (0, 3, 4)]
CUTOFF = "2026-12-01T12:00:00Z"


def fixture():
    return {
        "ticker": "SYNTHA", "venue": "HOSE", "start": DAYS[0], "end": DAYS[-1],
        "as_of": CUTOFF, "action_coverage": "NONE_DECLARED",
        "calendar": [{"session": d, "is_session": d in SESSIONS,
                      "session_end_at": d + "T08:00:00Z" if d in SESSIONS else None} for d in DAYS],
        "observations": [{"session": d, "close": p, "volume": v,
                          "recorded_at": d + "T09:00:00Z", "phase": "FINAL",
                          "price_unit": "VND_PER_SHARE", "volume_unit": "SHARES"}
                         for d, p, v in zip(SESSIONS, (100, 105, 110), (300, 600, 900))],
    }


def wire(f):
    """Build synthetic K1 calendar, K3 revisions/catalog/checkpoint and K5 context."""
    cal = ("date,is_session,source_id,session_end_at\n" + "".join(
        f'{x["session"]},{int(x["is_session"])},SYNTHETIC_CAL,{x["session_end_at"] or ""}\n'
        for x in f["calendar"])).encode()
    revisions, claims, previous = [], [], {}
    for o in sorted(f["observations"], key=lambda x: instant(x["recorded_at"])):
        d, p = o["session"], o["close"]
        v, t = o.get("venue", f["venue"]), o.get("ticker", f["ticker"])
        key = (v, t, d)
        row = seal_revision({"venue": v, "ticker": t, "session": d,
            "session_end_at": o.get("session_end_at", d + "T08:00:00Z"),
            "source_available_at": o.get("source_available_at", d + "T08:30:00Z"),
            "received_at": o.get("received_at", o["recorded_at"]),
            "recorded_at": o["recorded_at"], "source_id": o.get("source_id", "SYNTHETIC_PRICE"),
            "source_locator": "synthetic:" + d, "source_sha256": sha256(_canonical(o)),
            "rights_ref": "synthetic-only", "reason": "fixture", "parent_id": previous.get(key),
            "ohlcv": {"open": p, "high": p, "low": p, "close": p, "volume": o["volume"]}})
        previous[key] = row["revision_id"]
        revisions.append(row)
        if instant(o["recorded_at"]) <= instant(f["as_of"]) and not o.get("omit_claim"):
            claims.append({"revision_id": row["revision_id"],
                "known_at": o.get("known_at", o["recorded_at"]), "source_phase": o["phase"],
                "payload_as_of": o.get("payload_as_of", d + "T08:00:00Z"),
                "price_unit": o["price_unit"], "price_basis": o.get("price_basis", "RAW_UNADJUSTED"),
                "volume_unit": o["volume_unit"], "volume_scope": o.get("volume_scope", "NORMAL_MATCHED"),
                "volume_basis": o.get("volume_basis", "AS_TRADED")})
    raw = b"".join(_canonical(r) + b"\n" for r in revisions)
    prefix = b"".join(_canonical(r) + b"\n" for r in revisions
                      if instant(r["recorded_at"]) <= instant(f["as_of"]))
    receipt = {"receipt_id": "r1", "witness_id": "fixture-witness", "witnessed_at": f["as_of"],
               "receipt_ref": "synthetic-receipt", "log_id": "synthetic-log", "byte_count": len(prefix),
               "prefix_sha256": sha256(prefix)}
    catalog = _canonical({"schema_version": 1, "log_id": "synthetic-log", "receipts": [receipt]})
    cp = seal_catalog_checkpoint({"kind": CHECKPOINT_KIND, "log_id": "synthetic-log",
        "custodian_id": "fixture-custodian", "observed_at": f["as_of"], "catalog_sha256": sha256(catalog),
        "parent_id": None, "evidence_ref": "synthetic-checkpoint"})
    ctx = {"kind": KIND, "log_id": "synthetic-log", "custodian_id": "fixture-custodian",
           "retained_tip_id": cp["checkpoint_id"], "venue": f["venue"], "ticker": f["ticker"],
           "start": f["start"], "end": f["end"], "as_of": f["as_of"], "basis_observed_at": f["as_of"],
           "calendar": {"sha256": sha256(cal), "byte_count": len(cal)},
           "action_coverage": f["action_coverage"], "observation_claims": claims}
    return {"raw": raw, "calendar_bytes": cal, "checkpoint_journal_bytes": _canonical(cp) + b"\n",
            "catalog_versions": {sha256(catalog): catalog}}, ctx, revisions


def run(w, ctx):
    raw = _canonical(ctx)
    return audit_checkpointed_window(**w, context_bytes=raw, expected_context_sha256=sha256(raw))


def evaluate(f):
    w, ctx, _ = wire(f)
    return run(w, ctx)


class MarketWindowTests(unittest.TestCase):
    def test_clean_one_replay_exact_immutable(self):
        w, ctx, rows = wire(fixture()); before = copy.deepcopy((w, ctx))
        from decision_support.market_custody import audit_checkpointed_revision_as_of
        with patch("decision_support.market_window.audit_checkpointed_revision_as_of",
                   wraps=audit_checkpointed_revision_as_of) as call:
            r = run(w, ctx)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(r["raw_close_endpoint_ratio_minus_one"], {"numerator": 1, "denominator": 10})
        self.assertEqual(r["conditional_comparable_close_ratio"], r["raw_close_endpoint_ratio_minus_one"])
        self.assertEqual(r["conditional_adv_shares"], {"numerator": 600, "denominator": 1})
        self.assertTrue(r["complete_declared_window"])
        self.assertEqual(r["declared_session_count"], 3)
        self.assertEqual(r["selected_revision_ids"], {row["session"]: row["revision_id"] for row in rows})
        self.assertEqual((w, ctx), before)
        self.assertEqual(r, run(w, ctx))

    def test_missing_interior_and_calendar_hole(self):
        f = fixture(); del f["observations"][1]
        r = evaluate(f)
        self.assertEqual(r["raw_close_endpoint_ratio_minus_one"], {"numerator": 1, "denominator": 10})
        self.assertEqual(r["blocking_by_date"][SESSIONS[1]]["shared"], ["MISSING_OBSERVATION"])
        self.assertIsNone(r["conditional_adv_shares"])
        self.assertIsNone(r["conditional_comparable_close_ratio"])
        f = fixture(); del f["calendar"][1]
        r = evaluate(f)
        self.assertEqual(r["calendar_missing_dates"], [DAYS[1]])
        self.assertIsNone(r["declared_session_count"])
        self.assertIsNone(r["conditional_adv_shares"])

    def test_all_64_defect_combinations(self):
        for switches in itertools.product((False, True), repeat=6):
            f = fixture(); hole, missing, zero, late, unit, event = switches
            if hole: del f["calendar"][1]
            if zero: f["observations"][0]["volume"] = 0
            if late: f["observations"][-1]["recorded_at"] = "2026-12-02T00:00:00Z"
            if unit: f["observations"][-1]["volume_unit"] = "LOTS"
            if missing: del f["observations"][1]
            if event: f["action_coverage"] = "EVENT_DECLARED"
            with self.subTest(switches=switches):
                r = evaluate(f)
                self.assertEqual(r["conditional_adv_shares"] is not None, not any(switches))
                self.assertEqual(r["conditional_comparable_close_ratio"] is not None, not any(switches))
                self.assertFalse(r["real_case_authorized"])

    def test_phase_units_and_bases_distinct_reasons(self):
        for field, value, group, reason in (
            ("phase", "PROVISIONAL", "shared", "PROVISIONAL_CANDIDATE"),
            ("payload_as_of", None, "shared", "UNKNOWN_PAYLOAD_TIME"),
            ("price_unit", "VND", "price", "PRICE_UNIT_MISMATCH"),
            ("price_basis", "ADJUSTED", "price", "PRICE_BASIS_MISMATCH"),
            ("volume_unit", "LOTS", "volume", "VOLUME_UNIT_MISMATCH"),
            ("volume_scope", "TOTAL", "volume", "VOLUME_SCOPE_MISMATCH"),
            ("volume_basis", "ADJUSTED_SHARES", "volume", "VOLUME_BASIS_MISMATCH"),
        ):
            f = fixture(); f["observations"][1][field] = value
            with self.subTest(field=field):
                r = evaluate(f)
                self.assertIn(reason, r["blocking_by_date"][SESSIONS[1]][group])
                self.assertIsNone(r["conditional_adv_shares"])
                self.assertIsNone(r["conditional_comparable_close_ratio"])
                self.assertIsNotNone(r["raw_close_endpoint_ratio_minus_one"])

    def test_phase_before_close_is_not_final(self):
        f = fixture(); f["observations"][1]["payload_as_of"] = SESSIONS[1] + "T07:00:00Z"
        r = evaluate(f)
        self.assertIn("CONFLICTING_FINAL_CLAIM", r["blocking_by_date"][SESSIONS[1]]["shared"])
        self.assertIsNone(r["conditional_adv_shares"])

    def test_actions_unknown_and_event(self):
        for action in ("UNKNOWN", "EVENT_DECLARED"):
            f = fixture(); f["action_coverage"] = action; r = evaluate(f)
            self.assertTrue(r["complete_declared_window"])
            self.assertIsNotNone(r["raw_close_endpoint_ratio_minus_one"])
            self.assertIsNone(r["conditional_comparable_close_ratio"])
            self.assertIsNone(r["conditional_adv_shares"])

    def test_revision_correction_no_fallback(self):
        f = fixture(); newer = copy.deepcopy(f["observations"][-1])
        newer.update(recorded_at=SESSIONS[-1] + "T10:00:00Z", volume=0)
        f["observations"].append(newer); w, ctx, rows = wire(f); r = run(w, ctx)
        self.assertEqual(r["selected_revision_ids"][SESSIONS[-1]], rows[-1]["revision_id"])
        self.assertIn("ZERO_VOLUME_UNRESOLVED", r["blocking_by_date"][SESSIONS[-1]]["shared"])
        self.assertIsNone(r["raw_close_endpoint_ratio_minus_one"])
        newer.update(volume=900, close=120, omit_claim=True)
        w, ctx, rows = wire(f); r = run(w, ctx)
        self.assertEqual(r["selected_revision_ids"][SESSIONS[-1]], rows[-1]["revision_id"])
        self.assertIn("MISSING_REVISION_CLAIM", r["blocking_by_date"][SESSIONS[-1]]["shared"])
        self.assertIsNone(r["conditional_adv_shares"])

    def test_wrong_revision_claim_and_pre_recording(self):
        w, ctx, _ = wire(fixture()); ctx["observation_claims"][-1]["revision_id"] = "0" * 64
        self.assertIsNone(run(w, ctx)["conditional_adv_shares"])
        w, ctx, _ = wire(fixture()); ctx["observation_claims"][-1]["known_at"] = SESSIONS[-1] + "T08:59:59Z"
        r = run(w, ctx)
        self.assertIn("CLAIM_PRECEDES_REVISION", r["blocking_by_date"][SESSIONS[-1]]["shared"])

    def test_late_claim_or_basis_rejected(self):
        w, ctx, _ = wire(fixture()); ctx["basis_observed_at"] = "2026-12-01T12:00:01Z"
        with self.assertRaises(ValueError): run(w, ctx)
        w, ctx, _ = wire(fixture()); ctx["observation_claims"][-1]["known_at"] = "2026-12-01T12:00:01Z"
        with self.assertRaises(ValueError): run(w, ctx)

    def test_suffix_invariance_and_bad_prefix(self):
        w, ctx, _ = wire(fixture()); expected = run(w, ctx)
        extra = dict(w, raw=w["raw"] + b"not even JSON\xff", checkpoint_journal_bytes=w["checkpoint_journal_bytes"] + b"broken")
        self.assertEqual(run(extra, ctx), expected)
        broken = dict(w, raw=b"x" + w["raw"][1:])
        with self.assertRaises(ValueError): run(broken, ctx)

    def test_checkpoint_before_genesis(self):
        w, ctx, _ = wire(fixture()); ctx["as_of"] = ctx["basis_observed_at"] = "2026-12-01T11:59:59Z"
        r = run(w, ctx)
        self.assertEqual(r["declared_checkpoint_span"]["status"], "CUTOFF_BEFORE_RETAINED_GENESIS")
        self.assertEqual(r["selected_revision_ids"], {})
        self.assertIsNone(r["conditional_adv_shares"])

    def test_pinned_context_calendar_and_tip(self):
        w, ctx, _ = wire(fixture()); blob = _canonical(ctx)
        with self.assertRaises(ValueError): audit_checkpointed_window(**w, context_bytes=blob, expected_context_sha256="0" * 64)
        with self.assertRaises(ValueError): run(dict(w, calendar_bytes=w["calendar_bytes"] + b"\n"), ctx)
        ctx["retained_tip_id"] = "0" * 64
        with self.assertRaises(ValueError): run(w, ctx)

    def test_no_real_provenance_or_flags(self):
        f = fixture(); f["observations"][0]["source_id"] = "REAL_FEED"
        with self.assertRaises(ValueError): evaluate(f)
        w, ctx, _ = wire(fixture()); ctx["real_case_authorized"] = True
        with self.assertRaises(ValueError): run(w, ctx)
        w, ctx, _ = wire(fixture()); ctx["ticker"] = "FPT"
        with self.assertRaises(ValueError): run(w, ctx)
        r = evaluate(fixture())
        self.assertFalse(r["real_case_authorized"])
        self.assertEqual(r["temporal_evidence"], "UNKNOWN")
        self.assertEqual(r["declared_checkpoint_span"]["coverage_evidence"], "UNKNOWN")
        self.assertEqual(r["checkpoint_time_evidence"], "UNKNOWN")
        self.assertEqual(r["custodian_verification"], "NOT_PERFORMED")
        self.assertEqual(r["genesis_late_claim_assessment"], "NO_PRIOR_CHECKPOINT")
        self.assertEqual(r["selected_receipt_first_checkpoint"], r["selected_checkpoint_id"])
        for key in ("trade_price", "traded_volume", "realized_return", "pit_decision"):
            self.assertEqual(r["uses"][key], "BLOCKED")
        for key in ("total_return", "actual_turnover", "realized_return"):
            self.assertIsNone(r[key])

    def test_single_session_and_closed_day_endpoint(self):
        f = fixture(); f.update(end=DAYS[0], calendar=f["calendar"][:1], observations=f["observations"][:1])
        r = evaluate(f)
        self.assertIsNone(r["conditional_comparable_close_ratio"])
        self.assertEqual(r["conditional_adv_shares"], {"numerator": 300, "denominator": 1})
        f = fixture(); f.update(end=DAYS[2], calendar=f["calendar"][:3], observations=f["observations"][:1])
        r = evaluate(f)
        self.assertIsNone(r["raw_close_endpoint_ratio_minus_one"])
        self.assertEqual(r["conditional_adv_shares"], {"numerator": 300, "denominator": 1})

    def test_future_closed_day_and_unexpected_row(self):
        f = fixture(); f["end"] = "2026-12-02"; f["calendar"].append({"session": f["end"], "is_session": False, "session_end_at": None})
        r = evaluate(f)
        self.assertIn("DATE_AFTER_CUTOFF", r["blocking_by_date"][f["end"]]["shared"])
        self.assertIsNone(r["conditional_adv_shares"])
        f = fixture(); row = dict(f["observations"][0], session=DAYS[1], recorded_at=DAYS[1]+"T09:00:00Z")
        f["observations"].append(row); r = evaluate(f)
        self.assertIn("ROW_ON_DECLARED_CLOSED_DATE", r["blocking_by_date"][DAYS[1]]["shared"])
        self.assertIsNone(r["conditional_adv_shares"])

    def test_wrong_venue_and_session_end(self):
        f = fixture(); f["observations"][1]["venue"] = "HNX"
        self.assertIsNone(evaluate(f)["conditional_adv_shares"])
        f = fixture(); f["observations"][1]["session_end_at"] = SESSIONS[1] + "T07:59:00Z"
        r = evaluate(f)
        self.assertIn("SESSION_END_MISMATCH", r["blocking_by_date"][SESSIONS[1]]["shared"])
        self.assertIsNone(r["conditional_adv_shares"])

    def test_duplicate_claim_and_bad_json(self):
        w, ctx, _ = wire(fixture()); ctx["observation_claims"].append(ctx["observation_claims"][0])
        with self.assertRaises(ValueError): run(w, ctx)
        raw = b'{"kind":1,"kind":2}'
        with self.assertRaises(ValueError): audit_checkpointed_window(**w, context_bytes=raw, expected_context_sha256=sha256(raw))

    def test_consumer_requires_custody_report_schema_2(self):
        w, ctx, _ = wire(fixture())
        from decision_support.market_custody import audit_checkpointed_revision_as_of
        actual = audit_checkpointed_revision_as_of(
            w["raw"], log_id=ctx["log_id"], custodian_id=ctx["custodian_id"],
            checkpoint_journal_bytes=w["checkpoint_journal_bytes"],
            retained_tip_id=ctx["retained_tip_id"], catalog_versions=w["catalog_versions"],
            venue=ctx["venue"], ticker=ctx["ticker"], session=ctx["start"], as_of=ctx["as_of"])
        for version in (None, 1, 3, "2", 2.0, True):
            with self.subTest(version=version):
                altered = dict(actual, schema_version=version)
                if version is None:
                    del altered["schema_version"]
                with patch("decision_support.market_window.audit_checkpointed_revision_as_of",
                           return_value=altered), self.assertRaisesRegex(ValueError, "Unsupported custody report schema"):
                    run(w, ctx)

    def test_future_checkpoint_does_not_change_historical_rows(self):
        w, ctx, _ = wire(fixture()); first = run(w, ctx)
        catalog = next(iter(w["catalog_versions"].values()))
        cp2 = seal_catalog_checkpoint({"kind": CHECKPOINT_KIND, "log_id": ctx["log_id"],
            "custodian_id": ctx["custodian_id"], "observed_at": "2026-12-02T12:00:00Z",
            "catalog_sha256": sha256(b"future missing catalog"), "parent_id": ctx["retained_tip_id"],
            "evidence_ref": "future-fixture"})
        w["checkpoint_journal_bytes"] += _canonical(cp2) + b"\n"
        ctx["retained_tip_id"] = cp2["checkpoint_id"]
        later = run(w, ctx)
        for field in ("selected_revision_ids", "selected_receipt", "selected_checkpoint_id",
                      "raw_close_endpoint_ratio_minus_one", "conditional_comparable_close_ratio",
                      "conditional_adv_shares", "blocking_by_date", "complete_declared_window", "uses"):
            self.assertEqual(later[field], first[field])
        self.assertEqual(later["declared_checkpoint_span"]["coverage_evidence"], "UNKNOWN")
        self.assertNotEqual(later["declared_checkpoint_span"], first["declared_checkpoint_span"])
        self.assertGreater(instant(later["declared_checkpoint_span"]["retained_tip_observed_at"]),
                           instant(later["as_of"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
