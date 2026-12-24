"""BH-14 · Lợi nhuận sau thuế so với dòng tiền kinh doanh qua nhiều năm (SYNTHETIC ONLY, DIAGNOSTIC_ONLY).

Nơi dùng: ``python -B -m decision_support.q10_profit_cash --public-case`` đọc đúng một object JSON từ stdin gồm
``cutoff``, ``facts``, ``revisions``, ``events`` và in đúng tám khóa ra stdout. Lệnh #148/7982564473, hợp đồng MFG_PUBLIC_1.

Cách làm, theo thứ tự phụ thuộc:
  1. Dựng kho Q06 thật (FactVersion, DocMeta, FactStore, populate) đúng cách của fixture đã khóa: một tài liệu giả lập
     cho mỗi bản ghi gốc, giữ nguyên thứ tự ``facts``, bản sửa nối bằng ``supersedes`` và ``revision_reason``.
  2. Đọc từng ô (chỉ tiêu, năm) bằng ``FactStore.resolve`` và ``status`` tại đúng ``cutoff``; dấu chuỗi từ ``head_at``.
  3. Sau khi Q06 chọn phiên bản mới xét quyền của bài: một thông báo WITHDRAW đã biết tại mốc (cả ``available_at`` lẫn
     ``recorded_at``) chỉ rút đúng phiên bản nó nêu nếu version_id thật đã có trong lịch sử lúc ghi thông báo.
     Rút bản đang là đầu chuỗi thì ô đó mất căn cứ: không quay về bản cũ, không thay bằng 0.
  4. Chênh LNST trừ CFO lấy từng năm; chỉ cộng ba năm khi đủ ba cặp. Mỗi chênh có căn cứ riêng, nên mất một ô chỉ rút
     các kết luận phụ thuộc ô đó.
  5. Bài BH-14 lấy từ sổ hiện hành qua ``parse_lessons`` và đi qua ``evaluate_application`` thật, mỗi quy thuộc một
     lượt vì API chỉ nhận một nguồn. Hai quy thuộc được nhớ lại vẫn là một câu hỏi nghiên cứu, không phải hai bằng chứng.

Không đọc bộ đề, đáp án hay kết quả khác; không nhận mã ca. Không sinh giá, điểm, prior, quyền Q07 hay lệnh.
Sai cấu trúc bị từ chối (mã thoát 2, stdout rỗng); ca hợp lệ thiếu dữ kiện vẫn trả báo cáo với null và lý do.
Hồ sơ áp dụng và trạng thái thật của bộ đánh giá ghi ra stderr, không thay stdout.
"""
import argparse
from dataclasses import asdict, replace
from datetime import date, datetime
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
from .q0607.view import LineageIndex

ANALYSIS_STATUS = "DIAGNOSTIC_ONLY"
LOG_SCHEMA = "BH14_PROFIT_CASH_RUN_LOG_v1"
LESSON_ID = "BH-14"
RULE_ID = "EXP-Q10-BH14-PROFIT-CASH-v1"
ROOT = pathlib.Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "library/kinh_nghiem/SO_KINH_NGHIEM.md"

# Fixture đã khóa MFG_PUBLIC_1. Hai mã dòng là tên chỉ tiêu nội bộ của mẫu, không phải mã dòng quy định.
NAMESPACE, ENTITY, FIXTURE, FORM = "SYNTHETIC", "SYNTH_MFG_BOOK_01", "MFG_BOOK_01", "MFG_TEST_1"
ORIGIN_AT = "2026-04-10T08:00:00+07:00"
LINES = {"NI": ("B02", "60"), "CFO": ("B03", "20")}
LABEL = {"NI": "LNST", "CFO": "CFO"}
SOURCE_DOC = {"NI": "báo cáo kết quả hoạt động kinh doanh hợp nhất", "CFO": "báo cáo lưu chuyển tiền tệ hợp nhất"}
# Phép so của bài: hợp nhất toàn doanh nghiệp, VND, tỷ đồng, FY2023–FY2025.
SCOPE, CURRENCY, SCALE_EXP = "CONSOLIDATED", "VND", 9
YEARS = (2023, 2024, 2025)
UNIT_SUFFIX = {6: "MN", 9: "BN"}
USE_RIGHT = "USE_IN_THIS_EXERCISE_ONLY"
REASON_ORDER = ("WITHDRAWN", "SCOPE", "CURRENCY", "MISSING_YEAR")     # lý do chính khi nhiều ô cùng mất căn cứ

FACT_KEYS = ("metric", "year", "amount", "currency", "scale_exp", "scope", "version")
REVISION_KEYS = FACT_KEYS + ("supersedes", "recorded_at", "revision_reason")
EVENT_KEYS = ("event", "available_at", "recorded_at", "entity", "scope", "period_end", "unit", "target", "ref", "right")
ALIAS = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
VERSION_NAME = re.compile(r"([A-Za-z][A-Za-z0-9_]*)\.v([1-9][0-9]*)")
AMOUNT = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")
CCY = re.compile(r"[A-Z]{3}")

SLOTS = tuple((metric, year) for year in YEARS for metric in LINES)
HORIZON_DAYS = (date(YEARS[-1], 12, 31) - date(YEARS[0], 1, 1)).days + 1
EXCEPTIONS = (
    ExceptionCondition("PAIR_BASIS_MISMATCH",
                       "Một vế của cặp LNST và CFO chỉ có ở phạm vi hoặc tiền tệ khác với LNST hợp nhất bằng VND, ví dụ CFO "
                       "riêng công ty mẹ hay CFO ngoại tệ không có quy tắc đổi; phép trừ khi đó không có nghĩa kinh tế"),
    ExceptionCondition("FEWER_THAN_TWO_COMPARABLE_YEARS",
                       "Có ít hơn hai năm đủ cặp cùng chủ thể, phạm vi, kỳ, tiền tệ và đơn vị; chênh của một năm có thể chỉ "
                       "là lệch thời điểm thu chi, chưa phải quan hệ qua nhiều năm"),
)


