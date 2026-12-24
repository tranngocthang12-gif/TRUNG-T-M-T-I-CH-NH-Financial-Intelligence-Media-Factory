"""BH-15 · Q10 · Tồn kho, phải thu khách hàng và doanh thu thuần. SYNTHETIC ONLY, DIAGNOSTIC_ONLY, chỉ đọc.

Nơi dùng duy nhất: ``python -B -m decision_support.q10_working_capital --public-case``. Mỗi lần đọc đúng một object
JSON qua stdin gồm cutoff, facts, revisions, events (không nhận mã ca hay đáp án) và in đúng một bản ghi tám khóa ra
stdout. Hồ sơ áp dụng bài học cùng trạng thái thật của ``evaluate_application`` ghi riêng ra stderr, không thay stdout.

Cách làm:
  * Dựng kho Q06 thật (FactVersion, DocMeta, FactStore, populate) đúng cách tạo chứng từ, kỳ, thứ tự ghi, đơn vị và
    phiên bản của bộ dữ kiện mẫu MFG_PUBLIC_1, rồi đọc lại từng dữ kiện bằng khóa kinh tế đầy đủ tại đúng mốc qua
    ``FactStore.resolve``, ``status`` và ``head_at``. Vai của một dữ kiện do chủ thể, dòng, kỳ, phạm vi và tiền tệ
    quyết định, không do nhãn alias.
  * Ba tốc độ (doanh thu thuần, tồn kho, phải thu khách hàng) tính riêng bằng cuối chia đầu trừ 1, chỉ khi mẫu dương.
    Hai phép so với doanh thu tính riêng. Mất căn cứ nào chỉ rút phép phụ thuộc; không điền 0, không chia cho 0.
  * Chứng từ sau kỳ chỉ được dùng khi đúng lô tồn cuối kỳ và đo bằng giá vốn (bán), hoặc đúng nhóm nợ cũ và là tiền
    thu (thu). Mẫu số của tỷ lệ phải do chính chứng từ nêu; không lấy số dư B01 thay vào.
  * Chứng từ đã biết còn phải nhất quán về thời gian: mốc khả dụng và mốc ghi cùng nằm sau ngày khóa sổ tính theo
    UTC+07, và mốc khả dụng không sau mốc ghi. Đây chỉ là điều kiện cần; mốc của hồ sơ không thay ngày bán hay ngày
    thu thực tế. Chứng từ mâu thuẫn mốc vẫn có dấu đã biết nhưng không được dùng.
  * Lời giải thích tách giá bán khỏi tốc độ luân chuyển và chỉ nói chứng từ xác nhận phần nó đo; phần còn lại chưa
    được các chứng từ đang đọc xác nhận, không kết luận là chưa bán, chưa thu, chưa có chứng từ hay mất vốn.
  * Bài BH-15 lấy từ sổ hiện hành qua ``tools.experience_audit.parse_lessons`` và được xét bằng
    ``experience.evaluate_application`` với điều kiện, ngoại lệ và chứng cứ của chính hồ sơ đã đọc.

Không suy tổn thất, gian lận, số gộp hay số thuần; không tính dự phòng; không sinh giá, điểm, xác suất, quyền Q07
hay lệnh. Sự kiện và phiên bản chưa biết tại mốc không vào báo cáo, dấu lịch sử hay nhật ký.
"""
import argparse
from dataclasses import replace
from datetime import date, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import pathlib
import platform
import re
import sys

from .experience import (ApplicabilityContext, ExceptionCheck, ExceptionCondition, ExperienceApplication,
                         ExperienceRule, SourceAttribution, evaluate_application)
from .q0607.facts_v2 import FactStore, FactVersion, LineItem, Locator, Period, Times, canonical, ts
from .q0607.registry import DocMeta
from .q0607.synth import populate
from .q0607.units import Quantity, Rounding, Unit

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "library/kinh_nghiem/SO_KINH_NGHIEM.md"
LESSON_ID = "BH-15"
RULE_ID = "EXP-Q10-BH15-WORKING-CAPITAL-v1"
EXCEPTION_ID = "BASE_NOT_POSITIVE"
LOG_SCHEMA = "Q10_BH15_APPLICATION_LOG_v1"
CONTEXT = ("VN", "MANUFACTURING", "NON_FINANCIAL", "FUNDAMENTAL_RESEARCH", 365)

# ----------------------------------------------------------------------------- mẫu fixture MFG_PUBLIC_1 (đã khóa)
NAMESPACE, ENTITY, SCOPE, CURRENCY = "SYNTHETIC", "SYNTH_MFG_BOOK_01", "CONSOLIDATED", "VND"
FIXTURE_LABEL, FORM_VERSION, UNIT_LABEL = "MFG_BOOK_01", "MFG_TEST_1", "VND_BN"
STAMP = "2026-04-10T08:00:00+07:00"                 # bản ghi gốc có sẵn và được ghi tại mốc kỹ thuật này
BASE_YEAR, END_YEAR = 2024, 2025
PERIOD_END = "2025-12-31"
CLOSE_DATE = date.fromisoformat(PERIOD_END)         # ngày khóa sổ của lô tồn và nhóm nợ cuối kỳ
CLOSE_ZONE = timezone(timedelta(hours=7))           # mốc chốt của đề tính theo UTC+07
TIME_MISMATCH = "FOLLOWUP_TIME_MISMATCH"            # chứng từ đã biết nhưng mốc mâu thuẫn với ngày khóa sổ
# Mã chỉ tiêu nội bộ của đề (không phải mã dòng quy định): chỉ tiêu -> (báo cáo, dòng, cơ sở kỳ).
CODES = {"NI": ("B02", "60", "FY"), "CFO": ("B03", "20", "FY"), "REV": ("B02", "10", "FY"),
         "INV": ("B01", "MFG_INVENTORY_END", "INSTANT"), "AR": ("B01", "MFG_TRADE_RECEIVABLES_END", "INSTANT"),
         "CHANGE_INV": ("B03", "MFG_CHANGE_INVENTORY", "FY")}
METRICS = ("REV", "INV", "AR")                      # thứ tự xét: doanh thu thuần, tồn kho, phải thu khách hàng
FLOW_OF = {"INV": "CHANGE_INV"}                     # dòng biến động B03 dễ bị thế cho số dư B01
FIELD = {"REV": "revenue_growth", "INV": "inventory_growth", "AR": "ar_growth"}
LABEL = {"REV": "REVENUE", "INV": "INVENTORY", "AR": "AR"}
# Chứng từ sau kỳ: đúng lô tồn cuối FY2025 đo bằng giá vốn; đúng nhóm nợ cuối FY2025 và là tiền thu.
FOLLOWUP = {
    "SALE": {"cohort": "INV25_LOT", "measure": "COST", "base_measure": "COST",
             "wrong_cohort": "LOT_MISMATCH", "wrong_measure": "NOT_COST"},
    "RECEIPT": {"cohort": "AR25_OLD", "measure": "CASH", "base_measure": "CLAIM",
                "wrong_cohort": "COHORT_MISMATCH", "wrong_measure": "NOT_CASH"},
}

TOP_KEYS = frozenset({"cutoff", "facts", "revisions", "events"})
FACT_KEYS = frozenset({"metric", "year", "amount", "currency", "scale_exp", "scope", "version"})
REVISION_KEYS = frozenset({"supersedes", "amount", "recorded_at", "revision_reason", "version"})
EVENT_KEYS = frozenset({"event", "available_at", "recorded_at", "entity", "scope", "period_end", "unit", "cohort",
                        "measure", "amount", "base_amount", "base_measure", "ref"})
