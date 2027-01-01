"""G3b · Q12 · Chọn đúng một kết quả cho một quyết định Q07 và lập đúng một thông điệp gửi Q13.

Hợp đồng: docs/hop_dong_gd1/G3b/QUY_PHAM_Q12_B3.md, khóa tại #148/8223403486 kèm các cách đọc M1–M5. Số mục
(A.1, §3.1, V3) trong tệp này là của hợp đồng ấy.

* Không đổi tài sản. `plan` là hàm thuần: cùng đầu vào cho cùng đầu ra, không đọc đồng hồ, mạng, kho giá, tệp.
* `submit` đọc Q13 chỉ qua `state`, `decision`, `answer`, rồi chuyển nguyên thông điệp của `plan` tới `apply`.
* Ba cửa theo đúng thứ tự: kiểu, ảnh Q13, giá trị. Dừng ở cửa đầu tiên không đạt, không hỏi, không gửi.
* Tiền và giá so bằng Fraction. Giá giới hạn giữ nguyên từng ký tự.
"""

from decision_support.state_paper import _is_count, _is_id, _is_lots, _is_number, _is_price, _is_time, _number

INPUT_INVALID, STATE_UNAVAILABLE = "Q07_INPUT_INVALID", "STATE_UNAVAILABLE"
_SLOTS = ("deliverable_by", "buy_bound")
NO_ANSWER = dict.fromkeys(_SLOTS)  # chỉ cho người gọi dùng: ai cũng sửa được nó, nên mã ở đây không dựa vào nó

_DECISION_KEYS = frozenset((
    "decision_id", "price_ref", "intent_expires_at", "buy", "cap", "by", "authorized_reduce_qty",
    "limit_price", "info"))
_POINTS, _PERMITS = ("budget_points", "work_points", "delay_points"), ("allow_research", "allow_wait")


class PlanPaperError(ValueError):
    """Người gọi vi phạm tiền điều kiện: quyết định chưa đăng ký hoặc chưa tới giờ, vị trí ngoài lịch."""


class ReadLinkError(Exception):
    """M4: câu trả lời của Q13 sai khuôn, hoặc thuộc nhánh, ảnh, quyết định hay lượng khác. Lớp riêng để G4 nhận ra
    và dừng chu kỳ. Q13 không trả lời thì không phải lỗi này."""


def _require(condition, message):
    if not condition:
        raise PlanPaperError(message)


# --- Ba cửa của A.1 ---------------------------------------------------------------------------

def _well_typed(d, at):
    """Cửa một: kiểu JSON của mọi trường, kể cả trường nhánh sau không dùng. M3: đúng tập khóa."""
    if type(d) is not dict or d.keys() - {"voluntary_sell_qty"} != _DECISION_KEYS:
        return False
    info = d["info"]
    return (type(at) is str
            and all(type(d[k]) is str for k in ("decision_id", "price_ref", "intent_expires_at"))
            and all(d.get(k) is None or type(d[k]) is int
                    for k in ("buy", "cap", "authorized_reduce_qty", "voluntary_sell_qty"))
            and all(d[k] is None or type(d[k]) is str for k in ("by", "limit_price"))
            and type(info) is dict and info.keys() == {*_POINTS, *_PERMITS}
            and all(type(info[k]) is bool for k in _PERMITS) and all(type(info[k]) is int for k in _POINTS))


def _valid(d, state, position, at):
    """Cửa ba: mẫu chữ, lịch, ảnh giá, dấu, lô, cận, liên kết và loại trừ."""
    slot, lot, held = state["decision_schedule"][position], state["lot_shares"], state["balances"]["Q"]
    market = state["markets"].get(d["price_ref"])
    buy, cap, by, need, own = _rights(d)
    # M4: mã rỗng không lập được thông điệp đúng, kể cả khi `markets` có khóa rỗng.
    if not (_is_id(d["decision_id"]) and _is_id(d["price_ref"]) and _is_time(at) and at == slot["at"]
            and _is_time(d["intent_expires_at"]) and d["intent_expires_at"] == slot["intent_expires_at"]):
        return False
    if market is None or market["cutoff"] > at:  # M2: ảnh chưa công bố lúc quyết định thì không được trỏ tới
        return False
    if not all(_is_count(d["info"][k]) for k in _POINTS):
        return False
    if cap is None:
        if need is not None or by is not None:
            return False
    elif not (cap >= 0 and _is_time(by) and buy is None and need == _lots_up(max(0, held - cap), lot)):
        return False
    if buy is not None and not _is_lots(buy, lot):
        return False
    if own is not None and not (_is_lots(own, lot) and own <= held and buy is None and cap is None):
        return False
    # M1: giá giới hạn không dùng tới thì chỉ kiểm kiểu ở cửa một.
    return not (buy is not None or need or own is not None) or _is_price(d["limit_price"])