class InputError(ValueError):
    """Đầu vào sai cấu trúc hoặc ngoài hợp đồng: từ chối, không sinh báo cáo."""


# ----------------------------------------------------------------------------- kiểm đầu vào
def _need(ok, path, why):
    if not ok:
        raise InputError(f"{path}: {why}")


def _is_text(value):
    return isinstance(value, str) and bool(value.strip())


def _is_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _when(path, value):
    _need(isinstance(value, str), path, "mốc thời gian phải là chuỗi ISO-8601 có múi giờ")
    try:
        return ts(value)
    except (ValueError, OverflowError) as exc:
        raise InputError(f"{path}: mốc thời gian không hợp lệ ({exc})") from exc


def _fact_fields(path, x, keys):
    _need(type(x) is dict and set(x) == set(keys), path, "phải là object có đúng các khóa " + ", ".join(keys))
    _need(isinstance(x["metric"], str) and x["metric"] in LINES, f"{path}.metric", "BH-14 chỉ nhận chỉ tiêu NI hoặc CFO")
    _need(type(x["year"]) is int and 1000 <= x["year"] <= 9999, f"{path}.year", "năm tài chính phải là số nguyên bốn chữ số")
    _need(isinstance(x["amount"], str) and AMOUNT.fullmatch(x["amount"]) is not None, f"{path}.amount",
          "số tiền phải là chuỗi thập phân hữu hạn, không mũ, không khoảng trắng")
    _need(isinstance(x["currency"], str) and CCY.fullmatch(x["currency"]) is not None, f"{path}.currency",
          "mã tiền tệ gồm ba chữ in hoa")
    _need(type(x["scale_exp"]) is int and x["scale_exp"] in (0, 3, 6, 9), f"{path}.scale_exp", "bậc đơn vị phải là 0, 3, 6 hoặc 9")
    _need(isinstance(x["scope"], str) and x["scope"] in ("CONSOLIDATED", "SEPARATE"), f"{path}.scope",
          "phạm vi phải là CONSOLIDATED hoặc SEPARATE")
    _need(type(x["version"]) is int and x["version"] >= 1, f"{path}.version", "số phiên bản phải là số nguyên dương")


def validate_request(obj):
    """Kiểm cấu trúc trước mọi truy cập. Lỗi nêu đường dẫn và phần đầu tiên sai; không tự sửa đầu vào."""
    _need(type(obj) is dict, "$", "phải là đúng một object")
    _need(set(obj) == {"cutoff", "facts", "revisions", "events"}, "$",
          "chỉ nhận đúng bốn khóa cutoff, facts, revisions, events; không nhận mã ca hay đáp án")
    _when("$.cutoff", obj["cutoff"])
    facts, revisions, events = obj["facts"], obj["revisions"], obj["events"]
    _need(type(facts) is dict, "$.facts", "phải là object tên dữ kiện → bản ghi")
    _need(type(revisions) is list, "$.revisions", "phải là mảng")
    _need(type(events) is list, "$.events", "phải là mảng")
    identity, recorded, seen = {}, {}, set()
    for alias, x in facts.items():
        path = f"$.facts.{alias}"
        _need(ALIAS.fullmatch(alias) is not None, path, "tên dữ kiện chỉ gồm chữ, số và gạch dưới, bắt đầu bằng chữ")
        _fact_fields(path, x, FACT_KEYS)
        _need(x["version"] == 1, f"{path}.version", "bản ghi gốc phải là phiên bản 1")
        econ = (x["metric"], x["year"], x["scope"], x["currency"])
        _need(econ not in seen, path, "trùng chỉ tiêu, năm, phạm vi và tiền tệ với một bản ghi gốc khác")
        seen.add(econ)
        identity[alias + ".v1"], recorded[alias + ".v1"] = x, ts(ORIGIN_AT)
    for i, rev in enumerate(revisions):
        path = f"$.revisions[{i}]"
        _fact_fields(path, rev, REVISION_KEYS)
        match = VERSION_NAME.fullmatch(rev["supersedes"]) if isinstance(rev["supersedes"], str) else None
        _need(match is not None and rev["supersedes"] in identity, f"{path}.supersedes",
              "phải nêu một phiên bản đã có trước nó trong lịch sử")
        name = f"{match.group(1)}.v{rev['version']}"
        _need(rev["version"] == int(match.group(2)) + 1 and name not in identity, f"{path}.version",
              "phải là phiên bản kế tiếp duy nhất của bản bị thay")
        base = identity[rev["supersedes"]]
        for field in ("metric", "year", "currency", "scale_exp", "scope"):
            _need(rev[field] == base[field], f"{path}.{field}",
                  f"khác bản bị thay ({rev[field]!r} thay cho {base[field]!r}); fixture đã khóa chỉ cho bản sửa đổi amount")
        at = _when(f"{path}.recorded_at", rev["recorded_at"])
        _need(at > recorded[rev["supersedes"]], f"{path}.recorded_at", "bản sửa phải được ghi sau bản bị thay")
        _need(_is_text(rev["revision_reason"]), f"{path}.revision_reason", "bản sửa cần lý do")
        identity[name], recorded[name] = base, at
    for i, event in enumerate(events):
        path = f"$.events[{i}]"
        _need(type(event) is dict and set(event) == set(EVENT_KEYS), path,
              "phải là object có đúng các khóa " + ", ".join(EVENT_KEYS))
        _need(event["event"] == "WITHDRAW", f"{path}.event", "BH-14 chỉ nhận sự kiện WITHDRAW")
        _need(event["right"] == USE_RIGHT, f"{path}.right", f"chỉ nhận quyền {USE_RIGHT}")
        available_at = _when(f"{path}.available_at", event["available_at"])
        recorded_at = _when(f"{path}.recorded_at", event["recorded_at"])
        _need(available_at <= recorded_at, f"{path}.available_at", "giờ khả dụng không được sau recorded_at")
        for field in ("entity", "scope", "unit", "ref"):
            _need(_is_text(event[field]), f"{path}.{field}", "phải là chuỗi không rỗng")
        _need(isinstance(event["target"], str) and VERSION_NAME.fullmatch(event["target"]) is not None,
              f"{path}.target", "phải có dạng TÊN.vN")
        _need(_is_date(event["period_end"]), f"{path}.period_end", "phải là ngày YYYY-MM-DD")
    return obj


