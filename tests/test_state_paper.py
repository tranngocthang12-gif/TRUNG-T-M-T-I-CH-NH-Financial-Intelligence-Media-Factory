"""G3a · Q13 · Bộ kiểm của decision_support/state_paper.py theo hợp đồng docs/hop_dong_gd1/G3a.

* Dấu SHA-256 của tệp hợp đồng được so trước, sai thì không nạp ca nào.
* 451 ca bổ sung, bộ G (29 nhánh), bộ V (23 nhánh): so đủ khóa, kiểu và giá trị của từng bước, cả dòng sổ.
* Bước PLAN: G3a chưa có Q12 nên đưa thẳng `expected.message` vào `apply("MESSAGE", ...)` và so `reads` bằng
  `answer`. Việc Q12 lập đúng thông điệp do G3b kiểm trọn. Khi `q13_answer` là MISSING thì Q12 không nhận
  được câu trả lời, `reads` trong ca không phải đầu ra của Q13 nên không so. V04, V11, V12 dừng ở Q12,
  không gửi gì sang Q13, nên ở đây chỉ so số dư.
* Bản sai của ban_sai.md: mỗi bản là một lần thay chữ trong mã, tắt phép tự đối soát của mã để chính các ca
  phải bắt được, chạy đúng cặp ca mà bảng nêu.
"""

import ast
from contextlib import suppress
from copy import deepcopy
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import types
import unittest

from decision_support import state_paper

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs" / "hop_dong_gd1" / "G3a"
SOURCE = Path(state_paper.__file__).read_text(encoding="utf-8")
SEVEN = ("C", "P", "R", "J", "Qs", "Qb", "Qd")
T = "2031-01-07T{}+07:00".format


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
        files[name.removeprefix("./")] = data
    return files


@lru_cache(None)
def cases():
    """case_id -> (bộ, rules, ca). Các bộ dùng chung một bảng quy tắc."""
    found = {}
    for suite, name in (("SCA", "ca_bo_sung.json"), ("G", "nguon/8179999132.json"),
                        ("G", "nguon/8179999747.json"), ("V", "nguon/V.json")):
        data = json.loads(contract()[name])
        for case in data["cases"]:
            assert case["case_id"] not in found
            found[case["case_id"]] = (suite, data["rules"], case)
    return found


# --- Chạy một ca --------------------------------------------------------------------------------

class Mismatch(AssertionError):
    def __init__(self, step, field, got=None, want=None):
        super().__init__(f"bước {step}, {field}: ra {got!r}, đúng là {want!r}")
        self.step, self.field = step, field


