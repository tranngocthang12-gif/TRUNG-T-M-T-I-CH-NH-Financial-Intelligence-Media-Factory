"""G3a · Q13 · Nơi duy nhất đổi tiền và cổ phần của danh mục giấy, trên doanh nghiệp giả.

Hợp đồng: docs/hop_dong_gd1/G3a/hop_dong.md, khóa tại #148/8222988456 kèm ba cách đọc K1–K3. K4, K5, K7, K8 và
`register` do luồng chốt kiến trúc quyết (#148/8223164942, 8224014618, 8224931961). Ký hiệu C, P, R, J, Qs, Qb, Qd, Q, S và số mục (§4, C6, V5)
trong tệp này là của hợp đồng ấy.

* Sổ là các dòng JSON một dạng duy nhất, chỉ thêm. Dòng OPEN rồi các dòng sự kiện nối nhau thành một
  chuỗi băm. Các dòng DECISION, mỗi quyết định Q07 đã đăng ký một dòng, là chuỗi băm riêng, nên đăng ký
  sớm hay muộn không đổi byte nào của sổ sự kiện.
* Kiểm xong mới ghi. Lượt bị từ chối, phát lại hay chỉ đọc không đổi byte nào của sổ.
* Tiền tính bằng Fraction. Không số thực, không làm tròn. NAV tính khi hỏi, không lưu vào sổ (§5).
* `load` chạy lại từng dòng qua đúng đường ghi rồi so từng byte. Sai một byte thì báo lỗi.
* Không gọi Q07, Q12, kho giá, mạng hay đồng hồ máy. `at` do người gọi cấp, đúng mẫu và không lùi (C9).
  Sai tiền điều kiện ấy là lỗi của người gọi nên ném StatePaperError, không phải một lý do từ chối.

Cắt nguyên các dòng cuối để lại một sổ cũ hợp lệ, cắt dòng DECISION cuối khi chưa thông điệp nào dùng nó
cũng vậy. Chuỗi băm không tự thấy được. Người giữ sổ phải khóa `head`, `seq` ở nơi khác, như Q14 khóa
`head_T`, `seq_T`.
"""

from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import re

SCHEMA = "TTC_STATE_PAPER_v1"
CONTROLS = {"real_case_authorized": False, "execution_available": False,
            "actual_executable_quantity": 0}

MAX_DEPTH = 32
FIRST_HEAD, HALT_PREFIX = "H0", "HALT/"
APPLIED, REFUSED, REPLAY, HALTED = "APPLIED", "REFUSED", "REPLAY", "HALTED"

_NUMBER = re.compile(r"(0|[1-9][0-9]*)(\.[0-9]*[1-9])?")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+07:00")

_FILL_KEYS = frozenset(("fill_id", "order_id", "side", "qty", "price", "matched_at"))
_MESSAGE_IDS = ("history_id", "branch_id", "state_ref", "decision_id", "intent_id", "plan_id",
                "rule_id", "price_ref", "reason")
_MESSAGE_KEYS = frozenset(_MESSAGE_IDS + (
    "cutoff", "expires_at", "action", "outcome", "qty", "limit_price", "required_qty", "reduce_by",
    "excess_qty", "min_excess_qty", "warning", "actual_executable_quantity", "execution_available"))
_ACTIONS = ("BUY", "REDUCE", "NO_ORDER")
_OUTCOMES = ("BUY", "REDUCE", "RESEARCH", "WAIT", "UNKNOWN", "NO_POLICY")
_OPENING_KEYS = frozenset((
    "history_id", "branch_id", "head", "seq", "feed_complete_through", "match_calendar",
    "decision_schedule", "markets", "balances", "fills"))
_DECISION_KEYS = frozenset((
    "decision_id", "price_ref", "intent_expires_at", "buy", "cap", "by", "authorized_reduce_qty",
    "limit_price", "info"))
_MONEY, _SHARES = ("C", "P", "R", "J"), ("Qs", "Qb", "Qd")


class StatePaperError(ValueError):
    """Mở đầu sai, sổ hỏng, hoặc người gọi vi phạm tiền điều kiện. Không ghi gì."""


def _require(condition, message):
    if not condition:
        raise StatePaperError(message)


# --- Một dạng viết duy nhất -------------------------------------------------------------------

def _canon(x):
    """JSON khóa xếp thứ tự, chỉ ASCII. Đi qua Decimal vì str(int) bị Python chặn ở 4.300 chữ số."""
    if x is None or type(x) in (bool, str, float):
        return json.dumps(x, allow_nan=False)
    if type(x) is int:
        return format(Decimal(x), "f")
    if type(x) is list:
        return "[" + ",".join(map(_canon, x)) + "]"
    if type(x) is dict and all(type(k) is str for k in x):
        names = [json.dumps(k) for k in sorted(x)]
        _require(len(set(names)) == len(names), "Hai khóa khác nhau mà viết ra JSON như nhau")
        return "{" + ",".join(name + ":" + _canon(x[k]) for name, k in zip(names, sorted(x))) + "}"
    raise StatePaperError("Giá trị không viết được thành JSON")