ALIAS = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")
AMOUNT = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")          # số tiền trên chứng từ sau kỳ: không âm

# ----------------------------------------------------------------------------- lời Việt (chỉ phụ thuộc trạng thái tại mốc)
NAME = {"REV": "doanh thu thuần", "INV": "tồn kho", "AR": "phải thu khách hàng"}
REL_TEXT = {"GT": "cao hơn", "EQ": "bằng", "LT": "thấp hơn"}
REL_NOTE = {"GT": "dấu hiệu cần soi, chưa phải kết luận", "EQ": "phép so này không cho dấu hiệu cần soi",
            "LT": "phép so này không cho dấu hiệu cần soi"}
CAUSE_TEXT = {
    "SCOPE": "chỉ đọc được số ở phạm vi khác hợp nhất, không có chuyển đổi hợp lệ",
    "CURRENCY": "chỉ đọc được số bằng tiền tệ khác VND, không có chuyển đổi hợp lệ",
    "NOT_BALANCE": "chỉ đọc được dòng biến động của B03, không thế được cho số dư của B01",
    "MISSING": "chưa đọc được tại mốc này",
    "AMBIGUOUS": "có các bản ghi Q06 còn mâu thuẫn, chưa phân định",
    "CONTRADICTED": "có bằng chứng Q06 đang bị bác hoặc xung đột",
    "ZERO_BASE": "bằng 0 nên không chia; số 0 có nguồn vẫn được giữ làm dữ kiện",
    "NEGATIVE_BASE": "âm nên tốc độ thay đổi không có nghĩa",
}
CAUSE_ASK = {
    "SCOPE": "{name} {when} ở phạm vi hợp nhất là bao nhiêu?",
    "CURRENCY": "{name} {when} tính bằng VND là bao nhiêu, theo căn cứ chuyển đổi nào?",
    "NOT_BALANCE": "Số dư {name} trên B01 tại {when} là bao nhiêu?",
    "MISSING": "{name} {when} ở phạm vi hợp nhất là bao nhiêu?",
    "AMBIGUOUS": "Bản ghi nào của {name} {when} là đúng, theo chứng từ gốc nào?",
    "CONTRADICTED": "Bản ghi nào của {name} {when} là đúng, theo chứng từ gốc nào?",
    "ZERO_BASE": "Vì sao {name} {when} bằng 0, và kỳ gốc dương nào so sánh được?",
    "NEGATIVE_BASE": "Vì sao {name} {when} âm, và kỳ gốc dương nào so sánh được?",
}
CAUSE_NEED = {
    "SCOPE": "Báo cáo hợp nhất có {name} {when} cùng đơn vị, hoặc căn cứ chuyển đổi hợp lệ từ số riêng sang hợp nhất.",
    "CURRENCY": "{name} {when} bằng VND kèm căn cứ chuyển đổi tiền tệ.",
    "NOT_BALANCE": "Số dư {name} trên B01 tại {when}, không phải dòng biến động của B03.",
    "MISSING": "Dữ kiện {name} {when} đúng phạm vi hợp nhất và đơn vị.",
    "AMBIGUOUS": "Chứng từ gốc phân định các bản ghi {name} {when} đang mâu thuẫn.",
    "CONTRADICTED": "Chứng từ gốc phân định các bản ghi {name} {when} đang mâu thuẫn.",
    "ZERO_BASE": "Giải thích có chứng từ vì sao {name} {when} bằng 0 và một kỳ gốc dương so sánh được.",
    "NEGATIVE_BASE": "Giải thích có chứng từ vì sao {name} {when} âm và một kỳ gốc dương so sánh được.",
}
BASE_TEXT = {
    "MISSING_COHORT_BASE": "chứng từ không nêu mẫu số riêng",
    "COHORT_BASE_MEASURE": "mẫu số của chứng từ đo bằng thước khác",
    "ZERO_COHORT_BASE": "mẫu số của chứng từ bằng 0",
    "EXCEEDS_COHORT_BASE": "tử số lớn hơn mẫu số của chính chứng từ",
}
REJECT_TEXT = {
    "LOT_MISMATCH": f"Chứng từ bán bị loại: hàng bán không thuộc lô tồn cuối FY{END_YEAR} (chẳng hạn lô mới); không "
                    "nhận giá vốn, tỷ lệ hay cờ giá bán mục tiêu từ chứng từ này.",
    "NOT_COST": "Chứng từ bán bị loại: số ghi không đo bằng giá vốn (chẳng hạn doanh thu bán); không chia cho giá vốn "
                "của lô và không nhận cờ giá bán mục tiêu từ chứng từ này.",
    "COHORT_MISMATCH": f"Chứng từ thu bị loại: tiền thu không thuộc nhóm nợ cuối FY{END_YEAR} (chẳng hạn nợ mới phát "
                       "sinh).",
    "NOT_CASH": "Chứng từ thu bị loại: khoản ghi không phải tiền thu (chẳng hạn bù trừ công nợ).",
    "FOLLOWUP_ENTITY": "Một chứng từ sau kỳ bị loại vì sai doanh nghiệp.",
    "FOLLOWUP_SCOPE": "Một chứng từ sau kỳ bị loại vì không cùng phạm vi hợp nhất.",
    "FOLLOWUP_PERIOD": f"Một chứng từ sau kỳ bị loại vì không gắn với ngày khóa sổ 31/12/{END_YEAR}.",
    "FOLLOWUP_UNIT": "Một chứng từ sau kỳ bị loại vì khác đơn vị tiền, không có chuyển đổi hợp lệ.",
    "MULTIPLE_SALE_DOCUMENTS": "Có nhiều chứng từ bán cùng đủ điều kiện: chưa phân định cộng dồn hay thay thế nên "
                               "không dùng chứng từ nào.",
    "MULTIPLE_RECEIPT_DOCUMENTS": "Có nhiều chứng từ thu cùng đủ điều kiện: chưa phân định cộng dồn hay thay thế nên "
                                  "không dùng chứng từ nào.",
    # Câu này đi sau tên loại chứng từ bị loại (xem _owner_text).
    TIME_MISMATCH: f" đã biết nhưng bị loại vì mốc thời gian mâu thuẫn với ngày khóa sổ 31/12/{END_YEAR}: mốc khả dụng "
                   "và mốc ghi phải cùng nằm sau ngày khóa sổ tính theo giờ UTC+07, và mốc khả dụng không được sau "
                   "mốc ghi. Mốc của hồ sơ không thay được ngày giao dịch thực tế nên không nhận số nào từ đó.",
}
KIND_NAME = {"SALE": "chứng từ bán", "RECEIPT": "chứng từ thu"}
TIME_NEED = {
    "SALE": f"Chứng từ bán của đúng lô tồn cuối FY{END_YEAR} có mốc khả dụng và mốc ghi nhất quán, cùng nằm sau ngày "
            f"khóa sổ 31/12/{END_YEAR} theo giờ UTC+07, kèm ngày bán thực tế: chứng từ đang đọc mâu thuẫn về mốc nên "
            "chưa chứng minh được giao dịch sau kỳ.",
    "RECEIPT": f"Chứng từ thu của đúng nhóm nợ cuối FY{END_YEAR} có mốc khả dụng và mốc ghi nhất quán, cùng nằm sau "
               f"ngày khóa sổ 31/12/{END_YEAR} theo giờ UTC+07, kèm ngày thu thực tế: chứng từ đang đọc mâu thuẫn về "
               "mốc nên chưa chứng minh được khoản thu sau kỳ.",
}
INV_NEED = {
    "GT": f"Với tồn kho 31/12/{END_YEAR}: đơn đã ký và lịch giao gắn đúng lô, tuổi hàng, bảng giá trị tồn kho tách theo "
          "lượng và giá vốn đơn vị; sau kỳ là chứng từ bán của đúng lô ghi theo giá vốn, kèm giá vốn của chính lô, "
          "ngày bán thực tế và hàng trả lại. Có đơn và giao đúng lịch ủng hộ tích hàng theo đơn; lô tồn lâu không có "
          "đơn ủng hộ chậm luân chuyển. Giá bán so với giá bán mục tiêu là câu hỏi riêng về giá, không phân biệt "
          "được hai cách giải thích này.",
    "EQ": f"Bảng giá trị tồn kho tại 31/12/{BASE_YEAR} và 31/12/{END_YEAR} tách theo lượng và giá vốn đơn vị, để biết "
          "thay đổi giá trị tồn kho đến từ lượng hàng hay từ giá vốn đơn vị; phép so tồn kho kỳ này chưa cần chứng "
          "từ phân biệt khác.",
    "LT": f"Bảng giá trị tồn kho tại 31/12/{BASE_YEAR} và 31/12/{END_YEAR} tách theo lượng và giá vốn đơn vị, để biết "
          "thay đổi giá trị tồn kho đến từ lượng hàng hay từ giá vốn đơn vị; phép so tồn kho kỳ này chưa cần chứng "
          "từ phân biệt khác.",
}
AR_NEED = {
    "GT": f"Với phải thu 31/12/{END_YEAR}: kỳ hạn và ngày đến hạn từng khoản, điều khoản thanh toán có nới hay không, "
          "doanh thu ghi dồn cuối kỳ và hàng trả lại sau kỳ; sau kỳ là chứng từ tiền thu của đúng nhóm nợ cũ, tách "
          "khỏi bù trừ, kèm số nợ gốc của chính nhóm và ngày thu thực tế. Nợ còn trong hạn và thu được tiền ủng hộ "
          "bán dồn cuối kỳ hoặc nới hạn; nợ quá hạn chưa thu ủng hộ khách chậm trả.",
    "EQ": "Phải thu thay đổi bằng tốc độ doanh thu: phép so này chưa cần chứng từ phân biệt; theo dõi lại khi có kỳ "
          "mới.",
    "LT": f"Bảng biến động phải thu FY{END_YEAR} theo doanh thu bán chịu, tiền thu, bù trừ, hàng trả lại và xóa sổ, "
          "để biết tốc độ có dấu của phải thu thấp hơn của doanh thu là do thu tiền hay do khoản không phải tiền.",
}


