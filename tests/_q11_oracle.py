"""Oracle công khai Q11 (SYNTHETIC ONLY, TEST_FIXTURE_ONLY). Viết TRƯỚC mã thực thi, khóa cùng hợp đồng.

Không import module `decision_support.q11_*` (không import implementation). `Fraction` thuần theo hợp đồng
#148/7372860730 và quyết định khóa #148/7373833730. Oracle KHÔNG phải scanner: coverage, hàng thiếu và thứ tự canonical do
test tính theo universe đăng ký. Cùng ghế tác giả nên là kiểm tính toán/hồi quy, không phải holdout.
"""
from fractions import Fraction as F
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _q08q10_oracle as O08                                      # noqa: E402  (oracle Q08–Q10 công khai, không import mã)

COST = F(2, 100)                                                  # chi phí khứ hồi tỷ lệ của fixture scanner
PRICE = F(100)
SCENARIOS = ("S_BASE", "S_LOW", "S_HIGH")                         # S_BASE là kịch bản baseline một-kịch-bản
UNIVERSE = ("SYNTH_SCAN_A", "SYNTH_SCAN_B", "SYNTH_SCAN_C", "SYNTH_SCAN_D")


def gap(v, p=PRICE):
    return F(v) / F(p) - 1


def score(values, cost=COST, p=PRICE):
    """min_s gap_s - c; None nếu có kịch bản không phải số."""
    if any(not isinstance(v, (int, F)) for v in values):
        return None
    return min(gap(v, p) for v in values) - cost


def baseline_score(values, cost=COST, p=PRICE, base_index=0):
    v = values[base_index]
    return None if not isinstance(v, (int, F)) else gap(v, p) - cost


def status_from_score(s):
    return None if s is None else ("RESEARCH_PRIORITY" if s > 0 else "NO_ROBUST_GAP")


# A/B/C/D công khai (#148/7372860730); C: ADV sai cửa sổ / late claim ⇒ BLOCKED; D: một kịch bản UNKNOWN ⇒ NEEDS_REVIEW
PUBLIC = {
    "SYNTH_SCAN_A": {"values": (F(120), F(110), F(130)), "status": "RESEARCH_PRIORITY", "score": F(8, 100),
                     "baseline_score": F(18, 100), "rank": 1},
    "SYNTH_SCAN_B": {"values": (F(125), F(90), F(140)), "status": "NO_ROBUST_GAP", "score": F(-12, 100),
                     "baseline_score": F(23, 100), "rank": None},
    "SYNTH_SCAN_C": {"values": (F(150), F(160), F(170)), "status": "BLOCKED", "score": None, "baseline_score": None,
                     "rank": None, "reason": "ADV_WINDOW_INVALID"},
    "SYNTH_SCAN_D": {"values": (F(140), "UNKNOWN", F(160)), "status": "NEEDS_REVIEW", "score": None,
                     "baseline_score": None, "rank": None, "raw_diagnostic_gap_min": None},
}
assert score(PUBLIC["SYNTH_SCAN_A"]["values"]) == F(8, 100)
assert score(PUBLIC["SYNTH_SCAN_B"]["values"]) == F(-12, 100)
assert baseline_score(PUBLIC["SYNTH_SCAN_B"]["values"]) == F(23, 100)
assert score(PUBLIC["SYNTH_SCAN_D"]["values"]) is None

# Biến thể: A với chi phí 10/100 ⇒ điểm 0 ⇒ NO_ROBUST_GAP (không ưu tiên)
assert score(PUBLIC["SYNTH_SCAN_A"]["values"], cost=F(10, 100)) == 0
# Hòa kỹ thuật: D' = A ⇒ cùng điểm 8/100, thứ tự theo issuer_id, cờ tie
TIE_VALUES = PUBLIC["SYNTH_SCAN_A"]["values"]
# Baseline-đủ-tốt nhiều issuer: ba issuer eligible, baseline và min-gap cùng thứ tự ⇒ NO_ADDITIONAL_VALUE cho phần bổ sung
GOOD_BASELINE = {"SYNTH_SCAN_A": (F(120), F(118), F(122)), "SYNTH_SCAN_B": (F(110), F(109), F(111)),
                 "SYNTH_SCAN_D": (F(130), F(128), F(132))}
assert [k for k, _ in sorted(GOOD_BASELINE.items(), key=lambda kv: -score(kv[1]))] == \
       [k for k, _ in sorted(GOOD_BASELINE.items(), key=lambda kv: -baseline_score(kv[1]))] == \
       ["SYNTH_SCAN_D", "SYNTH_SCAN_A", "SYNTH_SCAN_B"]