def parse_request(raw):
    """Đúng một object JSON UTF-8. Từ chối khóa trùng, số thực, NaN/Infinity và cấu trúc ngoài hợp đồng."""
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise InputError(f"$: khóa trùng {key!r}")
            out[key] = value
        return out

    def reject(token):
        raise InputError(f"$: số ngoài hợp đồng {token!r}; chỉ nhận số nguyên, số tiền là chuỗi thập phân")

    _need(isinstance(raw, bytes), "$", "stdin phải là byte UTF-8")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject, parse_float=reject)
    except InputError:
        raise
    except (ValueError, RecursionError) as exc:
        raise InputError(f"$: không phải đúng một object JSON UTF-8 hợp lệ ({exc})") from exc
    return validate_request(obj)


# ----------------------------------------------------------------------------- kho Q06 theo fixture đã khóa
def build_store(request):
    """(tên phiên bản → FactVersion, FactStore). Không sắp lại ``facts``: thứ tự ghi cùng giờ quyết định dấu chuỗi."""
    versions, docs, known = {}, {}, {}
    try:
        for alias, x in request["facts"].items():
            statement, code = LINES[x["metric"]]
            start, end = f"{x['year']}-01-01", f"{x['year']}-12-31"
            # Một tài liệu giả lập bền vững cho một dòng và phạm vi; nội dung bản đọc đầu làm nên dấu tài liệu.
            doc = hashlib.sha256(canonical({"fixture": FIXTURE, "as_extracted_initially": x})).hexdigest()
            docs[doc] = DocMeta(doc, end, x["scope"], "SYNTHETIC_FILING_INDEX")
            known[doc] = ORIGIN_AT
            versions[alias + ".v1"] = FactVersion(
                NAMESPACE, ENTITY, LineItem(statement, FORM, code), Period(start, end, "FY"), x["scope"],
                Quantity(Decimal(x["amount"]), Unit("money", x["currency"], x["scale_exp"])),
                Locator(doc, 1, statement, x["metric"], code, str(x["year"]), f"{start}..{end}|FY", x["scope"]),
                Times(ORIGIN_AT, ORIGIN_AT, ORIGIN_AT, ORIGIN_AT), "SYNTHETIC_MFG_" + alias, "deterministic_tool",
                relation="ORIGINAL", authority="ISSUER", rounding=Rounding("EXACT", 0))
        for rev in request["revisions"]:
            prev = versions[rev["supersedes"]]
            name = rev["supersedes"].rpartition(".v")[0] + ".v" + str(rev["version"])
            versions[name] = replace(prev, quantity=replace(prev.quantity, value=Decimal(rev["amount"])),
                                     times=replace(prev.times, recorded_at=rev["recorded_at"]),
                                     supersedes=prev.version_id, revision_reason=rev["revision_reason"])
        store = populate(FactStore(NAMESPACE), versions, docs.values(), known)
    except ValueError as exc:
        raise InputError(f"$: Q06 từ chối lịch sử này ({exc})") from exc
    return versions, store