# ----------------------------------------------------------------------------- đầu vào: một object, từ chối sai cấu trúc
class InputError(ValueError):
    """Đầu vào sai cấu trúc hoặc số không hợp lệ: từ chối, không sinh bản ghi (khác ca hợp lệ thiếu dữ kiện)."""

    def __init__(self, code, detail):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, str(detail)


def _need(ok, code, detail):
    if not ok:
        raise InputError(code, detail)


def _unique(pairs):
    out = {}
    for key, value in pairs:
        _need(key not in out, "DUPLICATE_KEY", key)
        out[key] = value
    return out


def _no_float(text):
    raise InputError("INVALID_NUMBER", text)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _time(value, where):
    try:
        return ts(value)
    except (ValueError, TypeError):
        raise InputError("INVALID_TIMESTAMP", where) from None


def _revision_name(rev):
    return rev["supersedes"].rsplit(".v", 1)[0] + ".v" + str(rev["version"])


def validate_request(obj):
    """Kiểm cấu trúc đúng mẫu fixture. Không đổi kiểu, không sắp lại; sai cấu trúc thì từ chối bằng InputError."""
    _need(isinstance(obj, dict), "INVALID_STRUCTURE", "đầu vào phải là đúng một object JSON")
    _need(set(obj) == TOP_KEYS, "INVALID_STRUCTURE", "chỉ nhận đúng cutoff, facts, revisions, events")
    _time(obj["cutoff"], "cutoff")
    facts, revisions, events = obj["facts"], obj["revisions"], obj["events"]
    _need(isinstance(facts, dict) and isinstance(revisions, list) and isinstance(events, list),
          "INVALID_STRUCTURE", "facts là object; revisions và events là mảng")
    for alias, x in facts.items():
        _need(ALIAS.fullmatch(alias) is not None, "INVALID_FACT", alias)
        _need(isinstance(x, dict) and set(x) == FACT_KEYS, "INVALID_FACT", alias)
        _need(isinstance(x["metric"], str) and x["metric"] in CODES, "INVALID_FACT", alias + ".metric")
        _need(type(x["year"]) is int and 1000 <= x["year"] <= 9999, "INVALID_FACT", alias + ".year")
        _need(isinstance(x["amount"], str) and NUMBER.fullmatch(x["amount"]) is not None,
              "INVALID_NUMBER", alias + ".amount")
        _need(_text(x["currency"]) and _text(x["scope"]), "INVALID_FACT", alias + ".currency/scope")
        _need(type(x["scale_exp"]) is int, "INVALID_FACT", alias + ".scale_exp")
        _need(type(x["version"]) is int and x["version"] == 1, "INVALID_FACT", alias + ".version")
    names = {alias + ".v1" for alias in facts}
    for i, rev in enumerate(revisions):
        where = f"revisions[{i}]"
        _need(isinstance(rev, dict) and REVISION_KEYS <= set(rev) <= REVISION_KEYS | {"available_at"},
              "INVALID_REVISION", where)
        _need(isinstance(rev["supersedes"], str) and rev["supersedes"] in names,
              "INVALID_REVISION", where + ".supersedes")
        _need(isinstance(rev["amount"], str) and NUMBER.fullmatch(rev["amount"]) is not None,
              "INVALID_NUMBER", where + ".amount")
        _need(type(rev["version"]) is int and rev["version"] >= 2, "INVALID_REVISION", where + ".version")
        _need(_text(rev["revision_reason"]), "INVALID_REVISION", where + ".revision_reason")
        recorded = _time(rev["recorded_at"], where + ".recorded_at")
        if "available_at" in rev:
            _need(_time(rev["available_at"], where + ".available_at") <= recorded,
                  "INVALID_REVISION", where + ".available_at")
        name = _revision_name(rev)
        _need(name not in names, "INVALID_REVISION", where + ".version")
        names.add(name)
    for i, event in enumerate(events):
        where = f"events[{i}]"
        _need(isinstance(event, dict) and isinstance(event.get("event"), str) and event["event"] in FOLLOWUP,
              "INVALID_EVENT", where + ".event")
        keys = EVENT_KEYS | {"at_target"} if event["event"] == "SALE" else EVENT_KEYS
        _need(set(event) == keys, "INVALID_EVENT", where)
        for key in ("available_at", "recorded_at"):
            _time(event[key], where + "." + key)
        for key in ("entity", "scope", "period_end", "unit", "cohort", "measure", "ref"):
            _need(_text(event[key]), "INVALID_EVENT", where + "." + key)
        _need(isinstance(event["amount"], str) and AMOUNT.fullmatch(event["amount"]) is not None,
              "INVALID_NUMBER", where + ".amount")
        base = event["base_amount"]
        _need(base is None or (isinstance(base, str) and AMOUNT.fullmatch(base) is not None),
              "INVALID_NUMBER", where + ".base_amount")
        _need(event["base_measure"] is None or _text(event["base_measure"]), "INVALID_EVENT", where + ".base_measure")
        if event["event"] == "SALE":
            _need(event["at_target"] is None or type(event["at_target"]) is bool,
                  "INVALID_EVENT", where + ".at_target")
    return obj