def _plain(x):
    """K8: cửa vào chung. Trả bản sao đúng như đọc lại từ JSON, để sổ đang chạy và sổ nạp lại luôn giữ một giá trị.

    Lồng quá MAX_DEPTH tầng thì báo lỗi. Đếm theo từng tầng bằng vòng lặp nên kết quả không tùy chỗ gọi. Mỗi
    đối tượng chỉ xét một lần trong một tầng, nên giá trị tự chứa chính nó cũng dừng ở đúng trần ấy.
    """
    level, depth = [x], 0
    while level:
        boxes = list({id(v): v for v in level if type(v) in (list, dict)}.values())
        depth += bool(boxes)
        _require(depth <= MAX_DEPTH, "Giá trị lồng quá sâu")
        level = [v for box in boxes for v in (box if type(box) is list else box.values())]
    try:
        return _parse(_canon(x))
    except ValueError as error:
        raise StatePaperError("Giá trị không viết được thành JSON") from error


def _key(x):
    """Khóa để so mã chưa qua kiểm kiểu: 1, true, "1", [1], [true] đều khác nhau. Không viết được thì None."""
    try:
        return _canon(_plain(x))
    except StatePaperError:
        return None


def _parse(text):
    return json.loads(text, parse_int=lambda digits: int(Decimal(digits)))


def _number(text):
    return Fraction(Decimal(text))


def _text(x):
    """Số thập phân đúng mẫu §1. Mọi số ở đây là tổng và tích của số thập phân nên luôn viết hết."""
    places = 0
    while x.denominator != 1:
        x, places = x * 10, places + 1
    digits = format(Decimal(x.numerator), "f").rjust(places + 1, "0")
    return digits[:-places] + "." + digits[-places:] if places else digits


def _digest(row):
    return sha256(_canon({k: v for k, v in row.items() if k != "hash"}).encode("ascii")).hexdigest()


# --- Cửa kiểu: §1, C2, C3, C4 -----------------------------------------------------------------

def _is_id(x):
    return type(x) is str and x != ""


def _is_count(x):
    return type(x) is int and x >= 0


def _is_lots(x, lot):
    return type(x) is int and x > 0 and x % lot == 0


def _is_number(x):
    return type(x) is str and _NUMBER.fullmatch(x) is not None


def _is_price(x):
    return _is_number(x) and x != "0"


def _is_time(x):
    if type(x) is not str or _TIME.fullmatch(x) is None:
        return False
    try:
        datetime(*(int(x[a:b]) for a, b in ((0, 4), (5, 7), (8, 10), (11, 13), (14, 16), (17, 19))))
    except ValueError:
        return False
    return True


def _is_one_of(x, names):
    return type(x) is str and x in names


def _is_message(m, lot):
    if type(m) is not dict or m.keys() != _MESSAGE_KEYS:
        return False
    if not all(_is_id(m[k]) for k in _MESSAGE_IDS):
        return False
    if not (_is_time(m["cutoff"]) and _is_time(m["expires_at"])):
        return False
    if not (m["reduce_by"] is None or _is_time(m["reduce_by"])):
        return False
    if not (_is_one_of(m["action"], _ACTIONS) and _is_one_of(m["outcome"], _OUTCOMES)):
        return False
    if not (_is_count(m["required_qty"]) and _is_count(m["excess_qty"])):
        return False
    if not (m["min_excess_qty"] is None or _is_count(m["min_excess_qty"])):
        return False
    if m["action"] == "NO_ORDER":
        if not (type(m["qty"]) is int and m["qty"] == 0 and m["limit_price"] is None):
            return False
    elif not (_is_lots(m["qty"], lot) and _is_price(m["limit_price"])):
        return False
    if m["required_qty"] > 0:
        if not _is_one_of(m["warning"], ("REDUCTION_OUTSTANDING",)):
            return False
    elif m["warning"] is not None:
        return False
    return (type(m["actual_executable_quantity"]) is int and m["actual_executable_quantity"] == 0
            and m["execution_available"] is False)


def _is_fill(f, lot):
    return (type(f) is dict and f.keys() == _FILL_KEYS and _is_id(f["fill_id"])
            and _is_id(f["order_id"]) and _is_one_of(f["side"], ("BUY", "SELL"))
            and _is_lots(f["qty"], lot) and _is_price(f["price"]) and _is_time(f["matched_at"]))


def _is_feed(p, lot):
    return (type(p) is dict and p.keys() == {"through", "fills"} and _is_time(p["through"])
            and type(p["fills"]) is list and all(_is_fill(f, lot) for f in p["fills"])
            and len({_key(f["fill_id"]) for f in p["fills"]}) == len(p["fills"]))


_TYPED = {
    "MESSAGE": _is_message,
    "FILL": _is_fill,
    "FEED_COMPLETE": _is_feed,
    "EXPIRE": lambda p, lot: type(p) is dict and p.keys() == {"order_id"} and _is_id(p["order_id"]),
    "SETTLE": lambda p, lot: type(p) is dict and p.keys() == {"fill_id"} and _is_id(p["fill_id"]),
}