def _event_sha(event):
    return hashlib.sha256(json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def _unit_label(unit):
    suffix = UNIT_SUFFIX.get(unit.scale_exp)
    return None if suffix is None else f"{unit.currency}_{suffix}"


def bind_events(request, versions, store):
    """Thông báo đã biết tại mốc, theo đúng thứ tự vào, kèm phiên bản thật mà mỗi thông báo nêu đích danh.

    Mốc báo cáo quyết định có thấy thông báo hay không. Chỉ gắn đích đã biết tại giờ ghi thông báo và khớp
    doanh nghiệp, phạm vi, kỳ, đơn vị. Đích xuất hiện muộn hơn không làm thông báo cũ có hiệu lực hồi tố."""
    cut = ts(request["cutoff"])
    rows = []
    for event in request["events"]:
        if ts(event["available_at"]) > cut or ts(event["recorded_at"]) > cut:
            continue
        row = {"sha256": _event_sha(event), "ref": event["ref"], "target": event["target"], "version_id": None,
               "applies": False, "basis": "TARGET_NOT_IN_KNOWN_HISTORY"}
        target = versions.get(event["target"])
        if target is not None and target.version_id in LineageIndex(store, event["recorded_at"]).lineage:
            checks = (("entity", event["entity"], target.entity), ("scope", event["scope"], target.scope),
                      ("period_end", event["period_end"], target.period.end),
                      ("unit", event["unit"], _unit_label(target.quantity.unit)))
            mismatch = [field for field, got, want in checks if got != want]
            row.update(version_id=target.version_id, applies=not mismatch,
                       basis="MISMATCH:" + ",".join(mismatch) if mismatch else "BOUND_TO_NAMED_VERSION")
        rows.append(row)
    return rows


def read_slots(store, versions, cutoff, withdrawn):
    """Mỗi ô (chỉ tiêu, năm) đọc qua Q06 tại đúng mốc, rồi mới xét phạm vi, tiền tệ và quyền dùng của bài."""
    name_of = {v.version_id: name for name, v in versions.items()}
    known = store.known_observations(cutoff)
    slots = {}
    for metric, year in SLOTS:
        statement, code = LINES[metric]
        line, period = LineItem(statement, FORM, code), Period(f"{year}-01-01", f"{year}-12-31", "FY")
        heads = []
        for v in known:
            if (v.namespace, v.entity, v.line, v.period) != (NAMESPACE, ENTITY, line, period):
                continue
            r = store.resolve(v.key, cutoff)
            if r["status"] != "RESOLVED" or (set(store.status(r["head"].version_id, at=cutoff).values())
                                            & {"CONTRADICTED", "CONFLICTED"}):
                raise RuntimeError(f"Q06 không cho một cách đọc duy nhất của {metric} FY{year} tại mốc")
            if r["head"] not in heads:
                heads.append(r["head"])
        on = [h for h in heads if (h.scope, h.quantity.unit.dim, h.quantity.unit.currency) == (SCOPE, "money", CURRENCY)]
        off = [h for h in heads if h not in on]
        slot = {"metric": metric, "year": year, "status": "MISSING_YEAR", "name": None, "version_id": None,
                "value": None, "supersedes": None, "revision_reason": None,
                "off_basis": [{"name": name_of[h.version_id], "scope": h.scope, "currency": h.quantity.unit.currency,
                               "use_right": h.version_id not in withdrawn} for h in off]}
        if on:
            head = on[0]
            slot.update(status="WITHDRAWN" if head.version_id in withdrawn else "OK", name=name_of[head.version_id],
                        version_id=head.version_id, revision_reason=head.revision_reason,
                        supersedes=None if head.supersedes is None else name_of[head.supersedes])
            if slot["status"] == "OK":
                slot["value"] = Fraction(head.quantity.value) * Fraction(10) ** (head.quantity.unit.scale_exp - SCALE_EXP)
        elif any(h.scope != SCOPE for h in off):
            slot["status"] = "SCOPE"
        elif off:
            slot["status"] = "CURRENCY"
        slots[(metric, year)] = slot
    return slots


# ----------------------------------------------------------------------------- Q10: bài BH-14 của sổ hiện hành
def load_lesson(path=None):
    """Dòng BH-14 qua parser đã kiểm toán; băm byte sổ và dòng nguyên gốc không kèm xuống dòng."""
    from tools.experience_audit import parse_lessons      # lớp đọc sổ (cần PyYAML); nhập cục bộ như q08q10_slice
    data = pathlib.Path(path or LEDGER_PATH).read_bytes()
    rows = parse_lessons(data.decode("utf-8"))
    row = next((r for r in rows if r.id == LESSON_ID), None)
    if row is None:
        raise RuntimeError(f"sổ kinh nghiệm không có dòng {LESSON_ID}")
    sources = []
    for part in row.source.split("; "):
        author, sep, title = part.partition(", ")
        if not sep or not author.strip() or not title.strip():
            raise RuntimeError(f"không tách được tác giả và tài liệu của {LESSON_ID}: {part!r}")
        sources.append((author, title))
    return {"ledger_sha256": hashlib.sha256(data).hexdigest(),
            "row_sha256": hashlib.sha256(row.original_line.encode("utf-8")).hexdigest(),
            "line_number": row.line_number, "tier": row.source_tier, "question": row.question,
            "opposing_view": row.opposing_view, "sources": tuple(sources), "lesson_ids": tuple(r.id for r in rows),
            "conflicts": tuple(sorted(set(re.findall(r"\bBH-[1-9][0-9]*\b", row.opposing_view))))}


def _fact_id(metric, year):
    return f"Q06:{metric}_FY{year}"


def _one(values, what):
    distinct = set(values)
    if len(distinct) != 1:
        raise RuntimeError(f"các quy thuộc của {LESSON_ID} cho {what} khác nhau; không gộp")
    return distinct.pop()


def apply_lesson(lesson, slots, cutoff):
    """Điều kiện, ngoại lệ và chứng cứ thật của ca đi qua ``evaluate_application``; mỗi quy thuộc một lượt."""
    usable = tuple(_fact_id(m, y) for m, y in SLOTS if slots[(m, y)]["status"] == "OK")
    off_basis = tuple(_fact_id(m, y) + ":OFF_BASIS" for m, y in SLOTS
                      if slots[(m, y)]["status"] in ("SCOPE", "CURRENCY")
                      and any(o["use_right"] for o in slots[(m, y)]["off_basis"]))
    required = tuple(_fact_id(m, y) for m, y in SLOTS)
    pairs = sum(1 for y in YEARS if all(slots[(m, y)]["status"] == "OK" for m in LINES))
    if off_basis:
        basis = (True, off_basis, "có quan sát Q06 tại mốc nằm ngoài phạm vi hoặc tiền tệ của phép so")
    elif len(usable) == len(required):
        basis = (False, usable, "cả sáu ô đều là số hợp nhất bằng VND còn quyền dùng")
    else:
        basis = (None, usable, "còn ô chưa có số dùng được nên chưa đánh giá được cơ sở của cặp đó")
    span = (pairs < 2, usable, f"{pairs} năm đủ cặp LNST và CFO cùng cơ sở")
    checks = (ExceptionCheck(EXCEPTIONS[0].id, basis[0], basis[1]), ExceptionCheck(EXCEPTIONS[1].id, span[0], span[1]))
    context = ApplicabilityContext("SYNTHETIC", "MANUFACTURING", "NON_FINANCIAL", "FUNDAMENTAL_RESEARCH", HORIZON_DAYS,
                                   datetime.fromisoformat(cutoff.replace("Z", "+00:00")).date().isoformat())
    available = usable + off_basis
    evaluations = []
    for author, title in lesson["sources"]:
        rule = ExperienceRule(
            id=RULE_ID, lesson_ids=(LESSON_ID,), question=lesson["question"],
            source=SourceAttribution(lesson["tier"], author, title), markets=("SYNTHETIC",),
            sectors=("MANUFACTURING",), business_types=("NON_FINANCIAL",), strategy_families=("FUNDAMENTAL_RESEARCH",),
            min_horizon_days=730, max_horizon_days=3653,
            applicability="Doanh nghiệp sản xuất phi tài chính giả lập; so LNST hợp nhất của toàn doanh nghiệp với CFO cùng "
                          "chủ thể, phạm vi, kỳ, tiền tệ và đơn vị qua ít nhất hai năm tài chính",
            exceptions=EXCEPTIONS,
            counterexample="Doanh nghiệp đang mở rộng có thể để CFO thấp hơn LNST nhiều năm do tăng vốn lưu động mà lợi nhuận "
                           "vẫn thu được tiền ở kỳ sau; chênh dương vì thế chưa là bằng chứng lợi nhuận kém chất lượng",
            observable_test="Bảng điều chỉnh từ LNST sang CFO từng năm tách được khoản phi tiền khỏi thay đổi vốn lưu động, "
                            "kèm chứng từ thu chi sau kỳ",
            required_fact_ids=required, conflicting_lesson_ids=lesson["conflicts"],
            conflict_search_note=f"Cột Ngược với của dòng {LESSON_ID} trong sổ ghi: {lesson['opposing_view']}")
        application = ExperienceApplication(rule.id, context, usable, checks, ())
        evaluations.append((author, title, evaluate_application(rule, application, available_fact_ids=available,
                                                                known_lesson_ids=lesson["lesson_ids"])))
    statuses = sorted({ev.status for _, _, ev in evaluations})
    granted = statuses == ["APPLICABLE_FOR_RESEARCH"]
    return {
        "granted": granted, "statuses": statuses,
        "question": _one((ev.question for _, _, ev in evaluations), "câu hỏi") if granted else None,
        "attribution_status": _one((ev.attribution_status for _, _, ev in evaluations), "trạng thái quy thuộc"),
        "profitability_status": _one((ev.profitability_status for _, _, ev in evaluations), "trạng thái sinh lợi"),
        "financial_fact_verified": _one((ev.financial_fact_verified for _, _, ev in evaluations), "xác minh dữ kiện"),
        "execution_authorized": _one((ev.execution_authorized for _, _, ev in evaluations), "quyền thực thi"),
        "log": {"rule_id": RULE_ID, "context": asdict(context), "required_fact_ids": list(required),
                "available_fact_ids": list(available), "supporting_case_fact_ids": list(usable),
                "exception_checks": [{"exception_id": check.exception_id, "triggered": check.triggered,
                                      "case_fact_ids": list(check.case_fact_ids), "basis": why}
                                     for check, why in zip(checks, (basis[2], span[2]))],
                "conflicting_lesson_ids": list(lesson["conflicts"]),
                "evaluations": [{"claimed_author": author, "claimed_title": title, "status": ev.status,
                                 "reasons": list(ev.reasons), "question": ev.question,
                                 "attribution_status": ev.attribution_status,
                                 "profitability_status": ev.profitability_status,
                                 "financial_fact_verified": ev.financial_fact_verified,
                                 "execution_authorized": ev.execution_authorized} for author, title, ev in evaluations],
                "question_granted": granted, "research_questions": 1 if granted else 0, "independent_confirmations": 0,
                "note": "Các quy thuộc của cùng một dòng sổ được đánh giá riêng vì API chỉ nhận một nguồn; gộp thành "
                        "một câu hỏi nghiên cứu, không đếm thành nhiều bằng chứng"},
    }


# ----------------------------------------------------------------------------- lời Việt cho người dùng
def _num(x):
    return str(Fraction(x))


def _exact(x):
    return None if x is None else _num(x)


def _faults(slots):
    return [(LABEL[m] + f" FY{y}", slots[(m, y)]) for m, y in SLOTS if slots[(m, y)]["status"] != "OK"]


def _owner_text(cutoff, slots, gaps, total, events, lesson, known_names):
    parts = [f"Báo cáo chẩn đoán {LESSON_ID} cho {ENTITY} (dữ liệu giả lập, hợp nhất, tỷ đồng) tại mốc {cutoff}: lợi nhuận "
             "sau thuế (LNST) trừ lưu chuyển tiền thuần từ hoạt động kinh doanh (CFO), lấy chênh từng năm trước khi cộng."]
    measured = [f"FY{y} LNST {_num(slots[('NI', y)]['value'])} trừ CFO {_num(slots[('CFO', y)]['value'])} bằng {_num(g)}"
                for y, g in gaps.items() if g is not None]
    parts.append("Đo được: " + "; ".join(measured) + "." if measured
                 else "Chưa năm nào đủ cặp LNST và CFO có căn cứ để tính chênh.")
    parts.append(f"Đủ ba cặp nên tổng chênh ba năm bằng {_num(total)}." if total is not None
                 else "Không cộng ba năm vì chưa đủ ba cặp có căn cứ; phần thiếu không được thay bằng 0.")
    for label, slot in _faults(slots):
        # Mỗi căn cứ ngoài cơ sở của ô được nêu riêng theo đúng phạm vi và tiền tệ của nó; không in trị số của chúng.
        others = [(f"{o['name']} thuộc phạm vi {o['scope']} (báo cáo riêng, không phải hợp nhất toàn doanh nghiệp), ghi bằng "
                   f"{o['currency']}" if o["scope"] != SCOPE
                   else f"{o['name']} là số hợp nhất nhưng ghi bằng {o['currency']}, chưa có quy tắc đổi tiền được cấp")
                  + ("" if o["use_right"] else ", và quyền dùng trong bài này đã bị rút") for o in slot["off_basis"]]
        foreign = [o for o in slot["off_basis"] if o["scope"] == SCOPE]
        if slot["status"] == "WITHDRAWN":
            refs = ", ".join(e["ref"] for e in events if e["applies"] and e["version_id"] == slot["version_id"])
            parts.append(f"Phải rút: quyền dùng số {label} phiên bản {slot['name']} trong bài này đã bị rút theo thông báo "
                         f"{refs}. Số đó chỉ còn trong lịch sử: không hiện lại, không thay bằng 0 và không tự quay về "
                         "phiên bản cũ hơn. Đây là rút quyền dùng một số liệu, không phải giao dịch rút tiền.")
            if others:
                parts.append(f"Trong cùng ô {label} còn {len(others)} căn cứ khác, cũng không dùng được cho phép so hợp nhất "
                             f"bằng {CURRENCY}: " + "; ".join(others) + ".")
        elif slot["status"] in ("SCOPE", "CURRENCY"):
            limits = ((["số riêng chưa từng có quyền dùng cho phép so hợp nhất"] if len(foreign) < len(others) else [])
                      + ([f"không tự đổi sang {CURRENCY}"] if foreign else []))
            parts.append(f"Không tính được chênh FY{slot['year']}: số {label} đã biết tại mốc gồm {len(others)} căn cứ và "
                         f"không căn cứ nào dùng được cho phép so hợp nhất bằng {CURRENCY}: " + "; ".join(others)
                         + f". Cần đúng số {label} hợp nhất bằng {CURRENCY}"
                         + (", hoặc quy tắc đổi tiền hợp lệ được cấp quyền cho bản hợp nhất ghi bằng ngoại tệ" if foreign else "")
                         + "; " + " và ".join(limits) + ".")
        else:
            parts.append(f"Không tính được chênh FY{slot['year']}: trong dữ kiện đã biết tại mốc chưa có số {label} hợp "
                         f"nhất bằng {CURRENCY}; không suy từ năm khác và không coi là 0.")
    kept = [f"{LABEL[m]} FY{y} = {_num(slots[(m, y)]['value'])}" for m, y in SLOTS
            if gaps[y] is None and slots[(m, y)]["status"] == "OK"]
    if kept:
        parts.append("Vẫn giữ vì có căn cứ riêng: " + "; ".join(kept) + "." +
                     (" Các chênh đã đo ở trên không phụ thuộc phần thiếu nên vẫn đứng." if measured else ""))
    for m, y in SLOTS:
        slot = slots[(m, y)]
        if slot["status"] == "OK" and slot["supersedes"] is not None:
            parts.append(f"Số {LABEL[m]} FY{y} đang dùng là phiên bản {slot['name']}, thay {slot['supersedes']} với lý do "
                         f"{slot['revision_reason']}; căn cứ và dấu vết đi theo phiên bản này kể cả khi trị số không đổi, "
                         "bản cũ chỉ còn trong lịch sử.")
    heads = {slot["version_id"] for slot in slots.values() if slot["version_id"] is not None}
    for e in events:
        if e["applies"] and e["version_id"] not in heads:
            parts.append(f"Thông báo {e['ref']} chỉ rút quyền dùng đúng phiên bản {e['target']}; phiên bản khác của cùng "
                         "dòng không bị rút theo.")
        elif e["basis"] == "TARGET_NOT_IN_KNOWN_HISTORY" and e["target"] in known_names:
            parts.append(f"Khi ghi thông báo {e['ref']}, lịch sử chưa có {e['target']}. Phiên bản này xuất hiện sau đó "
                         "nên thông báo cũ không rút quyền dùng số liệu của phiên bản này.")
        elif not e["applies"]:
            parts.append(f"Thông báo {e['ref']} nêu {e['target']} nhưng không khớp phiên bản nào trong lịch sử đã biết tại "
                         "mốc theo doanh nghiệp, phạm vi, kỳ và đơn vị, nên chưa rút số nào; cần làm rõ đích của thông báo.")
    for y, g in gaps.items():
        if g == 0:
            parts.append(f"Chênh FY{y} bằng 0 là kết quả đo từ hai số có nguồn, không phải thiếu dữ liệu.")
    signed = [(y, g) for y, g in gaps.items() if g is not None and g != 0]
    if any(g > 0 for _, g in signed) and any(g < 0 for _, g in signed):
        parts.append("Các năm lệch ngược dấu (" + ", ".join(f"FY{y}: {_num(g)}" for y, g in signed) + ") nên phép cộng bù "
                     "trừ nhau; đọc từng năm trước khi đọc tổng." +
                     (" Tổng ba năm bằng 0 vì thế không chứng minh lợi nhuận thành tiền đều từng năm." if total == 0 else ""))
    for y in YEARS:
        cash = slots[("CFO", y)]
        if cash["status"] == "OK" and cash["value"] == 0:
            parts.append(f"CFO FY{y} bằng 0 là số có nguồn, được giữ nguyên chứ không coi là thiếu.")
        elif cash["status"] == "OK" and cash["value"] < 0:
            parts.append(f"CFO FY{y} âm ({_num(cash['value'])}): dòng tiền thuần từ hoạt động kinh doanh của năm đó là dòng ra.")
    parts.append("Giới hạn: chênh dương chưa chứng minh chậm thu tiền hay lợi nhuận kém chất lượng; chênh âm hoặc bằng 0 "
                 "cũng chưa chứng minh điều ngược lại; nguyên nhân còn UNKNOWN. Ít nhất hai cơ chế có thể cùng góp vào một "
                 "khoản chênh, và chưa loại trừ nguyên nhân khác: (a) khoản phi tiền hoặc bút toán ghi nhận không kèm dòng "
                 "tiền; (b) khác biệt thời điểm thu chi của vốn lưu động. Nếu có phần (b), thời điểm tiền về hoặc tiền chi "
                 "phụ thuộc điều khoản của từng khoản, kể cả ngày đến hạn nếu có; các điều khoản ấy chưa có trong dữ kiện "
                 "được cấp và có thể kéo dài hơn một kỳ, nên báo cáo không dự kiến khoản nào đảo lại ở kỳ nào. Số liệu hiện "
                 "có chưa tách được phần của từng cơ chế.")
    names = " và ".join(f"{author} ({title})" for author, title in lesson["sources"])
    parts.append(f"Bài học {LESSON_ID} ở cấp {lesson['tier']}: các quy thuộc {names} là điều được nhớ lại, chưa xác minh; "
                 f"{len(lesson['sources'])} quy thuộc vẫn chỉ ứng với một câu hỏi, không phải {len(lesson['sources'])} xác "
                 "nhận độc lập. Đây là chẩn đoán: không phải dữ kiện tài chính đã xác minh, không phải khuyến nghị hay "
                 "quyền hành động.")
    return " ".join(parts)


def _question(cutoff, slots, gaps, total, lesson, experience):
    if experience["granted"]:
        yearly = ", ".join(f"FY{y}: {_num(g)}" for y, g in gaps.items() if g is not None)
        return (f"Câu hỏi nghiên cứu do bộ đánh giá cấp cho {LESSON_ID} (cấp {lesson['tier']}, một câu hỏi cho mọi quy "
                f"thuộc): «{experience['question']}». Áp vào {ENTITY} tại mốc {cutoff}: trong chênh LNST trừ CFO từng năm "
                f"({yearly}; tổng ba năm {_exact(total)}), phần nào là khoản phi tiền, phần nào là khác biệt thời điểm thu "
                "chi, và điều khoản, ngày đến hạn nếu có của các khoản thu chi ấy ra sao?")
    asks = []
    for label, slot in _faults(slots):
        if slot["status"] == "WITHDRAWN":
            asks.append(f"Có phiên bản {label} hợp nhất bằng {CURRENCY} nào còn quyền dùng trong bài này thay cho "
                        f"{slot['name']} đã bị rút, hoặc có thông báo khôi phục quyền nêu đúng phiên bản không?")
        elif slot["status"] in ("SCOPE", "CURRENCY"):
            foreign = ", ".join(o["name"] for o in slot["off_basis"] if o["scope"] == SCOPE)
            asks.append(f"Số {label} hợp nhất bằng {CURRENCY} của toàn doanh nghiệp là bao nhiêu và nằm ở tài liệu nào?"
                        + (f" Nếu chưa có số đó, có quy tắc đổi tiền hợp lệ, với nguồn, tỷ giá và ngày áp dụng được cấp "
                           f"quyền, cho bản hợp nhất ngoại tệ {foreign} không?" if foreign else ""))
        else:
            asks.append(f"Số {label} hợp nhất bằng {CURRENCY} là bao nhiêu, theo tài liệu nào và được ghi nhận khi nào?")
    missing = ", ".join(label for label, _ in _faults(slots)) or "điều kiện áp dụng của bài học cho ca này"
    return ("Câu hỏi để bổ sung thông tin, chưa phải câu hỏi nghiên cứu do bộ đánh giá cấp (trạng thái "
            f"{', '.join(experience['statuses'])}): "
            + (" ".join(asks) or "Cần căn cứ nào để bộ đánh giá cho phép dùng bài học này cho ca đang xét?")
            + f" Còn thiếu: {missing}.")


def _next_evidence(slots, gaps):
    needs = []
    for label, slot in _faults(slots):
        if slot["status"] == "WITHDRAWN":
            needs.append(f"một phiên bản {label} hợp nhất bằng {CURRENCY} còn quyền dùng: bản thay thế có supersedes và lý do "
                         "sửa, hoặc thông báo khôi phục quyền nêu đúng phiên bản")
        elif slot["status"] in ("SCOPE", "CURRENCY"):
            apart = ", ".join(o["name"] for o in slot["off_basis"] if o["scope"] != SCOPE)
            foreign = ", ".join(o["name"] for o in slot["off_basis"] if o["scope"] == SCOPE)
            notes = (([f"số riêng {apart} không thay được"] if apart else [])
                     + ([f"bản hợp nhất ngoại tệ {foreign} chỉ dùng được khi có quy tắc đổi tiền với nguồn, tỷ giá và ngày áp "
                         "dụng được cấp quyền"] if foreign else []))
            needs.append(f"số {label} hợp nhất bằng {CURRENCY} trên {SOURCE_DOC[slot['metric']]} của toàn doanh nghiệp ("
                         + "; ".join(notes) + ")")
        else:
            needs.append(f"số {label} trên {SOURCE_DOC[slot['metric']]}, bằng {CURRENCY}, kèm tài liệu nguồn và thời điểm ghi nhận")
    yearly = ", ".join(f"FY{y} = {_num(g)}" for y, g in gaps.items() if g is not None)
    test = ("bảng điều chỉnh từ LNST sang CFO theo phương pháp gián tiếp của từng năm (hợp nhất, VND), tách khoản phi tiền "
            "như khấu hao, dự phòng, lãi lỗ chưa thực hiện khỏi thay đổi phải thu, tồn kho và phải trả. Với phần nằm ở vốn "
            "lưu động cần thêm: lịch đến hạn của từng khoản nếu có, chứng từ thu chi của đúng khoản đó, tách riêng khoản mới "
            "phát sinh sau kỳ, và thời gian theo dõi đủ dài để qua hạn của khoản. Cách đọc theo từng phần: khoản thu hoặc chi "
            "đủ đúng hạn thì ủng hộ khác biệt thời điểm cho đúng khoản đó; khoản đã quá hạn mà chưa thu hoặc chưa chi thì làm "
            "yếu cách giải thích thời điểm cho khoản đó; phần được xác định là điều chỉnh phi tiền chứ không phải khoản thu "
            "chờ đến hạn thì bác cách giải thích thời điểm cho đúng phần đó. Chưa thấy tiền ở kỳ kế tiếp tự nó chưa bác được "
            "khác biệt thời điểm, vì khoản có thể chưa đến hạn; số dư tổng không đổi cũng chưa cho biết khoản cũ đã thu hay "
            "chưa, vì khoản mới có thể thay vào. Hai cơ chế có thể cùng góp vào một khoản chênh, nên kết luận theo từng phần "
            "của từng năm; phần chưa có chứng từ thì giữ là chưa biết.")
    return (("Trước hết cần: " + "; ".join(needs) + ". " if needs else "")
            + (f"Để tách phần của từng cơ chế trong các chênh {yearly}: " if yearly
               else "Khi đã có ít nhất một cặp LNST và CFO cùng căn cứ, để tách phần của từng cơ chế: ") + test)


# ----------------------------------------------------------------------------- báo cáo
def code_sha256():
    """SHA-256 trên byte của chính tệp mô-đun đang chạy."""
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


def analyze(request, *, ledger_path=None):
    """request đã qua ``validate_request``. Trả (bản ghi tám khóa cho stdout, nhật ký kỹ thuật cho stderr)."""
    cutoff = request["cutoff"]
    versions, store = build_store(request)
    events = bind_events(request, versions, store)
    # Chỉ để diễn giải đích xuất hiện muộn, không dùng lịch sử tại cutoff để gắn thông báo.
    known_ids = LineageIndex(store, cutoff).lineage
    known_names = {name for name, v in versions.items() if v.version_id in known_ids}
    withdrawn = {e["version_id"] for e in events if e["applies"]}
    slots = read_slots(store, versions, cutoff, withdrawn)
    gaps = {}
    for year in YEARS:
        profit, cash = slots[("NI", year)], slots[("CFO", year)]
        gaps[year] = profit["value"] - cash["value"] if profit["status"] == cash["status"] == "OK" else None
    total = sum(gaps.values(), Fraction(0)) if all(g is not None for g in gaps.values()) else None
    faults = {slot["status"] for slot in slots.values()} - {"OK"}
    reason = next((r for r in REASON_ORDER if r in faults), "OK")
    lesson = load_lesson(ledger_path)
    experience = apply_lesson(lesson, slots, cutoff)
    head = store.head_at(cutoff)
    code = code_sha256()
    record = {
        "controls": {"lesson_id": LESSON_ID, "source_tier": lesson["tier"],
                     "claimed_sources": [list(pair) for pair in lesson["sources"]],
                     "ledger_sha256": lesson["ledger_sha256"], "row_sha256": lesson["row_sha256"],
                     "attribution_status": experience["attribution_status"],
                     "profitability_status": experience["profitability_status"],
                     "financial_fact_verified": experience["financial_fact_verified"],
                     "execution_authorized": experience["execution_authorized"],
                     "probability_adjustment": "NONE", "decision_effect": "NONE", "cause": "UNKNOWN"},
        "values": {**{f"gap_{year}": _exact(gap) for year, gap in gaps.items()}, "gap_3y": _exact(total), "reason": reason},
        "trace": {"cutoff": cutoff, "q06_head": head,
                  "usable": {slot["name"]: slot["version_id"] for slot in slots.values() if slot["status"] == "OK"},
                  "known_events": [e["sha256"] for e in events], "used_followups": []},
        "question": _question(cutoff, slots, gaps, total, lesson, experience),
        "owner_text": _owner_text(cutoff, slots, gaps, total, events, lesson, known_names),
        "next_evidence": _next_evidence(slots, gaps),
        "analysis_status": ANALYSIS_STATUS,
        "code_sha256": code,
    }
    log = {
        "log": LOG_SCHEMA,
        "environment": {"implementation": platform.python_implementation(), "python": sys.version,
                        "platform": platform.platform(), "machine": platform.machine(),
                        "pyyaml": getattr(sys.modules.get("yaml"), "__version__", None)},
        "code_sha256": code, "ledger_sha256": lesson["ledger_sha256"], "ledger_row_sha256": lesson["row_sha256"],
        "ledger_line_number": lesson["line_number"], "cutoff": cutoff, "q06_head": head, "reason": reason,
        "fields": {_fact_id(m, y): {"status": slot["status"], "version": slot["name"], "version_id": slot["version_id"],
                                    "value_vnd_bn": _exact(slot["value"]), "supersedes": slot["supersedes"],
                                    "revision_reason": slot["revision_reason"], "off_basis": slot["off_basis"],
                                    "withdrawn_by": [e["sha256"] for e in events
                                                     if e["applies"] and e["version_id"] == slot["version_id"]]}
                   for (m, y), slot in slots.items()},
        "formulas": {**{f"gap_{y}": {"expression": f"NI_FY{y} - CFO_FY{y}",
                                     "inputs": {f"NI_FY{y}": _exact(slots[("NI", y)]["value"]),
                                                f"CFO_FY{y}": _exact(slots[("CFO", y)]["value"])},
                                     "result": _exact(gaps[y])} for y in YEARS},
                     "gap_3y": {"expression": " + ".join(f"gap_{y}" for y in YEARS),
                                "inputs": {f"gap_{y}": _exact(gaps[y]) for y in YEARS}, "result": _exact(total)}},
        "events": events,
        "experience": experience["log"],
    }
    return record, log


def _dump(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _write(stream, data):
    binary = getattr(stream, "buffer", None)
    if binary is None:
        stream.write(data.decode("utf-8"))
    else:
        binary.write(data)
    stream.flush()


def main(argv=None):
    ap = argparse.ArgumentParser(description="BH-14: LNST so với CFO FY2023–FY2025 (SYNTHETIC, chỉ chẩn đoán, không hành động)")
    ap.add_argument("--public-case", action="store_true",
                    help="đọc đúng một object JSON (cutoff, facts, revisions, events) từ stdin và in báo cáo ra stdout")
    args = ap.parse_args(argv)
    if not args.public_case:
        ap.error("chỉ hỗ trợ --public-case (SYNTHETIC); không nhận mã ca, tệp đề hay đáp án")
    try:
        record, log = analyze(parse_request(sys.stdin.buffer.read()))
    except InputError as exc:
        _write(sys.stderr, _dump({"log": LOG_SCHEMA, "error": "INVALID_INPUT", "detail": str(exc), "exit_code": 2}))
        return 2
    out = _dump(record)
    _write(sys.stderr, _dump(dict(log, exit_code=0, stdout_sha256=hashlib.sha256(out).hexdigest())))
    _write(sys.stdout, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
