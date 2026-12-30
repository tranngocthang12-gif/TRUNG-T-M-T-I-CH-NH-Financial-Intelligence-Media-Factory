"""G3b · Q12 · Bộ kiểm của decision_support/plan_paper.py theo hợp đồng docs/hop_dong_gd1/G3b.

* Dấu SHA-256 của tệp hợp đồng được so trước, sai thì không nạp ca nào.
* 309 ca đi từ opening, qua `submit` với StatePaper thật: so đủ khóa, kiểu và giá trị của mọi bước, thông điệp Q13
  thực nhận, số lần hỏi, số lần gửi, và byte sổ khi Q12 báo lỗi. Mọi bước PLAN của bộ G3a cũng chạy lại ở đây.
* 24 ảnh D1 không đi được từ opening. Chúng được đặt vào sổ trong bộ nhớ để `state` và `answer` thật đọc, rồi
  đưa qua `plan`. Không gửi, không tạo biên nhận.
* 194 bản sai của hợp đồng: mỗi bản là một lần thay chữ trong plan_paper.py, hoặc state_paper.py khi quy tắc nằm ở
  phép đọc của Q13, chạy đúng ca mà hợp đồng đòi phải bắt, không muộn hơn bước đã khai.
"""

import ast
from copy import deepcopy
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import types
import unittest

from decision_support import plan_paper, state_paper
from tests.test_state_paper import Mismatch, cases as g3a_cases, check, same

CONTRACT = Path(__file__).resolve().parents[1] / "docs" / "hop_dong_gd1" / "G3b"
SOURCES = [Path(m.__file__).read_text(encoding="utf-8") for m in (plan_paper, state_paper)]
KEEP = ("history_id", "branch_id", "decision_schedule", "markets")
D0, D1 = "2031-01-07T09:05:00+07:00", "2031-01-08T09:05:00+07:00"