# --- Số dư và nghĩa vụ ------------------------------------------------------------------------

class _Book:
    """Trạng thái dựng từ các dòng. Mỗi lần ghi làm trên một bản sao rồi mới thay."""

    def __init__(self, balances, head, seq, feed):
        for k in _MONEY:
            setattr(self, k, _number(balances[k]))
        for k in _SHARES:
            setattr(self, k, balances[k])
        self.head, self.seq, self.feed = head, seq, feed
        self.at, self.halted = None, False
        self.orders, self.fills, self.used, self.events = {}, {}, {}, {}

    @property
    def Q(self):
        return self.Qs + self.Qb - self.Qd

    @property
    def S(self):
        return self.Qs - self.Qd

    @property
    def cash(self):
        return self.C - self.P - self.J

    def owed(self, side):
        return [f for f in self.fills.values() if f["side"] == side and not f["settled"]]

    def balances(self):
        return {**{k: _text(getattr(self, k)) for k in _MONEY}, **{k: getattr(self, k) for k in _SHARES}}

    def reconciled(self):
        """§5: C ≥ P + J, Qs ≥ Qd, và P, Qb, R, Qd bằng tổng các nghĩa vụ đang mở."""
        buys, sells = self.owed("BUY"), self.owed("SELL")
        return (self.cash >= 0 and self.S >= 0
                and self.P == sum(f["amount"] for f in buys) and self.Qb == sum(f["qty"] for f in buys)
                and self.R == sum(f["amount"] for f in sells) and self.Qd == sum(f["qty"] for f in sells)
                and self.J == sum(o["left"] * o["unit"] for o in self.orders.values() if o["side"] == "BUY"))


def _six(fill):
    return {k: fill[k] for k in _FILL_KEYS}