def parse_request(raw):
    """Đúng một object JSON bằng UTF-8: từ chối khóa trùng, số thực, NaN/Infinity, dữ liệu thừa và cấu trúc sai."""
    _need(isinstance(raw, (bytes, bytearray)), "INVALID_ENCODING", "stdin phải là byte UTF-8")
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputError("INVALID_ENCODING", exc) from None
    try:
        obj = json.loads(text, object_pairs_hook=_unique, parse_float=_no_float, parse_constant=_no_float)
    except InputError:
        raise
    except (ValueError, RecursionError) as exc:
        raise InputError("INVALID_JSON", exc) from None
    return validate_request(obj)


# ----------------------------------------------------------------------------- Q06 thật: dựng đúng fixture, đọc tại mốc
def _window(metric, year):
    statement, code, basis = CODES[metric]
    end = str(year) + "-12-31"
    return statement, code, basis, (end if basis == "INSTANT" else str(year) + "-01-01"), end


def _fixture(request):
    versions, docs, known = {}, {}, {}
    for alias, x in request["facts"].items():               # giữ thứ tự facts: thứ tự ghi cùng giờ quyết định dấu chuỗi
        statement, code, basis, start, end = _window(x["metric"], x["year"])
        doc = hashlib.sha256(canonical({"fixture": FIXTURE_LABEL, "as_extracted_initially": x})).hexdigest()
        docs[doc] = DocMeta(doc, end, x["scope"], "SYNTHETIC_FILING_INDEX")
        known[doc] = STAMP
        versions[alias + ".v1"] = FactVersion(
            NAMESPACE, ENTITY, LineItem(statement, FORM_VERSION, code), Period(start, end, basis), x["scope"],
            Quantity(Decimal(x["amount"]), Unit("money", x["currency"], x["scale_exp"])),
            Locator(doc, 1, statement, x["metric"], code, str(x["year"]), start + ".." + end + "|" + basis, x["scope"]),
            Times(STAMP, STAMP, STAMP, STAMP), "SYNTHETIC_MFG_" + alias, "deterministic_tool",
            relation="ORIGINAL", authority="ISSUER", rounding=Rounding("EXACT", 0))
    for rev in request["revisions"]:                         # mỗi phiên bản sửa chỉ thay các trường đã ghi
        prev = versions[rev["supersedes"]]
        versions[_revision_name(rev)] = replace(
            prev, quantity=replace(prev.quantity, value=Decimal(rev["amount"])),
            times=replace(prev.times, recorded_at=rev["recorded_at"]),
            supersedes=prev.version_id, revision_reason=rev["revision_reason"])
    return versions, populate(FactStore(NAMESPACE), versions, docs.values(), known)


def build_store(request):
    """(versions theo tên phiên bản, FactStore) dựng đúng cách của fixture đã khóa; Q06 từ chối thì từ chối đầu vào."""
    try:
        return _fixture(request)
    except ValueError as exc:
        raise InputError("INVALID_EVIDENCE", exc) from None


def _is_line(v, metric, year, *, scope=SCOPE, currency=CURRENCY):
    """Bản ghi Q06 có đúng chủ thể, dòng và kỳ của chỉ tiêu, cùng phạm vi và tiền tệ nếu được nêu, hay không."""
    statement, code, basis, start, end = _window(metric, year)
    unit = v.quantity.unit
    return (v.namespace == NAMESPACE and v.entity == ENTITY
            and (v.line.statement, v.line.form_version, v.line.row_code) == (statement, FORM_VERSION, code)
            and (v.period.start, v.period.end, v.period.basis) == (start, end, basis)
            and unit.dim == "money" and (scope is None or v.scope == scope)
            and (currency is None or unit.currency == currency))


def read_q06(store, versions, cutoff):
    """Sáu dữ kiện của bài đọc tại đúng mốc. Trả {(chỉ tiêu, năm): bản ghi}; cause=None nghĩa là dùng được.

    Không dùng được thì ghi nguyên do: khác phạm vi, khác tiền tệ, chỉ có dòng biến động thế cho số dư, chưa đọc
    được tại mốc, Q06 mơ hồ, hoặc bằng chứng bị bác. Số 0 có nguồn vẫn là dữ kiện dùng được."""
    known = store.known_observations(cutoff)
    names = {v.version_id: name for name, v in versions.items()}
    out = {}
    for metric in METRICS:
        for year in (BASE_YEAR, END_YEAR):
            hits = [v for v in known if _is_line(v, metric, year)]
            if not hits:
                flow = FLOW_OF.get(metric)
                if any(_is_line(v, metric, year, scope=None) for v in known):
                    cause = "SCOPE"
                elif any(_is_line(v, metric, year, currency=None) for v in known):
                    cause = "CURRENCY"
                elif flow is not None and any(_is_line(v, flow, year, scope=None, currency=None) for v in known):
                    cause = "NOT_BALANCE"
                else:
                    cause = "MISSING"
                out[metric, year] = {"cause": cause, "q06": "NONE"}
                continue
            result = store.resolve(hits[0].key, cutoff)
            head = result["head"]
            if result["status"] != "RESOLVED" or head is None:
                out[metric, year] = {"cause": "AMBIGUOUS", "q06": result["status"]}
                continue
            if set(store.status(head.version_id, at=cutoff).values()) & {"CONTRADICTED", "CONFLICTED"}:
                out[metric, year] = {"cause": "CONTRADICTED", "q06": "RESOLVED"}
                continue
            out[metric, year] = {"cause": None, "q06": "RESOLVED", "name": names[head.version_id],
                                 "version_id": head.version_id,
                                 "value": Fraction(head.quantity.value) * 10 ** head.quantity.unit.scale_exp}
    return out


# ----------------------------------------------------------------------------- ba tốc độ, hai phép so
def _growth(roles, metric):
    """(tốc độ, nguyên do rút, năm gây rút). Chỉ chia khi cả hai số dùng được và mẫu dương."""
    base, end = roles[metric, BASE_YEAR], roles[metric, END_YEAR]
    for year, role in ((BASE_YEAR, base), (END_YEAR, end)):
        if role["cause"] is not None:
            return None, role["cause"], year
    if base["value"] == 0:
        return None, "ZERO_BASE", BASE_YEAR
    if base["value"] < 0:
        return None, "NEGATIVE_BASE", BASE_YEAR
    return end["value"] / base["value"] - 1, None, None


def _compare(value, revenue):
    if value is None or revenue is None:
        return None
    return "GT" if value > revenue else ("LT" if value < revenue else "EQ")


def _fact_reason(metric, cause):
    if cause == "NOT_BALANCE":
        return cause
    if cause in ("ZERO_BASE", "NEGATIVE_BASE"):
        return cause.replace("BASE", LABEL[metric] + "_BASE")
    return LABEL[metric] + "_" + cause