# Thứ tự khác nhau giữa min-gap và baseline (không phải bằng chứng ưu thế, chỉ là khác biệt phương pháp)
DIFF_ORDER = {"SYNTH_SCAN_A": (F(130), F(104), F(135)), "SYNTH_SCAN_B": (F(115), F(112), F(118))}
assert score(DIFF_ORDER["SYNTH_SCAN_A"]) == F(2, 100) and score(DIFF_ORDER["SYNTH_SCAN_B"]) == F(10, 100)
assert baseline_score(DIFF_ORDER["SYNTH_SCAN_A"]) > baseline_score(DIFF_ORDER["SYNTH_SCAN_B"])


# ----------------------------------------------------------------------------- E2E SYNTH_STEEL (từ oracle Q08–Q10 công khai)
E2E_COST = F(2, 100)
E2E_PRICES = (F(12800), F(11000), F(10000))


def e2e_value_per_share(sid):
    ev = O08.ev_two_stage(O08.nopat_next(sid), O08.G_FWD)[0]
    return (ev - O08.net_debt()) * 1000 / O08.diluted_shares()


def e2e_scores(p):
    vals = [e2e_value_per_share(s) for s in O08.SCENARIOS]
    return {"min_gap_minus_cost": min(gap(v, p) for v in vals) - E2E_COST,
            "baseline": gap(vals[0], p) - E2E_COST,
            "gaps": {s: gap(v, p) for s, v in zip(O08.SCENARIOS, vals)}}


assert e2e_scores(F(12800))["min_gap_minus_cost"] == F(-719852659, 6286579200)
assert e2e_scores(F(11000))["min_gap_minus_cost"] == F(36375709, 1080505800)
assert e2e_scores(F(10000))["min_gap_minus_cost"] == F(27313613, 196455600)
# Trạng thái khóa (#148/7373833730): 12800 NO_ROBUST_GAP; 11000 RESEARCH_PRIORITY; 10000 NEEDS_REVIEW (2 NO_ROOT_PROVEN),
# +13,9032% chỉ raw diagnostic, score/rank/baseline_score null.
E2E_EXPECT = {F(12800): "NO_ROBUST_GAP", F(11000): "RESEARCH_PRIORITY", F(10000): "NEEDS_REVIEW"}


# ----------------------------------------------------------------------------- tranh tiên (chính sách cố định, không nhìn trước)
def net_return(fill, exit_price, fee_round_trip):
    """Lợi suất ròng giả lập của một cổ phiếu mua ở `fill`, bán ở `exit_price`, phí khứ hồi tuyệt đối trên cổ phiếu."""
    if fill is None or exit_price is None:
        return None
    return (F(exit_price) - F(fill) - F(fee_round_trip)) / F(fill)


def first_mover(early_fill, late_fill, exit_price, fee):
    e, l = net_return(early_fill, exit_price, fee), net_return(late_fill, exit_price, fee)
    return {"early": e, "late_forced": l, "no_trade": F(0),
            "delta_early_vs_late": None if e is None or l is None else e - l,
            "delta_early_vs_no_trade": None if e is None else e}


W = {
    "W1_early_advantage": dict(early_fill=F(100), late_fill=F(112), exit_price=F(110), fee=F(2)),
    "W2_instant_absorption": dict(early_fill=F(112), late_fill=F(112), exit_price=F(110), fee=F(2)),
    "W3_missing_fill": dict(early_fill=None, late_fill=F(112), exit_price=F(110), fee=F(2)),
    "W4_false_alarm": dict(early_fill=F(100), late_fill=F(97), exit_price=F(95), fee=F(2)),
}
_w1 = first_mover(**W["W1_early_advantage"])
assert (_w1["early"], _w1["late_forced"], _w1["delta_early_vs_late"], _w1["delta_early_vs_no_trade"]) == \
       (F(8, 100), F(-1, 28), F(81, 700), F(2, 25))
_w2 = first_mover(**W["W2_instant_absorption"])
assert _w2["delta_early_vs_late"] == 0 and _w2["early"] < 0
assert first_mover(**W["W3_missing_fill"])["early"] is None
_w4 = first_mover(**W["W4_false_alarm"])
assert (_w4["early"], _w4["late_forced"], _w4["delta_early_vs_late"]) == (F(-7, 100), F(-4, 97), F(-279, 9700))

# Dải tham số khóa trước (phí × hấp thụ early-fill); exit 110, late 112; gồm ca lợi thế 0 và âm
SWEEP_FEES = (F(0), F(2), F(5))
SWEEP_EARLY_FILLS = (F(100), F(106), F(112), F(115))


def sweep():
    out = {}
    for fee in SWEEP_FEES:
        for ef in SWEEP_EARLY_FILLS:
            out[(fee, ef)] = first_mover(ef, F(112), F(110), fee)["delta_early_vs_late"]
    return out


_sw = sweep()
assert _sw[(F(2), F(112))] == 0 and _sw[(F(2), F(115))] < 0 and _sw[(F(2), F(100))] == F(81, 700)