class StatePaper:
    """Một nhánh của danh mục giấy. Dùng `open` để tạo, `load` để dựng lại từ byte đã lưu."""

    # --- Tạo, lưu, dựng lại -------------------------------------------------------------------

    @classmethod
    def open(cls, opening, rules, q07_decisions=()):
        _require(type(opening) is dict and type(opening.get("balances")) is dict
                 and _is_number(opening["balances"].get("NAV")), "Mở đầu thiếu số dư hoặc NAV")
        kept = {k: v for k, v in opening["balances"].items() if k != "NAV"}
        paper = cls({**opening, "balances": kept}, rules)
        schedule = paper._opening["decision_schedule"]
        _require(type(q07_decisions) in (list, tuple) and len(q07_decisions) <= len(schedule),
                 "Danh sách quyết định phải là mảng, không dài hơn lịch")
        for decision, slot in zip(q07_decisions, schedule):
            paper.register(decision, slot["at"])
        return paper

    def __init__(self, opening, rules):
        self._opening, self._rules = opening, rules = _plain(opening), _plain(rules)
        try:
            row = {"seq": opening["seq"], "head": opening["head"], "kind": "OPEN", "schema": SCHEMA,
                   "controls": CONTROLS, "opening": opening, "rules": rules, "prev": ""}
            self._read_rules()
            self._read_opening()
        except StatePaperError:
            raise
        except (KeyError, TypeError, ValueError, AttributeError, RecursionError) as error:
            raise StatePaperError("Mở đầu hoặc quy tắc sai cấu trúc") from error
        row["hash"] = _digest(row)
        self._lines, self._hash = [_canon(row)], row["hash"]
        self._registered, self._decisions, self._decision_hash = {}, {}, row["hash"]

    def _read_rules(self):
        rules = self._rules
        _require(_is_id(rules["rule_id"]) and _is_lots(rules["lot_shares"], 1), "Sai mã quy tắc hoặc lô")
        _require(_is_number(rules["fee_rate"]) and _is_number(rules["sell_tax_rate"]), "Sai phí hoặc thuế")
        self._lot, self._fee = rules["lot_shares"], _number(rules["fee_rate"])
        self._sell_keep = 1 - self._fee - _number(rules["sell_tax_rate"])
        _require(self._sell_keep > 0, "Phí và thuế bán ăn hết tiền bán")
        sessions, self._session_of = rules["sessions"], {}
        _require(_is_count(rules["settlement_lag_sessions"]), "Sai số phiên chờ tất toán")
        for number in range(len(sessions)):
            day = sessions[str(number)]
            _require(type(day) is str and _is_time(day + "T" + rules["settlement_time"])
                     and (number == 0 or day > sessions[str(number - 1)]), "Sai bảng phiên")
            self._session_of[day] = number
        self._windows = rules["match_calendars"][self._opening["match_calendar"]]
        for start, end in self._windows:
            _require(_is_time(start) and _is_time(end) and start <= end
                     and start[:10] == end[:10] and start[:10] in self._session_of, "Sai cửa khớp")

    def _read_opening(self):
        opening, balances = self._opening, self._opening["balances"]
        _require(opening.keys() == _OPENING_KEYS and _is_id(opening["history_id"])
                 and _is_id(opening["branch_id"]) and opening["head"] == FIRST_HEAD
                 and _is_count(opening["seq"]) and _is_time(opening["feed_complete_through"]),
                 "Sai khuôn mở đầu")
        _require(balances.keys() == {*_MONEY, *_SHARES, "Q", "S", "cash_available"}
                 and all(_is_number(balances[k]) for k in (*_MONEY, "cash_available"))
                 and all(_is_count(balances[k]) for k in (*_SHARES, "Q", "S")), "Sai kiểu số dư mở đầu")
        self._book = book = _Book(balances, FIRST_HEAD, opening["seq"], opening["feed_complete_through"])

        schedule = opening["decision_schedule"]
        _require(type(schedule) is list and all(_is_time(s["at"]) and _is_time(s["intent_expires_at"])
                                                for s in schedule)
                 and all(a["at"] < b["at"] for a, b in zip(schedule, schedule[1:])), "Sai lịch quyết định")
        markets = opening["markets"].values()
        _require(all(_is_time(m["cutoff"]) and _is_number(m["mark_price"]) for m in markets)
                 and len({m["cutoff"] for m in markets}) == len(markets), "Sai ảnh giá")

        for f in opening["fills"]:
            six = _six(f)
            _require(_is_fill(six, self._lot) and f["side"] == "BUY" and f["status"] == "OPEN"
                     and f["fill_id"] not in book.fills, "Sai khoản mua mở đầu")
            self._record_fill(book, six)
            made = book.fills[f["fill_id"]]
            _require(f["amount"] == _text(made["amount"]) and f["due_at"] == made["due_at"],
                     "Tiền hoặc hạn của khoản mua mở đầu không khớp công thức")
            # §2: lệnh gốc đã đóng, không có giờ mở và không có hạn ý định.
            book.orders[f["order_id"]] = dict(side="BUY", left=0, unit=Fraction(0), limit_price=None,
                                              opened_at=None, expires_at=None, expired=False)
        _require(book.reconciled() and balances["Q"] == book.Q and balances["S"] == book.S
                 and balances["cash_available"] == _text(book.cash), "Số dư mở đầu không khớp nhau")

    def register(self, decision, at):
        """K7: đăng ký quyết định Q07 của giờ `at` trong `decision_schedule`. Không phải sự kiện, không biên nhận.

        Đăng ký theo giờ tăng dần. Giờ bị bỏ qua nghĩa là kỳ ấy Q07 không phát quyết định. Gửi lại đúng
        quyết định ở đúng giờ thì không làm gì. Mọi trường hợp khác là lỗi của người gọi. Quyết định sai kiểu
        vẫn được nhận: Q12 phải trả Q07_INPUT_INVALID, còn Q13 không cấp quyền.
        """
        _require(type(decision) is dict, "Quyết định phải là đối tượng")
        _require(at in [slot["at"] for slot in self._opening["decision_schedule"]], "Giờ quyết định ngoài lịch")
        kept = _plain(decision)
        text = _canon(kept)
        if at in self._registered:
            _require(_canon(self._registered[at]) == text, "Giờ này đã có quyết định khác")
            return
        name = kept.get("decision_id")
        key = _key(name) if "decision_id" in kept else None  # vắng mã thì không có gì để so trùng
        _require(all(at > earlier for earlier in self._registered), "Giờ quyết định không muộn hơn lần trước")
        _require(key not in self._decisions, "Mã quyết định đã đăng ký ở giờ khác")
        if _is_id(name):
            _require("O/P/" + name not in self._book.orders, "Mã lệnh trùng lệnh mở đầu")
        row = {"seq": self._book.seq, "head": self._book.head, "kind": "DECISION", "at": at,
               "decision": kept, "prev": self._decision_hash}
        row["hash"] = _digest(row)
        self._lines.append(_canon(row))
        self._decision_hash = row["hash"]
        self._registered[at] = kept
        if key is not None:
            self._decisions[key] = {"at": at, "decision": kept}

    def dump(self):
        """Toàn bộ sổ. Bản lưu sau luôn bắt đầu bằng đúng các byte của bản lưu trước."""
        return "".join(line + "\n" for line in self._lines).encode("ascii")

    @classmethod
    def load(cls, data):
        """Dựng lại bằng cách chạy lại từng dòng qua đúng đường ghi, rồi so từng byte."""
        _require(type(data) is bytes and data.endswith(b"\n"), "Sổ phải là byte và kết thúc bằng xuống dòng")
        try:
            lines = data[:-1].decode("ascii").split("\n")
            first = _parse(lines[0])
            paper = cls(first["opening"], first["rules"])
            for line in lines[1:]:
                row = _parse(line)
                if row["kind"] == "DECISION":
                    paper.register(row["decision"], row["at"])
                    continue
                content = {"message": row["payload"]} if row["kind"] == "MESSAGE" else row["payload"]
                paper.apply(row["kind"], row["event_id"], row["at"], content)
        except (KeyError, TypeError, ValueError, AttributeError, RecursionError, ArithmeticError) as error:
            raise StatePaperError("Sổ hỏng, không nạp") from error
        _require(paper._lines == lines, "Sổ hỏng, không nạp")
        return paper

    # --- Nhận sự kiện -------------------------------------------------------------------------

    def apply(self, kind, event_id, at, payload):
        """Kiểm theo đúng thứ tự §4. Chỉ ghi khi đã qua hết. Trả biên nhận bảy trường."""
        self._clock(at)
        book, is_message = self._book, _is_one_of(kind, ("MESSAGE",))
        # K2: nội dung của MESSAGE là đối tượng `message`, khóa khác nằm ngoài nó không xét.
        content = payload.get("message") if is_message and type(payload) is dict else payload
        source = content.get("reason") if is_message and type(content) is dict else None

        if not (_is_id(event_id) and _is_one_of(kind, _TYPED) and _TYPED[kind](content, self._lot)):
            return self._receipt(REFUSED, "TYPE_INVALID", source)
        event_id, content, source = _plain([event_id, content, source])
        if book.halted:
            return self._receipt(REFUSED, "BRANCH_HALTED", source)
        written = _canon([kind, content])
        if book.events.get(event_id) == written:
            return self._receipt(REPLAY, "SAME_EVENT", source)
        verdict, reason = getattr(self, "_check_" + kind.lower())(content, at)
        # §4 bước 3: mã đã ghi mà nội dung khác thì chỉ kết luận dừng nhánh được vượt qua.
        # Trong năm loại, chỉ FILL và FEED_COMPLETE có thể dừng nhánh.
        taken = event_id in book.events or event_id == FIRST_HEAD or event_id.startswith(HALT_PREFIX)
        if taken and verdict != HALTED:
            return self._receipt(REFUSED, "EVENT_ID_CONFLICT", source)
        if verdict in (REFUSED, REPLAY):
            return self._receipt(verdict, reason, source)

        after = deepcopy(book)
        after.seq, after.at = book.seq + 1, at
        after.head = HALT_PREFIX + _canon(after.seq) if taken else event_id
        after.events[event_id] = written
        order_id = None
        if verdict == HALTED:
            after.halted = True
        else:
            order_id = getattr(self, "_post_" + kind.lower())(after, content, at)
        if not after.reconciled():
            raise StatePaperError("Số dư sau dòng này không đối soát được, không ghi")
        receipt = dict(verdict=verdict, reason=reason, source_reason=source, committed=True,
                       order_id=order_id, head=after.head, seq=after.seq)
        row = {"seq": after.seq, "head": after.head, "event_id": event_id, "kind": kind, "at": at,
               "payload": content, "receipt": receipt, "balances": after.balances(), "prev": self._hash}
        row["hash"] = _digest(row)
        line = _canon(row)
        self._book, self._hash = after, row["hash"]
        self._lines.append(line)
        return receipt

    def _receipt(self, verdict, reason, source):
        return dict(verdict=verdict, reason=reason, source_reason=source, committed=False,
                    order_id=None, head=self._book.head, seq=self._book.seq)

    def _clock(self, at):
        _require(_is_time(at) and (self._book.at is None or at >= self._book.at),
                 "`at` sai mẫu hoặc lùi so với dòng đã ghi")

    # --- §4: từng bảng kiểm, không đổi gì -----------------------------------------------------

    def _check_message(self, m, at):
        book = self._book
        used = book.used.get(m["decision_id"])
        if used is not None:
            return (REPLAY, "SAME_PLAN") if used == _canon(m) else (REFUSED, "DECISION_ALREADY_USED")
        found = self._decisions.get(_key(m["decision_id"]))
        decision = None if found is None else found["decision"]
        if decision is None or any(m[k] != v for k, v in self._lineage(decision).items()):
            return REFUSED, "LINEAGE_MISMATCH"
        if at > m["expires_at"]:
            return REFUSED, "INTENT_EXPIRED"
        if m["state_ref"] != book.head:
            return REFUSED, "STATE_CHANGED"
        if any(o["left"] > 0 for o in book.orders.values()):
            return REFUSED, "ORDER_OPEN"
        if m["action"] == "NO_ORDER":
            return "NO_ORDER", "NO_ORDER_RECORDED"
        if not self._authorized(decision, m):
            return REFUSED, "NOT_AUTHORIZED"
        if m["action"] == "BUY":
            if m["qty"] * self._buy_unit(m["limit_price"]) > book.cash:
                return REFUSED, "CASH_INCLUDING_FEE"
            return APPLIED, "RESERVED"
        if m["qty"] > book.S:
            return REFUSED, "INSUFFICIENT_SELLABLE"
        return APPLIED, "SELL_ORDER_OPEN"

    def _lineage(self, decision):
        ref = decision.get("price_ref")
        market = self._opening["markets"].get(ref) if type(ref) is str else None
        return {"history_id": self._opening["history_id"], "branch_id": self._opening["branch_id"],
                "intent_id": "I/" + decision["decision_id"], "plan_id": "P/" + decision["decision_id"],
                "rule_id": self._rules["rule_id"], "price_ref": ref,
                "cutoff": None if market is None else market["cutoff"], "expires_at": decision.get("intent_expires_at")}

    def _authorized(self, decision, m):
        voluntary, buy, cap = (decision.get(k) for k in ("voluntary_sell_qty", "buy", "cap"))
        if m["limit_price"] != decision.get("limit_price"):
            return False
        if voluntary is not None:  # V5: luôn bác BUY, bán thì đúng bằng V
            return m["action"] == "REDUCE" and self._valid_voluntary(decision) and m["qty"] == voluntary
        if buy is not None and cap is not None:  # C10
            return False
        if m["action"] == "BUY":
            granted = buy
        else:  # K5: không có `cap` thì không có quyền giảm. C6: nhỏ hơn quyền thì vẫn nhận
            granted = None if cap is None else decision.get("authorized_reduce_qty")
        return type(granted) is int and m["qty"] <= granted

    def _valid_voluntary(self, d):
        """V2 (a) và (c). Phần (b), trạng thái trùng `head`, đã kiểm ở STATE_CHANGED."""
        info = d.get("info")
        return (d.keys() >= _DECISION_KEYS and _is_id(d["price_ref"]) and _is_time(d["intent_expires_at"])
                and type(info) is dict
                and all(type(info.get(k)) is bool for k in ("allow_research", "allow_wait"))
                and all(_is_count(info.get(k)) for k in ("budget_points", "work_points", "delay_points"))
                and _is_lots(d["voluntary_sell_qty"], self._lot) and d["voluntary_sell_qty"] <= self._book.Q
                and _is_price(d["limit_price"])
                and all(d[k] is None for k in ("buy", "cap", "by", "authorized_reduce_qty")))

    def _check_fill(self, f, at):
        book, matched = self._book, f["matched_at"]
        old = book.fills.get(f["fill_id"])
        if old is not None:
            if _six(old) == f:  # K1: chỉ so sáu trường, kể cả khoản mở đầu và sau tất toán
                return REPLAY, "SAME_FILL"
            if old["matched_at"] <= book.feed or matched <= book.feed:
                return HALTED, "LATE_FILL_CONFLICT"
            return REFUSED, "FILL_ID_CONFLICT"
        if matched <= book.feed:
            return HALTED, "LATE_FILL_CONFLICT"
        order = book.orders.get(f["order_id"])
        if order is None:
            return REFUSED, "UNKNOWN_ORDER"
        if matched > at:
            return REFUSED, "FUTURE_EVENT"
        if order["opened_at"] is not None and matched < order["opened_at"]:
            return REFUSED, "FILL_BEFORE_ORDER"
        if f["side"] != order["side"]:
            return REFUSED, "FILL_SIDE_MISMATCH"
        if order["expired"] or (order["expires_at"] is not None and matched > order["expires_at"]):
            return REFUSED, "ORDER_ALREADY_EXPIRED"
        if not any(start <= matched <= end for start, end in self._windows):
            return REFUSED, "OUTSIDE_MATCH_WINDOW"
        if order["left"] == 0:
            return REFUSED, "ORDER_NOT_OPEN"
        if f["qty"] > order["left"]:
            return REFUSED, "FILL_EXCEEDS_ORDER"
        price, limit = _number(f["price"]), _number(order["limit_price"])
        if (price > limit) if f["side"] == "BUY" else (price < limit):
            return REFUSED, "LIMIT_PRICE"
        if f["qty"] == order["left"]:
            return "FULL_FILL", f["side"] + "_COMPLETE"
        return "PARTIAL_FILL", f["side"] + "_PARTIAL"

    def _check_feed_complete(self, p, at):
        through, start = p["through"], self._opening["feed_complete_through"]
        if through > at:
            return REFUSED, "FUTURE_EVENT"
        recorded = {k: _six(f) for k, f in self._book.fills.items() if start < f["matched_at"] <= through}
        if {f["fill_id"]: f for f in p["fills"]} != recorded:
            return HALTED, "FEED_MISMATCH"
        if through <= self._book.feed:
            return REPLAY, "ALREADY_CERTIFIED"
        return APPLIED, "FEED_CERTIFIED"

    def _check_expire(self, p, at):
        order = self._book.orders.get(p["order_id"])
        if order is None or order["left"] == 0:
            return REFUSED, "ORDER_NOT_OPEN"
        if at < order["expires_at"]:
            return REFUSED, "NOT_YET_EXPIRED"
        if self._book.feed < order["expires_at"]:
            return REFUSED, "FILL_FEED_INCOMPLETE"
        return APPLIED, "EXPIRED_REMAINDER"

    def _check_settle(self, p, at):
        fill = self._book.fills.get(p["fill_id"])
        if fill is not None and fill["settled"]:
            return REFUSED, "OBLIGATION_ALREADY_CLOSED"
        if fill is None:
            return REFUSED, "UNKNOWN_OBLIGATION"
        if fill["due_at"] is None or at < fill["due_at"]:
            return REFUSED, "NOT_DUE"
        return APPLIED, fill["side"] + "_SETTLED"

    # --- §5: đẳng thức cập nhật, chỉ chạy trên bản sao sau khi đã qua kiểm --------------------

    def _buy_unit(self, price):
        return _number(price) * (1 + self._fee)

    def _due(self, matched_at):
        """09:00 của phiên khớp cộng hai. K4: phiên ấy ngoài bảng `sessions` thì hạn chưa biết, None."""
        number = self._session_of[matched_at[:10]] + self._rules["settlement_lag_sessions"]
        day = self._rules["sessions"].get(_canon(number))
        return None if day is None else day + "T" + self._rules["settlement_time"]

    def _record_fill(self, book, six):
        keep = self._buy_unit(six["price"]) if six["side"] == "BUY" else _number(six["price"]) * self._sell_keep
        made = {**six, "amount": six["qty"] * keep, "due_at": self._due(six["matched_at"]), "settled": False}
        book.fills[six["fill_id"]] = made
        return made["amount"]

    def _post_message(self, book, m, at):
        book.used[m["decision_id"]] = _canon(m)
        if m["action"] == "NO_ORDER":
            return None
        order_id, side = "O/" + m["plan_id"], "BUY" if m["action"] == "BUY" else "SELL"
        unit = self._buy_unit(m["limit_price"])
        book.orders[order_id] = dict(side=side, left=m["qty"], unit=unit, limit_price=m["limit_price"],
                                     opened_at=at, expires_at=m["expires_at"], expired=False)
        if side == "BUY":
            book.J += m["qty"] * unit
        return order_id

    def _post_fill(self, book, f, at):
        order, amount = book.orders[f["order_id"]], self._record_fill(book, dict(f))
        order["left"] -= f["qty"]
        if f["side"] == "BUY":
            book.J -= f["qty"] * order["unit"]
            book.P += amount
            book.Qb += f["qty"]
        else:
            book.R += amount
            book.Qd += f["qty"]
        return f["order_id"]

    def _post_feed_complete(self, book, p, at):
        book.feed = p["through"]

    def _post_expire(self, book, p, at):
        order = book.orders[p["order_id"]]
        if order["side"] == "BUY":
            book.J -= order["left"] * order["unit"]
        order["left"], order["expired"] = 0, True
        return p["order_id"]

    def _post_settle(self, book, p, at):
        fill = book.fills[p["fill_id"]]
        fill["settled"] = True
        if fill["side"] == "BUY":
            book.C -= fill["amount"]
            book.P -= fill["amount"]
            book.Qs += fill["qty"]
            book.Qb -= fill["qty"]
        else:
            book.C += fill["amount"]
            book.R -= fill["amount"]
            book.Qs -= fill["qty"]
            book.Qd -= fill["qty"]

    # --- Chỉ đọc ------------------------------------------------------------------------------

    def snapshot(self, at):
        """Mười một ô `after`. NAV lấy ảnh giá có `cutoff` lớn nhất không muộn hơn `at`, kể cả bằng."""
        self._clock(at)
        book = self._book
        seen = [m for m in self._opening["markets"].values() if m["cutoff"] <= at]
        _require(seen, "Chưa có ảnh giá nào không muộn hơn `at`")
        mark = _number(max(seen, key=lambda m: m["cutoff"])["mark_price"])
        return {**self._read_balances(), "NAV": _text(book.C + book.R - book.P + mark * book.Q)}

    def _read_balances(self):
        book = self._book
        return {**book.balances(), "Q": book.Q, "S": book.S, "cash_available": _text(book.cash)}

    def state(self):
        """Bản chụp cho Q12. `head` là `state_ref`. Khoản mua đang chờ có `due_at` null khi hạn chưa biết.

        Kèm phần cố định của nhánh mà Q12 cần: mã nhánh và quy tắc, lô, lịch, cửa khớp, ảnh giá.
        """
        book, opening = self._book, self._opening
        fixed = {"history_id": opening["history_id"], "branch_id": opening["branch_id"],
                 "rule_id": self._rules["rule_id"], "lot_shares": self._lot,
                 "decision_schedule": opening["decision_schedule"], "match_windows": self._windows,
                 "markets": opening["markets"]}
        return {**deepcopy(fixed), "head": book.head, "seq": book.seq, "balances": self._read_balances(),
                "pending_buys": [{k: f[k] for k in ("fill_id", "qty", "due_at")} for f in book.owed("BUY")],
                "feed_complete_through": book.feed}

    def decision(self, decision_id):
        """Quyết định đã đăng ký dưới mã này, kèm giờ của nó, hoặc None. Mã sai kiểu vẫn tìm được: 7 khác "7".

        K8: mã lồng quá trần thì như mã chưa đăng ký.
        """
        return deepcopy(self._decisions.get(_key(decision_id)))

    def answer(self, decision_id, at):
        """Hai ô `reads` (C7). Có N dương thì hỏi `deliverable_by`, có `buy` thì hỏi `buy_bound`.

        K7: hỏi trước giờ đã đăng ký thì quyết định coi như chưa có, dù nhánh mở sẵn cả danh sách.
        """
        self._clock(at)
        reads, book = {"deliverable_by": None, "buy_bound": None}, self._book
        found = self._decisions.get(_key(decision_id)) if _is_id(decision_id) else None
        if found is None or at < found["at"]:
            return reads
        d = found["decision"]
        if d.get("voluntary_sell_qty") is not None:  # V3: Q12 không hỏi Q13 câu nào
            return reads
        base = {"history_id": self._opening["history_id"], "branch_id": self._opening["branch_id"],
                "state_ref": book.head, "decision_id": d["decision_id"]}
        need, by, buy, limit = (d.get(k) for k in ("authorized_reduce_qty", "by", "buy", "limit_price"))
        if _is_count(need) and need > 0 and _is_time(by):
            due = sum(f["qty"] for f in book.owed("BUY") if f["due_at"] is not None and f["due_at"] <= by)
            status = "ENOUGH" if book.S >= need else "SHORT" if book.S + due < need else "UNCLEAR"
            reads["deliverable_by"] = {**base, "qty": need, "by": by, "status": status, "S": book.S,
                                       "due_by_qty": due,
                                       "source_shortfall_qty": max(0, need - book.S - due)}
        elif _is_count(buy) and buy > 0 and _is_price(limit):
            reads["buy_bound"] = {**base, "qty": buy, "limit_price": limit,
                                  "buy_bound": _text(buy * self._buy_unit(limit))}
        return reads

    def rows(self, upto_seq=None):
        """Các dòng OPEN, DECISION và sự kiện có `seq` không quá `upto_seq`. Bản sao, sửa không động tới sổ."""
        first, last = self._opening["seq"], self._book.seq
        upto = last if upto_seq is None else upto_seq
        _require(_is_count(upto) and first <= upto <= last, "`upto_seq` ngoài sổ")
        return [row for row in map(_parse, self._lines) if row["seq"] <= upto]