@lru_cache(None)
def contract():
    """Byte gốc của từng tệp hợp đồng, sau khi đã khớp dấu."""
    files = {}
    for line in (CONTRACT / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        want, name = line.split()
        path = CONTRACT / name
        data = path.read_bytes() if path.exists() else gzip.decompress(Path(str(path) + ".gz").read_bytes())
        if sha256(data).hexdigest() != want:
            raise AssertionError("Sai dấu tệp hợp đồng " + name)
        files[name] = data
    return files


@lru_cache(None)
def load(name):
    return json.loads(contract()[f"TTC_G3b_{name}_GPT1_B3.json"])


@lru_cache(None)
def cases():
    """case_id -> (rules, ca) của 309 ca G3b."""
    found = {c["case_id"]: (load("CA")["rules"], c) for c in load("CA")["cases"]}
    assert len(found) == len(load("CA")["cases"]) and not found.keys() & g3a_cases().keys()
    return found


@lru_cache(None)
def images():
    return {c["case_id"]: c for c in load("ANH_D1")["cases"]}


def find(case_id):
    return cases()[case_id] if case_id in cases() else g3a_cases()[case_id][1:]


# --- Chạy một ca --------------------------------------------------------------------------------

class Desk:
    """Đứng giữa Q12 và StatePaper thật, chỉ để đếm và để làm mất ảnh hoặc câu trả lời. Không tự trả đáp số."""

    def __init__(self, paper):
        self.paper, self.seen, self.sent = paper, [], []
        self.asked, self.looked, self.no_state, self.no_answer = 0, 0, False, False

    def state(self):
        self.looked += 1
        return None if self.no_state else self.paper.state()

    def decision(self, decision_id):
        return self.paper.decision(decision_id)

    def answer(self, decision_id, at):
        self.asked += 1
        answer = self.paper.answer(decision_id, at)
        return dict.fromkeys(answer) if self.no_answer else answer

    def apply(self, kind, event_id, at, payload):
        self.sent.append(deepcopy([kind, event_id, at, payload]))
        return self.paper.apply(kind, event_id, at, payload)


def run_case(pp, sp, rules, case, lost_on_the_way=False):
    """Chạy trọn một ca. `lost_on_the_way`: câu trả lời mất trên đường gọi thật, thay vì báo trước bằng tham số."""
    step = 0
    try:
        paper = sp.StatePaper.open(case["opening"], rules, case["q07_decisions"])
        desk = Desk(paper)
        for step, item in enumerate(case["steps"], 1):
            kind, event_id, at, given, want = (item[k] for k in ("kind", "event_id", "at", "input", "expected"))
            before = paper.dump()
            desk.seen.append(paper.state())
            if kind != "PLAN":
                receipt = None if kind == "READ_ONLY" else paper.apply(kind, event_id, at, given)
                check(step, "receipt", receipt, want["receipt"])
                check(step, "after", paper.snapshot(at), want["after"])
                continue
            missing = given.get("q13_answer") == "MISSING"
            asked, looked, sent = desk.asked, desk.looked, len(desk.sent)
            desk.no_state, desk.no_answer = given.get("state") == "UNAVAILABLE", missing and lost_on_the_way
            got = pp.submit(desk, given["decision_id"], event_id, at,
                            pp.NO_ANSWER if missing and not lost_on_the_way else None)
            for field in ("reads", "message", "error", "receipt"):
                check(step, field, got.get(field), want.get(field))
            # A.1: sai kiểu thì chưa đòi ảnh. Thiếu ảnh mà vẫn ra Q07_INPUT_INVALID là sai kiểu, như nhóm Z.
            if want.get("error") != "Q07_INPUT_INVALID" or desk.no_state:
                check(step, "lần đọc ảnh", desk.looked - looked, int(want.get("error") != "Q07_INPUT_INVALID"))
            check(step, "tập khóa", sorted([*got, "after"]), sorted(want))
            check(step, "after", paper.snapshot(at), want["after"])
            message = want["message"]
            check(step, "lần gửi", desk.sent[sent:],
                  [] if message is None else [["MESSAGE", event_id, at, {"message": message}]])
            decision = next(d for d in case["q07_decisions"] if same(d["decision_id"], given["decision_id"]))
            needed = message is not None and bool(decision["authorized_reduce_qty"] or decision["buy"] is not None)
            check(step, "lần hỏi", desk.asked - asked, int(needed and not (missing and not lost_on_the_way)))
            if message is None:
                check(step, "sổ khi Q12 báo lỗi", paper.dump() == before, True)
        step += 1
        for grade in case.get("q14", ()):
            check(step, "q14", sp.grade_deadlines(paper.rows(), **grade["input"]), grade["expected"])
        return desk
    except Mismatch:
        raise
    except Exception as error:
        raise Mismatch(step, type(error).__name__, str(error)) from error


def image_paper(sp, image):
    """Sổ trong bộ nhớ mang đúng ảnh D1 của hợp đồng, để phép đọc thật chạy trên ảnh ấy."""
    state, rules, decision = image["state"], load("ANH_D1")["rules"], image["q07_decision"]
    b = state["balances"]
    empty = {**b, "P": "0", "R": "0", "J": "0", "Qb": 0, "Qd": 0, "Q": b["Qs"], "S": b["Qs"], "cash_available": b["C"]}
    opening = {**{k: state[k] for k in (*KEEP, "feed_complete_through", "match_calendar")},
               "head": "H0", "seq": 0, "balances": empty, "fills": []}
    paper = sp.StatePaper.open(opening, rules)
    paper.register(decision, image["at"])
    book = paper._book
    book.head, book.seq = state["head"], state["seq"]
    for f in state["fills"]:
        amount = paper._record_fill(book, {k: f[k] for k in ("fill_id", "order_id", "side", "qty", "price", "matched_at")})
        check(1, "khoản " + f["fill_id"], [sp._text(amount), book.fills[f["fill_id"]]["due_at"]], [f["amount"], f["due_at"]])
        if f["side"] == "BUY":
            book.P, book.Qb = book.P + amount, book.Qb + f["qty"]
        else:
            book.R, book.Qd = book.R + amount, book.Qd + f["qty"]
    check(1, "số dư ảnh", paper.snapshot(image["at"]), b)
    return paper


def run_image(pp, sp, image):
    try:
        paper, name, at = image_paper(sp, image), image["q07_decision"]["decision_id"], image["at"]
        found = paper.decision(name)
        position = [s["at"] for s in image["state"]["decision_schedule"]].index(found["at"])
        answers = pp.NO_ANSWER if image["input"].get("q13_answer") == "MISSING" else paper.answer(name, at)
        got = pp.plan(paper.state(), found["decision"], position, at, answers)
        for field in ("reads", "message"):
            check(1, field, got[field], image["expected"][field])
        check(1, "tập khóa", sorted(got), sorted(image["expected"]))
    except Mismatch:
        raise
    except Exception as error:
        raise Mismatch(1, type(error).__name__, str(error)) from error


# --- Bản sai của hợp đồng ------------------------------------------------------------------------

V, N, LIMIT = "voluntary_sell_qty", "authorized_reduce_qty", "limit_price"
GIVEN = "    position = None\n"
READ = "paper.state() if _well_typed(decision, at) else None"
ASK_AGAIN = " and not _same(answers, paper.answer(decision_id, at))"
SEND = '    receipt = None if made["message"] is None else paper.apply("MESSAGE", event_id, at, {"message": made["message"]})\n'
MADE = "    made = plan(state, decision, position, at, answers)\n"
TYPED = "    if not _well_typed(d, at):\n"
NO_STATE = "    if state is None:\n        return STATE_UNAVAILABLE\n"
INTS = '("buy", "cap", "authorized_reduce_qty", "voluntary_sell_qty"))'
IDS = '("decision_id", "price_ref", "intent_expires_at"))'
OR_PRICE = 'own is not None) or _is_price(d["limit_price"])'
NEED = "need == _lots_up(max(0, held - cap), lot)"
HELD = 'state["lot_shares"], state["balances"]["Q"]'
NO_CAP = "if need is not None or by is not None:"
SHORT_OWN = 'if state["balances"]["S"] < own:'
OWN_WINDOW = '_window_open(state, at, d["intent_expires_at"])'
NOW_OPEN = '_window_open(state, current["at"], current["intent_expires_at"], by)'
LATER_OPEN = 'slot["intent_expires_at"], by)'
LATER_HAVE = '(sellable + _arriving(state, slot["at"]), '
SELL_NOW = "if options[0][0] >= need and options[0][1]:"
CLOSED = '        return "NO_POLICY", "REDUCTION_WINDOW_CLOSED", 0, left\n'
NO_BOUND = '        if answer is None:\n            return "UNKNOWN", "SOURCE_ANSWER_MISSING", 0, 0\n'
SENT_PRICE = 'decision["limit_price"] if trades'
MARK = 'state["markets"][decision["price_ref"]]["mark_price"]'
LATE = '[s["intent_expires_at"] for s in state["decision_schedule"] if s["at"] == found["at"]][0]'
FEED_AFTER = 'last > state["feed_complete_through"]'
WAIT_OK = 'info["allow_wait"] and info["budget_points"] >= info["delay_points"]'
ANSWER_DUE = 'for f in book.owed("BUY") if f["due_at"]'
STATE_DUE = 'for f in book.owed("BUY")],'
MIDDLE_SELL = '[f for f in [x for x in book.fills.values() if not x["settled"]][{}] if f["side"] == "SELL"]'.format
NOTHING = ('{"history_id": state["history_id"], "branch_id": state["branch_id"], "state_ref": state["head"], "decision_id": '
           'decision["decision_id"], "intent_id": "I/" + decision["decision_id"], "plan_id": "P/" + decision["decision_id"], '
           '"rule_id": state["rule_id"], "price_ref": decision["price_ref"], "cutoff": state["markets"][decision["price_ref"]]["cutoff"], '
           '"expires_at": decision["intent_expires_at"], "action": "NO_ORDER", "outcome": "NO_POLICY", "reason": "NO_ELIGIBLE_ACTION", '
           '"qty": 0, "limit_price": None, "required_qty": 0, "reduce_by": None, "excess_qty": 0, "min_excess_qty": 0, "warning": None, '
           '"actual_executable_quantity": 0, "execution_available": False}')


def price(condition):
    return OR_PRICE, OR_PRICE[:-len('_is_price(d["limit_price"])')] + condition


def given(*changes, when="True"):
    """Nơi gọi sửa quyết định Q07 trước khi đưa vào `plan`."""
    fields = ", ".join(f'"{k}": {v}' for k, v in changes)
    return [(GIVEN, f"{GIVEN}    if {when}:\n        decision = {{**decision, {fields}}}\n")]


def before_state(condition):
    """Cửa giá trị chen lên trước cửa ảnh."""
    return [(NO_STATE, f"    if {condition}:\n        return INPUT_INVALID\n{NO_STATE}")]


def turned_away(condition):
    """Nơi gọi tự trả lỗi giá trị trước khi biết có ảnh hay không."""
    return [(GIVEN, f'{GIVEN}    if {condition}:\n        return {{"reads": dict(NO_ANSWER), "message": None, "error": INPUT_INVALID, "receipt": None}}\n')]


def stale(change):
    """Nơi gọi sửa ảnh Q13 trước khi đưa vào `plan`."""
    return [(GIVEN, f"{GIVEN}    if state is not None:\n        {change}\n")]


MUTANTS = {
    "P01": ([(' and at == slot["at"]', "")], [(GIVEN, GIVEN + '    at = found["at"]\n')]),
    "P02": ([(' and d["intent_expires_at"] == slot["intent_expires_at"]', "")], given(("intent_expires_at", LATE))),
    "P03": ([("and buy is None and need ==", "and need ==")], given(("buy", None))),
    "P04": ([(HELD, HELD + ' - state["balances"]["Qb"]')],
            stale('state["balances"]["Q"] = state["balances"]["Qs"] + state["balances"]["Qb"]')),
    "P05": ([(NEED, "_is_count(need)")], given((N, '_lots_up(max(0, state["balances"]["Q"] - decision["cap"]), 100)'))),
    "P06": ([("cap >= 0 and", "cap >= 0 and cap != held and")], [('"reduce_by": by', '"reduce_by": by if need else None')]),
    "P07": ([('d.keys() - {"voluntary_sell_qty"} !=', 'd.keys() - ({"voluntary_sell_qty"} if d.get("voluntary_sell_qty") is not None else set()) !=')],
            [(GIVEN, GIVEN + '    decision = {k: v for k, v in decision.items() if k != "voluntary_sell_qty"}\n')]),
    "P08": ([(INTS, INTS.replace(', "voluntary_sell_qty"', ""))], given(("info", '{**decision["info"], "allow_wait": True}'))),
    "P09": (before_state('d.get("voluntary_sell_qty") is not None and d["voluntary_sell_qty"] % 100'),
            [(READ, READ.replace("paper.state()", "(paper.state() or paper.seen[0])"))]),
    "P10": ([("_is_lots(own, lot)", "own % lot == 0")], given((V, 'decision.get("voluntary_sell_qty") or None'))),
    "P11": ([("_is_lots(own, lot)", "own > 0")], given((V, 'decision["voluntary_sell_qty"] // 100 * 100'))),
    "P12": ([("own <= held", "own < held")], [("own <= held", 'own <= state["balances"]["S"]')]),
    "P13": ([price('_is_price(d["limit_price"]) or d["limit_price"] == "0"')], given((LIMIT, 'decision["limit_price"].rstrip()'))),
    "P14": ([("own <= held and buy is None and", "own <= held and")], given(("buy", None))),
    "P15": ([("    if cap is None:\n", "    if own is not None and cap is not None:\n        pass\n    elif cap is None:\n"),
             ("buy is None and cap is None):", "buy is None):")], given(("cap", None))),
    "P16": ([(NO_CAP, "if need is not None or (by is not None and own is None):")], given(("by", None), when='"voluntary_sell_qty" in decision')),
    "P17": ([(NO_CAP, "if (need is not None and own is None) or by is not None:")], given((N, 'decision["authorized_reduce_qty"] or None'))),
    "P18": ([('at == slot["at"]', '(at == slot["at"] or own is not None)')],
            [(SEND, SEND.replace('made["message"] is None', "False").replace('{"message": made["message"]}', f'{{"message": made["message"] or {NOTHING}}}'))]),
    "P19": ([('"ENOUGH" if book.S >= need', '"ENOUGH" if book.S > need')], stale('state["balances"]["S"] = paper.seen[0]["balances"]["S"]')),
    "P20": ([('f["due_at"] is not None and f["due_at"] <= by)\n            status', 'f["due_at"] is not None and f["due_at"] < by)\n            status')],
            [(ANSWER_DUE, 'for f in book.owed("BUY")[:1] if f["due_at"]')]),
    "P21": ([("options = [(sellable, ", 'options = [(sellable + _arriving(state, current["at"]), ')], [(LATER_HAVE, "(sellable + _arriving(state, by), ")]),
    "P22": ([('for slot in later if slot["at"] <= by]', "for slot in ()]")],
            [('state["decision_schedule"][position:]', 'state["decision_schedule"][position:position + 1]')]),
    "P23": ([("max(opens, start) <= last", "max(opens, start) < last")], [("max(opens, start) <= last", "opens <= last")]),
    "P24": ([(FEED_AFTER, FEED_AFTER.replace(">", ">="))], stale('state["feed_complete_through"] = paper.seen[0]["feed_complete_through"]')),
    "P25": ([(LATER_OPEN, LATER_OPEN.replace("],", '].replace("09:04:00", "09:03:59"),'))], [(LATER_OPEN, 'current["intent_expires_at"], by)')]),
    "P26": ([(LATER_OPEN, LATER_OPEN.replace("by)", 'by.replace("09:04:00", "09:03:59"))'))], [(LATER_OPEN, 'slot["intent_expires_at"])')]),
    "P27": ([(SELL_NOW, SELL_NOW[:-1] + " and not any(able[1:]):")], [(SELL_NOW, "if False:")]),
    "P28": ([("in options if have >= need]", "in options if have >= need and sellable >= need]")], [(LATER_HAVE, "(sellable, ")]),
    "P29": ([('"WINDOW_AT_LATER_DECISION_ONLY" if enough else ', "")], [('else answer["status"] == "ENOUGH"', "else False")]),
    "P30": ([("    if short:\n", f"    if not any(is_open for _, is_open in options):\n{CLOSED}    if short:\n")],
            [("    if short:\n", f"    if not options[0][1]:\n{CLOSED}    if short:\n")]),
    "P31": ([("    if able:\n", "    if False:\n")], [("    if any(able):\n", "    if able and any(is_open for _, is_open in options):\n")]),
    "P32": ([('return "NO_POLICY", "NO_DECISION_BETWEEN_DELIVERY_AND_DEADLINE"', 'return "UNKNOWN", "DELIVERY_UNCLEAR_BY_DEADLINE"')],
            [("    best = max(", '    options += [(sellable + _arriving(state, f["due_at"]), _window_open(state, f["due_at"], by)) for f in state["pending_buys"] if f["due_at"] <= by]\n    best = max(')]),
    "P33": ([('0 if cap is None else max(0, state["balances"]["Q"] - cap)', "need or 0")], given(("cap", 'state["balances"]["Q"] - decision["authorized_reduce_qty"]'))),
    "P34": ([("in options if is_open), default=0)", "in options), default=0)")], [("min(need, have // lot * lot) for", "(need if have >= need else 0) for")]),
    "P35": ([("    if any(able):\n", "    if any(able) or answer is None:\n")], [(MADE, f'    if answers == NO_ANSWER:\n        state["pending_buys"] = []\n{MADE}')]),
    "P36": ([('        if answer is None:\n            return "UNKNOWN", "SOURCE_ANSWER_MISSING", 0, None\n', "")], [('"min_excess_qty": left', '"min_excess_qty": left or 0')]),
    "P37": ([(NO_STATE, NO_STATE.replace("return STATE_UNAVAILABLE", "return INPUT_INVALID"))],
            [(READ, READ.replace("paper.state()", "(paper.state() or paper.seen[-2])"))]),
    "P38": ([('own = d["voluntary_sell_qty"]', 'own = min(d["voluntary_sell_qty"], state["balances"]["S"])')], [(SHORT_OWN, SHORT_OWN.replace('"S"', '"Q"'))]),
    "P39": ([(SHORT_OWN, SHORT_OWN[:-1] + f" and {OWN_WINDOW}:")], [(SHORT_OWN, SHORT_OWN.replace("<", '+ sum(f["qty"] for f in state["pending_buys"]) <'))]),
    "P40": ([(OWN_WINDOW, "_window_open(state, at)"), ("min(closes, *limits)", "min((closes, *limits))")], [(OWN_WINDOW, '_window_open(state, "", d["intent_expires_at"])')]),
    "P42": ([("outcome, reason, qty, left = _sell_by_choice(decision, state, at)",
              'outcome, reason, qty, left = _sell_by_choice(decision, state, at) if answers != NO_ANSWER else ("UNKNOWN", "SOURCE_ANSWER_MISSING", 0, 0)')],
            [(MADE, f"    if answers == NO_ANSWER:\n        paper.answer(decision_id, at)\n{MADE}")]),
    "P43": ([('return _without_trade(d["info"]), "VOLUNTARY_SHARES_SHORT"', 'return _without_trade({**d["info"], "allow_research": False}), "VOLUNTARY_SHARES_SHORT"')],
            [('return _without_trade(d["info"]), "VOLUNTARY_SHARES_SHORT"', 'return _without_trade({**d["info"], "work_points": 6}), "VOLUNTARY_SHARES_SHORT"')]),
    "P44": ([(WAIT_OK, 'info["allow_wait"]')],
            [('return _without_trade(d["info"]), "VOLUNTARY_SHARES_SHORT"', 'return _without_trade({**d["info"], "allow_wait": True}), "VOLUNTARY_SHARES_SHORT"')]),
    "P45": ([('        book.used[m["decision_id"]] = _canon(m)\n', '        if m["action"] != "NO_ORDER":\n            book.used[m["decision_id"]] = _canon(m)\n')],
            [(SEND, SEND.replace("is None else", 'is None or made["message"]["action"] == "NO_ORDER" else'))]),
    "P46": ([('"required_qty": need or 0', '"required_qty": need or decision.get("voluntary_sell_qty") or 0')],
            [(SEND, f'    if paper.sent and made["message"]:\n        made["message"]["warning"] = paper.sent[-1][3]["message"]["warning"]\n{SEND}')]),
    "P47": ([('_number(answer["buy_bound"]) <=', '_number(answer["buy_bound"]) <')], [('<= _number(state["balances"]["cash_available"])', '<= _number(state["balances"]["cash_available"]) + _number(state["balances"]["R"])')]),
    "P48": ([(NO_BOUND, '        if answer is None:\n            answer = {"buy_bound": str(int(d["limit_price"]) * buy * 1001 // 1000)}\n')],
            [(NO_BOUND + "        if _number(", "        if answer is not None and _number(")]),
    "P49": ([('info["budget_points"] >= info["work_points"]', 'info["budget_points"] > info["work_points"]')], given(("info", '{**decision["info"], "work_points": 0}'))),
    "P50": ([('if buy is None else "CASH_BELOW_BOUND_WAIT_AUTHORIZED"', "")], given(("info", '{**decision["info"], "allow_wait": True}'))),
    "P51": ([('else "NO_POLICY"\n\n', 'else "WAIT"\n\n')], [('outcome = _without_trade(d["info"])', 'outcome = _without_trade(d["info"]).replace("NO_POLICY", "WAIT")')]),
    "P52": ([('state["markets"][decision["price_ref"]]["cutoff"],', "at,")], given(("price_ref", '"M0"'))),
    "P53": ([(SENT_PRICE, 'decision["limit_price"].split(".")[0] if trades')], [(SENT_PRICE, MARK + " if trades")]),
    "P54": ([('"required_qty": need or 0', '"required_qty": 0 if outcome == "UNKNOWN" else need or 0')], [('"reduce_by": by', '"reduce_by": by and decision["intent_expires_at"]')]),
    "P55": ([('"execution_available": False}\n    return', '"execution_available": trades}\n    return')],
            [(SEND, SEND.replace('{"message": made["message"]}', '{"message": {**made["message"], "actual_executable_quantity": made["message"]["qty"], "execution_available": True}}'))]),
    "P56": ([('"message": None, "error": error}', f'"message": {NOTHING}}}')], [(SEND, "    receipt = None\n")]),
    "P57": ([("_is_lots(buy, lot)", "buy % lot == 0")], given(("buy", 'decision["buy"] or None'))),
    "P58": ([("_is_lots(buy, lot)", "buy > 0")], given(("buy", '_lots_up(decision["buy"], 100)'), when='decision["buy"] is not None')),
    "P59": ([price('d["limit_price"] is None or _is_price(d["limit_price"])')], given((LIMIT, f'decision["limit_price"] or {MARK}'))),
    "P60": ([price('_is_price(d["limit_price"]) or d["limit_price"] == "0"')], [price('_is_price(d["limit_price"]) or buy is not None and d["limit_price"] == "0"')]),
    "P61": ([price('d["limit_price"].replace(".", "").isdigit()')], given((LIMIT, 'decision["limit_price"].removesuffix(".0")'))),
    "P62": ([price('d["limit_price"] is None or _is_price(d["limit_price"])')], given((LIMIT, 'decision["limit_price"] or state["markets"]["M0"]["mark_price"]'))),
    "P63": ([price('_is_price(d["limit_price"]) or d["limit_price"] == "0"')], [price('_is_price(d["limit_price"]) or bool(need) and d["limit_price"] == "0"')]),
    "P64": ([price('d["limit_price"].replace(".", "").isdigit()')], given((LIMIT, 'decision["limit_price"].removesuffix(".0")'))),
    "P65": ([("cap >= 0 and _is_time(by) and", "cap >= 0 and (by is None or _is_time(by)) and")], given(("by", 'decision["by"] or decision["intent_expires_at"]'))),
    # E10 còn sai vì N dương mà thiếu giá. Bản sai này nhận trọn N không có trần; bỏ riêng một phép kiểm thì xem OWN_MUTANTS.
    "P66": ([(NO_CAP, "if by is not None:"), ("buy is not None or need or own", "buy is not None or need and cap is not None or own")], given((N, "None"), when='decision["cap"] is None')),
    "P67": ([(NO_CAP, "if need is not None:")], given(("by", "None"), when='decision["cap"] is None')),
    "P68": ([('market is None or market["cutoff"] > at', 'market is not None and market["cutoff"] > at')], given(("price_ref", '"M0"'), when='decision["price_ref"] not in state["markets"]')),
    "P69": ([(IDS, IDS.replace('"decision_id", ', "")), ('_is_id(d["decision_id"]) and ', "")], given(("decision_id", '"D1"'), when='type(decision["decision_id"]) is not str')),
    "P70": ([(IDS, IDS.replace(', "intent_expires_at"', "")), ('_is_time(d["intent_expires_at"]) and d["intent_expires_at"] == slot["intent_expires_at"]',
             '(type(d["intent_expires_at"]) is not str or d["intent_expires_at"] == slot["intent_expires_at"])')], given(("intent_expires_at", LATE))),
    "P71": ([(INTS, INTS.replace('"buy", ', "")), ("_is_lots(buy, lot)", "int(buy) % lot == 0")], given(("buy", 'int(decision["buy"])'), when='decision["buy"] is not None')),
    "P72": ([(INTS, INTS.replace('"cap", ', "")), ('*(d[k] for k in ("buy", "cap",', '*(int(d[k]) if k == "cap" else d[k] for k in ("buy", "cap",')], given(("cap", 'int(decision["cap"])'))),
    "P73": ([('for k in ("by", "limit_price"))', 'for k in ("limit_price",))'), ("cap >= 0 and _is_time(by) and", "cap >= 0 and")],
            given(("by", 'found["at"][:11] + "15:00:00+07:00"'))),
    "P74": ([("and type(info) is dict and info.keys()", "and (type(info) is not dict or info.keys()"), ("for k in _POINTS))\n", "for k in _POINTS)))\n"),
             ('all(_is_count(d["info"][k]) for k in _POINTS)', '(type(d["info"]) is not dict or all(_is_count(d["info"][k]) for k in _POINTS))')],
            given(("info", 'decision["info"] or {"allow_research": False, "allow_wait": True, "budget_points": 3, "work_points": 6, "delay_points": 3}'))),
    "P75": ([("cap >= 0 and _is_time(by) and", "cap >= 0 and (not need or _is_time(by)) and")], given(("cap", "None"), (N, "None"), when='decision["authorized_reduce_qty"] == 0')),
    "P76": ([("cap >= 0 and _is_time(by) and", "cap >= 0 and _is_time(by) and by >= at and")], [(NOW_OPEN, '_window_open(state, current["at"], current["intent_expires_at"], max(by, current["at"]))')]),
    "P77": ([("    if any(able):\n", f'    if by < current["at"]:\n{CLOSED}    if any(able):\n')], [("in options if is_open), default=0)", "in options), default=0)")]),
    "P78": ([("    if any(able):\n", "    if any(able) or answer is None:\n")], [(NOW_OPEN, '_window_open(state, current["at"], current["intent_expires_at"], by if answer else current["intent_expires_at"])')]),
    "P79": ([(ANSWER_DUE, 'for f in book.owed("BUY") + book.owed("SELL") if f["due_at"]')], [(ANSWER_DUE, f'for f in book.owed("BUY") + {MIDDLE_SELL("1:2")} if f["due_at"]')]),
    "P80": ([(ANSWER_DUE, f'for f in book.owed("BUY") + {MIDDLE_SELL("-1:")} if f["due_at"]')], [(ANSWER_DUE, 'for f in book.owed("BUY") + book.owed("SELL") if f["due_at"]')]),
    "P81": ([(STATE_DUE, f'for f in book.owed("BUY") + {MIDDLE_SELL("1:2")}],')], [(STATE_DUE, 'for f in book.owed("BUY") + book.owed("SELL")],')]),
    "P82": ([('if m["cutoff"] <= at]', 'if m["cutoff"] < at]')],
            [('max(seen, key=lambda m: m["cutoff"])', '(self._opening["markets"][_parse(list(book.used.values())[-1])["price_ref"]] if book.used else seen[0])')]),
    "P83": ([(NO_CAP, "if need or by is not None:")], given((N, 'decision["authorized_reduce_qty"] or None'))),
    "P84": (before_state('d["limit_price"] is not None and not _is_price(d["limit_price"])'), turned_away('decision.get("voluntary_sell_qty") is not None and not _is_price(decision["limit_price"])')),
    "P85": (before_state('(d.get("voluntary_sell_qty") or 0) < 0'), turned_away('(decision.get("voluntary_sell_qty") or 0) < 0')),
    "P86": (turned_away('_well_typed(decision, at) and state is None and at != found["at"]'), turned_away('at != found["at"]')),
    "P87": (before_state('d["buy"] is not None and d["cap"] is not None'), turned_away('decision["buy"] is not None and decision["cap"] is not None')),
    "P88": (before_state('d["by"] is not None and not _is_time(d["by"])'), turned_away('decision["by"] is not None and not _is_time(decision["by"])')),
    "P89": ([("or type(d[k]) is int\n", "or isinstance(d[k], int)\n")], given(("cap", "0"), when='decision["cap"] is False')),
    "P90": ([(TYPED, NO_STATE + TYPED)], given(("info", '{"allow_research": False, "allow_wait": True, "budget_points": 3, "work_points": 6, "delay_points": 3}'), when='type(decision["info"]) is not dict')),
    "P91": ([('        if _number(answer["buy_bound"])', '        if _window_open(state, "", d["intent_expires_at"]) and _number(answer["buy_bound"])')],
            given(("buy", "None"), when='state["feed_complete_through"] >= decision["intent_expires_at"]')),
    "P92": ([("cap >= 0 and ", "")], given(("cap", 'abs(decision["cap"])'), (N, '_lots_up(max(0, state["balances"]["Q"] - abs(decision["cap"])), 100)'))),
    "P93": ([("and buy is None and need ==", "and (buy is None or need == 0) and need ==")], given(("cap", "None"), ("by", "None"), (N, "None"), when='decision["authorized_reduce_qty"] == 0')),
    "P94": ([('_number(answer["buy_bound"]) <= _number(state["balances"]["cash_available"])', 'float(answer["buy_bound"]) <= float(state["balances"]["cash_available"])')],
            [("_text(buy * self._buy_unit(limit))", '_text(buy * self._buy_unit(self._opening["markets"][d["price_ref"]]["mark_price"]))')]),
    "P95": ([('"min_excess_qty": left', '"min_excess_qty": None if asked and answer is None else left')], [('state["balances"]["Q"] - cap - best', "need - best")]),
    "P96": ([(SENT_PRICE, 'decision["limit_price"].split(".")[0] if trades')], [(SENT_PRICE, MARK + " if trades")]),
    "P97": ([('if info["allow_research"] and', 'if info["allow_research"] and info["allow_wait"] and')], [('    if info["allow_research"] and', '    if not info["allow_wait"]:\n        return "NO_POLICY"\n    if info["allow_research"] and')]),
}
MUTANTS["P41"] = MUTANTS["P24"]  # cùng một chỗ trong mã, hợp đồng đòi bắt ở đường bán tự nguyện
MUTANTS = {f"{rule}.{side}": edits for rule, pair in sorted(MUTANTS.items()) for side, edits in zip("AB", pair)}

# Bản sai ở nơi gọi mà lệnh 172 nêu riêng, và các cách đọc M1–M5. Tên -> (ca hoặc ca thêm phải bắt, các lần thay chữ).
OWN_MUTANTS = {
    "Bỏ lời gọi sang Q13": ("C01", [(SEND, "    receipt = None\n")]),
    "Bỏ qua câu trả lời": ("C01", [("else paper.answer(decision_id, at)\n", "else paper.answer(decision_id, at) and NO_ANSWER\n")]),
    "Truyền thiếu trường": ("C01", [(SEND, SEND.replace('{"message": made["message"]}', '{"message": {k: v for k, v in made["message"].items() if k != "warning"}}'))]),
    "Gửi lại thông điệp cũ": ("G19", [(SEND, SEND.replace('{"message": made["message"]}', '(paper.sent or [[0, 0, 0, {"message": made["message"]}]])[-1][3]'))]),
    "Sửa thông điệp sau khi lập": ("C01", [(SEND, SEND.replace('{"message": made["message"]}', '{"message": {**made["message"], "reason": "OK"}}'))]),
    "Gửi hai lần": ("C01", [(SEND, SEND + SEND)]),
    "M1 kiểm mẫu giá không dùng tới": ("m1", [("not (buy is not None or need or own is not None) or ", 'd["limit_price"] is None or ')]),
    "M2 nhận ảnh chưa công bố": ("m2", [(' or market["cutoff"] > at', "")]),
    "M2 chỉ nhận ảnh mới nhất": ("m2", [('market["cutoff"] > at', 'market["cutoff"] != max(m["cutoff"] for m in state["markets"].values() if m["cutoff"] <= at)')]),
    "M3 nhận khóa lạ": ("m3", [('d.keys() - {"voluntary_sell_qty"} != _DECISION_KEYS', "not d.keys() >= _DECISION_KEYS")]),
    "M3 nhận khóa lạ trong info": ("m3", [("info.keys() == {", "info.keys() >= {")]),
    "K7 đếm số quyết định đã đăng ký": ("skipped_period", [('[slot["at"] for slot in state["decision_schedule"]].index(found["at"])', 'sum(paper.decision(x) is not None for x in ("D0", "D1")) - 1')]),
    "Bỏ riêng phép kiểm N khi không có trần": ("need_without_cap", [(NO_CAP, "if by is not None:")]),
    "M4 mã rỗng xét trước ảnh": ("m4", [("type(at) is str\n", 'type(at) is str and d["decision_id"] != ""\n')]),
    "M4 nhận mã rỗng": ("m4", [('_is_id(d["decision_id"]) and ', "")]),
    "M4 nhận mã ảnh giá rỗng": ("m4", [('_is_id(d["price_ref"]) and _is_time(at)', "_is_time(at)")]),
    "M5 thấy quyết định trước giờ": ("m5", [(' and not (_is_time(at) and at < found["at"])', "")]),
    "M5 không thấy quyết định đúng giờ": ("m5", [('(_is_time(at) and at < found', '(_is_time(at) and at <= found')]),
    "So câu trả lời không xét kiểu": ("foreign_answer", [("if not _same(answer, want):", "if answer != want:")]),
    "Nhận cận chi sai khuôn": ("broken_answer", [('_is_number(answer.get("buy_bound"))', '"buy_bound" in answer')]),
    "Nhận câu trả lời thừa khóa": ("broken_answer", [("else x.keys() == y.keys() and", "else x.keys() >= y.keys() and")]),
    "Coi câu trả lời hỏng là không trả lời": ("broken_answer", [("    if asked is None or answers[asked] is None:", "    if asked is None or type(answers[asked]) is not dict:")]),
    "Coi câu trả lời của việc khác là không trả lời": ("other_question", [('        raise ReadLinkError("Câu trả lời của Q13 sai khuôn hoặc trả lời câu không hỏi")\n', "        return None\n")]),
    "Không nhìn ô không hỏi": ("other_question", [("            and all(answers[k] is None for k in _SLOTS if k != asked))", "            )")]),
    "Chỉ nhìn ô không hỏi khi ô được hỏi có trả lời": ("other_question", [("for k in _SLOTS if k != asked)", "for k in _SLOTS if k != asked and answers.get(asked) is not None)")]),
    "Chỉ nhìn ô không hỏi khi có hỏi": ("other_question", [("for k in _SLOTS if k != asked)", "for k in _SLOTS if asked and k != asked)")]),
    "Chỉ nhìn ô không hỏi ở chiều mua": ("other_question", [("for k in _SLOTS if k != asked)", 'for k in _SLOTS if k != asked and asked != "deliverable_by")')]),
    "Chỉ nhìn ô không hỏi ở chiều giảm": ("other_question", [("for k in _SLOTS if k != asked)", 'for k in _SLOTS if k != asked and asked != "buy_bound")')]),
    "Đòi ảnh trước khi kiểm kiểu": ("Z012", [(READ, "paper.state()")]),
    "Đòi ảnh trước khi kiểm kiểu, có ảnh": ("wrong_types_everywhere", [(READ, "paper.state()")]),
    "Nhận cận chi nhỏ hơn tiền mua chưa có phí": ("low_bound", [('\n                and _number(answer["buy_bound"]) >= before_fee', "")]),
    "Bác cận chi khi phí bằng 0": ("low_bound", [(">= before_fee", "> before_fee")]),
    "So cận chi bằng số lẻ gần đúng": ("low_bound", [('_number(answer["buy_bound"]) >= before_fee', 'float(answer["buy_bound"]) >= float(before_fee)')]),
    "Nhận ra thiếu câu trả lời bằng hằng dùng chung": ("shared_constant", [("not _blank_except(answers, None)", "answers != NO_ANSWER")]),
    "Lấy hằng dùng chung làm câu trả lời khi không hỏi": ("shared_constant", [("dict.fromkeys(_SLOTS) if asked is None", "NO_ANSWER if asked is None")]),
    "Lấy hằng dùng chung làm ô đọc khi báo lỗi": ("shared_constant", [('{"reads": dict.fromkeys(_SLOTS), "message": None', '{"reads": dict(NO_ANSWER), "message": None')]),
    "Không đối chiếu câu trả lời với sổ": ("other_fee", [(ASK_AGAIN, " and False")]),
    "Đối chiếu với sổ mà bỏ qua cận chi": ("other_fee", [(ASK_AGAIN, ASK_AGAIN.replace("_same(answers, ", "_same({k: v and {**v, 'buy_bound': None} for k, v in answers.items()}, ").replace(
        "paper.answer(decision_id, at)", "{k: v and {**v, 'buy_bound': None} for k, v in paper.answer(decision_id, at).items()}"))]),
    "Lặng lẽ thay câu người gọi đưa bằng câu của sổ": ("other_fee", [('        raise ReadLinkError("Câu trả lời đưa vào khác câu sổ này trả")\n', "        answers = paper.answer(decision_id, at)\n")]),
    "Sổ không trả lời được thì tin người gọi": ("silent_book", [(ASK_AGAIN, " and paper.answer(decision_id, at) not in (NO_ANSWER, answers)")]),
    "Đòi đối chiếu cả khi Q13 không trả lời": ("silent_book", [(" and not _blank_except(answers, None)", "")]),
    "Đối chiếu cả khi quyết định không hỏi gì": ("other_question", [("elif asked is not None and", "elif")]),
}
for _field in ("history_id", "branch_id", "state_ref", "decision_id", "qty", "by", "limit_price", "S", "due_by_qty", "source_shortfall_qty", "status"):
    OWN_MUTANTS[f"Tin ô {_field} của câu trả lời"] = ("foreign_answer", [("    if not _same(answer, want):\n", (
        f'    if "{_field}" in want:\n        want["{_field}"] = answer["{_field}"]\n    if not _same(answer, want):\n'))])


def mutant(edits):
    """(plan_paper, state_paper) sau khi thay chữ. Chữ cũ phải có đúng một chỗ trong hai tệp, để bảng không lệch khỏi mã."""
    texts = list(SOURCES)
    for old, new in edits:
        where = [i for i, text in enumerate(texts) if old in text]
        if len(where) != 1 or texts[where[0]].count(old) != 1:
            raise AssertionError(f"{[t.count(old) for t in texts]} chỗ cho {old!r}")
        texts[where[0]] = texts[where[0]].replace(old, new)
    made = []
    for text, original, real in zip(texts, SOURCES, (plan_paper, state_paper)):
        module = real
        if text != original:
            module = types.ModuleType("mutant")
            exec(compile(text, "mutant_of_" + Path(real.__file__).name, "exec"), module.__dict__)
        made.append(module)
    return made


@lru_cache(None)
def listed_mutants():
    """CHI_MUC: mã bản sai -> (ca, bước phải bắt)."""
    listed = {}
    for rule in load("CHI_MUC")["rules"]:
        for side, key in (("A", "remove"), ("B", "caller")):
            where = rule[key]["catch_at"]
            name, step = (where[4:], 1) if where.startswith("CUT/") else re.fullmatch(r"(.+)-(\d+)", where).groups()
            if not where.startswith("CUT/"):
                step = next(i for i, s in enumerate(find(name)[1]["steps"], 1) if s["event_id"] == where)
            listed[f"{rule['rule_id']}.{side}"] = (name, step)
    return listed


def caught_at(name):
    """(ca, bước, trường) lộ bản sai ở đúng ca hợp đồng đòi, hoặc None khi lọt."""
    pp, sp = mutant(MUTANTS[name])
    case_id, _ = listed_mutants()[name]
    try:
        if case_id in images():
            run_image(pp, sp, images()[case_id])
        else:
            run_case(pp, sp, *find(case_id))
    except Mismatch as miss:
        return case_id, miss.step, miss.field
    return None


# --- Ca thêm: M1–M5, K7, câu trả lời của việc khác -------------------------------------------------

def expect(got, want):
    if not same(got, want):
        raise AssertionError(f"ra {got!r}, đúng là {want!r}")


def start(sp, name="C01", **changes):
    rules, case = find(name)
    decision = {**deepcopy(case["q07_decisions"][0]), "decision_id": "D0", **changes}
    return sp.StatePaper.open(case["opening"], rules, [decision]), decision


def outcome(pp, paper, name="D0", at=D0):
    before = paper.dump()
    got = pp.submit(paper, name, "E1", at)
    if "error" in got:
        expect([got["reads"], got["message"], got["receipt"], paper.dump() == before], [pp.NO_ANSWER, None, None, True])
        return got["error"]
    return got["message"]["reason"]


def refused(pp, paper, answers, name="D0", at=D0, plan_sees=True):
    """`submit` ném ReadLinkError, không gửi, sổ nguyên từng byte. `plan` nhận cùng câu ấy cũng ném, trừ cận chi của sổ khác."""
    found, state, before = paper.decision(name), paper.state(), paper.dump()
    position = [slot["at"] for slot in state["decision_schedule"]].index(found["at"])
    calls = {"submit": lambda: pp.submit(paper, name, "E1", at, answers),
             "plan": lambda: pp.plan(state, found["decision"], position, at, answers)}
    for way, call in calls.items():
        if way == "plan" and not plan_sees:
            expect(call()["message"]["decision_id"], name)
            continue
        try:
            call()
        except pp.ReadLinkError as error:
            expect([isinstance(error, ValueError), paper.dump() == before], [False, True])
        else:
            raise AssertionError(f"{way} nhận câu trả lời không phải của việc này: {answers!r:.200}")


def extra_m1(pp, sp):
    """Giá giới hạn không dùng tới thì chỉ kiểm kiểu."""
    for price in ("10000.0", "x", "", "0", None):
        expect(outcome(pp, start(sp, buy=None, limit_price=price)[0]), "WAIT_FOR_SCHEDULED_EVIDENCE")
    expect(outcome(pp, start(sp, buy=None, limit_price=10000)[0]), "Q07_INPUT_INVALID")
    expect(outcome(pp, start(sp, limit_price="10000.0")[0]), "Q07_INPUT_INVALID")


def extra_m2(pp, sp):
    """Ảnh giá phải công bố không muộn hơn giờ quyết định. Ảnh cũ hơn vẫn được."""
    rules, case = find("C01")
    decision = {**case["q07_decisions"][0], "decision_id": "D0"}
    for cutoff, want in ((D0, "BUY_WITHIN_CASH_BOUND"), (D0.replace("05:00", "05:01"), "Q07_INPUT_INVALID")):
        markets = {**case["opening"]["markets"], "M9": {"cutoff": cutoff, "mark_price": "10000"}}
        for ref, expected in (("M9", want), ("M0", "BUY_WITHIN_CASH_BOUND")):
            paper = sp.StatePaper.open({**case["opening"], "markets": markets}, rules, [{**decision, "price_ref": ref}])
            expect(outcome(pp, paper), expected)


def extra_m3(pp, sp):
    """Đúng tập khóa. Chỉ `voluntary_sell_qty` được vắng."""
    _, decision = start(sp)
    info = decision["info"]
    expect(outcome(pp, start(sp, voluntary_sell_qty=None)[0]), "BUY_WITHIN_CASH_BOUND")
    expect(outcome(pp, start(sp, note=None)[0]), "Q07_INPUT_INVALID")
    expect(outcome(pp, start(sp, info={**info, "note": 1})[0]), "Q07_INPUT_INVALID")
    for key in info:
        expect(outcome(pp, start(sp, info={k: v for k, v in info.items() if k != key})[0]), "Q07_INPUT_INVALID")
    state = start(sp)[0].state()
    for key in decision:
        cut = {k: v for k, v in decision.items() if k != key}
        for seen in (state, None):
            expect(pp.plan(seen, cut, 0, D0, pp.NO_ANSWER)["error"], "Q07_INPUT_INVALID")
    for junk in (None, [], "x", 5):
        expect(pp.plan(state, junk, 0, D0, pp.NO_ANSWER)["error"], "Q07_INPUT_INVALID")


def extra_m4(pp, sp):
    """Mã rỗng và mã ảnh giá rỗng là chuỗi nên qua cửa một: thiếu ảnh dừng ở cửa hai, có ảnh dừng ở cửa ba."""
    for name, changes in (("", {"decision_id": ""}), ("D0", {"price_ref": ""})):
        paper, decision = start(sp, **changes)
        expect(outcome(pp, paper, name), "Q07_INPUT_INVALID")
        expect(pp.plan(None, decision, 0, D0, pp.NO_ANSWER)["error"], "STATE_UNAVAILABLE")
    # Sổ mở với một ảnh giá mang khóa rỗng: ảnh có thật, nhưng thông điệp trỏ tới nó sẽ bị Q13 bác TYPE_INVALID.
    for name in ("C01", "B01"):
        rules, case = find(name)
        decision = {**case["q07_decisions"][0], "decision_id": "D0", "price_ref": ""}
        for changes in ({}, {"buy": None, "cap": None, "by": None, "authorized_reduce_qty": None}):
            markets = {"" if ref == "M0" else ref: m for ref, m in case["opening"]["markets"].items()}
            paper = sp.StatePaper.open({**case["opening"], "markets": markets}, rules, [{**decision, **changes}])
            expect("" in paper.state()["markets"], True)
            expect(outcome(pp, paper), "Q07_INPUT_INVALID")


def extra_other_question(pp, sp):
    """Ô không hỏi mà có nội dung thì câu trả lời là của việc khác: ReadLinkError, không gửi, sổ giữ nguyên từng byte."""
    other = {"buy_bound": "deliverable_by", "deliverable_by": "buy_bound", None: "buy_bound"}
    real = {asked: start(sp, name)[0].answer("D0", D0)[asked] for name, asked in (("C01", "buy_bound"), ("B01", "deliverable_by"))}
    nothing = {"buy": None, "cap": None, "by": None, "authorized_reduce_qty": None}
    for name, asked, changes in (("C01", "buy_bound", {}), ("B01", "deliverable_by", {}), ("C01", None, nothing),
                                 ("B01", None, {**nothing, "voluntary_sell_qty": 100})):
        paper, _ = start(sp, name, **changes)
        good = paper.answer("D0", D0)
        expect([k for k, v in good.items() if v is not None], [asked] if asked else [])
        for slot in {other[asked], *(() if asked else real)}:
            for value in (real[slot], {}, [], 0, False, ""):
                for answers in ({**good, slot: value}, {**pp.NO_ANSWER, slot: value}):
                    refused(pp, paper, answers)
        desk = Desk(paper)
        expect(pp.submit(desk, "D0", "E1", D0, good)["receipt"]["committed"], True)
        expect([desk.looked, desk.asked], [1, int(asked is not None)])
    # Không hỏi gì thì cũng không hỏi Q13 để đối chiếu. Đã sai ở một cửa thì trả mã lỗi của cửa ấy, không xét câu trả lời.
    for changes, want in (({"buy": None}, None), ({"limit_price": "0"}, "Q07_INPUT_INVALID"), ({"info": None}, "Q07_INPUT_INVALID")):
        desk = Desk(start(sp, **changes)[0])
        try:
            got = pp.submit(desk, "D0", "E1", D0, {**pp.NO_ANSWER, **{"deliverable_by": real["deliverable_by"]}})["error"]
        except pp.ReadLinkError:
            got = None
        expect([got, desk.asked, desk.sent], [want, 0, []])
    # Đúng cảnh người săn lỗi nêu: kỳ đầu giảm, kỳ sau mua, đưa nhầm câu trả lời của kỳ đầu vào kỳ sau.
    rules, case = find("B01")
    slots = case["opening"]["decision_schedule"]
    first = {**case["q07_decisions"][0], "decision_id": "D0"}
    second = {**find("C01")[1]["q07_decisions"][0], "decision_id": "D1", "intent_expires_at": slots[1]["intent_expires_at"]}
    paper = sp.StatePaper.open(case["opening"], rules, [first, second])
    refused(pp, paper, paper.answer("D0", D0), "D1", slots[1]["at"])
    expect(paper.answer("D1", slots[1]["at"])["buy_bound"] is not None, True)


def extra_broken_answer(pp, sp):
    """Câu trả lời sai khuôn ở bất kỳ ô nào là ReadLinkError, không gửi gì. Ô null mới là Q13 không trả lời."""
    deep, loop = 1, []
    for _ in range(3000):
        deep = [deep]
    loop.append(loop)
    junk = (5, -1, 1.5, True, "x", "", [], {}, [1], (), b"x", deep, loop, float("nan"))
    for name, asked in (("C01", "buy_bound"), ("B01", "deliverable_by")):
        paper, _ = start(sp, name)
        good = paper.answer("D0", D0)
        broken = [*junk, {}, {asked: good[asked]}, {**good, "note": None}]
        broken += [{**good, asked: value} for value in junk]
        broken += [{**good, asked: {**good[asked], "note": 1}}]
        for key, right in good[asked].items():
            broken.append({**good, asked: {k: v for k, v in good[asked].items() if k != key}})
            broken += [{**good, asked: {**good[asked], key: value}} for value in (None, *junk, [right], {key: right})]
        for answers in broken:
            refused(pp, paper, answers)
        expect(outcome(pp, paper), "BUY_WITHIN_CASH_BOUND" if name == "C01" else outcome(pp, start(sp, name)[0]))


def extra_wrong_types_everywhere(pp, sp):
    """Quyết định sai kiểu hay lồng sâu ở bất kỳ ô nào: dừng ở cửa một, sổ nạp lại trả như sổ đang chạy."""
    deep = 1
    for _ in range(30):
        deep = [deep]
    for name in ("C01", "B01"):
        _, good = start(sp, name)
        for key in (*good, "voluntary_sell_qty", "note"):
            for value in (deep, {}, 1.5, True, "\ud83d\ude00" if key in ("buy", "cap", "authorized_reduce_qty", "voluntary_sell_qty", "info") else [None]):
                paper, decision = start(sp, name, **{key: value})
                asked = decision["decision_id"] if key == "decision_id" else "D0"
                twin = sp.StatePaper.load(paper.dump())
                desk = Desk(paper)
                got = pp.submit(desk, asked, "E1", D0)
                expect([got["error"], pp.submit(twin, asked, "E1", D0)], ["Q07_INPUT_INVALID", got])
                expect([desk.looked, desk.asked, desk.sent], [0, 0, []])
                expect(twin.dump() == paper.dump(), True)
                expect(pp.plan(None, paper.decision(asked)["decision"], 0, D0, pp.NO_ANSWER)["error"], "Q07_INPUT_INVALID")


def extra_odd_text(pp, sp):
    """K8: mã có cặp thay thế tách đôi thì hỏi, lập và gửi vẫn khớp nhau, viết tách hay viết liền đều như một."""
    for name in ("C01", "B01"):
        made = []
        for asked in ("D\ud83d\ude00", "D\U0001f600"):
            made.append(pp.submit(start(sp, name, decision_id="D\ud83d\ude00")[0], asked, "E" + asked, D0))
            expect([made[-1]["message"]["decision_id"], made[-1]["receipt"]["committed"]], ["D\U0001f600", True])
        expect(made[0], made[1])


def extra_m5(pp, sp):
    """Gửi D1 trước giờ đã đăng ký một giây: như chưa có, dù mở trọn danh sách hay đăng ký dần. Muộn hơn thì Q12 báo lỗi."""
    rules, case = find("C01")
    slot = case["opening"]["decision_schedule"][1]["at"]
    expect(slot, D1)
    first = {**case["q07_decisions"][0], "decision_id": "D0"}
    later = {**first, "decision_id": "D1", "intent_expires_at": case["opening"]["decision_schedule"][1]["intent_expires_at"]}
    full = sp.StatePaper.open(case["opening"], rules, [first, later])
    slow = sp.StatePaper.open(case["opening"], rules, [first])
    for paper in (full, slow, sp.StatePaper.load(full.dump())):
        before = paper.dump()
        for early in (D0, D1.replace("09:05:00", "09:04:59")):
            for answers in (None, pp.NO_ANSWER):
                try:
                    pp.submit(paper, "D1", "E1", early, answers)
                except pp.PlanPaperError:
                    expect(paper.dump() == before, True)
                else:
                    raise AssertionError("thấy quyết định trước giờ đăng ký")
    slow.register(later, slot)
    expect(outcome(pp, full, "D1", D1.replace("09:05:00", "09:05:01")), "Q07_INPUT_INVALID")
    expect([outcome(pp, full, "D1", D1), outcome(pp, slow, "D1", D1)], ["BUY_WITHIN_CASH_BOUND"] * 2)
    # `plan` nhận thẳng quyết định thì giữ mã lỗi của hợp đồng khi `at` khác giờ trong lịch.
    expect(pp.plan(full.state(), later, 1, D1.replace("09:05:00", "09:04:59"), pp.NO_ANSWER)["error"], "Q07_INPUT_INVALID")


def extra_need_without_cap(pp, sp):
    """N dương không có trần, đủ giá: chỉ phép kiểm liên kết với `cap` chặn được."""
    expect(outcome(pp, start(sp, "E10", limit_price="10000")[0]), "Q07_INPUT_INVALID")


def extra_skipped_period(pp, sp):
    """K7: kỳ đầu không phát quyết định thì D1 vẫn đứng ở vị trí thứ hai, không còn kỳ nào sau nó."""
    rules, case = find("G19")
    paper = sp.StatePaper.open(case["opening"], rules)
    second = case["opening"]["decision_schedule"][1]["at"]
    decision = {**case["q07_decisions"][1], "decision_id": "D1"}
    paper.register(decision, second)
    paper.apply("SETTLE", "E0", second, {"fill_id": "A"})
    expect(outcome(pp, paper, "D1", second), "INDEPENDENT_RISK_REDUCTION")


def extra_foreign_answer(pp, sp):
    """Đổi riêng từng ô của câu trả lời thật, kể cả đổi mỗi kiểu số, thì cả `submit` lẫn `plan` đều phải thấy."""
    changed = {"history_id": "other", "branch_id": "other", "state_ref": "other", "decision_id": "other", "qty": 100000,
               "by": D1, "limit_price": "9999", "S": 123400, "due_by_qty": 123400, "source_shortfall_qty": 123400}
    for name, asked in (("C01", "buy_bound"), ("B01", "deliverable_by")):
        paper, _ = start(sp, name)
        good = paper.answer("D0", D0)
        for key, right in good[asked].items():
            values = [changed[key]] if key in changed else {"ENOUGH", "SHORT", "UNCLEAR"} - {right} if key == "status" else []
            for value in (*values, *((float(right), str(right)) if type(right) is int else ())):
                refused(pp, paper, {**good, asked: {**good[asked], key: value}})
        expect(pp.submit(paper, "D0", "E1", D0, good)["receipt"]["committed"], True)


def two_books(sp, first, second):
    """Hai sổ mở cùng tên nhánh, cùng quyết định, chỉ khác mở đầu hoặc quy tắc. Đầu chuỗi đều là H0."""
    papers = [sp.StatePaper.open(opening, rules, decisions) for opening, rules, decisions in (first, second)]
    expect(papers[0].state()["head"], papers[1].state()["head"])
    return papers


def extra_other_image(pp, sp):
    """C2 vòng 1: hai ảnh cùng `head` mà khác nội dung. Câu trả lời của ảnh kia đúng mọi nhãn nhưng không phải của ảnh này."""
    rules, case = find("C01")
    due, early, late = "2031-01-08T09:00:00+07:00", "2031-01-08T09:05:00+07:00", "2031-01-08T09:05:01+07:00"
    rules = {**rules, "match_calendars": {"DAY": [["2031-01-07T09:00:00+07:00", "2031-01-07T15:00:00+07:00"], [late, late]]}}
    seed = case["opening"]
    opening = {**seed, "decision_schedule": [{"at": early, "intent_expires_at": early}, {"at": late, "intent_expires_at": late}],
               "balances": {**seed["balances"], "Qs": 0, "S": 0, "Q": 100, "NAV": "0"}}
    decision = {**case["q07_decisions"][0], "decision_id": "D0", "intent_expires_at": early, "buy": None,
                "cap": 0, "by": late, "authorized_reduce_qty": 100}
    # Một sổ ghi tất toán, sổ kia chỉ chứng nhận nguồn, cùng mã sự kiện: S khác nhau.
    ready, waiting = two_books(sp, *[(opening, rules, [decision])] * 2)
    ready.apply("SETTLE", "E", due, {"fill_id": "A"})
    waiting.apply("FEED_COMPLETE", "E", due, {"through": due, "fills": []})
    expect([ready.state()["head"], waiting.state()["head"]], ["E", "E"])
    answers = [paper.answer("D0", early) for paper in (ready, waiting)]
    expect([a["deliverable_by"]["status"] for a in answers], ["ENOUGH", "UNCLEAR"])
    refused(pp, ready, answers[1], at=early)
    refused(pp, waiting, answers[0], at=early)
    for paper, answer, reason in ((ready, answers[0], "WINDOW_AT_LATER_DECISION_ONLY"), (waiting, answers[1], "DELIVERY_UNCLEAR_BY_DEADLINE")):
        expect(pp.submit(paper, "D0", "E1", early, answer)["message"]["reason"], reason)
    # Cùng S, khác ngày khoản mua về: chỉ B(H) và trạng thái khác nhau.
    fill = {**opening["fills"][0], "matched_at": "2031-01-07T09:00:00+07:00", "due_at": "2031-01-09T09:00:00+07:00"}
    soon, later = two_books(sp, (opening, rules, [decision]), ({**opening, "fills": [fill]}, rules, [decision]))
    answers = [paper.answer("D0", early) for paper in (soon, later)]
    expect([(a["deliverable_by"]["S"], a["deliverable_by"]["due_by_qty"]) for a in answers], [(0, 100), (0, 0)])
    refused(pp, soon, answers[1], at=early)
    refused(pp, later, answers[0], at=early)


def extra_other_fee(pp, sp):
    """C3 vòng 1: hai sổ cùng nhãn, khác mức phí. `submit` đối chiếu cận chi với sổ. `plan` không có mức phí nên không thấy."""
    rules, case = find("C01")
    decision = {**case["q07_decisions"][0], "decision_id": "D0"}
    balances = {**case["opening"]["balances"], "C": "1001000", "P": "0", "Qb": 0, "Q": 100, "NAV": "0"}
    opening = {**case["opening"], "fills": [], "balances": balances}
    cheap, dear = two_books(sp, *[(opening, {**rules, "rule_id": name, "fee_rate": fee}, [decision])
                                  for name, fee in (("R1", "0.001"), ("R2", "0.002"))])
    answers = [paper.answer("D0", D0) for paper in (cheap, dear)]
    expect([a["buy_bound"]["buy_bound"] for a in answers], ["1001000", "1002000"])
    refused(pp, cheap, answers[1], plan_sees=False)
    refused(pp, dear, answers[0], plan_sees=False)
    for paper, answer, reason in ((cheap, answers[0], "BUY_WITHIN_CASH_BOUND"), (dear, answers[1], "CASH_BELOW_BOUND_WAIT_AUTHORIZED")):
        got = pp.submit(paper, "D0", "E1", D0, answer)
        expect([got["message"]["reason"], got["receipt"]["committed"]], [reason, True])


def extra_shared_constant(pp, sp):
    """`NO_ANSWER` là dict nên người gọi sửa được. Sửa rồi thì nó chỉ là câu trả lời người ấy đưa, không đổi cách mã nhận ra thiếu."""
    asks = (("C01", {}), ("B01", {}), ("C01", {"buy": None}), ("C01", {"limit_price": "0"}), ("C01", {"info": None}))
    for name in ("C01", "B01"):
        foreign = start(sp, name, decision_id="D9")[0].answer("D9", D0)
        clean = [[pp.submit(start(sp, n, **c)[0], "D0", "E1", D0, given) for given in (None, dict.fromkeys(pp.NO_ANSWER))] for n, c in asks]
        kept = dict(pp.NO_ANSWER)
        pp.NO_ANSWER.update(foreign)
        try:
            expect([[pp.submit(start(sp, n, **c)[0], "D0", "E1", D0, given) for given in (None, dict.fromkeys(kept))] for n, c in asks], clean)
            for n, c in asks[:3]:
                refused(pp, start(sp, n, **c)[0], pp.NO_ANSWER)
        finally:
            pp.NO_ANSWER.update(kept)
    # Đúng cảnh người săn lỗi nêu: sửa hằng bằng câu của sổ khác phí, mọi nhãn đều đúng.
    paper, _ = start(sp)
    good = paper.answer("D0", D0)
    pp.NO_ANSWER["buy_bound"] = {**good["buy_bound"], "buy_bound": "1002000"}
    try:
        refused(pp, paper, pp.NO_ANSWER, plan_sees=False)
    finally:
        pp.NO_ANSWER["buy_bound"] = None


def extra_low_bound(pp, sp):
    """Phí không âm nên cận chi không thể nhỏ hơn lượng nhân giá giới hạn. Bằng thì được, đó là khi phí bằng 0."""
    rules, case = find("C01")
    balances = {**case["opening"]["balances"], "C": "9000000000000000000000", "P": "0", "Qb": 0, "Q": 100, "NAV": "0"}
    balances["cash_available"] = balances["C"]
    opening = {**case["opening"], "fills": [], "balances": balances}
    for limit, low, exact in (("10000", "999999.9999", "1000000"), ("10000.5", "1000049", "1000050"),
                              ("90071992547409.93", "9007199254740992.999", "9007199254740993")):
        decision = {**case["q07_decisions"][0], "decision_id": "D0", "limit_price": limit}
        paper = sp.StatePaper.open(opening, {**rules, "fee_rate": "0"}, [decision])
        good = paper.answer("D0", D0)
        expect(good["buy_bound"]["buy_bound"], exact)
        for bound in (low, "0", "1"):
            refused(pp, paper, {**good, "buy_bound": {**good["buy_bound"], "buy_bound": bound}})
        expect(pp.plan(paper.state(), decision, 0, D0, good)["message"]["action"], "BUY")
        expect(pp.submit(paper, "D0", "E1", D0, good)["receipt"]["reason"], "RESERVED")


def extra_silent_book(pp, sp):
    """Sổ không trả lời được thì không có gì để đối chiếu: câu người gọi đưa vào bị từ chối, còn hai ô null vẫn là thiếu trả lời."""
    for name in ("C01", "B01"):
        paper, _ = start(sp, name)
        desk, good, before = Desk(paper), paper.answer("D0", D0), paper.dump()
        desk.no_answer = True
        try:
            pp.submit(desk, "D0", "E1", D0, good)
        except pp.ReadLinkError:
            expect([paper.dump() == before, desk.sent], [True, []])
        else:
            raise AssertionError("tin câu trả lời mà sổ không xác nhận")
        desk.asked = 0
        expect(pp.submit(desk, "D0", "E1", D0, dict(pp.NO_ANSWER))["message"]["reason"], "SOURCE_ANSWER_MISSING")
        expect(desk.asked, 0)


EXTRA = {k.removeprefix("extra_"): v for k, v in list(globals().items()) if k.startswith("extra_")}


# --- unittest ------------------------------------------------------------------------------------

class PlanTests(unittest.TestCase):
    def test_every_locked_case(self):
        self.assertEqual(len(cases()), 309)
        for name, (rules, case) in cases().items():
            with self.subTest(case=name):
                run_case(plan_paper, state_paper, rules, case)

    def test_answer_lost_on_the_way(self):
        """Q12 đã hỏi mà không nhận được trả lời thì kết quả như khi biết trước là thiếu."""
        for name, (rules, case) in cases().items():
            if any(s["input"].get("q13_answer") for s in case["steps"]):
                with self.subTest(case=name):
                    run_case(plan_paper, state_paper, rules, case, lost_on_the_way=True)

    def test_plan_steps_of_g3a(self):
        plans = 0
        for name, (_, rules, case) in g3a_cases().items():
            with self.subTest(case=name):
                run_case(plan_paper, state_paper, rules, case)
                plans += sum(s["kind"] == "PLAN" for s in case["steps"])
        self.assertGreaterEqual(plans, 8)

    def test_every_image(self):
        self.assertEqual(len(images()), 24)
        for name, image in images().items():
            with self.subTest(image=name):
                run_image(plan_paper, state_paper, image)

    def test_nav_checks(self):
        nav = load("ANH_D1")["nav_check"]
        after = nav["balances_after"]
        held = after["Qs"]
        image = next(iter(images().values()))["state"]
        opening = {**{k: image[k] for k in (*KEEP, "feed_complete_through", "match_calendar")}, "head": "H0", "seq": 0, "fills": [],
                   "markets": nav["markets"], "balances": {**after, "Q": held, "S": held, "cash_available": after["C"], "NAV": "0"}}
        self.assertEqual(len(nav["checks"]), 8)
        for item in nav["checks"]:
            with self.subTest(check=item["check_id"]):
                paper = state_paper.StatePaper.open(opening, load("ANH_D1")["rules"])
                value = paper.snapshot(item["at"])["NAV"]
                mark = (state_paper._number(value) - state_paper._number(after["C"])) / held
                self.assertEqual({"mark_price": state_paper._text(mark), "NAV": value}, item["expected"])

    def test_extra_cases(self):
        for name, scenario in EXTRA.items():
            with self.subTest(case=name):
                scenario(plan_paper, state_paper)

    def test_warning_and_mandatory_quantity(self):
        """A.3 trên mọi thông điệp của bộ ca: cảnh báo khi và chỉ khi còn yêu cầu giảm, giảm bắt buộc đúng N."""
        seen = 0
        for _, case in cases().values():
            for step in case["steps"]:
                m = step["expected"].get("message") if step["kind"] == "PLAN" else None
                if m is not None:
                    seen += 1
                    self.assertEqual(m["warning"] is not None, m["required_qty"] > 0)
                    self.assertFalse(m["action"] == "REDUCE" and m["required_qty"] and m["qty"] != m["required_qty"])
        self.assertEqual(seen, 278)

    def test_plan_is_pure(self):
        paper, decision = start(state_paper)
        inputs = [paper.state(), decision, 0, D0, paper.answer("D0", D0)]
        kept = deepcopy(inputs)
        first = plan_paper.plan(*inputs)
        self.assertEqual(plan_paper.plan(*inputs), first)
        first["reads"]["buy_bound"].clear()
        first["message"].clear()
        self.assertEqual(inputs, kept)
        self.assertEqual(plan_paper.NO_ANSWER, {"deliverable_by": None, "buy_bound": None})

    def test_callers_duty(self):
        paper, decision = start(state_paper)
        before = paper.dump()
        for name in ("D9", 7, None, "d0"):
            with self.assertRaises(plan_paper.PlanPaperError):
                plan_paper.submit(paper, name, "E1", D0)
        for position in (-1, 2, True, None, "0", 0.0):
            with self.assertRaises(plan_paper.PlanPaperError):
                plan_paper.plan(paper.state(), decision, position, D0, plan_paper.NO_ANSWER)
        self.assertEqual(paper.dump(), before)

    def test_source_reads_nothing_outside(self):
        tree = ast.parse(SOURCES[0])
        self.assertFalse([n for n in ast.walk(tree) if isinstance(n, ast.Import)])
        self.assertEqual({n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}, {"decision_support.state_paper"})
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        self.assertFalse(names & {"open", "now", "today", "float", "round", "exec", "eval", "__import__", "input", "print", "rows", "snapshot", "_book"})
        self.assertFalse(re.search(r"case_id|expected|SYNTH_ISS3|TTC_G3b", SOURCES[0]))


class MutantTests(unittest.TestCase):
    def test_table_is_complete(self):
        self.assertEqual(len(listed_mutants()), 194)
        self.assertEqual(set(MUTANTS), set(listed_mutants()))

    def test_every_listed_mutant_is_caught_in_time(self):
        for name in MUTANTS:
            with self.subTest(mutant=name):
                caught = caught_at(name)
                self.assertIsNotNone(caught, "bản sai lọt")
                self.assertLessEqual(caught[1], listed_mutants()[name][1])

    def test_own_mutants_are_caught(self):
        for name, (where, edits) in OWN_MUTANTS.items():
            with self.subTest(mutant=name):
                pp, sp = mutant(edits)
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError, pp.ReadLinkError)):  # ném lỗi ra ngoài cũng là sai
                    EXTRA[where](pp, sp) if where in EXTRA else run_case(pp, sp, *find(where))


if __name__ == "__main__":
    unittest.main()