# ----------------------------------------------------------------------------- chứng từ sau kỳ
def _digest(event):
    return hashlib.sha256(json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def _after_close(moment):
    """Thời điểm nằm sau ngày khóa sổ: ngày của nó tính theo UTC+07 lớn hơn ngày khóa sổ. So thời điểm, không so chuỗi."""
    return moment.astimezone(CLOSE_ZONE).date() > CLOSE_DATE


def _time_consistent(event):
    """Điều kiện cần về thời gian để một chứng từ đã biết được coi là chứng từ sau kỳ.

    Mốc khả dụng và mốc ghi phải cùng nằm sau ngày khóa sổ, và mốc khả dụng không sau mốc ghi (đọc được trước hoặc
    cùng lúc ghi). Hai mốc này là mốc của hồ sơ: chúng không thay ngày bán hay ngày thu thực tế và không đủ để chứng
    minh giao dịch diễn ra sau kỳ."""
    available, recorded = ts(event["available_at"]), ts(event["recorded_at"])
    return available <= recorded and _after_close(available) and _after_close(recorded)


def read_followups(events, cutoff):
    """Chứng từ đã biết tại mốc (cả available_at lẫn recorded_at), giữ thứ tự đầu vào.

    Chứng từ bị loại vẫn có dấu trong `known`. Tử số chỉ nhận khi đúng doanh nghiệp, phạm vi, ngày khóa sổ, đơn vị,
    đúng lô hoặc nhóm nợ, đúng thước đo và nhất quán về thời gian với ngày khóa sổ. Thứ tự xét các nguyên do cũ giữ
    nguyên; mâu thuẫn mốc được xét sau cùng. Tỷ lệ chỉ tính với mẫu số do chính chứng từ nêu, cùng thước và dương."""
    cut = ts(cutoff)
    known, rejected, eligible = [], [], {kind: [] for kind in FOLLOWUP}
    for event in events:
        if ts(event["available_at"]) > cut or ts(event["recorded_at"]) > cut:
            continue                                        # chưa biết tại mốc: không vào báo cáo, dấu hay nhật ký
        digest, kind = _digest(event), event["event"]
        spec = FOLLOWUP[kind]
        known.append(digest)
        if event["entity"] != ENTITY:
            why = "FOLLOWUP_ENTITY"
        elif event["scope"] != SCOPE:
            why = "FOLLOWUP_SCOPE"
        elif event["period_end"] != PERIOD_END:
            why = "FOLLOWUP_PERIOD"
        elif event["unit"] != UNIT_LABEL:
            why = "FOLLOWUP_UNIT"
        elif event["cohort"] != spec["cohort"]:
            why = spec["wrong_cohort"]
        elif event["measure"] != spec["measure"]:
            why = spec["wrong_measure"]
        elif not _time_consistent(event):                   # đã biết nhưng mốc mâu thuẫn: giữ dấu, không dùng
            why = TIME_MISMATCH
        else:
            eligible[kind].append((digest, event))
            continue
        rejected.append({"kind": kind, "sha256": digest, "reason": why})
    docs = {}
    for kind, spec in FOLLOWUP.items():
        hits = eligible[kind]
        if len(hits) > 1:                                   # cộng dồn hay thay thế chưa phân định: không dùng
            rejected.extend({"kind": kind, "sha256": digest, "reason": "MULTIPLE_" + kind + "_DOCUMENTS"}
                            for digest, _ in hits)
            continue
        if not hits:
            continue
        digest, event = hits[0]
        amount, fraction, why = Fraction(Decimal(event["amount"])), None, None
        if event["base_amount"] is None or event["base_measure"] is None:
            why = "MISSING_COHORT_BASE"
        elif event["base_measure"] != spec["base_measure"]:
            why = "COHORT_BASE_MEASURE"
        else:
            base = Fraction(Decimal(event["base_amount"]))
            if base == 0:
                why = "ZERO_COHORT_BASE"
            elif amount > base:
                why = "EXCEEDS_COHORT_BASE"
            else:
                fraction = amount / base
        docs[kind] = {"sha256": digest, "amount": amount, "fraction": fraction, "base_reason": why,
                      "at_target": event.get("at_target")}
    taken = {doc["sha256"] for doc in docs.values()}
    return {"known": known, "used": [digest for digest in known if digest in taken], "docs": docs,
            "rejected": rejected}


# ----------------------------------------------------------------------------- sổ kinh nghiệm và bộ đánh giá thật
def load_ledger(path=None):
    """Bài BH-15 từ sổ hiện hành qua bộ đọc đã kiểm toán; băm byte sổ và dòng nguyên gốc không kèm xuống dòng."""
    from tools.experience_audit import parse_lessons       # lớp đọc sổ nạp chậm, như q08q10_slice.load_ledger
    data = pathlib.Path(path or LEDGER_PATH).read_bytes()
    rows = parse_lessons(data.decode("utf-8"))
    hits = [row for row in rows if row.id == LESSON_ID]
    if len(hits) != 1:
        raise LookupError(LESSON_ID + " phải có đúng một dòng trong sổ kinh nghiệm")
    return {"sha256": hashlib.sha256(data).hexdigest(), "lesson_ids": sorted(row.id for row in rows), "row": hits[0],
            "row_sha256": hashlib.sha256(hits[0].original_line.encode("utf-8")).hexdigest()}


def _claimed_sources(source):
    """Từng cặp [tác giả, tài liệu] như sổ ghi. Không sửa tên, không thêm tác giả từ trí nhớ mô hình."""
    pairs = []
    for part in source.split(";"):
        author, comma, title = part.strip().partition(", ")
        if not comma or not author.strip() or not title.strip():
            raise LookupError("không tách được tác giả và tài liệu từ cột nguồn của sổ")
        pairs.append([author.strip(), title.strip()])
    return pairs


def _fact_id(metric, year):
    return f"Q06:{metric}:{year}"


def apply_lesson(ledger, roles, cutoff):
    """Xét bài BH-15 bằng `evaluate_application` với chứng cứ có thật: chỉ dữ kiện Q06 dùng được mới là căn cứ.

    Ngoại lệ được chấm từ chính số gốc đã đọc: True khi có số gốc không dương, False khi cả ba số gốc dương,
    None khi còn thiếu số gốc (chưa biết không có nghĩa là không vi phạm)."""
    row = ledger["row"]
    pairs = _claimed_sources(row.source)
    required = tuple(_fact_id(metric, year) for metric in METRICS for year in (BASE_YEAR, END_YEAR))
    available = tuple(_fact_id(metric, year) for (metric, year), role in roles.items() if role["cause"] is None)
    bases = [(metric, roles[metric, BASE_YEAR]) for metric in METRICS]
    base_ids = tuple(_fact_id(metric, BASE_YEAR) for metric, role in bases if role["cause"] is None)
    if any(role["cause"] is None and role["value"] <= 0 for _, role in bases):
        triggered = True
    elif len(base_ids) == len(bases):
        triggered = False
    else:
        triggered = None
    opposing = tuple(dict.fromkeys(re.findall(r"\bBH-[1-9][0-9]*\b", row.opposing_view)))
    market, sector, business, strategy, horizon = CONTEXT
    as_of = ts(cutoff).date().isoformat()
    rule = ExperienceRule(
        id=RULE_ID, lesson_ids=(row.id,), question=row.question,
        source=SourceAttribution(row.source_tier, "; ".join(a for a, _ in pairs), "; ".join(t for _, t in pairs)),
        markets=(market,), sectors=(sector,), business_types=(business,), strategy_families=(strategy,),
        min_horizon_days=90, max_horizon_days=1825,
        applicability="Doanh nghiệp sản xuất phi tài chính có doanh thu thuần hai năm liền kề và số dư tồn kho, phải "
                      "thu khách hàng tại hai ngày cuối năm, cùng phạm vi hợp nhất và cùng tiền tệ",
        exceptions=(ExceptionCondition(
            EXCEPTION_ID, "Số gốc năm trước của doanh thu thuần, tồn kho hoặc phải thu khách hàng không dương: tốc độ "
                          "thay đổi không xác định nên không so được với doanh thu"),),
        counterexample="Tồn kho tăng nhanh hơn doanh thu do tích hàng cho đơn đã ký và được giao đúng lịch, hoặc do giá "
                       "vốn đơn vị tăng trong khi lượng hàng không tăng: dấu hiệu không dẫn tới hàng chậm luân chuyển",
        observable_test="Sau ngày khóa sổ: giá vốn đã bán của đúng lô tồn cuối kỳ và tiền thu của đúng nhóm nợ cũ, "
                        "mỗi tử số so với mẫu số do chính chứng từ nêu",
        required_fact_ids=required, conflicting_lesson_ids=opposing,
        conflict_search_note="Cột 'Ngược với' của sổ ghi: " + row.opposing_view)
    application = ExperienceApplication(
        rule.id, ApplicabilityContext(market, sector, business, strategy, horizon, as_of), available,
        (ExceptionCheck(EXCEPTION_ID, triggered, base_ids),), ())
    evaluation = evaluate_application(rule, application, available_fact_ids=available,
                                      known_lesson_ids=ledger["lesson_ids"])
    log = {"rule_id": RULE_ID, "lesson_id": row.id, "status": evaluation.status, "reasons": list(evaluation.reasons),
           "question_released": evaluation.question is not None,
           "required_fact_ids": list(required), "available_fact_ids": list(available),
           "missing_fact_ids": [fact_id for fact_id in required if fact_id not in available],
           "exception": {"id": EXCEPTION_ID, "triggered": triggered, "case_fact_ids": list(base_ids)},
           "context": {"market": market, "sector": sector, "business_type": business, "strategy_family": strategy,
                       "horizon_days": horizon, "as_of": as_of},
           "conflicting_lesson_ids": list(opposing)}
    return pairs, evaluation, log


# ----------------------------------------------------------------------------- lời giải thích
def _s(value):
    return None if value is None else str(value)


def _pct(value):
    return str(value * 100) + "%"


def _move(value):
    """Chiều thay đổi có dấu nói bằng lời: tăng, giảm hoặc không đổi (để hai bên cùng giảm không bị gọi là chậm hơn)."""
    if value > 0:
        return "tăng " + _pct(value)
    if value < 0:
        return "giảm " + _pct(-value)
    return "không đổi"


def _when(metric, year):
    return f"FY{year}" if CODES[metric][2] == "FY" else f"31/12/{year}"


def _cap(text):
    return text[:1].upper() + text[1:]


def _question(evaluation, gaps):
    """Chỉ gọi câu hỏi của bộ đánh giá khi đủ quyền; nếu thiếu thì ghi rõ đây là câu hỏi để bổ sung thông tin."""
    if evaluation.status == "APPLICABLE_FOR_RESEARCH" and _text(evaluation.question):
        return evaluation.question
    asks = [_cap(CAUSE_ASK[cause].format(name=NAME[metric], when=_when(metric, year))) for metric, year, cause in gaps]
    if not asks:
        asks = ["Cần bổ sung căn cứ nào để đủ điều kiện áp dụng bài " + LESSON_ID + " cho hồ sơ này?"]
    return "Câu hỏi để bổ sung thông tin, chưa phải câu hỏi nghiên cứu của bộ đánh giá: " + " ".join(asks)


def _owner_text(state):
    growths, follow = state["growths"], state["follow"]
    sale, receipt = follow["docs"].get("SALE"), follow["docs"].get("RECEIPT")
    parts = [f"Chẩn đoán {LESSON_ID} (nguồn cấp {state['tier']}, chưa kiểm chứng) cho {ENTITY}: số liệu SYNTHETIC, "
             f"hợp nhất, tỷ đồng, FY{BASE_YEAR} đến FY{END_YEAR}, đọc tại mốc {state['cutoff']}."]
    kept = [f"{NAME[metric]} thay đổi {value} ({_pct(value)})"
            for metric, (value, _, _) in growths.items() if value is not None]
    parts.append("Đo được: " + "; ".join(kept) + "." if kept else "Không đo được tốc độ nào.")
    for metric, rel in (("INV", state["inv_rel"]), ("AR", state["ar_rel"])):
        if rel is not None:
            parts.append(f"{_cap(NAME[metric])} {_move(growths[metric][0])} trong khi doanh thu thuần "
                         f"{_move(growths['REV'][0])}: tính theo tốc độ có dấu, {NAME[metric]} {REL_TEXT[rel]} doanh "
                         f"thu thuần; {REL_NOTE[rel]}.")
    for metric, year, cause in state["gaps"]:
        parts.append(f"Rút tốc độ của {NAME[metric]} và phép so phụ thuộc: {NAME[metric]} {_when(metric, year)} "
                     f"{CAUSE_TEXT[cause]}.")
    if growths["REV"][0] is None and kept:
        parts.append("Thiếu tốc độ của doanh thu thuần nên không so được; các tốc độ còn lại được giữ riêng.")
    if not follow["known"]:
        parts.append("Tại mốc này chưa đọc được chứng từ bán hàng hay thu tiền sau kỳ.")
    if sale:
        text = (f"Chứng từ bán có mốc khả dụng và mốc ghi sau ngày khóa sổ 31/12/{END_YEAR} được dùng: chứng từ xác "
                f"nhận giá vốn đã bán của đúng lô tồn cuối FY{END_YEAR} là {sale['amount']}")
        if sale["fraction"] is not None:
            text += f", bằng {sale['fraction']} giá vốn của lô do chính chứng từ nêu"
        else:
            text += f"; chưa tính tỷ lệ ({BASE_TEXT[sale['base_reason']]}), không lấy số dư B01 thay vào"
        text += {True: "; chứng từ ghi đã đạt giá bán mục tiêu.", False: "; chứng từ ghi không đạt giá bán mục tiêu.",
                 None: "; chưa biết có đạt giá bán mục tiêu hay không."}[sale["at_target"]]
        if sale["fraction"] is not None and sale["fraction"] < 1:
            text += (f" Phần còn lại của lô ({1 - sale['fraction']} giá vốn) chưa được các chứng từ đang đọc xác nhận: "
                     "chưa thể kết luận là chưa bán, chưa có chứng từ hay mất vốn.")
        parts.append(text)
    if receipt:
        text = (f"Chứng từ thu có mốc khả dụng và mốc ghi sau ngày khóa sổ 31/12/{END_YEAR} được dùng: chứng từ xác "
                f"nhận tiền đã thu của đúng nhóm nợ cuối FY{END_YEAR} là {receipt['amount']}")
        if receipt["fraction"] is not None:
            text += f", bằng {receipt['fraction']} số nợ của nhóm do chính chứng từ nêu."
        else:
            text += f"; chưa tính tỷ lệ ({BASE_TEXT[receipt['base_reason']]}), không lấy số dư B01 thay vào."
        if receipt["fraction"] is not None and receipt["fraction"] < 1:
            text += (f" Phần còn lại của nhóm nợ ({1 - receipt['fraction']} số nợ) chưa được các chứng từ đang đọc xác "
                     "nhận: chưa thể kết luận là chưa thu, chưa có chứng từ hay mất vốn.")
        parts.append(text)
    if sale or receipt:
        parts.append("Mốc khả dụng và mốc ghi hợp lệ chỉ là điều kiện cần: các chứng từ được dùng không nêu ngày bán "
                     "hay ngày thu thực tế.")
    for reason in dict.fromkeys(item["reason"] for item in follow["rejected"]):
        if reason == TIME_MISMATCH:                         # nêu rõ loại chứng từ bị loại vì mâu thuẫn mốc
            kinds = [KIND_NAME[kind] for kind in FOLLOWUP
                     if any(item["kind"] == kind and item["reason"] == reason for item in follow["rejected"])]
            parts.append(_cap(" và ".join(kinds)) + REJECT_TEXT[reason])
        else:
            parts.append(REJECT_TEXT[reason])
    if state["inv_rel"] == "GT":
        text = ("Hai cách giải thích còn cạnh tranh cho tồn kho: hàng chậm luân chuyển, hoặc tích hàng để giao theo "
                "đơn đã có; chưa chọn nguyên nhân.")
        if sale:
            text += (" Giá bán và tốc độ luân chuyển là hai việc khác nhau: cờ giá bán mục tiêu chỉ nói về giá của "
                     "phần chứng từ xác nhận, không loại trừ và không ủng hộ cách giải thích nào; lô tồn lâu, giao "
                     "trễ vẫn có thể bán đúng giá. Chưa biết tuổi hàng, ngày bán, lịch giao và hàng trả lại.")
        parts.append(text)
    if state["ar_rel"] == "GT":
        text = ("Hai cách giải thích còn cạnh tranh cho phải thu: khách chậm trả, hoặc bán dồn cuối kỳ hay nới hạn "
                "thanh toán nhưng nợ còn trong hạn; thiếu ngày đến hạn nên chưa kết luận quá hạn.")
        if receipt:
            text += (" Tiền đã thu chỉ xác nhận đúng số tiền chứng từ ghi cho nhóm nợ cũ; chưa biết kỳ hạn, bù trừ "
                     "và hàng trả lại nên chưa phân biệt được hai cách giải thích.")
        parts.append(text)
    parts.append("Giới hạn: không suy tổn thất, gian lận, số gộp hay số thuần; chưa có số dự phòng nên không tính "
                 "thay đổi dự phòng; nguyên nhân chưa xác định. Đây là chẩn đoán, không phải khuyến nghị hay quyền "
                 "hành động.")
    return " ".join(parts)


def _next_evidence(state):
    follow = state["follow"]
    sale, receipt = follow["docs"].get("SALE"), follow["docs"].get("RECEIPT")
    lost = {kind: {item["reason"] for item in follow["rejected"] if item["kind"] == kind} for kind in FOLLOWUP}
    items = [_cap(CAUSE_NEED[cause].format(name=NAME[metric], when=_when(metric, year)))
             for metric, year, cause in state["gaps"]]
    if sale:
        if sale["fraction"] is None:
            items.append(f"Giá vốn của đúng lô tồn cuối FY{END_YEAR} do chứng từ bán hoặc sổ kho của chính lô xác "
                         f"nhận, làm mẫu số cho giá vốn đã bán {sale['amount']}; không dùng số dư B01 thay.")
        elif sale["fraction"] < 1:
            items.append(f"Với phần lô tồn cuối FY{END_YEAR} chưa được các chứng từ đang đọc xác nhận "
                         f"({1 - sale['fraction']} giá vốn của lô): chứng từ bán khác của đúng lô nếu có, đơn đã ký "
                         "và lịch giao gắn đúng lô, để phân biệt chậm luân chuyển với tích hàng theo đơn.")
        else:
            items.append(f"Các chứng từ đang đọc xác nhận toàn bộ giá vốn của lô tồn cuối FY{END_YEAR}.")
        items.append("Với phần chứng từ bán xác nhận: ngày bán thực tế, tuổi hàng, lịch giao và hàng trả lại sau kỳ, "
                     "vì mốc khả dụng và mốc ghi của hồ sơ chỉ là điều kiện cần.")
        if sale["at_target"] is None:
            items.append("Giá bán thực tế của phần chứng từ bán xác nhận so với giá bán mục tiêu, vì chứng từ chưa "
                         "ghi; đây là câu hỏi về giá, không phải về tốc độ luân chuyển.")
    elif lost["SALE"] - {TIME_MISMATCH}:
        items.append(f"Chứng từ bán của đúng lô tồn cuối FY{END_YEAR}, ghi theo giá vốn và nêu giá vốn của chính lô.")
    elif not lost["SALE"] and state["inv_rel"] is not None:
        items.append(INV_NEED[state["inv_rel"]])
    if TIME_MISMATCH in lost["SALE"]:
        items.append(TIME_NEED["SALE"])
    if receipt:
        if receipt["fraction"] is None:
            items.append(f"Số nợ gốc của đúng nhóm nợ cuối FY{END_YEAR} do chứng từ thu hoặc sổ chi tiết công nợ của "
                         f"chính nhóm xác nhận, làm mẫu số cho tiền đã thu {receipt['amount']}; không dùng số dư "
                         "B01 thay.")
        elif receipt["fraction"] < 1:
            items.append(f"Với phần nhóm nợ cuối FY{END_YEAR} chưa được các chứng từ đang đọc xác nhận "
                         f"({1 - receipt['fraction']} số nợ của nhóm): chứng từ thu khác của đúng nhóm nếu có, kỳ hạn "
                         "và ngày đến hạn từng khoản, để phân biệt khách chậm trả với nợ còn trong hạn.")
        else:
            items.append(f"Các chứng từ đang đọc xác nhận toàn bộ số nợ của nhóm nợ cuối FY{END_YEAR}.")
        items.append("Với phần chứng từ thu xác nhận: ngày thu thực tế, kỳ hạn, bù trừ và hàng trả lại sau kỳ, vì mốc "
                     "khả dụng và mốc ghi của hồ sơ chỉ là điều kiện cần.")
    elif lost["RECEIPT"] - {TIME_MISMATCH}:
        items.append(f"Chứng từ tiền thu của đúng nhóm nợ cuối FY{END_YEAR}, tách khỏi bù trừ và nêu số nợ gốc của "
                     "chính nhóm.")
    elif not lost["RECEIPT"] and state["ar_rel"] is not None:
        items.append(AR_NEED[state["ar_rel"]])
    if TIME_MISMATCH in lost["RECEIPT"]:
        items.append(TIME_NEED["RECEIPT"])
    items.append(f"Số dự phòng giảm giá tồn kho và dự phòng phải thu khó đòi tại 31/12/{BASE_YEAR} và "
                 f"31/12/{END_YEAR}, kèm thuyết minh số dư là gộp hay thuần: hồ sơ chưa có nên chưa trả lời được "
                 "câu hỏi về dự phòng.")
    return " ".join(items)


# ----------------------------------------------------------------------------- bản ghi tám khóa và hồ sơ áp dụng
def analyze(request, *, ledger=None):
    """(bản ghi tám khóa, hồ sơ áp dụng ngoài stdout) cho một yêu cầu. Chỉ đọc: không ghi kho, sổ hay tệp."""
    request = validate_request(request)
    cutoff = request["cutoff"]
    ledger = load_ledger() if ledger is None else ledger
    versions, store = build_store(request)
    roles = read_q06(store, versions, cutoff)
    growths = {metric: _growth(roles, metric) for metric in METRICS}
    gaps = [(metric, year, cause) for metric, (_, cause, year) in growths.items() if cause is not None]
    inv_rel = _compare(growths["INV"][0], growths["REV"][0])
    ar_rel = _compare(growths["AR"][0], growths["REV"][0])
    follow = read_followups(request["events"], cutoff)
    sale, receipt = follow["docs"].get("SALE"), follow["docs"].get("RECEIPT")
    reasons = ([_fact_reason(metric, cause) for metric, _, cause in gaps]
               + [item["reason"] for item in follow["rejected"]]
               + [doc["base_reason"] for doc in follow["docs"].values() if doc["base_reason"] is not None])
    main_reason = reasons[0] if reasons else ("OBSERVED" if follow["used"] else "NO_FOLLOWUP")
    pairs, evaluation, application_log = apply_lesson(ledger, roles, cutoff)
    row = ledger["row"]
    state = {"cutoff": cutoff, "tier": row.source_tier, "growths": growths, "gaps": gaps, "inv_rel": inv_rel,
             "ar_rel": ar_rel, "follow": follow}
    values = {
        "revenue_growth": _s(growths["REV"][0]), "inventory_growth": _s(growths["INV"][0]),
        "ar_growth": _s(growths["AR"][0]), "inventory_vs_revenue": inv_rel, "ar_vs_revenue": ar_rel,
        "sold_cost": _s(sale["amount"]) if sale else None,
        "cash_received": _s(receipt["amount"]) if receipt else None,
        "sold_fraction": _s(sale["fraction"]) if sale else None,
        "collected_fraction": _s(receipt["fraction"]) if receipt else None,
        "sale_at_target": sale["at_target"] if sale else None,
        "reason": main_reason,
    }
    record = {
        "controls": {
            "lesson_id": row.id, "source_tier": row.source_tier, "claimed_sources": pairs,
            "ledger_sha256": ledger["sha256"], "row_sha256": ledger["row_sha256"],
            "attribution_status": evaluation.attribution_status,
            "profitability_status": evaluation.profitability_status,
            "financial_fact_verified": evaluation.financial_fact_verified,
            "execution_authorized": evaluation.execution_authorized,
            "probability_adjustment": "NONE", "decision_effect": "NONE", "cause": "UNKNOWN",
            "provision_change": None, "inventory_loss": "UNKNOWN", "receivables_loss": "UNKNOWN"},
        "values": values,
        "trace": {"cutoff": cutoff, "q06_head": store.head_at(cutoff),
                  "usable": {role["name"]: role["version_id"] for role in roles.values() if role["cause"] is None},
                  "known_events": follow["known"], "used_followups": follow["used"]},
        "question": _question(evaluation, gaps),
        "owner_text": _owner_text(state),
        "next_evidence": _next_evidence(state),
        "analysis_status": "DIAGNOSTIC_ONLY",
        "code_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
    }
    formulas = {}
    for metric in METRICS:
        value, cause, _ = growths[metric]
        formulas[FIELD[metric]] = {
            "formula": "end / base - 1, chỉ khi base > 0", "base": _s(roles[metric, BASE_YEAR].get("value")),
            "end": _s(roles[metric, END_YEAR].get("value")), "result": _s(value),
            "withdrawn_because": None if cause is None else _fact_reason(metric, cause)}
    for field, metric, rel in (("inventory_vs_revenue", "INV", inv_rel), ("ar_vs_revenue", "AR", ar_rel)):
        formulas[field] = {"formula": "so tốc độ với tốc độ doanh thu thuần: GT, EQ, LT",
                           "value": _s(growths[metric][0]), "revenue": _s(growths["REV"][0]), "result": rel}
    log = {
        "log_schema": LOG_SCHEMA,
        "environment": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                        "system": platform.system(), "machine": platform.machine(),
                        "pyyaml": getattr(sys.modules.get("yaml"), "__version__", None)},
        "code_sha256": record["code_sha256"], "ledger_sha256": ledger["sha256"],
        "ledger_row_sha256": ledger["row_sha256"], "cutoff": cutoff, "q06_head": record["trace"]["q06_head"],
        "facts": {f"{metric}:{year}": {"q06": role["q06"], "withdrawn_because": role["cause"],
                                       "version": role.get("name"), "version_id": role.get("version_id"),
                                       "base_unit_value": _s(role.get("value"))}
                  for (metric, year), role in roles.items()},
        "formulas": formulas,
        "followups": {"known_events": follow["known"], "used_followups": follow["used"],
                      "rejected": follow["rejected"],
                      "time_rule": {"close_date": PERIOD_END, "zone": "UTC+07:00",
                                    "condition": "available_at <= recorded_at và cả hai mốc sau ngày khóa sổ; chỉ "
                                                 "là điều kiện cần"},
                      "documents": {kind: {"sha256": doc["sha256"], "amount": _s(doc["amount"]),
                                           "fraction": _s(doc["fraction"]),
                                           "fraction_withdrawn_because": doc["base_reason"],
                                           "at_target": doc["at_target"]}
                                    for kind, doc in follow["docs"].items()}},
        "evaluate_application": application_log,
        "kept_fields": sorted(key for key, value in values.items() if key != "reason" and value is not None),
        "null_fields": sorted(key for key, value in values.items() if value is None),
        "reasons": reasons, "main_reason": main_reason,
    }
    return record, log