def _refusal(d, state, position, at):
    """Mã lỗi của cửa đầu tiên không đạt, hoặc None."""
    if not _well_typed(d, at):
        return INPUT_INVALID
    if state is None:
        return STATE_UNAVAILABLE
    return None if _valid(d, state, position, at) else INPUT_INVALID


def _rights(d):
    return (*(d[k] for k in ("buy", "cap", "by", "authorized_reduce_qty")), d.get("voluntary_sell_qty"))


def _lots_up(shares, lot):
    return -(-shares // lot) * lot


def _question(d):
    """Câu duy nhất Q12 cần hỏi Q13 cho một quyết định đã qua ba cửa. Bán tự nguyện thì không hỏi (V3)."""
    buy, _, _, need, _ = _rights(d)
    return "deliverable_by" if need else "buy_bound" if buy is not None else None


# --- Chọn kết quả -----------------------------------------------------------------------------

def _window_open(state, start, *limits):
    """Có một giây nằm trong một cửa khớp, từ `start`, sau mốc đã chứng nhận và không quá mọi hạn."""
    for opens, closes in state["match_windows"]:
        last = min(closes, *limits)
        if max(opens, start) <= last and last > state["feed_complete_through"]:
            return True
    return False


def _arriving(state, by):
    """B(x): khoản mua đang chờ có hạn giao không muộn hơn x. Hạn chưa biết thì không cộng."""
    return sum(f["qty"] for f in state["pending_buys"] if f["due_at"] is not None and f["due_at"] <= by)


def _reduce(d, state, position, answer):
    """§3.1. Trả (outcome, reason, qty, min_excess_qty)."""
    _, cap, by, need, _ = _rights(d)
    sellable, lot = state["balances"]["S"], state["lot_shares"]
    short = (sellable + _arriving(state, by) < need) if answer is None else answer["status"] == "SHORT"
    enough = sellable >= need if answer is None else answer["status"] == "ENOUGH"

    # Mỗi giờ quyết định còn kịp hạn: lượng có được và còn cửa hay không. Phần tử đầu là quyết định đang làm.
    current, *later = state["decision_schedule"][position:]
    options = [(sellable, _window_open(state, current["at"], current["intent_expires_at"], by))]
    options += [(sellable + _arriving(state, slot["at"]), _window_open(state, slot["at"], slot["intent_expires_at"], by))
                for slot in later if slot["at"] <= by]
    best = max((min(need, have // lot * lot) for have, is_open in options if is_open), default=0)
    left = max(0, state["balances"]["Q"] - cap - best)

    able = [is_open for have, is_open in options if have >= need]
    if any(able):
        if answer is None:
            return "UNKNOWN", "SOURCE_ANSWER_MISSING", 0, None
        if options[0][0] >= need and options[0][1]:
            return "REDUCE", "INDEPENDENT_RISK_REDUCTION", need, left
        return "UNKNOWN", "WINDOW_AT_LATER_DECISION_ONLY" if enough else "DELIVERY_UNCLEAR_BY_DEADLINE", 0, left
    if short:
        return "NO_POLICY", "REDUCTION_INFEASIBLE_BY_DEADLINE", 0, left
    if able:
        return "NO_POLICY", "REDUCTION_WINDOW_CLOSED", 0, left
    return "NO_POLICY", "NO_DECISION_BETWEEN_DELIVERY_AND_DEADLINE", 0, left


def _without_trade(info):
    """Phần không mua của §3.2: nghiên cứu, rồi chờ, rồi hết phương án."""
    if info["allow_research"] and info["budget_points"] >= info["work_points"] + info["delay_points"]:
        return "RESEARCH"
    return "WAIT" if info["allow_wait"] and info["budget_points"] >= info["delay_points"] else "NO_POLICY"


def _sell_by_choice(d, state, at):
    """V3."""
    own = d["voluntary_sell_qty"]
    if state["balances"]["S"] < own:
        return _without_trade(d["info"]), "VOLUNTARY_SHARES_SHORT", 0, 0
    if not _window_open(state, at, d["intent_expires_at"]):
        return _without_trade(d["info"]), "VOLUNTARY_WINDOW_CLOSED", 0, 0
    return "REDUCE", "VOLUNTARY_VALUE_EXIT", own, 0


def _buy_or_not(d, state, answer):
    """§3.2. Mua chỉ so tiền chi được với cận chi gồm phí, không xét cửa khớp."""
    buy = d["buy"]
    if buy is not None:
        if answer is None:
            return "UNKNOWN", "SOURCE_ANSWER_MISSING", 0, 0
        if _number(answer["buy_bound"]) <= _number(state["balances"]["cash_available"]):
            return "BUY", "BUY_WITHIN_CASH_BOUND", buy, 0
    outcome = _without_trade(d["info"])
    waiting = "WAIT_FOR_SCHEDULED_EVIDENCE" if buy is None else "CASH_BELOW_BOUND_WAIT_AUTHORIZED"
    return outcome, {"RESEARCH": "VERIFY_JOINT_EVIDENCE_WITHIN_BUDGET", "WAIT": waiting,
                     "NO_POLICY": "NO_ELIGIBLE_ACTION"}[outcome], 0, 0


# --- Điểm vào ---------------------------------------------------------------------------------

def plan(state, decision, position, at, answers):
    """Trả `{"reads", "message"}`; khi một cửa không đạt thì thêm `"error"` và `message` là None.

    `state` là `StatePaper.state()`, None khi không có ảnh đã xác nhận. `position` là vị trí trong
    `decision_schedule` của giờ đã đăng ký. `answers` là hai ô của `StatePaper.answer()`, ô null nghĩa là Q13
    không trả lời. `decision` là bản `StatePaper.decision()` trả ra, không phải bản người gọi tự giữ.

    Hàm này không có sổ nên chỉ kiểm được câu trả lời theo ảnh và quyết định. Ảnh không ghi mức phí, vì vậy cận chi
    `buy_bound` chỉ được kiểm là không nhỏ hơn lượng nhân giá giới hạn. Muốn cận được đối chiếu với sổ thì gọi `submit`.
    """
    _require(state is None or (type(position) is int and 0 <= position < len(state["decision_schedule"])),
             "Vị trí ngoài lịch quyết định")
    error = _refusal(decision, state, position, at)
    if error is not None:
        return {"reads": dict.fromkeys(_SLOTS), "message": None, "error": error}

    asked = _question(decision)
    answer = _read_answer(asked, answers, state, decision)
    if asked == "deliverable_by":
        outcome, reason, qty, left = _reduce(decision, state, position, answer)
    elif decision.get("voluntary_sell_qty") is not None:
        outcome, reason, qty, left = _sell_by_choice(decision, state, at)
    else:
        outcome, reason, qty, left = _buy_or_not(decision, state, answer)

    _, cap, by, need, _ = _rights(decision)
    name, trades = decision["decision_id"], outcome in ("BUY", "REDUCE")
    message = {
        "history_id": state["history_id"], "branch_id": state["branch_id"], "state_ref": state["head"],
        "decision_id": name, "intent_id": "I/" + name, "plan_id": "P/" + name, "rule_id": state["rule_id"],
        "price_ref": decision["price_ref"], "cutoff": state["markets"][decision["price_ref"]]["cutoff"],
        "expires_at": decision["intent_expires_at"], "action": outcome if trades else "NO_ORDER",
        "outcome": outcome, "reason": reason, "qty": qty,
        "limit_price": decision["limit_price"] if trades else None, "required_qty": need or 0, "reduce_by": by,
        "excess_qty": 0 if cap is None else max(0, state["balances"]["Q"] - cap), "min_excess_qty": left,
        "warning": "REDUCTION_OUTSTANDING" if need else None,
        "actual_executable_quantity": 0, "execution_available": False}
    return {"reads": {k: answer if k == asked else None for k in _SLOTS}, "message": message}


def _same(x, y):
    """Bằng nhau cả kiểu của từng giá trị: 100 khác 100.0, 1 khác true."""
    if type(x) is not type(y):
        return False
    return x == y if type(x) is not dict else x.keys() == y.keys() and all(_same(x[k], y[k]) for k in y)


def _blank_except(answers, asked):
    """Đúng khuôn hai ô của `reads`, ô nào khác `asked` cũng null. `asked` là None thì nghĩa là Q13 không trả lời."""
    return (type(answers) is dict and answers.keys() == {*_SLOTS}
            and all(answers[k] is None for k in _SLOTS if k != asked))


def _read_answer(asked, answers, state, decision):
    """Bản sao câu trả lời, None khi không hỏi hoặc Q13 không trả lời.

    Đúng khuôn `reads`, ô không hỏi phải null: ô ấy có gì thì câu trả lời là của việc khác, không phải bị thiếu.
    Ô được hỏi phải đúng nhánh, ảnh, quyết định, lượng, và khớp những gì tính được từ ảnh: hai ảnh khác nhau vẫn có
    thể cùng `head`, nên nhãn đúng chưa đủ. Cận chi thì ảnh không có mức phí, chỉ biết nó không nhỏ hơn lượng nhân
    giá giới hạn; phần còn lại `submit` đối chiếu với sổ.
    """
    if not _blank_except(answers, asked):
        raise ReadLinkError("Câu trả lời của Q13 sai khuôn hoặc trả lời câu không hỏi")
    if asked is None or answers[asked] is None:
        return None
    answer = answers[asked]
    want = {"history_id": state["history_id"], "branch_id": state["branch_id"], "state_ref": state["head"],
            "decision_id": decision["decision_id"]}
    if asked == "deliverable_by":
        need, by, ready = decision["authorized_reduce_qty"], decision["by"], state["balances"]["S"]
        due = _arriving(state, by)
        want.update(qty=need, by=by, S=ready, due_by_qty=due, source_shortfall_qty=max(0, need - ready - due),
                    status="ENOUGH" if ready >= need else "SHORT" if ready + due < need else "UNCLEAR")
    else:
        before_fee = decision["buy"] * _number(decision["limit_price"])
        if not (type(answer) is dict and _is_number(answer.get("buy_bound"))
                and _number(answer["buy_bound"]) >= before_fee):
            raise ReadLinkError("Cận chi của Q13 sai khuôn hoặc nhỏ hơn tiền mua chưa có phí")
        want.update(qty=decision["buy"], limit_price=decision["limit_price"], buy_bound=answer["buy_bound"])
    if not _same(answer, want):
        raise ReadLinkError("Câu trả lời của Q13 sai khuôn, không thuộc quyết định này hoặc không khớp ảnh")
    return dict(answer)


def submit(paper, decision_id, event_id, at, answers=None):
    """Lập kế hoạch từ sổ Q13 rồi gửi đúng thông điệp ấy, đúng một lần. Lỗi thì không hỏi, không gửi.

    `answers` là None thì hỏi Q13 khi cần. Đưa `NO_ANSWER` khi Q13 không trả lời được. Đưa câu trả lời lấy từ trước
    thì nó phải bằng đúng câu sổ này trả lúc `at`, khác một giá trị cũng là `ReadLinkError`. Kết quả là của `plan`
    kèm `receipt`, None khi không gửi.
    """
    found = paper.decision(decision_id)
    # M5: trước giờ đã đăng ký thì coi như chưa có, để mở trọn danh sách và đăng ký dần cho cùng kết quả.
    _require(found is not None and not (_is_time(at) and at < found["at"]), "Quyết định chưa đăng ký")
    decision = found["decision"]
    state = paper.state() if _well_typed(decision, at) else None  # sai kiểu thì dừng ở cửa một, chưa đòi ảnh
    position = None
    if state is not None:
        position = [slot["at"] for slot in state["decision_schedule"]].index(found["at"])
    asked = _question(decision) if _refusal(decision, state, position, at) is None else None
    if answers is None:
        answers = dict.fromkeys(_SLOTS) if asked is None else paper.answer(decision_id, at)
    elif asked is not None and not _blank_except(answers, None) and not _same(answers, paper.answer(decision_id, at)):
        raise ReadLinkError("Câu trả lời đưa vào khác câu sổ này trả")
    made = plan(state, decision, position, at, answers)
    receipt = None if made["message"] is None else paper.apply("MESSAGE", event_id, at, {"message": made["message"]})
    return {**made, "receipt": receipt}