# --- §6 và C8: Q14 chấm hạn trên các dòng đã khóa ---------------------------------------------

def grade_deadlines(rows, T, head_T, seq_T):
    """Chấm mọi yêu cầu giảm có `cap` tới giờ T, trên `StatePaper.rows()`.

    Chỉ đọc các dòng có `seq` không quá `seq_T`, kể cả dòng DECISION: quyết định đăng ký sau vị trí khóa
    chưa có mặt ở lần khóa ấy. Dòng thiếu trường hay sai kiểu thì báo lỗi như `load`.
    """
    try:
        return _grade(rows, T, head_T, seq_T)
    except StatePaperError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError, ArithmeticError) as error:
        raise StatePaperError("Các dòng đưa vào chấm bị hỏng") from error


def _grade(rows, T, head_T, seq_T):
    _require(_is_time(T) and _is_count(seq_T), "Sai kiểu T hoặc seq_T")
    prefix = [r for r in rows if r["seq"] <= seq_T]
    ledger = [r for r in prefix if r["kind"] != "DECISION"]
    registered = [r for r in prefix if r["kind"] == "DECISION"]
    _require(ledger and ledger[0]["kind"] == "OPEN", "Thiếu dòng mở đầu")
    for chain, link in ((ledger, ""), (registered, ledger[0]["hash"])):
        for row in chain:
            _require(row["prev"] == link and row["hash"] == _digest(row), "Chuỗi dòng không liền")
            link = row["hash"]
    first, events = ledger[0], ledger[1:]
    _require(ledger[-1]["seq"] == seq_T and ledger[-1]["head"] == _plain(head_T)
             and all(r["at"] <= T for r in events), "Vị trí khóa không khớp sổ")
    # Quyết định của giờ sau T không được động tới kết quả tại T, kể cả khi mã của nó sai kiểu.
    known = {_key(r["decision"]["decision_id"]) for r in registered if r["at"] <= T and "decision_id" in r["decision"]}
    _require(all(_key(r["payload"]["decision_id"]) in known for r in events
                 if r["kind"] == "MESSAGE" and r["receipt"]["verdict"] != HALTED), "Thiếu dòng quyết định đã dùng")
    halted = any(r["receipt"]["verdict"] == HALTED for r in events)
    certified = [r for r in events if r["receipt"]["reason"] == "FEED_CERTIFIED"]
    moves = [(r["payload"]["matched_at"], r["payload"]["qty"] * (1 if r["payload"]["side"] == "BUY" else -1))
             for r in events if r["kind"] == "FILL" and r["receipt"]["verdict"] != HALTED]
    opened = first["opening"]["balances"]["Q"]

    records = []
    for row in registered:
        decision = row["decision"]
        cap, by = decision.get("cap"), decision.get("by")
        if cap is None or row["at"] > T:
            continue
        record = {"source_decision_id": decision.get("decision_id"), "deadline": by, "cap": cap,
                  "as_of_event": None, "as_of_seq": None, "Q_at_deadline": None, "overdue_qty": None,
                  "status": "UNKNOWN"}
        final = next((r for r in certified if _is_time(by) and r["payload"]["through"] >= by), None)
        if final is not None and not halted and _is_count(cap):
            held = opened + sum(q for matched, q in moves if matched <= by)
            late = max(0, held - cap)
            record.update(as_of_event=final["head"], as_of_seq=final["seq"], Q_at_deadline=held,
                          overdue_qty=late, status="OVERDUE" if late else "MET")
        records.append(record)
    return {"Q_T": opened + sum(q for _, q in moves), "deadline_records": records}