def _wire(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def main(argv=None, *, stdin=None, stdout=None, stderr=None):
    parser = argparse.ArgumentParser(
        prog="python -B -m decision_support.q10_working_capital",
        description="BH-15: tồn kho, phải thu và doanh thu (SYNTHETIC, DIAGNOSTIC_ONLY, không hành động)")
    parser.add_argument("--public-case", action="store_true",
                        help="đọc đúng một object JSON (cutoff, facts, revisions, events) từ stdin, in bản ghi ra stdout")
    args = parser.parse_args(argv)
    if not args.public_case:
        parser.error("chỉ hỗ trợ --public-case (SYNTHETIC); REAL/PIT chưa mở")
    stdin = sys.stdin.buffer if stdin is None else stdin
    stdout = sys.stdout.buffer if stdout is None else stdout
    stderr = sys.stderr.buffer if stderr is None else stderr
    try:
        record, log = analyze(parse_request(stdin.read()))
    except InputError as exc:                                # sai cấu trúc: không có bản ghi, lý do ở stderr, mã thoát 2
        stderr.write(_wire({"log_schema": LOG_SCHEMA, "status": "INPUT_REFUSED", "code": exc.code,
                            "detail": exc.detail, "exit_code": 2}))
        stderr.flush()
        return 2
    body = _wire(record)
    stdout.write(body)
    stdout.flush()
    stderr.write(_wire(dict(log, exit_code=0, stdout_sha256=hashlib.sha256(body).hexdigest())))
    stderr.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