def same(a, b):
    """Bằng nhau cả khóa, kiểu và giá trị: true không phải 1, 1 không phải 1.0."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(map(same, a, b))
    if type(a) is dict and type(b) is dict:
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def check(step, field, got, want):
    if not same(got, want):
        raise Mismatch(step, field, got, want)


def check_new_line(step, added, link, event, receipt, after):
    """Một lần ghi thêm đúng một dòng, chỉ có bảy số dư, không có NAV, nối dấu băm dòng trước."""
    lines = added.decode("ascii").splitlines()
    check(step, "số dòng thêm", len(lines), 1)
    row = json.loads(lines[0])
    digest = row.pop("hash")
    text = json.dumps(row, sort_keys=True, separators=(",", ":"))
    check(step, "dấu băm dòng", digest, sha256(text.encode("ascii")).hexdigest())
    kind, event_id, at, payload = event
    check(step, "dòng sổ", row, {
        "seq": receipt["seq"], "head": receipt["head"], "event_id": event_id, "kind": kind, "at": at,
        "payload": payload["message"] if kind == "MESSAGE" else payload, "receipt": receipt,
        "balances": {k: after[k] for k in SEVEN}, "prev": link})
    return digest


def last_hash(paper):
    return [r for r in paper.rows() if r["kind"] != "DECISION"][-1]["hash"]


def run_case(sp, rules, case, reload=False, lazy=False, heard=None):
    """Chạy trọn một ca trên mô-đun `sp`. Lệch chỗ nào thì ném Mismatch tại đó."""
    step = 0
    try:
        waiting = list(zip(case["q07_decisions"], case["opening"]["decision_schedule"])) if lazy else []
        paper = sp.StatePaper.open(case["opening"], rules, *(() if lazy else (case["q07_decisions"],)))
        link = last_hash(paper)
        for step, item in enumerate(case["steps"], 1):
            kind, event_id, at, given, want = (item[k] for k in ("kind", "event_id", "at", "input", "expected"))
            while waiting and waiting[0][1]["at"] <= at:
                decision, slot = waiting.pop(0)
                paper.register(decision, slot["at"])
            if reload:
                paper = sp.StatePaper.load(paper.dump())
            before, state, receipt = paper.dump(), paper.state(), None
            if heard is not None:  # hỏi mọi quyết định của ca ở mọi bước, kể cả quyết định chưa tới giờ
                heard.append([paper.answer(d.get("decision_id"), at) for d in case["q07_decisions"]])
            if "reads" in want and given.get("q13_answer") != "MISSING":
                check(step, "reads", paper.answer(given["decision_id"], at), want["reads"])
                check(step, "sổ sau khi đọc", paper.dump() == before, True)
                check(step, "trạng thái sau khi đọc", paper.state(), state)
            if kind == "PLAN":
                kind, given = "MESSAGE", {"message": want["message"]}
            if kind != "READ_ONLY" and given != {"message": None}:
                receipt = paper.apply(kind, event_id, at, given)
            check(step, "receipt", receipt, want["receipt"])
            check(step, "after", paper.snapshot(at), want["after"])
            if receipt and receipt["committed"]:
                check(step, "byte cũ giữ nguyên", paper.dump().startswith(before), True)
                link = check_new_line(step, paper.dump()[len(before):], link,
                                      (kind, event_id, at, given), receipt, want["after"])
            else:
                check(step, "sổ khi không ghi", paper.dump() == before, True)
                check(step, "trạng thái khi không ghi", paper.state(), state)
        step += 1
        for decision, slot in waiting:
            paper.register(decision, slot["at"])
        for grade in case.get("q14", ()):
            check(step, "q14", sp.grade_deadlines(paper.rows(), **grade["input"]), grade["expected"])
        again = sp.StatePaper.load(paper.dump())
        check(step, "dựng lại", [again.rows(), again.state(), again.snapshot(at)],
              [paper.rows(), paper.state(), paper.snapshot(at)])
        return paper
    except Mismatch:
        raise
    except Exception as error:
        raise Mismatch(step, type(error).__name__, str(error)) from error


def ledger_bytes(paper):
    """Chỉ các dòng của sổ sự kiện, không lấy dòng DECISION."""
    return [line for line in paper.dump().splitlines() if b'"kind":"DECISION"' not in line]


# --- Ca thêm ngoài hợp đồng: K1–K5, K7 và các chỗ đã nêu lúc khóa ---------------------------------

def base(name="SCA018", **changes):
    """Mở đầu, quy tắc, quyết định lấy từ một ca đã khóa, cho phép đổi vài trường của D0."""
    _, rules, case = cases()[name]
    decisions = deepcopy(case["q07_decisions"])
    decisions[0].update(changes)
    return deepcopy(case["opening"]), deepcopy(rules), decisions


def message(name="SCA018", **changes):
    return {**deepcopy(cases()[name][2]["steps"][0]["input"]["message"]), **changes}


def fill(fill_id, qty=100, price="10000", at=T("10:00:00"), side="BUY", order="O/P/D0"):
    return dict(fill_id=fill_id, order_id=order, side=side, qty=qty, price=price, matched_at=at)


def verdict(receipt):
    return receipt["verdict"] + " / " + receipt["reason"]


def expect(got, want):
    if not same(got, want):
        raise AssertionError(f"ra {got!r}, đúng là {want!r}")


def extra_k1(sp):
    opening, rules, decisions = base()
    first = {k: opening["fills"][0][k] for k in fill("")}
    paper = sp.StatePaper.open(opening, rules, decisions)
    expect(verdict(paper.apply("FILL", "E1", T("09:05:00"), first)), "REPLAY / SAME_FILL")
    paper.apply("SETTLE", "E2", "2031-01-08T09:00:00+07:00", {"fill_id": "A"})
    expect(verdict(paper.apply("FILL", "E3", "2031-01-08T09:00:00+07:00", first)), "REPLAY / SAME_FILL")
    expect(verdict(paper.apply("FILL", "E4", "2031-01-08T09:00:00+07:00", {**first, "price": "9999"})),
           "HALTED / LATE_FILL_CONFLICT")


def extra_k2(sp):
    paper = sp.StatePaper.open(*base())
    wrapped = {"message": message(), "note": [1], "qty": False}
    expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), wrapped)), "APPLIED / RESERVED")
    expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})), "REPLAY / SAME_EVENT")


def extra_k3(sp):
    paper = sp.StatePaper.open(*base())
    good = {"MESSAGE": {"message": message()}, "FILL": fill("X"), "EXPIRE": {"order_id": "O/P/D0"},
            "FEED_COMPLETE": {"through": T("09:05:00"), "fills": []}, "SETTLE": {"fill_id": "A"}}
    for kind, payload in good.items():
        for event_id in ("", None, 5, True, ["E1"], {}):
            receipt = paper.apply(kind, event_id, T("09:05:00"), payload)
            expect(verdict(receipt), "REFUSED / TYPE_INVALID")
            expect(receipt["source_reason"], "BUY_WITHIN_CASH_BOUND" if kind == "MESSAGE" else None)


def extra_k4(sp):
    """Khớp ở phiên 3, hạn là phiên 5 không có trong `rules.sessions`."""
    late = "2031-01-09T{}+07:00".format
    opening, rules, decisions = base(intent_expires_at=late("15:00:00"))
    opening["decision_schedule"] = [{"at": late("09:05:00"), "intent_expires_at": late("15:00:00")},
                                    {"at": late("14:00:00"), "intent_expires_at": late("15:00:00")}]
    decisions.append({**decisions[0], "decision_id": "D1", "buy": None, "cap": 0, "authorized_reduce_qty": 500,
                      "by": "2031-01-10T15:00:00+07:00"})
    paper = sp.StatePaper.open(opening, rules, decisions)
    paper.apply("MESSAGE", "E1", late("09:05:00"), {"message": message(expires_at=late("15:00:00"))})
    expect(verdict(paper.apply("FILL", "E2", late("10:00:00"), fill("X", at=late("10:00:00")))),
           "PARTIAL_FILL / BUY_PARTIAL")
    expect(paper.state()["pending_buys"], [{"fill_id": "A", "qty": 100, "due_at": "2031-01-08T09:00:00+07:00"},
                                           {"fill_id": "X", "qty": 100, "due_at": None}])
    expect(paper.answer("D1", late("14:00:00"))["deliverable_by"]["due_by_qty"], 100)
    expect(verdict(paper.apply("SETTLE", "E3", "2031-01-13T09:00:00+07:00", {"fill_id": "X"})), "REFUSED / NOT_DUE")
    expect(sp.StatePaper.load(paper.dump()).state(), paper.state())


def extra_k5(sp):
    for changes, want in ((dict(), "APPLIED / SELL_ORDER_OPEN"),
                          (dict(cap=None, by=None), "REFUSED / NOT_AUTHORIZED"),
                          (dict(authorized_reduce_qty=None), "REFUSED / NOT_AUTHORIZED"),
                          (dict(authorized_reduce_qty=True), "REFUSED / NOT_AUTHORIZED"),
                          (dict(authorized_reduce_qty="200"), "REFUSED / NOT_AUTHORIZED")):
        paper = sp.StatePaper.open(*base("SCA076", **changes))
        expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message("SCA076")})), want)


def extra_no_order_false(sp):
    name, step = "SCA302", 2
    steps = cases()[name][2]["steps"]
    good = steps[step]["input"]["message"]
    for qty, want in ((False, "REFUSED / TYPE_INVALID"), (0, "NO_ORDER / NO_ORDER_RECORDED")):
        paper = sp.StatePaper.open(*base(name))
        for s in steps[:step]:
            paper.apply(s["kind"], s["event_id"], s["at"], s["input"])
        expect(verdict(paper.apply("MESSAGE", "E9", steps[step]["at"], {"message": {**good, "qty": qty}})), want)


def extra_strange_payloads(sp):
    """Nội dung lạ luôn trả TYPE_INVALID, không ném lỗi, không ghi."""
    paper = sp.StatePaper.open(*base())
    before = paper.dump()
    junk = (None, [], "x", 5, {}, True, 1.5, [[]], {"message": None}, {"message": []}, {"message": {}},
            {"message": {"reason": 5}}, {1: 2}, float("nan"), object())
    for kind in ("MESSAGE", "FILL", "FEED_COMPLETE", "EXPIRE", "SETTLE"):
        for payload in junk:
            expect(verdict(paper.apply(kind, "E1", T("09:05:00"), payload)), "REFUSED / TYPE_INVALID")
    for fills in (5, [5], [None], [[]], ["X"], "X", {}, {"X": fill("X")}, [fill("X"), 5], [fill("X"), {}]):
        receipt = paper.apply("FEED_COMPLETE", "E1", T("09:05:00"), {"through": T("09:05:00"), "fills": fills})
        expect(verdict(receipt), "REFUSED / TYPE_INVALID")
    for key in message():
        for value in ([], {}, 1.5, float("inf"), object()):
            receipt = paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message(**{key: value})})
            expect(verdict(receipt), "REFUSED / TYPE_INVALID")
    for kind in ("READ_ONLY", "PLAN", "message", "", None, 5, [], {}):
        expect(verdict(paper.apply(kind, "E1", T("09:05:00"), {})), "REFUSED / TYPE_INVALID")
    expect(paper.dump() == before, True)


def extra_smaller_reduce_keeps_its_size(sp):
    """C6: quyền 200, gửi 100 thì lệnh mang đúng 100, không tự nâng lên 200."""
    paper = sp.StatePaper.open(*base("L165-12"))
    paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message("L165-12")})
    sell = fill("X", 200, side="SELL")
    expect(verdict(paper.apply("FILL", "E2", T("10:00:00"), sell)), "REFUSED / FILL_EXCEEDS_ORDER")
    expect(verdict(paper.apply("FILL", "E2", T("10:00:00"), {**sell, "qty": 100})), "FULL_FILL / SELL_COMPLETE")


def extra_voluntary_types(sp):
    """V5 dẫn V2(a): quyết định gốc sai kiểu ở bất kỳ trường nào thì không cấp quyền bán."""
    good = cases()["SCA085"][2]["q07_decisions"][0]
    info = good["info"]
    for changes, want in ((dict(), "APPLIED / SELL_ORDER_OPEN"),
                          (dict(info=None), "REFUSED / NOT_AUTHORIZED"),
                          (dict(info={**info, "allow_wait": 1}), "REFUSED / NOT_AUTHORIZED"),
                          (dict(info={**info, "budget_points": -1}), "REFUSED / NOT_AUTHORIZED"),
                          (dict(voluntary_sell_qty="200"), "REFUSED / NOT_AUTHORIZED")):
        paper = sp.StatePaper.open(*base("SCA085", **changes))
        expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message("SCA085")})), want)


def refuses(sp, call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except sp.StatePaperError:
        return
    raise AssertionError(f"phải ném StatePaperError: {args!r:.200}")


def extra_register(sp):
    opening, rules, (d0,) = base()
    first, second = (slot["at"] for slot in opening["decision_schedule"])
    d1 = {**d0, "decision_id": "D1", "price_ref": "M1", "intent_expires_at": "2031-01-08T15:00:00+07:00"}
    paper = sp.StatePaper.open(opening, rules)
    expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})), "REFUSED / LINEAGE_MISMATCH")
    start = ledger_bytes(paper), paper.state(), paper.snapshot(T("09:05:00"))
    expect(paper.register(d0, first), None)
    expect((ledger_bytes(paper), paper.state(), paper.snapshot(T("09:05:00"))) == start, True)
    expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})), "APPLIED / RESERVED")
    full = sp.StatePaper.open(opening, rules, [d0, d1])
    full.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})
    expect(ledger_bytes(full) == ledger_bytes(paper), True)
    before = paper.dump(), paper.state()
    paper.register(json.loads(json.dumps(d0, sort_keys=True)), first)
    for decision, at in (({**d0, "buy": 200}, first), ({**d0, "buy": 200}, second), (d0, second), (d1, first), ([d0], second),
                         ({**d1, "buy": float("nan")}, second), ({**d1, "decision_id": "D-SEED"}, second),
                         (d1, "2031-01-08T09:05:01+07:00"), (d1, None), (d1, 1), (d1, [second])):
        refuses(sp, paper.register, decision, at)
    expect((paper.dump(), paper.state()) == before, True)
    paper.register(d1, second)
    refuses(sp, paper.register, {**d0, "decision_id": "D2"}, second)
    marks = [(r["at"], r["head"], r["seq"], r["decision"]["decision_id"])
             for r in paper.rows() if r["kind"] == "DECISION"]
    expect(marks, [[first, "H0", 0, "D0"], [second, "E1", 1, "D1"]])
    expect(len(paper.rows(0)), 2)
    expect(sp.StatePaper.load(paper.dump()).dump() == paper.dump(), True)
    d1["buy"] = 999  # sửa đối tượng của người gọi không động tới sổ
    expect(sp.StatePaper.load(paper.dump()).rows(), paper.rows())
    refuses(sp, sp.StatePaper.open, opening, rules, [d0, {**d0, "buy": 100}])
    refuses(sp, sp.StatePaper.open, opening, rules, [d0, {**d0, "decision_id": "D1"}, {**d0, "decision_id": "D2"}])
    refuses(sp, sp.StatePaper.open, opening, rules, [{**d0, "decision_id": "D-SEED"}])
    refuses(sp, sp.StatePaper.open, opening, rules, d0)


def extra_k7(sp):
    """Kỳ đầu không phát quyết định. D1 mang giờ kỳ hai, không bị coi là quyết định của kỳ đầu."""
    opening, rules, (d0,) = base()
    first, second = (slot["at"] for slot in opening["decision_schedule"])
    expect([first, second], ["2031-01-07T09:05:00+07:00", "2031-01-08T09:05:00+07:00"])
    d1 = {**d0, "decision_id": "D1", "price_ref": "M1", "intent_expires_at": "2031-01-08T15:00:00+07:00", "buy": None,
          "cap": 200, "by": "2031-01-08T11:00:00+07:00", "authorized_reduce_qty": 200}
    paper = sp.StatePaper.open(opening, rules)
    paper.register(d1, second)
    refuses(sp, paper.register, d0, first)
    expect(sp.grade_deadlines(paper.rows(), T("12:00:00"), "H0", 0), {"Q_T": 400, "deadline_records": []})
    after = sp.grade_deadlines(paper.rows(), "2031-01-08T15:00:00+07:00", "H0", 0)
    expect([(r["source_decision_id"], r["deadline"], r["cap"], r["status"]) for r in after["deadline_records"]],
           [["D1", d1["by"], 200, "UNKNOWN"]])
    reads = paper.answer("D1", second)
    alone = {**opening, "decision_schedule": opening["decision_schedule"][1:]}
    expect(reads, sp.StatePaper.open(alone, rules, [d1]).answer("D1", second))
    expect([reads["deliverable_by"][k] for k in ("qty", "by", "S", "due_by_qty")], [200, d1["by"], 300, 100])
    again = sp.StatePaper.load(paper.dump())
    expect([r["at"] for r in again.rows() if r["kind"] == "DECISION"], [second])
    expect([again.rows(), again.answer("D1", second)], [paper.rows(), reads])


def extra_question_before_registration(sp):
    """K7.4: trước giờ của D1 thì chưa thấy D1, kể cả một giây, dù mở sẵn cả danh sách. Đúng giờ thì thấy."""
    _, rules, case = cases()["SCA291"]
    slot = case["opening"]["decision_schedule"][1]["at"]
    just_before = slot.replace("09:05:00", "09:04:59")
    d0, d1 = case["q07_decisions"]
    buying = {**d1, "buy": 100, "cap": None, "by": None, "authorized_reduce_qty": None, "limit_price": "10000"}
    for later, asked in ((d1, "deliverable_by"), (buying, "buy_bound")):
        full = sp.StatePaper.open(case["opening"], rules, [d0, later])
        slow = sp.StatePaper.open(case["opening"], rules, [d0])
        for item in case["steps"][:6]:
            given = {"message": item["expected"]["message"]} if item["kind"] == "PLAN" else item["input"]
            kind = "MESSAGE" if item["kind"] == "PLAN" else item["kind"]
            expect(item["at"] < slot, True)
            expect(full.apply(kind, item["event_id"], item["at"], given), slow.apply(kind, item["event_id"], item["at"], given))
        name = later["decision_id"]
        for paper in (full, slow, sp.StatePaper.load(full.dump())):
            expect(paper.answer(name, just_before), {"deliverable_by": None, "buy_bound": None})
        slow.register(later, slot)
        reads = full.answer(name, slot)
        expect([k for k in reads if reads[k] is not None], [asked])
        expect(slow.answer(name, slot), reads)


def extra_same_id_any_type(sp):
    """K7.2 cho mọi giá trị JSON: cùng mã ở giờ khác thì báo lỗi và không đổi byte nào. Vắng mã thì không so."""
    opening, rules, (d0,) = base()
    first, second = (slot["at"] for slot in opening["decision_schedule"])
    odd = (1, 0, True, False, None, "", 1.5, [], [1], [True], ["1"], {}, {"a": 1}, {"a": True}, 10 ** 5000)
    for name in odd:
        paper = sp.StatePaper.open(opening, rules, [{**d0, "decision_id": name}])
        before = paper.dump()
        for again in ({**d0, "decision_id": name}, {**d0, "decision_id": name, "buy": 200}):
            refuses(sp, paper.register, again, second)
            refuses(sp, sp.StatePaper.open, opening, rules, [{**d0, "decision_id": name}, again])
        expect(paper.dump() == before, True)
        for other in odd:
            expect(paper.decision(other), {"at": first, "decision": {**d0, "decision_id": name}} if other is name else None)
            if other is not name:
                both = sp.StatePaper.open(opening, rules, [{**d0, "decision_id": name}, {**d0, "decision_id": other}])
                expect(both.decision(other)["at"], second)
                expect(sp.StatePaper.load(both.dump()).dump() == both.dump(), True)
        # Sổ ghép tay có hai dòng cùng mã, băm lại cho liền, cũng không nạp được.
        rows = paper.rows()
        twin = {**rows[-1], "at": second, "prev": rows[-1]["hash"]}
        twin["hash"] = sp._digest(twin)
        refuses(sp, sp.StatePaper.load, before + (sp._canon(twin) + "\n").encode("ascii"))
        expect(paper.answer(name, first), {"deliverable_by": None, "buy_bound": None})
    nameless = {k: v for k, v in d0.items() if k != "decision_id"}
    paper = sp.StatePaper.open(opening, rules, [nameless, nameless])
    expect(sp.StatePaper.load(paper.dump()).dump() == paper.dump(), True)
    expect([paper.decision(None), sp.StatePaper.open(opening, rules, [nameless, {**d0, "decision_id": None}]).decision(None)["at"]],
           [None, second])
    for strange in (float("nan"), object(), (1,), {1: 2}, {1}, b"D0"):
        expect(paper.decision(strange), None)


def extra_later_decision_keeps_the_grade(sp):
    """§6: đăng ký kỳ sau, dù mã sai kiểu, không đổi được kết quả đã chốt ở T. T sớm hơn kỳ ấy thì không đọc nó."""
    opening, rules, (d0,) = base()
    first, second = (slot["at"] for slot in opening["decision_schedule"])
    cut = {**d0, "buy": None, "cap": 200, "by": T("11:00:00"), "authorized_reduce_qty": 200}
    for name in ([True], {"a": [1]}, 7, None, "D1", KeyError):
        paper = sp.StatePaper.open(opening, rules, [cut])
        expect(verdict(paper.apply("FEED_COMPLETE", "F", T("12:00:00"), {"through": T("12:00:00"), "fills": []})), "APPLIED / FEED_CERTIFIED")
        graded = sp.grade_deadlines(paper.rows(), T("12:00:00"), "F", 1)
        expect([[r["status"], r["overdue_qty"]] for r in graded["deadline_records"]], [["OVERDUE", 200]])
        later = {**d0, "decision_id": name}
        if name is KeyError:
            del later["decision_id"]
        paper.register(later, second)
        expect(sp.grade_deadlines(paper.rows(), T("12:00:00"), "F", 1), graded)
        expect(sp.grade_deadlines(paper.rows(), "2031-01-08T15:00:00+07:00", "F", 1), graded)
    # Thông điệp dùng quyết định của giờ sau T thì thiếu quyết định đã dùng tại T, dù dòng ấy nằm sẵn trong sổ.
    paper = sp.StatePaper.open(opening, rules, [{**d0, "decision_id": "D9"}, d0])
    paper.apply("MESSAGE", "E1", first, {"message": message()})
    refuses(sp, sp.grade_deadlines, paper.rows(), T("12:00:00"), "E1", 1)


def extra_very_long_whole_numbers(sp):
    """Python chặn đổi số quá 4.300 chữ số sang chữ. `seq` và số phiên chờ dài hơn vẫn phải chạy đúng."""
    opening, rules, decisions = base("SCA018")
    last = 10 ** 4300 - 1
    paper = sp.StatePaper.open({**opening, "seq": last}, rules, decisions)
    seed = {k: opening["fills"][0][k] for k in sp._FILL_KEYS}
    halted = paper.apply("FILL", "H0", T("09:05:00"), {**seed, "price": "9999"})
    expect([verdict(halted), halted["head"], halted["seq"] == last + 1], ["HALTED / LATE_FILL_CONFLICT", "HALT/1" + "0" * 4300, True])
    expect(verdict(paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message("SCA018")})), "REFUSED / BRANCH_HALTED")
    expect(sp.StatePaper.load(paper.dump()).dump() == paper.dump(), True)

    opening, rules, decisions = base()
    calm = {**opening, "fills": [], "balances": {**opening["balances"], "P": "0", "Qb": 0, "Q": opening["balances"]["Qs"],
                                                "cash_available": opening["balances"]["C"]}}
    paper = sp.StatePaper.open(calm, {**rules, "settlement_lag_sessions": 10 ** 5000}, decisions)
    paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})
    expect(verdict(paper.apply("FILL", "E2", T("10:00:00"), fill("X"))), "PARTIAL_FILL / BUY_PARTIAL")
    expect([f["due_at"] for f in paper.state()["pending_buys"]], [None])


def nest(levels, kind=list):
    value = 1
    for _ in range(levels):
        value = [value] if kind is list else {"k": value}
    return value


def looped(width):
    value = []
    value.extend([value] * width)
    return value


def extra_k8_depth(sp):
    """K8: quyết định, phần mở đầu, quy tắc lồng 32 tầng thì nhận và dựng lại được, 33 tầng thì báo lỗi."""
    opening, rules, (d0,) = base()
    first = opening["decision_schedule"][0]["at"]
    fits = lambda paper: expect([sp.StatePaper.load(paper.dump()).dump() == paper.dump(), len(paper.rows()) > 0, paper.state()["head"]], [True, True, "H0"])
    blank = {"deliverable_by": None, "buy_bound": None}
    for kind in (list, dict):
        paper = sp.StatePaper.open(opening, rules)
        paper.register({**d0, "decision_id": nest(31, kind)}, first)  # đối tượng quyết định là tầng một
        fits(paper)
        for reader in (paper, sp.StatePaper.load(paper.dump())):
            expect(reader.decision(nest(31, kind)), {"at": first, "decision": {**d0, "decision_id": nest(31, kind)}})
        rules_31, opening_29 = {**deepcopy(rules), "note": nest(31, kind)}, deepcopy(opening)
        opening_29["markets"]["M0"]["note"] = nest(29, kind)  # opening, markets, M0 là ba tầng đầu
        fits(sp.StatePaper.open(opening_29, rules_31, [d0]))
    for deep in (nest(32), nest(32, dict), [1, nest(31), 2], nest(100), nest(600), nest(992), nest(5000), nest(5000, dict), looped(1), looped(3)):
        paper = sp.StatePaper.open(opening, rules)
        before = paper.dump()
        refuses(sp, paper.register, {**d0, "decision_id": deep}, first)
        refuses(sp, paper.register, {**d0, "info": {"note": deep}}, first)
        refuses(sp, sp.StatePaper.open, opening, {**rules, "note": deep})
        refuses(sp, sp.StatePaper.open, {**opening, "markets": {**opening["markets"], "M0": {**opening["markets"]["M0"], "note": deep}}}, rules)
        expect([paper.decision([deep]), paper.answer([deep], first)], [None, blank])
        for kind, payload in (("FILL", {**fill("X"), "fill_id": deep}), ("MESSAGE", {"message": message(plan_id=deep)}), ("FEED_COMPLETE", {"through": first, "fills": deep})):
            expect(paper.apply(kind, "E1", first, payload)["reason"], "TYPE_INVALID")
        expect(paper.dump() == before, True)
    # Gọi từ chỗ đã lồng 500 hàm vẫn cho cùng kết quả ở biên.
    far = lambda n, call: call() if n == 0 else far(n - 1, call)
    paper = sp.StatePaper.open(opening, rules)
    far(500, lambda: refuses(sp, paper.register, {**d0, "decision_id": nest(32)}, first))
    far(500, lambda: paper.register({**d0, "decision_id": nest(31)}, first))
    fits(paper)


SPLIT, JOINED = "\ud83d\ude00", "\U0001f600"  # hai chuỗi Python khác nhau, một chuỗi JSON


def extra_k8_text(sp):
    """K8.4: cặp thay thế tách đôi và khóa xếp khác thứ tự phải cho cùng kết quả ở sổ đang chạy và sổ nạp lại."""
    opening, rules, (d0,) = base()
    first, second = (slot["at"] for slot in opening["decision_schedule"])
    name = "D" + SPLIT
    note = message(decision_id=name, intent_id="I/" + name, plan_id="P/" + name, reason="R" + SPLIT)
    paper = sp.StatePaper.open(opening, rules, [{**d0, "decision_id": name}])
    refuses(sp, paper.register, {**d0, "decision_id": "D" + JOINED}, second)

    def both(call):
        got = call(paper)
        expect(call(sp.StatePaper.load(paper.dump())), got)
        return got

    for asked in (name, "D" + JOINED):
        expect(both(lambda p: p.decision(asked))["decision"]["decision_id"], "D" + JOINED)
        expect(both(lambda p: p.answer(asked, first))["buy_bound"]["decision_id"], "D" + JOINED)
    receipt = paper.apply("MESSAGE", "E" + SPLIT, first, {"message": note})
    expect([receipt["reason"], receipt["head"], receipt["source_reason"]], ["RESERVED", "E" + JOINED, "R" + JOINED])
    expect(both(lambda p: p.state())["head"], "E" + JOINED)
    for event_id in ("E" + SPLIT, "E" + JOINED):
        expect(both(lambda p: p.apply("MESSAGE", event_id, first, {"message": note}))["reason"], "SAME_EVENT")
    expect(both(lambda p: p.apply("MESSAGE", "E9", first, {"message": note}))["reason"], "SAME_PLAN")
    bought = {**fill("X" + SPLIT, order="O/P/" + name)}
    expect(paper.apply("FILL", "E2", T("10:00:00"), bought)["reason"], "BUY_PARTIAL")
    expect(both(lambda p: p.apply("FILL", "E3", T("10:00:00"), {**bought, "fill_id": "X" + JOINED}))["reason"], "SAME_FILL")
    # Hai mã khớp viết khác nhau mà là một chuỗi JSON: trùng mã trong danh sách, không được ghi.
    twice = {"through": T("10:00:00"), "fills": [bought, {**bought, "fill_id": "X" + JOINED}]}
    expect(both(lambda p: p.apply("FEED_COMPLETE", "E4", T("10:00:00"), twice))["reason"], "TYPE_INVALID")
    expect(paper.apply("FEED_COMPLETE", "F" + SPLIT, T("10:00:00"), {"through": T("10:00:00"), "fills": [bought]})["reason"], "FEED_CERTIFIED")
    for head in ("F" + SPLIT, "F" + JOINED):
        expect(both(lambda p: sp.grade_deadlines(p.rows(), T("12:00:00"), head, 3))["Q_T"], 500)
    # Khóa của đối tượng: thứ tự xếp đổi sau khi nạp lại, và hai khóa viết ra như nhau.
    paper = sp.StatePaper.open(opening, rules, [{**d0, "decision_id": {SPLIT: 1, "\uffff": 2}}])
    for asked in ({SPLIT: 1, "\uffff": 2}, {"\uffff": 2, JOINED: 1}):
        expect(both(lambda p: p.decision(asked))["at"], first)
    refuses(sp, paper.register, {**d0, "decision_id": {"\uffff": 2, JOINED: 1}}, second)
    refuses(sp, paper.register, {**d0, "decision_id": {SPLIT: 1, JOINED: 2}}, second)
    refuses(sp, sp.StatePaper.open, {**opening, "markets": {**opening["markets"], SPLIT: opening["markets"]["M0"], JOINED: opening["markets"]["M0"]}}, rules)


def extra_broken_rows(sp):
    """§6 trên dòng hỏng: luôn là StatePaperError, như `load`."""
    _, rules, case = cases()["G19"]
    lock = case["q14"][1]["input"]
    rows = run_case(sp, rules, case).rows(lock["seq_T"])
    for wrong in (None, 5, "x", [None], [5], [[]], [{}], [{"seq": 0}], [looped(1)], {"seq": 0}):
        refuses(sp, sp.grade_deadlines, wrong, **lock)
    for index, row in enumerate(rows):
        for key in row:
            for value in (KeyError, None, 5, "x", [], {}, nest(3000), looped(1)):
                broken = [dict(r) for r in rows]
                if value is KeyError:
                    del broken[index][key]
                else:
                    broken[index][key] = value
                if value is KeyError or not same(value, row[key]):
                    refuses(sp, sp.grade_deadlines, broken, **lock)
    for head in (None, 5, ["x"], nest(3000), looped(1), float("nan")):
        refuses(sp, sp.grade_deadlines, rows, lock["T"], head, lock["seq_T"])


def extra_deadlines(sp):
    """§6 và C8 trên bộ G19: khóa đúng vị trí, không đọc quá, không chấm trên sổ bị sửa."""
    _, rules, case = cases()["G19"]
    paper = run_case(sp, rules, case)
    rows = paper.rows()
    first, second = (g["input"] for g in case["q14"])
    expect(sp.grade_deadlines(paper.rows(first["seq_T"]), **first), case["q14"][0]["expected"])
    refuses(sp, sp.grade_deadlines, rows, **{**second, "head_T": "G19-6"})
    refuses(sp, sp.grade_deadlines, rows, **{**second, "seq_T": second["seq_T"] + 1})
    refuses(sp, sp.grade_deadlines, rows, **{**second, "T": "2031-01-08T09:00:00+07:00"})
    refuses(sp, sp.grade_deadlines, rows, **{**second, "T": "2031-01-09"})
    refuses(sp, sp.grade_deadlines, [], **first)
    for index in range(len(rows)):
        broken = deepcopy(rows)
        broken[index]["seq"], broken[index]["prev"] = rows[index]["seq"], "0" * 64
        refuses(sp, sp.grade_deadlines, broken, **second)
        refuses(sp, sp.grade_deadlines, rows[:index] + rows[index + 1:], **second)
    # Quyết định thiếu hạn, hoặc nhánh đã dừng: giữ mã, hạn, cap. Bốn số còn lại null.
    halting = {**fill("K", at=T("09:00:00"), side="SELL"), "order_id": "O/P/LA"}
    paper.apply("FILL", "X9", "2031-01-09T09:00:00+07:00", halting)
    halted = sp.grade_deadlines(paper.rows(), "2031-01-09T09:00:00+07:00", "X9", second["seq_T"] + 1)
    expect(halted["Q_T"], 200)
    blank = dict(as_of_event=None, as_of_seq=None, Q_at_deadline=None, overdue_qty=None, status="UNKNOWN")
    expect(halted["deadline_records"], [{**r, **blank} for r in case["q14"][1]["expected"]["deadline_records"]])
    expect(sp.grade_deadlines(paper.rows(), **second), case["q14"][1]["expected"])


EXTRA = {k.removeprefix("extra_"): v for k, v in list(globals().items()) if k.startswith("extra_")}


# --- Bản sai -------------------------------------------------------------------------------------

GATE = "        if not (_is_id(event_id) and"
CALL = "_TYPED[kind](content, self._lot)"
POST = '            order_id = getattr(self, "_post_" + kind.lower())(after, content, at)\n'
LINEAGE = "self._lineage(decision).items())"
SENT = '{f["fill_id"]: f for f in p["fills"]} != recorded:'
PRIOR = '(order["left"] + sum(x["qty"] for x in book.fills.values() if x["order_id"] == f["order_id"]))'
LATEST = "list(book.orders.values())[-1]"
IDS = "_is_id(m[k]) for k in _MESSAGE_IDS"
DEFAULT = ('{**self._lineage(next(iter(self._registered.values()))), "decision_id": "D0", "state_ref": self._book.head, "action": "BUY", '
           '"outcome": "BUY", "reason": "DEFAULT", "qty": 300, "limit_price": "10000", "required_qty": 0, '
           '"reduce_by": None, "excess_qty": 0, "min_excess_qty": 0, "warning": None, '
           '"actual_executable_quantity": 0, "execution_available": False}')


def pre(kind, change, when="type(content) is dict"):
    """Nơi gọi sửa nội dung trước khi kiểm kiểu."""
    return GATE, f'        if kind == "{kind}" and {when}:\n            content = {change}\n{GATE}'


def gate(kind, change):
    """Nơi gọi đưa cho cửa kiểu một bản khác với bản sẽ ghi."""
    return CALL, f'_TYPED[kind]({change} if kind == "{kind}" and type(content) is dict else content, self._lot)'


def put(kind, key, value):
    return pre(kind, f'{{**content, "{key}": {value}}}', f'type(content) is dict and "{key}" in content')


def known(kind, keys):
    return pre(kind, f"{{k: v for k, v in content.items() if k in {keys}}}")


def undo(reason, *lines):
    """Nơi ghép sổ làm sai số dư sau khi bút toán đã tính đúng."""
    return POST, POST + f'            if reason == "{reason}":\n' + "".join(f"                {x}\n" for x in lines)


MUTANTS = {
    "S01.A": [(r'r"(0|[1-9][0-9]*)(', r'r"([0-9]+)(')],
    "S01.B": [put("FILL", "price", 'str(content["price"]).strip()')],
    "S02.A": [('_is_count(m["required_qty"])', 'type(m["required_qty"]) is int')],
    "S02.B": [put("FILL", "qty", 'int(content["qty"])')],
    "S03.A": [("x > 0 and x % lot == 0", "x > 0")],
    "S03.B": [(CALL, "_TYPED[kind](content, 1)")],
    "S04.A": [("x > 0 and x % lot == 0", "x >= 0 and x % lot == 0")],
    "S04.B": [('elif not (_is_lots(m["qty"], lot)', 'elif not ((m["qty"] == 0 or _is_lots(m["qty"], lot))')],
    "S05.A": [('return _is_number(x) and x != "0"', "return _is_number(x)")],
    "S05.B": [('_is_price(m["limit_price"])', '_is_number(m["limit_price"])')],
    "S06.A": [(r'\+07:00")', r'(\+07:00|Z)")')],
    "S06.B": [put("FILL", "matched_at", 'str(content["matched_at"]).replace("T03:00:00Z", "T10:00:00+07:00")')],
    "S07.A": [("if book.events.get(event_id) == written:", "if False:")],
    "S07.B": [("written = _canon([kind, content])", "written = _canon([kind, content, at])")],
    "S08.A": [("if taken and verdict != HALTED:", "if False:")],
    "S08.B": [("taken = event_id in book.events or", 'taken = book.events.get(event_id, "").startswith(\'["\' + kind) or')],
    "S09.A": [("event_id == FIRST_HEAD or ", "")],
    "S09.B": [("in book.events or event_id == FIRST_HEAD or event_id.startswith(HALT_PREFIX)", "in book.events")],
    "S10.A": [("        verdict, reason = getattr", "        if event_id in book.events:\n            return self._receipt("
               'REFUSED, "EVENT_ID_CONFLICT", source)\n        verdict, reason = getattr')],
    "S10.B": [("HALT_PREFIX + _canon(after.seq) if taken else event_id", "event_id")],
    "S11.A": [("if book.halted:", "if False:")],
    "S11.B": [("after.halted = True", "after.halted = False")],
    "S12.A": [('return (REPLAY, "SAME_PLAN") if used == _canon(m) else', "return")],
    "S12.B": [('"SAME_PLAN") if used == _canon(m)', '"SAME_PLAN") if used == _canon({**m, "state_ref": book.head})')],
    "S13.A": [('book.used.get(m["decision_id"])', 'book.used.get(m["plan_id"])'),
              ('book.used[m["decision_id"]]', 'book.used[m["plan_id"]]')],
    "S13.B": [("if used is not None:", "if used is not None and used == _canon(m):")],
    "S14.A": [("if decision is None or any(", "if decision is None:\n            decision = next(iter(self._registered.values()))\n        elif any(")],
    "S14.B": [('self._decisions.get(_key(m["decision_id"]))', 'self._decisions.get(_key(m["decision_id"]), {"decision": next(iter(self._registered.values()))})')],
    "S23.A": [('if at > m["expires_at"]:', "if False:")],
    "S23.B": [('if at > m["expires_at"]:', 'if self._opening["decision_schedule"][0]["at"] > m["expires_at"]:')],
    "S24.A": [('if m["state_ref"] != book.head:', "if False:")],
    "S24.B": [('if m["state_ref"] != book.head:', 'if m["state_ref"] != m["state_ref"]:')],
    "S25.A": [('if any(o["left"] > 0 for o in book.orders.values()):', "if False:")],
    "S25.B": [('o["left"] > 0 for o in book.orders.values()', 'o["left"] > 0 and k not in {f["order_id"] for f in '
               "book.fills.values()} for k, o in book.orders.items()")],
    "S26.A": [("            granted = buy\n", '            granted = m["qty"] if buy is None else buy\n')],
    "S26.B": [('return type(granted) is int and m["qty"] <= granted', "return True")],
    "S27.A": [('type(granted) is int and m["qty"] <= granted', "type(granted) is int")],
    "S27.B": [('None if cap is None else decision.get("authorized_reduce_qty")', "None if cap is None else self._book.Q")],
    "S28.A": [('if m["limit_price"] != decision.get("limit_price"):',
               'if _number(m["limit_price"]) > _number(decision["limit_price"]):')],
    "S28.B": [("not self._authorized(decision, m)",
               'not self._authorized(decision, {**m, "limit_price": decision["limit_price"]})')],
    "S29.A": [('m["qty"] * self._buy_unit(m["limit_price"]) > book.cash', 'm["qty"] * _number(m["limit_price"]) > book.cash')],
    "S29.B": [("> book.cash:", "> book.C - book.J:")],
    "S30.A": [('if m["qty"] > book.S:', "if False:")],
    "S30.B": [('if m["qty"] > book.S:', 'if m["qty"] > book.Q:')],
    "S31.A": [("if voluntary is not None:", 'if voluntary is not None and (m["action"] != "BUY" or buy is None):')],
    "S31.B": [("if voluntary is not None:", 'if voluntary is not None and m["action"] != "BUY":')],
    "S36.A": [('m["qty"] == voluntary', 'm["qty"] <= voluntary')],
    "S36.B": [('m["qty"] == voluntary', 'm["qty"] <= self._book.S')],
    "S37.A": [('if m["limit_price"] != decision', 'if voluntary is None and m["limit_price"] != decision')],
    "S37.B": [("not self._authorized(decision, m)", 'not self._authorized(decision, m if decision.get("voluntary_sell_qty") '
               'is None else {**m, "limit_price": decision["limit_price"]})')],
    "S38.A": [(' and d["voluntary_sell_qty"] <= self._book.Q', "")],
    "S38.B": [('d["voluntary_sell_qty"] <= self._book.Q', 'd["voluntary_sell_qty"] <= d["voluntary_sell_qty"]')],
    "S39.A": [("if _six(old) == f:", "if False:")],
    "S39.B": [("if _six(old) == f:", "if _six(old) == f and at == book.at:")],
    "S40.A": [('            return REFUSED, "FILL_ID_CONFLICT"\n', "")],
    "S40.B": [("        verdict, reason = getattr", "        self._event = event_id\n        verdict, reason = getattr"),
              ('old = book.fills.get(f["fill_id"])', 'old = next((x for x in book.fills.values() if '
               'book.events.get(self._event) == _canon(["FILL", _six(x)])), None)')],
    "S41.A": [('if old["matched_at"] <= book.feed or matched', "if matched")],
    "S41.B": [('if old["matched_at"] <= book.feed or', 'if f["matched_at"] <= book.feed or')],
    "S42.A": [("<= book.feed or matched <= book.feed:", "<= book.feed:")],
    "S42.B": [("<= book.feed or matched <= book.feed:", "<= book.feed or at <= book.feed:")],
    "S43.A": [("        if matched <= book.feed:", "        if matched < book.feed:")],
    "S43.B": [("        if matched <= book.feed:", '        if f["order_id"] not in book.orders:\n            return REFUSED, '
               '"UNKNOWN_ORDER"\n        if matched <= book.feed:')],
    "S44.A": [('order = book.orders.get(f["order_id"])', f'order = book.orders.get(f["order_id"]) or {LATEST}'),
              ('order, amount = book.orders[f["order_id"]]', f'order, amount = book.orders.get(f["order_id"]) or {LATEST}')],
    "S44.B": [('order = book.orders.get(f["order_id"])', f"order = {LATEST}"),
              ('order, amount = book.orders[f["order_id"]]', f"order, amount = {LATEST}")],
    "S45.A": [("if matched > at:", "if False:")],
    "S45.B": [("if matched > at:", "if at > at:")],
    "S46.A": [('matched < order["opened_at"]', "False")],
    "S46.B": [('matched < order["opened_at"]', "matched < self._windows[0][0]")],
    "S47.A": [('if f["side"] != order["side"]:', "if False:")],
    "S47.B": [put("FILL", "side", 'book.orders.get(content["order_id"], content)["side"]')],
    "S48.A": [(' or (order["expires_at"] is not None and matched > order["expires_at"])', "")],
    "S48.B": [('if order["expired"] or (order["expires_at"] is not None and matched > order["expires_at"]):',
               "if matched > self._windows[-1][1]:")],
    "S49.A": [("if not any(start <= matched <= end for start, end in self._windows):", "if False:")],
    "S49.B": [("any(start <= matched <= end for start, end in self._windows)", "self._windows[0][0] <= matched <= self._windows[-1][1]")],
    "S50.A": [('        if order["left"] == 0:', "        if False:")],
    "S50.B": [('        if order["left"] == 0:', f"        if {PRIOR} == 0:")],
    "S51.A": [('if f["qty"] > order["left"]:', "if False:")],
    "S51.B": [('if f["qty"] > order["left"]:', f'if f["qty"] > {PRIOR}:')],
    "S52.A": [("(price > limit) if", "False if")],
    "S52.B": [('_number(order["limit_price"])', '_number(f["price"] if f["side"] == "BUY" else order["limit_price"])')],
    "S53.A": [("else (price < limit)", "else False")],
    "S53.B": [("else (price < limit)", 'else (price < limit and self.decision(f["order_id"][4:])["decision"].get("voluntary_sell_qty") is None)')],
    "S54.A": [("if through > at:", "if False:")],
    "S54.B": [("if through > at:", "if through > through:")],
    "S55.A": [('all(_is_fill(f, lot) for f in p["fills"])', 'all(type(f) is dict for f in p["fills"])')],
    "S55.B": [('all(_is_fill(f, lot) for f in p["fills"])', 'all(_is_fill(f, lot) for f in p["fills"][:1])')],
    "S56.A": [('\n            and len({_key(f["fill_id"]) for f in p["fills"]}) == len(p["fills"])', "")],
    "S56.B": [put("FEED_COMPLETE", "fills", 'list({f["fill_id"]: f for f in content["fills"]}.values())')],
    "S57.A": [("if " + SENT, 'if {f["fill_id"] for f in p["fills"]} != set(recorded):')],
    "S57.B": [("if " + SENT, 'if {f["fill_id"]: {**f, "price": recorded.get(f["fill_id"], f)["price"]} if f is p["fills"][-1] else f '
               'for f in p["fills"]} != recorded:')],
    "S58.A": [("if " + SENT, 'if any(recorded.get(f["fill_id"]) != f for f in p["fills"]):')],
    "S58.B": [("if " + SENT, 'if {f["fill_id"]: f for f in p["fills"]} != dict(list(recorded.items())[1:]):')],
    "S59.A": [("if " + SENT, 'if any(v not in p["fills"] for v in recorded.values()):')],
    "S59.B": [("if " + SENT, 'if {f["fill_id"]: f for f in p["fills"] if f["fill_id"] in recorded} != recorded:')],
    "S60.A": [("if " + SENT, 'if p["fills"] != list(recorded.values()):')],
    "S60.B": [("if " + SENT, 'if [(f["fill_id"], f) for f in p["fills"]] != list(recorded.items()):')],
    "S61.A": [('start < f["matched_at"] <= through', 'start < f["matched_at"] < through')],
    "S61.B": [('start < f["matched_at"] <= through', 'start < f["matched_at"] <= at')],
    "S62.A": [('p["through"], self._opening["feed_complete_through"]', 'p["through"], self._book.feed')],
    "S62.B": [('if start < f["matched_at"]', 'if self._book.feed < f["matched_at"]')],
    "S63.A": [("if through <= self._book.feed:", "if False:")],
    "S63.B": [("if through <= self._book.feed:", 'if through <= ("" if self._book.feed == start else self._book.feed):')],
    "S64.A": [("        recorded = {k: _six", '        if through <= self._book.feed:\n            return REPLAY, "ALREADY_CERTIFIED"\n'
               "        recorded = {k: _six")],
    "S64.B": [(SENT, SENT[:-1] + " and through > self._book.feed:")],
    "S65.A": [('order = self._book.orders.get(p["order_id"])', 'order = self._book.orders.get(p["order_id"]) or list(self._book.orders.values())[-1]'),
              ('order = book.orders[p["order_id"]]', f'order = book.orders.get(p["order_id"]) or {LATEST}')],
    "S65.B": [('order = self._book.orders.get(p["order_id"])', 'order = [o for o in self._book.orders.values() if o["opened_at"]][0]'),
              ('order = book.orders[p["order_id"]]', 'order = [o for o in book.orders.values() if o["opened_at"]][0]')],
    "S66.A": [('if at < order["expires_at"]:', "if False:")],
    "S66.B": [('if at < order["expires_at"]:', 'if order["expires_at"] < order["expires_at"]:')],
    "S67.A": [('if self._book.feed < order["expires_at"]:', "if False:")],
    "S67.B": [('book.feed = p["through"]', "book.feed = at")],
    "S68.A": [('fill = self._book.fills.get(p["fill_id"])', 'fill = self._book.fills.get(p["fill_id"], self._book.fills["A"])'),
              ('fill = book.fills[p["fill_id"]]', 'fill = book.fills.get(p["fill_id"], book.fills["A"])')],
    "S68.B": [('fill = self._book.fills.get(p["fill_id"])', "fill = next(iter(self._book.fills.values()))"),
              ('fill = book.fills[p["fill_id"]]', "fill = next(iter(book.fills.values()))")],
    "S69.A": [('at < fill["due_at"]:', 'at < fill["due_at"].replace("T09:00:00", "T08:59:59"):')],
    "S69.B": [('at < fill["due_at"]:', 'at[:10] < fill["due_at"][:10]:')],
    "S70.A": [('        order["left"] -= f["qty"]\n', '        order["left"] -= f["qty"]\n        book.fills[f["fill_id"]]["due_at"] = self._due(at)\n')],
    "S70.B": [('self._due(six["matched_at"])', 'self._due(book.at or six["matched_at"])')],
    "S71.A": [('fill = book.fills[p["fill_id"]]', 'fill = book.owed(book.fills[p["fill_id"]]["side"])[0]')],
    "S71.B": [('fill = book.fills[p["fill_id"]]', 'fill = (book.owed("BUY") + book.owed("SELL"))[0]')],
    "S72.A": [('if fill["due_at"] is None or at < fill["due_at"]:', "if False:")],
    "S72.B": [('at < fill["due_at"]:', 'at < self._book.fills["A"]["due_at"]:')],
    "S73.A": [('if fill is not None and fill["settled"]:', "if False:")],
    "S73.B": [('fill = self._book.fills.get(p["fill_id"])', 'fill = {k: x for k, x in self._book.fills.items() if not x["settled"]}.get(p["fill_id"])')],
    "S74.A": [('if start < f["matched_at"] <= through}', 'if start < f["matched_at"] <= through and not f["settled"]}')],
    "S74.B": [("for k, f in self._book.fills.items() if start", 'for k, f in [i for i in self._book.fills.items() if not i[1]["settled"]] if start')],
    "S75.A": [('fill = self._book.fills.get(p["fill_id"])', 'fill = self._book.fills.get(p["fill_id"]) or self._book.owed("BUY")[-1]'),
              ('fill = book.fills[p["fill_id"]]', 'fill = book.fills.get(p["fill_id"]) or book.owed("BUY")[-1]')],
    "S75.B": [('fill = self._book.fills.get(p["fill_id"])', 'fill = dict(list(self._book.fills.items())[:-1]).get(p["fill_id"])')],
    "S76.A": [("        if verdict in (REFUSED, REPLAY):\n", "        if verdict in (REFUSED, REPLAY):\n            book.events.setdefault(event_id, written)\n")],
    "S76.B": [("            if not self._authorized(decision, m):\n".replace("            if", "        if"),
               '        if not self._authorized(decision, {**m, "limit_price": decision["limit_price"]}):\n')],
    "S77.A": [("if taken else event_id", 'if taken else book.head if kind == "MESSAGE" else event_id')],
    "S77.B": [("if taken else event_id", 'if taken else "E" + str(after.seq)')],
    "S78.A": [("after.seq, after.at = book.seq + 1, at", "after.seq, after.at = book.seq, at")],
    "S78.B": [("        self._clock(at)\n        book, is_message", '        self._clock(at)\n        self._sent = getattr(self, "_sent", 0) + 1\n        book, is_message'),
              ("after.seq, after.at = book.seq + 1, at", "after.seq, after.at = self._sent, at"),
              ("head=self._book.head, seq=self._book.seq", "head=self._book.head, seq=self._sent")],
    "S79.A": [("committed=True", "committed=verdict != HALTED")],
    "S79.B": [("committed=True", "committed=verdict == APPLIED")],
    "S80.A": [("source_reason=source, committed=False", "source_reason=None, committed=False")],
    "S80.B": [("source_reason=source, committed=False", "source_reason=source and reason, committed=False")],
    "S81.A": [('            book.Qd += f["qty"]\n        return f["order_id"]', '            book.Qd += f["qty"]\n        return None')],
    "S81.B": [('return self._receipt(REFUSED, "EVENT_ID_CONFLICT", source)', 'return {**self._receipt(REFUSED, "EVENT_ID_CONFLICT", source), '
               '"order_id": content.get("order_id")}')],
    "S82.A": [("after.seq, after.at = book.seq + 1, at", "after.seq, after.at = book.seq + (at != book.at), at")],
    "S82.B": [("        if matched <= book.feed:", "        if matched <= book.feed and at != book.at:")],
    "S83.A": [('book.J += m["qty"] * unit', "pass")],
    "S83.B": [('unit = self._buy_unit(m["limit_price"])', 'unit = _number(m["limit_price"])')],
    "S84.A": [('            book.J += m["qty"] * unit\n', '            book.J += m["qty"] * unit\n        else:\n            book.Qd += m["qty"]\n')],
    "S84.B": [('            book.J += m["qty"] * unit\n', '            book.J += m["qty"] * unit\n        else:\n            self._post_fill(book, dict(fill_id="?", '
               'order_id=order_id, side=side, qty=m["qty"], price=m["limit_price"], matched_at=at), at)\n')],
    "S85.A": [("book.P += amount", "pass")],
    "S85.B": [("self._record_fill(book, dict(f))", 'self._record_fill(book, {**f, "price": book.orders[f["order_id"]]["limit_price"]} '
               'if f["side"] == "BUY" else dict(f))')],
    "S86.A": [('book.J -= f["qty"] * order["unit"]', "pass")],
    "S86.B": [('book.J -= f["qty"] * order["unit"]', "book.J -= amount")],
    "S87.A": [('book.Qb += f["qty"]', "pass")],
    "S87.B": [('book.Qb += f["qty"]', 'book.Qs += f["qty"]')],
    "S88.A": [("book.R += amount", "pass")],
    "S88.B": [('1 - self._fee - _number(rules["sell_tax_rate"])', "1 - self._fee")],
    "S89.A": [('book.Qd += f["qty"]', "pass")],
    "S89.B": [('book.Qd += f["qty"]', 'book.Qs -= f["qty"]')],
    "S90.A": [('if f["qty"] == order["left"]:', "if False:")],
    "S90.B": [('if f["qty"] == order["left"]:', f'if f["qty"] == {PRIOR}:')],
    "S91.A": [('if f["qty"] == order["left"]:', 'if f["qty"] == order["left"] or f["side"] == "SELL":')],
    "S91.B": [('if f["qty"] > order["left"]:', 'if f["qty"] > order["left"] or f["side"] == "SELL" and f["qty"] != order["left"]:')],
    "S92.A": [('book.J -= order["left"] * order["unit"]', "pass")],
    "S92.B": [('book.J -= order["left"] * order["unit"]', 'book.J -= (order["left"] + sum(x["qty"] for x in book.fills.values() '
               'if x["order_id"] == p["order_id"])) * order["unit"]')],
    "S93.A": [('            book.J -= order["left"] * order["unit"]\n', '            book.J -= order["left"] * order["unit"]\n        else:\n            book.R -= book.R\n')],
    "S93.B": [('if order["side"] == "BUY":', "if True:")],
    "S102.A": [('"Q": book.Q, "S": book.S, "cash', '"Q": self._opening["balances"]["Q"], "S": book.S, "cash')],
    "S102.B": [('"Q": book.Q, "S": book.S, "cash', '"Q": book.S, "S": book.S, "cash')],
    "S103.A": [('"Q": book.Q, "S": book.S, "cash', '"Q": book.Q, "S": self._opening["balances"]["S"], "cash')],
    "S103.B": [('"Q": book.Q, "S": book.S, "cash', '"Q": book.Q, "S": book.Q, "cash')],
    "S104.A": [('"cash_available": _text(book.cash)}', '"cash_available": self._opening["balances"]["cash_available"]}')],
    "S104.B": [('"cash_available": _text(book.cash)}', '"cash_available": _text(book.C - book.P)}')],
    "S105.A": [("_text(book.C + book.R - book.P + mark * book.Q)",
                '_text(_number(self._opening["balances"]["C"]) - _number(self._opening["balances"]["P"]) + mark * self._opening["balances"]["Q"])')],
    "S105.B": [("_text(book.C + book.R - book.P + mark * book.Q)", "_text(book.C + book.R - book.P + mark * book.Q + 1)")],
    "S106.A": [('due = sum(f["qty"] for f in book.owed("BUY") if', 'due = sum(0 for f in book.owed("BUY") if')],
    "S106.B": [('if f["due_at"] is not None and f["due_at"] <= by)', ")")],
    "S107.A": [("max(0, need - book.S - due)", "0")],
    "S107.B": [("max(0, need - book.S - due)", "max(0, need - due)")],
    "S108.A": [("_text(buy * self._buy_unit(limit))", "_text(buy * _number(limit))")],
    "S108.B": [("_text(buy * self._buy_unit(limit))", '_text(buy * self._buy_unit(self._opening["markets"]["M0"]["mark_price"]))')],
    "S109.A": [("        reads, book = {", "        self._lines.append(self._lines[-1])\n        reads, book = {")],
    "S109.B": [('        need, by, buy, limit = (', '        book.head = "READ"\n        need, by, buy, limit = (')],
    "S110.A": [("if verdict in (REFUSED, REPLAY):", 'if verdict in (REFUSED, REPLAY, "NO_ORDER"):')],
    "S110.B": [('        if m["action"] == "NO_ORDER":\n            return "NO_ORDER", "NO_ORDER_RECORDED"\n', "")],
    "S111.A": [('        book.used[m["decision_id"]] = _canon(m)\n', '        if m["action"] != "NO_ORDER":\n            book.used[m["decision_id"]] = _canon(m)\n')],
    "S111.B": [("if used is not None:", 'if used is not None and _parse(used)["action"] != "NO_ORDER":')],
    "S112.A": [("m.keys() != _MESSAGE_KEYS", "not m.keys() >= _MESSAGE_KEYS")],
    "S112.B": [known("MESSAGE", "_MESSAGE_KEYS")],
    "S113.A": [("> book.cash:", "> book.cash + 1:")],
    "S113.B": [("> book.cash:", "> book.C:")],
    "S114.A": [undo("BUY_SETTLED", 'after.P = sum(f["amount"] for f in after.owed("BUY")[1:])', 'after.Qb = sum(f["qty"] for f in after.owed("BUY")[1:])')],
    "S114.B": [undo("BUY_SETTLED", 'after.P = sum(f["amount"] for f in after.owed("BUY")[-1:])', 'after.Qb = sum(f["qty"] for f in after.owed("BUY")[-1:])')],
    "S115.A": [undo("SELL_SETTLED", 'after.R = sum(f["amount"] for f in after.owed("SELL")[1:])', 'after.Qd = sum(f["qty"] for f in after.owed("SELL")[1:])')],
    "S115.B": [undo("SELL_SETTLED", 'after.R = sum(f["amount"] for f in after.owed("SELL")[-1:])', 'after.Qd = sum(f["qty"] for f in after.owed("SELL")[-1:])')],
    "S116.A": [undo("FEED_CERTIFIED", 'for k in [f["fill_id"] for f in after.owed("BUY") + after.owed("SELL")]:', '    self._post_settle(after, {"fill_id": k}, at)')],
    "S116.B": [('"_post_" + kind.lower())(after, content, at)', '"_post_" + kind.lower())(after, content, at) if kind != "FEED_COMPLETE" '
                'else self._post_settle(after, {"fill_id": "A"}, at)')],
    "S117.A": [("        if verdict in (REFUSED, REPLAY):\n", '        if verdict in (REFUSED, REPLAY):\n            if kind == "MESSAGE":\n'
                '                book.J += content["qty"] * self._buy_unit(content["limit_price"])\n')],
    "S117.B": [("        if verdict in (REFUSED, REPLAY):\n", "        if verdict in (REFUSED, REPLAY):\n            self._lines.append(self._lines[-1])\n")],
    "S118.A": [('max(seen, key=lambda m: m["cutoff"])', 'self._opening["markets"][_parse(list(book.used.values())[-1])["price_ref"]]')],
    "S118.B": [('if m["cutoff"] <= at]', 'if m["cutoff"] <= (book.at or at)]')],
    "S118.C": [('if m["cutoff"] <= at]', 'if m["cutoff"] < at]')],
    "S118.D": [('max(seen, key=lambda m: m["cutoff"])', 'list(self._opening["markets"].values())[-1]')],
    "S118.E": [('"balances": after.balances(),', '"balances": {**after.balances(), "NAV": "0"},')],
    "S119.A": [('return m["action"] == "REDUCE" and', "return")],
    "S119.B": [("not self._authorized(decision, m)", 'not self._authorized(decision, m if decision.get("voluntary_sell_qty") is None else {**m, "action": "REDUCE"})')],
    "S120.A": [("granted = None if cap is None else", "granted = buy if cap is None else")],
    "S120.B": [('        if m["action"] == "BUY":\n            granted', '        if m["action"] == "BUY" or buy is not None:\n            granted')],
    "S121.A": [("granted = None if cap is None else", 'granted = m["qty"] if cap is None else')],
    "S121.B": [('return type(granted) is int and m["qty"] <= granted', 'return m["qty"] <= (m["qty"] if granted is None else granted)')],
    "S122.A": [("if buy is not None and cap is not None:", 'if buy is not None and cap is not None and m["action"] != "BUY":')],
    "S122.B": [("if buy is not None and cap is not None:", 'if buy is not None and cap is not None and m["action"] != "REDUCE":')],
    "S123.A": [('m["execution_available"] is False', 'type(m["execution_available"]) is bool')],
    "S123.B": [put("MESSAGE", "execution_available", "False")],
    "S124.A": [('m["actual_executable_quantity"] == 0', 'm["actual_executable_quantity"] >= 0')],
    "S124.B": [put("MESSAGE", "actual_executable_quantity", "0")],
    "S125.A": [('_is_one_of(m["outcome"], _OUTCOMES)', '_is_id(m["outcome"])')],
    "S125.B": [('_is_one_of(m["outcome"], _OUTCOMES)', '_is_one_of(m["action"], _OUTCOMES + _ACTIONS)')],
    "S126.A": [('_is_one_of(m["warning"], ("REDUCTION_OUTSTANDING",))', '_is_id(m["warning"])')],
    "S126.B": [put("MESSAGE", "warning", '"REDUCTION_OUTSTANDING" if content.get("required_qty") else None')],
    "S127.A": [('type(m["qty"]) is int and m["qty"] == 0 and', '_is_count(m["qty"]) and m["qty"] % lot == 0 and')],
    "S127.B": [put("MESSAGE", "qty", '0 if content.get("action") == "NO_ORDER" else content["qty"]')],
    "S128.A": [('m["qty"] == 0 and m["limit_price"] is None', 'm["qty"] == 0 and (m["limit_price"] is None or _is_price(m["limit_price"]))')],
    "S128.B": [put("MESSAGE", "limit_price", 'None if content.get("action") == "NO_ORDER" else content["limit_price"]')],
    "S129.A": [('_is_time(m["cutoff"]) and _is_time', '_is_id(m["cutoff"]) and _is_time')],
    "S130.A": [('_is_time(m["expires_at"])', '_is_id(m["expires_at"])')],
    "S131.A": [('_is_time(m["reduce_by"])', '_is_id(m["reduce_by"])')],
    "S132.A": [('_is_count(m["excess_qty"])', '(_is_count(m["excess_qty"]) or type(m["excess_qty"]) is bool)')],
    "S133.A": [('_is_count(m["excess_qty"])', 'type(m["excess_qty"]) is int')],
    "S134.A": [('_is_count(m["min_excess_qty"])', '(_is_count(m["min_excess_qty"]) or type(m["min_excess_qty"]) is bool)')],
    "S135.A": [('_is_count(m["min_excess_qty"])', 'type(m["min_excess_qty"]) is int')],
    "S136.A": [("f.keys() == _FILL_KEYS", "f.keys() >= _FILL_KEYS")],
    "S136.B": [known("FILL", "_FILL_KEYS")],
    "S137.A": [("f.keys() == _FILL_KEYS", "f.keys() <= _FILL_KEYS")],
    "S137.B": [pre("FILL", '{"price": book.orders.get(content.get("order_id"), {}).get("limit_price"), **content}')],
    "S138.A": [('_is_one_of(f["side"], ("BUY", "SELL"))', '_is_id(f["side"])')],
    "S138.B": [put("FILL", "side", 'book.orders.get(content["order_id"], content)["side"]')],
    "S139.A": [('_is_id(f["fill_id"])', 'type(f["fill_id"]) is str')],
    "S139.B": [gate("FILL", '{**content, "fill_id": content.get("fill_id") or "?"}')],
    "S140.A": [('_is_id(f["order_id"])', 'type(f["order_id"]) is str')],
    "S140.B": [gate("FILL", '{**content, "order_id": content.get("order_id") or "?"}')],
    "S141.A": [('p.keys() == {"through", "fills"}', 'p.keys() >= {"through", "fills"}')],
    "S141.B": [known("FEED_COMPLETE", '("through", "fills")')],
    "S142.A": [('p.keys() == {"order_id"}', 'p.keys() >= {"order_id"}')],
    "S142.B": [known("EXPIRE", '("order_id",)')],
    "S143.A": [('p.keys() == {"fill_id"}', 'p.keys() >= {"fill_id"}')],
    "S143.B": [known("SETTLE", '("fill_id",)')],
    "S144.A": [('_is_id(p["order_id"])', 'type(p["order_id"]) is str')],
    "S144.B": [gate("EXPIRE", '{**content, "order_id": content.get("order_id") or "?"}')],
    "S145.A": [('_is_id(p["fill_id"])', 'type(p["fill_id"]) is str')],
    "S145.B": [gate("SETTLE", '{**content, "fill_id": content.get("fill_id") or "?"}')],
    "S146.A": [('if order is None or order["left"] == 0:', 'if order is None or order["expired"]:')],
    "S146.B": [('if order is None or order["left"] == 0:', 'if order is None or order["left"] == 0 and (order["expired"] or order["opened_at"] is None):')],
    "S147.A": [('if order is None or order["left"] == 0:', 'if order is None or order["left"] == 0 and not order["expired"]:')],
    "S147.B": [('        if order is None or order["left"] == 0:', '        if order is not None and order["expired"]:\n            return REPLAY, "SAME_EVENT"\n'
                '        if order is None or order["left"] == 0:')],
    "S148.A": [('        if order is None:\n', '        if order is None or order["opened_at"] is None:\n')],
    "S148.B": [('book.orders[f["order_id"]] = dict(side="BUY", left=0', 'self._closed = dict(side="BUY", left=0')],
    "S149.A": [('start < f["matched_at"] <= through', 'start <= f["matched_at"] <= through')],
    "S149.B": [('if start < f["matched_at"]', 'if start.replace("T09:00:00", "T08:59:59") < f["matched_at"]')],
    "S154.A": [('elif not (_is_lots(m["qty"], lot)', 'elif not ((m["qty"] is True or _is_lots(m["qty"], lot))')],
    "S154.B": [put("MESSAGE", "qty", '100 if content["qty"] is True else content["qty"]')],
    "S155.A": [('type(m["actual_executable_quantity"]) is int and ', "")],
    "S155.B": [put("MESSAGE", "actual_executable_quantity", 'int(content["actual_executable_quantity"])')],
    "S156.A": [('payload.get("message") if is_message and type(payload) is dict else payload', 'payload["message"] if is_message else payload')],
    "S156.B": [pre("MESSAGE", DEFAULT, "type(payload) is not dict")],
    "S157.A": [("if type(m) is not dict or m.keys()", "if m.keys()")],
    "S157.B": [pre("MESSAGE", DEFAULT, "content == []")],
    "S158.A": [('type(p["fills"]) is list and ', "")],
    "S158.B": [put("FEED_COMPLETE", "fills", 'content["fills"] or []')],
    "S159.A": [("type(f) is dict and f.keys()", "f.keys()")],
    "S159.B": [put("FEED_COMPLETE", "fills", '[_six(book.fills[x]) if type(x) is str and x in book.fills else x for x in content["fills"]]')],
    "S160.A": [("written = _canon([kind, content])", 'written = _canon([kind, content if kind != "FEED_COMPLETE" else {**content, "fills": sorted(content["fills"], '
                'key=lambda f: f["fill_id"])}])')],
    "S160.B": [put("FEED_COMPLETE", "fills", 'sorted(content["fills"], key=lambda f: f["fill_id"])')],
    "S161.A": [('if not _is_one_of(m["warning"], ("REDUCTION_OUTSTANDING",)):', "if False:")],
    "S161.B": [gate("MESSAGE", '{**content, "required_qty": next(iter(self._registered.values()))["authorized_reduce_qty"] or 0}')],
    "S162.A": [('elif m["warning"] is not None:', "elif False:")],
    "S162.B": [put("MESSAGE", "warning", '"REDUCTION_OUTSTANDING" if next(iter(self._registered.values()))["authorized_reduce_qty"] else None')],
    "S163.A": [('_is_count(m["required_qty"])', '_is_count(m["required_qty"]) and m["required_qty"] % lot == 0')],
    "S163.B": [gate("MESSAGE", '{**content, "required_qty": next(iter(self._registered.values()))["authorized_reduce_qty"] or 0}')],
    "S164.A": [('_is_one_of(m["outcome"], _OUTCOMES)', '_is_one_of(m["outcome"], ("BUY",) if m["action"] == "BUY" else _OUTCOMES)')],
    "S164.B": [('_is_one_of(m["outcome"], _OUTCOMES)', '_is_one_of(m["outcome"], (m["action"],) if m["action"] != "NO_ORDER" else _OUTCOMES[2:])')],
    "S165.A": [('_is_count(m["min_excess_qty"])', '_is_count(m["min_excess_qty"]) and m["min_excess_qty"] % lot == 0')],
    "S165.B": [('_is_count(m["min_excess_qty"])', 'm["min_excess_qty"] == 0 or _is_lots(m["min_excess_qty"], lot)')],
    "S166.A": [('m["min_excess_qty"] is None or ', "")],
    "S166.B": [('m["min_excess_qty"] is None or ', 'm["min_excess_qty"] >= 0 and m["min_excess_qty"] is None or ')],
    "S167.A": [('_is_time(m["cutoff"]) and _is_time', '(m["cutoff"] is None or _is_time(m["cutoff"])) and _is_time')],
    "S167.B": [put("MESSAGE", "cutoff", 'content["cutoff"] or self._opening["markets"][content["price_ref"]]["cutoff"]')],
    "S168.A": [('_is_time(m["expires_at"])', '(m["expires_at"] is None or _is_time(m["expires_at"]))')],
    "S168.B": [put("MESSAGE", "expires_at", 'content["expires_at"] or next(iter(self._registered.values()))["intent_expires_at"]')],
    "S169.A": [("        datetime(*(int(x[a:b])", "        list((int(x[a:b])")],
    "S169.B": [("    except ValueError:\n        return False\n    return True", "    except ValueError:\n        return True\n    return True")],
    "S170.A": [('m["qty"] <= granted', 'm["qty"] == granted')],
    "S170.B": [('return type(granted) is int and m["qty"] <= granted', 'return type(granted) is int and (m["qty"] <= granted if m["action"] == "BUY" else '
               'm["qty"] == granted and self._valid_voluntary({**decision, "voluntary_sell_qty": granted, "cap": None, "by": None, '
               '"authorized_reduce_qty": None}))')],
}
for number, key in enumerate(("history_id", "branch_id", "intent_id", "plan_id", "rule_id", "price_ref", "cutoff", "expires_at"), 15):
    MUTANTS[f"S{number}.A"] = [(LINEAGE, f'{LINEAGE[:-1]} if k != "{key}")')]
    MUTANTS[f"S{number}.B"] = [(LINEAGE, f'{{**self._lineage(decision), "{key}": m["{key}"]}}.items())')]
for number, key in enumerate(("buy", "cap", "by", "authorized_reduce_qty"), 32):
    MUTANTS[f"S{number}.A"] = [('d[k] is None for k in ("buy", "cap", "by", "authorized_reduce_qty")', f'd[k] is None or k == "{key}" for k in ("buy", "cap", "by", "authorized_reduce_qty")')]
    MUTANTS[f"S{number}.B"] = [("self._valid_voluntary(decision)", f'self._valid_voluntary({{**decision, "{key}": None}})')]
for number, line in enumerate(('book.C -= fill["amount"]', 'book.P -= fill["amount"]', 'book.Qs += fill["qty"]', 'book.Qb -= fill["qty"]',
                               'book.C += fill["amount"]', 'book.R -= fill["amount"]', 'book.Qs -= fill["qty"]', 'book.Qd -= fill["qty"]'), 94):
    name = line.split()[0].removeprefix("book.")
    MUTANTS[f"S{number}.A"] = [(line, "pass")]
    MUTANTS[f"S{number}.B"] = [undo("BUY_SETTLED" if number < 98 else "SELL_SETTLED", f"after.{name} = book.{name}")]
for number, key in enumerate(("cutoff", "expires_at", "reduce_by"), 129):
    MUTANTS[f"S{number}.B"] = [put("MESSAGE", key, f'content["{key}"] and str(content["{key}"]).replace(" ", "T")')]
for number, key in ((132, "excess_qty"), (134, "min_excess_qty")):
    MUTANTS[f"S{number}.B"] = [put("MESSAGE", key, f'0 if content["{key}"] is False else content["{key}"]')]
    MUTANTS[f"S{number + 1}.B"] = [put("MESSAGE", key, f'max(0, content["{key}"] or 0)')]
for number, (key, value) in enumerate((("plan_id", '"P/" + content["decision_id"]'), ("intent_id", '"I/" + content["decision_id"]'),
                                       ("rule_id", 'self._rules["rule_id"]'), ("reason", '"BUY_WITHIN_CASH_BOUND"')), 150):
    MUTANTS[f"S{number}.A"] = [(IDS, f'_is_id(m[k]) or k == "{key}" and m[k] == "" for k in _MESSAGE_IDS')]
    MUTANTS[f"S{number}.B"] = [put("MESSAGE", key, f'content["{key}"] or {value}')]

# Bản sai thêm cho phần ngoài ban_sai.md: K1–K5, K7, đăng ký quyết định, chấm hạn §6. Ca thêm phải bắt được.
OWN_MUTANTS = {
    "K1 so cả tiền và hạn": ("k1", ("if _six(old) == f:", "if old == f:")),
    "K2 xét khóa ngoài message": ("k2", ("content = payload.get(\"message\") if is_message and type(payload) is dict",
                                         "content = payload.get(\"message\") if is_message and type(payload) is dict and len(payload) == 1")),
    "K3 nhận mã sự kiện rỗng": ("k3", (GATE, "        if not (type(event_id) is str and")),
    "K4 đoán hạn bằng ngày khớp": ("k4", ("return None if day is None else day", "return matched_at[:10] + \"T09:00:00+07:00\" if day is None else day")),
    "K5 nhận giảm khi không có cap": ("k5", ("granted = None if cap is None else decision", "granted = decision")),
    "NO_ORDER nhận qty false": ("no_order_false", ('type(m["qty"]) is int and m["qty"] == 0', 'm["qty"] == 0')),
    "fills nhận phần tử lạ": ("strange_payloads", ("return (type(f) is dict and f.keys()", "return type(f) is not dict or (f.keys()")),
    "Tự nâng lệnh giảm lên N": ("smaller_reduce_keeps_its_size", ('dict(side=side, left=m["qty"]', 'dict(side=side, left=200')),
    "Bỏ kiểm kiểu info của V": ("voluntary_types", ("and type(info) is dict\n", "and True\n"),
                               ("all(type(info.get(k)) is bool for k in (\"allow_research\", \"allow_wait\"))", "True"),
                               ("all(_is_count(info.get(k)) for k in (\"budget_points\", \"work_points\", \"delay_points\"))", "True")),
    "Đăng ký không giữ vị trí sổ": ("register", ('row = {"seq": self._book.seq, "head": self._book.head, "kind": "DECISION"', 'row = {"seq": 0, "head": "H0", "kind": "DECISION"')),
    "Đăng ký đổi nội dung cũ": ("register", ('_require(_canon(self._registered[at]) == text, "Giờ này đã có quyết định khác")', "pass")),
    "K7 cùng mã ở giờ khác": ("register", ('_require(key not in self._decisions, "Mã quyết định đã đăng ký ở giờ khác")', "pass")),
    "K7 chỉ xét trùng mã đúng kiểu": ("same_id_any_type", ('_require(key not in self._decisions, "Mã', '_require(not _is_id(name) or key not in self._decisions, "Mã')),
    "K7 vắng mã tính là trùng": ("same_id_any_type", ('key = _key(name) if "decision_id" in kept else None', "key = _key(name)")),
    "So mã bằng dấu bằng của Python": ("same_id_any_type", ("return deepcopy(self._decisions.get(_key(decision_id)))",
        'return next((deepcopy(x) for x in self._decisions.values() if type(x["decision"]["decision_id"]) is type(decision_id) and x["decision"]["decision_id"] == decision_id), None)')),
    "K7 trả lời trước giờ đăng ký": ("question_before_registration", (' or at < found["at"]:', ":")),
    "K7 không trả lời đúng giờ đăng ký": ("question_before_registration", (' or at < found["at"]:', ' or at <= found["at"]:')),
    "§6 băm mã thô": ("later_decision_keeps_the_grade", ('_key(r["decision"]["decision_id"]) for r in registered if r["at"] <= T and "decision_id" in r["decision"]',
        'r["decision"].get("decision_id") for r in registered'), ('_key(r["payload"]["decision_id"]) in known', 'r["payload"]["decision_id"] in known')),
    "§6 lấy cả mã của giờ sau T": ("later_decision_keeps_the_grade", (' if r["at"] <= T and "decision_id" in', ' if "decision_id" in')),
    "K8 trần 33 tầng": ("k8_depth", ("MAX_DEPTH = 32", "MAX_DEPTH = 33")),
    "K8 trần 31 tầng": ("k8_depth", ("MAX_DEPTH = 32", "MAX_DEPTH = 31")),
    "K8 không đếm tầng của quyết định": ("k8_depth", ("kept = _plain(decision)", "kept = _parse(_canon(decision))")),
    "K8 không đếm tầng của phần mở đầu": ("k8_depth", ("= _plain(opening), _plain(rules)", "= _parse(_canon(opening)), _plain(rules)")),
    "K8 không đếm tầng của quy tắc": ("k8_depth", ("= _plain(opening), _plain(rules)", "= _plain(opening), _parse(_canon(rules))")),
    "K8 không đếm tầng của mã được hỏi": ("k8_depth", ("        return _canon(_plain(x))\n", "        return _canon(x)\n")),
    "K8 cất sự kiện như người gọi viết": ("k8_text", ("        event_id, content, source = _plain([event_id, content, source])\n", "")),
    "K8 chỉ sửa nội dung, bỏ mã sự kiện": ("k8_text", ("event_id, content, source = _plain([event_id, content, source])", "content, source = _plain([content, source])")),
    "K8 chỉ sửa mã sự kiện, bỏ nội dung": ("k8_text", ("event_id, content, source = _plain([event_id, content, source])", "event_id = _plain(event_id)")),
    "K8 cất quyết định như người gọi viết": ("k8_text", ("kept = _plain(decision)", "kept = deepcopy(decision)")),
    "K8 nhận hai khóa viết như nhau": ("k8_text", ('_require(len(set(names)) == len(names), "Hai khóa', '_require(True, "Hai khóa')),
    "K8 so mã khớp trước khi đưa về một dạng": ("k8_text", ('len({_key(f["fill_id"]) for f', 'len({f["fill_id"] for f')),
    "K8 trả mã như người hỏi viết": ("k8_text", ('"decision_id": d["decision_id"]}', '"decision_id": decision_id}')),
    "K8 so vị trí khóa như người gọi viết": ("k8_text", ("== _plain(head_T)", "== head_T")),
    "§6 để lộ lỗi của dòng hỏng": ("broken_rows", ('RecursionError, ArithmeticError) as error:\n        raise StatePaperError("Các dòng', 'RecursionError, ArithmeticError) as error:\n        raise error\n        raise StatePaperError("Các dòng')),
    "Mã dòng dừng viết bằng str": ("very_long_whole_numbers", ("HALT_PREFIX + _canon(after.seq)", "HALT_PREFIX + str(after.seq)")),
    "Số phiên chờ viết bằng str": ("very_long_whole_numbers", (".get(_canon(number))", ".get(str(number))")),
    "K7 giờ ngoài lịch": ("register", ('_require(at in [slot["at"] for slot in self._opening["decision_schedule"]], "Giờ quyết định ngoài lịch")', "pass")),
    "K7 đăng ký lùi giờ": ("k7", ("all(at > earlier for earlier in self._registered)", "True")),
    "K7 lấy giờ theo số thứ tự": ("k7", ('"kind": "DECISION", "at": at,', '"kind": "DECISION", "at": self._opening["decision_schedule"][len(self._registered)]["at"],')),
    "K7 chấm hạn không xét giờ quyết định": ("k7", ('if cap is None or row["at"] > T:', "if cap is None:")),
    "Đăng ký nối vào chuỗi sự kiện": ("register", ("        self._decision_hash = row[\"hash\"]\n        self._reg", "        self._decision_hash = self._hash = row[\"hash\"]\n        self._reg")),
    "§6 đọc quá vị trí khóa": ("deadlines", ('prefix = [r for r in rows if r["seq"] <= seq_T]', "prefix = list(rows)")),
    "§6 bỏ kiểm chuỗi băm": ("deadlines", ('row["prev"] == link and row["hash"] == _digest(row)', "True")),
    "§6 lấy chứng nhận cuối": ("deadlines", ("final = next((r for r in certified", "final = next((r for r in certified[::-1]")),
    "§6 bỏ cận bằng của hạn": ("deadlines", ('r["payload"]["through"] >= by', 'r["payload"]["through"] > by')),
    "§6 chấm cả nhánh đã dừng": ("deadlines", ("final is not None and not halted", "final is not None")),
    "§6 lấy Q cuối thay Q tại hạn": ("deadlines", ("for matched, q in moves if matched <= by)", "for matched, q in moves)")),
}


def mutant(edits, audit=False):
    """Mã sau khi thay chữ. Mỗi chữ cũ phải có đúng một chỗ, để bảng này không lặng lẽ lệch khỏi mã."""
    text = SOURCE if audit else SOURCE.replace("if not after.reconciled():", "if False:")
    for old, new in edits:
        if text.count(old) != 1:
            raise AssertionError(f"{text.count(old)} chỗ cho {old!r}")
        text = text.replace(old, new)
    module = types.ModuleType("state_paper_mutant")
    exec(compile(text, "state_paper_mutant.py", "exec"), module.__dict__)
    return module


@lru_cache(None)
def listed_mutants():
    """ban_sai.md: mã bản sai -> [(ca, bước khai)]."""
    listed = {}
    for line in contract()["ban_sai.md"].decode("utf-8").splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) == 6 and re.fullmatch(r"S[0-9]+\.[A-E]", cells[1]):
            pairs = re.findall(r"([\w-]+)(?: ↔ ([\w-]+))? @(\d+)", cells[3])
            listed[cells[1]] = [(name, int(step)) for a, b, step in pairs for name in (a, b) if name]
    return listed


# Cặp ca mà bảng nêu không bắt được đúng bản sai mô tả; ca đã khóa khác bắt được.
INSTEAD = {
    "S01.B": ("SCA011", "SCA014"),  # SCA370 có giá "010000", không có khoảng trắng nào để cắt
}


def first_catch(name):
    """(ca, bước, trường) đầu tiên lộ bản sai, hoặc None khi lọt."""
    module = mutant(MUTANTS[name])
    for case_id in INSTEAD.get(name) or dict.fromkeys(c for c, _ in listed_mutants()[name]):
        _, rules, case = cases()[case_id]
        try:
            run_case(module, rules, case)
        except Mismatch as miss:
            return case_id, miss.step, miss.field
    return None


# --- unittest ------------------------------------------------------------------------------------

class ContractTests(unittest.TestCase):
    def test_every_locked_case(self):
        counted = {}
        for name, (suite, rules, case) in cases().items():
            with self.subTest(case=name):
                run_case(state_paper, rules, case)
                counted[suite] = counted.get(suite, 0) + 1
        self.assertEqual(counted, {"SCA": 451, "G": 29, "V": 23})

    def test_rebuilt_from_bytes_before_every_step(self):
        for name, (_, rules, case) in cases().items():
            with self.subTest(case=name):
                run_case(state_paper, rules, case, reload=True)

    def test_decisions_registered_only_when_due(self):
        """Đăng ký từng quyết định khi tới giờ cho cùng biên nhận, số dư, câu trả lời và cùng byte sổ sự kiện."""
        for name, (_, rules, case) in cases().items():
            with self.subTest(case=name):
                slow, full = [], []
                self.assertEqual(ledger_bytes(run_case(state_paper, rules, case, lazy=True, heard=slow)),
                                 ledger_bytes(run_case(state_paper, rules, case, heard=full)))
                self.assertTrue(same(slow, full))

    def test_odd_text_gives_the_same_story(self):
        """K8.4 trên mọi ca: thêm một cặp thay thế tách đôi vào mọi mã. Biên nhận giữ đúng lý do của ca, và sổ
        nạp lại trả lời đúng như sổ đang chạy, dù lời gọi viết tách hay viết liền."""
        ids = {"history_id", "branch_id", "decision_id", "rule_id", "price_ref", "fill_id", "order_id", "intent_id", "plan_id", "state_ref"}

        def odd(x, tail, key=None):
            if type(x) is dict:
                return {k + tail if key == "markets" else k: odd(v, tail, k) for k, v in x.items()}
            if type(x) is list:
                return [odd(v, tail, key) for v in x]
            return x + tail if key in ids and type(x) is str and x not in ("", "H0") and not x.startswith("HALT/") else x

        for name, (_, rules, case) in cases().items():
            with self.subTest(case=name):
                split, joined = (odd({"rules": rules, **case}, tail) for tail in (SPLIT, JOINED))
                paper = state_paper.StatePaper.open(split["opening"], split["rules"], split["q07_decisions"])
                for one, two in zip(split["steps"], joined["steps"]):
                    kind, at, want = one["kind"], one["at"], one["expected"]["receipt"]
                    given = [{"message": s["expected"]["message"]} if kind == "PLAN" else s["input"] for s in (one, two)]
                    event = [odd({"state_ref": one["event_id"]}, tail)["state_ref"] for tail in (SPLIT, JOINED)]
                    twin = state_paper.StatePaper.load(paper.dump())
                    if want is not None:
                        kind = "MESSAGE" if kind == "PLAN" else kind
                        receipts = [p.apply(kind, event[i], at, given[i]) for i, p in enumerate((paper, twin))]
                        self.assertEqual([receipts[0]["verdict"], receipts[0]["reason"]], [want["verdict"], want["reason"]])
                        self.assertTrue(same(*receipts))
                    self.assertEqual(twin.dump(), paper.dump())
                    self.assertTrue(same(twin.state(), paper.state()))
                    for mine, theirs in zip(split["q07_decisions"], joined["q07_decisions"]):
                        self.assertTrue(same(paper.answer(mine.get("decision_id"), at), twin.answer(theirs.get("decision_id"), at)))

    def test_rebuilt_in_a_new_process(self):
        dumps, want = [], []
        for _, rules, case in cases().values():
            paper, at = run_case(state_paper, rules, case), case["steps"][-1]["at"]
            dumps.append((paper.dump().decode("ascii"), at))
            want.append([paper.rows(), paper.state(), paper.snapshot(at)])
        code = ("import json, sys\nfrom decision_support.state_paper import StatePaper\nout = []\n"
                "for text, at in json.load(sys.stdin):\n    p = StatePaper.load(text.encode('ascii'))\n"
                "    out.append([p.rows(), p.state(), p.snapshot(at)])\njson.dump(out, sys.stdout)")
        done = subprocess.run([sys.executable, "-c", code], input=json.dumps(dumps), capture_output=True,
                              text=True, cwd=ROOT, check=True)
        self.assertTrue(same(json.loads(done.stdout), want))

    def test_extra_cases(self):
        for name, scenario in EXTRA.items():
            with self.subTest(case=name):
                scenario(state_paper)


class StoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, rules, case = cases()["G20"]
        cls.paper = run_case(state_paper, rules, case)
        cls.data = cls.paper.dump()

    def broken(self, data):
        with self.assertRaises(state_paper.StatePaperError):
            state_paper.StatePaper.load(data)

    def test_one_broken_byte(self):
        for index in [*range(0, len(self.data), 23), len(self.data) - 1]:
            with self.subTest(index=index):
                self.broken(self.data[:index] + bytes([self.data[index] ^ 1]) + self.data[index + 1:])
                self.broken(self.data[:index] + self.data[index + 1:])
                self.broken(self.data[:index] + b" " + self.data[index:])

    def test_moved_lines_and_wrong_types(self):
        lines = self.data.splitlines(keepends=True)
        for index in range(len(lines) - 1):
            self.broken(b"".join(lines[:index] + lines[index + 1:]))
            self.broken(b"".join(lines[:index] + [lines[index + 1], lines[index]] + lines[index + 2:]))
            self.broken(b"".join(lines[:index + 1] + lines[index:]))
        for data in (b"", b"\n", b"null\n", b"[]\n", self.data.decode("ascii"), None, self.data + b"\n", b"\xff\n"):
            self.broken(data)

    def test_rehashed_but_wrong_story(self):
        """Sửa số rồi băm lại cả chuỗi vẫn không nạp được, vì mỗi dòng được chạy lại qua đường ghi."""
        for path, value in ((("balances", "C"), "9999999"), (("receipt", "reason"), "BUY_SETTLED"),
                            (("payload", "qty"), 200), (("at",), T("09:06:00"))):
            rows, link = self.paper.rows(), {}
            target = next(r for r in rows if r["kind"] == "FILL")
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            for row in rows:
                chain = "DECISION" if row["kind"] == "DECISION" else "LEDGER"
                row["prev"] = link.get(chain, link.get("LEDGER", ""))
                row["hash"] = link[chain] = state_paper._digest(row)
            self.broken("".join(state_paper._canon(r) + "\n" for r in rows).encode("ascii"))

    def test_callers_cannot_reach_inside(self):
        opening, rules, decisions = base()
        payload = {"message": message()}
        paper = state_paper.StatePaper.open(opening, rules, decisions)
        receipt = paper.apply("MESSAGE", "E1", T("09:05:00"), payload)
        want = deepcopy([paper.rows(), paper.state(), paper.snapshot(T("09:05:00"))])
        state = paper.state()
        for thing in (opening, rules, decisions[0], payload["message"], receipt, paper.rows()[0], state["balances"],
                      state["markets"]["M0"], state["decision_schedule"], state["match_windows"][0]):
            thing.clear()
        self.assertEqual([paper.rows(), paper.state(), paper.snapshot(T("09:05:00"))], want)
        self.assertEqual(state_paper.StatePaper.load(paper.dump()).rows(), want[0])

    def test_clock_is_the_callers_duty(self):
        paper = state_paper.StatePaper.open(*base())
        paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})
        before = paper.dump()
        for at in (T("09:04:59"), "2031-01-07T10:00:00Z", "2031-02-31T10:00:00+07:00", "", None, 5):
            for call in (lambda: paper.apply("FILL", "E2", at, fill("X")), lambda: paper.snapshot(at),
                         lambda: paper.answer("D0", at)):
                with self.assertRaises(state_paper.StatePaperError):
                    call()
        self.assertEqual(paper.dump(), before)
        with self.assertRaises(state_paper.StatePaperError):
            state_paper.StatePaper.open(*base()).snapshot(T("08:59:59"))

    def test_very_long_numbers_and_texts(self):
        """Python chặn đổi số quá 4.300 chữ số sang chữ. Số hợp mẫu dài hơn vẫn phải nhận, ghi và nạp đúng."""
        long = "9" * 5000 + ".1"
        paper = state_paper.StatePaper.open(*base("SCA085"))
        note = message("SCA085", excess_qty=10 ** 5000, reason="\ud800 mã lạ \n")
        self.assertEqual(paper.apply("MESSAGE", "\udfff", T("09:05:00"), {"message": note})["reason"], "SELL_ORDER_OPEN")
        receipt = paper.apply("FILL", "E2", T("10:00:00"), fill("X", 100, long, side="SELL"))
        self.assertEqual(receipt["reason"], "SELL_PARTIAL")
        want = 100 * state_paper._number(long) * state_paper._number("0.998")
        self.assertEqual(state_paper._number(paper.snapshot(T("10:00:00"))["R"]), want)
        self.assertEqual(state_paper.StatePaper.load(paper.dump()).dump(), paper.dump())

    def test_money_text_is_exact(self):
        for text in ("0", "1", "10", "1.5", "0.001", "1001001.001", "0." + "0" * 40 + "1", "123456789012345678901234567890.12345"):
            self.assertEqual(state_paper._text(state_paper._number(text)), text)

    def test_rows_and_opening_shape(self):
        paper = self.paper
        self.assertEqual(len(paper.rows(0)), 1 + sum(r["kind"] == "DECISION" for r in paper.rows()))
        for upto in (-1, 99, "1", True, 1.0):
            with self.assertRaises(state_paper.StatePaperError):
                paper.rows(upto)
        first = paper.rows()[0]
        self.assertEqual(first["controls"], {"real_case_authorized": False, "execution_available": False,
                                             "actual_executable_quantity": 0})
        self.assertNotIn(b"NAV", self.data)
        state, opening, rules = paper.state(), first["opening"], first["rules"]
        self.assertEqual(set(state), {
            "history_id", "branch_id", "rule_id", "lot_shares", "decision_schedule", "match_windows", "markets",
            "head", "seq", "balances", "pending_buys", "feed_complete_through"})
        self.assertEqual({k: state[k] for k in ("history_id", "branch_id", "decision_schedule", "markets")},
                         {k: opening[k] for k in ("history_id", "branch_id", "decision_schedule", "markets")})
        self.assertEqual((state["rule_id"], state["lot_shares"], state["match_windows"]),
                         (rules["rule_id"], rules["lot_shares"], rules["match_calendars"][opening["match_calendar"]]))

    def test_registered_decision_is_found_by_exact_id(self):
        opening, rules, (d0,) = base()
        first, second = (slot["at"] for slot in opening["decision_schedule"])
        paper = state_paper.StatePaper.open(opening, rules)
        self.assertIsNone(paper.decision("D0"))
        paper.register({**d0, "decision_id": 1}, first)
        paper.register(d0, second)
        before = paper.dump()
        self.assertEqual(paper.decision(1), {"at": first, "decision": {**d0, "decision_id": 1}})
        self.assertEqual(paper.decision("D0"), {"at": second, "decision": d0})
        for name in ("1", 1.0, True, None, [], {}, "D1"):
            self.assertIsNone(paper.decision(name))
        paper.decision("D0")["decision"].clear()
        paper.state()["markets"].clear()
        self.assertEqual(paper.decision("D0")["decision"], d0)
        self.assertEqual(paper.state()["markets"], opening["markets"])
        self.assertEqual(paper.dump(), before)
        self.assertEqual(state_paper.StatePaper.load(before).decision(1), paper.decision(1))

    def test_bad_openings(self):
        def change(path, value):
            opening, rules, decisions = base()
            box = {"opening": opening, "rules": rules}
            target = box
            for key in path[:-1]:
                target = target[key]
            if value is KeyError:
                del target[path[-1]]
            else:
                target[path[-1]] = value
            return box["opening"], box["rules"], decisions

        state_paper.StatePaper.open(*change(("opening", "history_id"), "H9"))
        balances, first = ("opening", "balances"), ("opening", "fills", 0)
        for path, value in (
                (("opening", "head"), "H1"), (("opening", "seq"), -1), (("opening", "seq"), False), (("opening", "extra"), 1),
                (("opening", "branch_id"), ""), (("opening", "fills"), KeyError), (("opening", "match_calendar"), "KHONG_CO"),
                (("opening", "feed_complete_through"), "2031-01-07"), ((*balances, "C"), 9000000), ((*balances, "C"), "1000999"),
                ((*balances, "J"), "1"), ((*balances, "P"), "0"), ((*balances, "Qb"), 200), ((*balances, "Q"), 500),
                ((*balances, "R"), "1"), ((*balances, "Qd"), 100), ((*balances, "NAV"), None), ((*balances, "cash_available"), "1"),
                ((*first, "side"), "SELL"), ((*first, "status"), "CLOSED"), ((*first, "amount"), "1"), ((*first, "qty"), 150),
                ((*first, "due_at"), "2031-01-09T09:00:00+07:00"), ((*first, "matched_at"), "2031-01-05T10:00:00+07:00"),
                (("opening", "markets", "M1", "cutoff"), T("09:00:00")), (("opening", "markets", "M0", "mark_price"), 10000),
                (("opening", "decision_schedule", 1, "at"), T("09:05:00")), (("rules", "lot_shares"), 0), (("rules", "lot_shares"), True),
                (("rules", "fee_rate"), 0.001), (("rules", "sell_tax_rate"), "0.999"), (("rules", "settlement_time"), "09:00"),
                (("rules", "sessions", "1"), "2031-01-06"), (("rules", "sessions", "1"), KeyError), (("rules", "rule_id"), None),
                (("rules", "match_calendars", "DAY"), [[T("15:00:00"), T("09:00:00")]]),
                (("rules", "match_calendars", "DAY"), [["2031-01-11T09:00:00+07:00", "2031-01-11T15:00:00+07:00"]])):
            with self.subTest(path=path, value=value), self.assertRaises(state_paper.StatePaperError):
                state_paper.StatePaper.open(*change(path, value))
        for args in ((None, {}, []), ({}, {}, []), ([], None, None)):
            with self.assertRaises(state_paper.StatePaperError):
                state_paper.StatePaper.open(*args)

    def test_source_reads_nothing_outside(self):
        """Không mạng, không đồng hồ, không kho giá, không Q07, Q12, không tên ca trong mã sản phẩm."""
        tree = ast.parse(SOURCE)
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(imported, {"copy", "datetime", "decimal", "fractions", "hashlib", "json", "re"})
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        self.assertFalse(names & {"open_code", "now", "today", "utcnow", "exec", "eval", "__import__", "input", "print"})
        self.assertFalse([n for n in ast.walk(tree) if isinstance(n, ast.Constant) and type(n.value) is float])
        self.assertFalse(re.search(r"case_id|expected|SCA[0-9]|L16[15]-|SYNTH_ISS3|G[0-9]{2}|V[0-9]{2}", SOURCE))


class MutantTests(unittest.TestCase):
    def test_table_is_complete(self):
        self.assertEqual(len(listed_mutants()), 343)
        self.assertEqual(set(MUTANTS), set(listed_mutants()))

    def test_every_listed_mutant_is_caught(self):
        for name in MUTANTS:
            with self.subTest(mutant=name):
                self.assertIsNotNone(first_catch(name), "bản sai lọt")

    def test_own_mutants_are_caught(self):
        for name, (scenario, *edits) in OWN_MUTANTS.items():
            with self.subTest(mutant=name):
                module = mutant(edits)
                with self.assertRaises((AssertionError, TypeError, ValueError, KeyError, RecursionError)):  # ném lỗi ra ngoài cũng là sai
                    EXTRA[scenario](module)

    def test_unmutated_copy_passes_the_same_runs(self):
        clean = mutant([])
        for _, rules, case in cases().values():
            run_case(clean, rules, case)
        for scenario in EXTRA.values():
            scenario(clean)

    def test_audit_stops_a_wrong_entry_before_writing(self):
        """Bút toán sai thì phép tự đối soát chặn, không dòng nào được ghi."""
        wrong = mutant(MUTANTS["S83.A"], audit=True)
        paper = wrong.StatePaper.open(*base())
        before = paper.dump(), paper.state()
        with self.assertRaises(wrong.StatePaperError):
            paper.apply("MESSAGE", "E1", T("09:05:00"), {"message": message()})
        self.assertEqual((paper.dump(), paper.state()), before)


if __name__ == "__main__":
    unittest.main()
