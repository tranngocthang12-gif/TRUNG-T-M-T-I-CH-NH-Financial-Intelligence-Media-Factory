"""BH-7. Đối chiếu sản lượng giả lập theo nguồn đo, chỉ cho nghiên cứu Q10.

Đầu vào là một lịch sử đã chọn, mỗi mã tài liệu chỉ có một bản. Các mô tả
phương pháp là giả định của hợp đồng, chưa xác minh bằng chứng từ thật.
"""
from datetime import timedelta, timezone
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re

from tools.experience_audit import NOTEBOOK, parse_lessons

from . import experience as exp
from .q0607 import facts_v2 as q06


_BOOK = "08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332"
_ROW = "7af376436be829832b3979ec76e82aa5962e46863518b22ab1ae581eb97a9545"
_VN = timezone(timedelta(hours=7))
_SCOPE = dict(version="BH07-PUBLIC-DRAFT-1", namespace="SYNTHETIC",
              entity="SYNTH_MFG_07", product="P07", market="VN")
_FIELDS = ("publisher", "method_id", "quoted_doc", "amount", "unit", "basis",
           "start", "end", "coverage", "available_at", "recorded_at")
# Mã WEIGH chỉ có nghĩa khi khai báo vẫn chỉ rõ dùng cân và sổ riêng.
_METHODS = {
    "FIRM": "Doanh nghiệp tổng hợp phiếu giao nhận của mình.",
    "QUOTE": "Đăng lại số của quoted_doc, có thể đổi đơn vị. Không đo mới.",
    "WEIGH": "Hiệp hội trực tiếp cân hàng tại điểm nhận của đại lý, dùng cân và sổ riêng, "
             "không dùng dữ liệu doanh nghiệp.",
    "CHECKOUT": "Hiệp hội ghi khối lượng tại quầy khi khách cuối mua, không dùng phiếu giao đại lý.",
    "COUNT": "Hiệp hội đếm thùng trực tiếp khi đại lý nhận hàng, không dùng phiếu doanh nghiệp. "
             "Chưa biết khối lượng mỗi thùng.",
    "LOCAL": "Nhóm đại lý miền Bắc cân tại điểm nhận bằng cân và sổ riêng, "
             "không lấy dữ liệu của doanh nghiệp hoặc hiệp hội.",
}
_REASONS = {
    "UNKNOWN_ORIGIN": "chưa truy được phép đo gốc, cần cách thu thập và chứng từ nguồn",
    "PERIOD_MISMATCH": "khác kỳ, cần đủ cùng khoảng ngày thay vì ngoại suy",
    "RETAIL_NOT_DEALER_RECEIPT": "khách mua tại quầy khác với đại lý nhận hàng",
    "COVERAGE_MISMATCH": "chỉ đo một vùng, cần số cho toàn thị trường",
    "UNKNOWN_KG_PER_BOX": "chưa có hệ số kg mỗi thùng, cần phiếu cân hoặc quy cách đóng gói",
}


def _shape(value, keys):
    if (type(value) is not dict or not all(type(k) is str for k in value)
            or value.keys() != set(keys)):
        raise ValueError("Sai cấu trúc hồ sơ sản lượng")


def _identifier(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
        raise ValueError("Mã tài liệu không hợp lệ")


def _quantity(value):
    if type(value) is not str or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("Cần chuỗi thập phân không âm")
    return Fraction(value)


def _factors(raw):
    _shape(raw, ("kg", "t", "box"))
    if _quantity(raw["kg"]) != 1 or _quantity(raw["t"]) != 1000:
        raise ValueError("Sai quy đổi kg hoặc tấn")
    box = None if raw["box"] is None else _quantity(raw["box"])
    if box == 0:
        raise ValueError("Khối lượng mỗi thùng phải dương")
    return {"kg": Fraction(1), "t": Fraction(1000), "box": box}


def _instant(value, field):
    try:
        return q06.ts(value)
    except ValueError as error:
        # Chỉ ghi tên trường, kể cả với tài liệu chưa đủ hai mốc.
        error.args = (f"{error.code} tại {field}",)
        raise


def _local_day(instant):
    try:
        return instant.astimezone(_VN).date().isoformat()
    except OverflowError:
        raise ValueError("Ngày tại UTC+7 ngoài miền lịch") from None


def _read(request):
    _shape(request, (*_SCOPE, "claim_doc", "kg_per_unit", "methods", "cutoff", "documents"))
    if any(type(request[k]) is not str or request[k] != v for k, v in _SCOPE.items()):
        raise ValueError("Ngoài phạm vi sản phẩm, thị trường hoặc phiên bản giả lập")
    methods = request["methods"]
    _shape(methods, _METHODS)
    if any(type(methods[k]) is not str or methods[k] != v for k, v in _METHODS.items()):
        raise ValueError("Thiếu hoặc thay đổi căn cứ phương pháp đo")
    factors = _factors(request["kg_per_unit"])
    claim = request["claim_doc"]
    _identifier(claim)
    documents = request["documents"]
    if type(documents) is not dict:
        raise ValueError("Cần danh mục tài liệu theo mã")
    cutoff = _instant(request["cutoff"], "cutoff")
    dates = {}
    for key, doc in documents.items():
        _identifier(key)
        _shape(doc, _FIELDS)
        # Đọc cả hai, không để một nhánh lọc che khuất mốc sai độ chính xác.
        dates[key] = (_instant(doc["available_at"], "documents.*.available_at"),
                      _instant(doc["recorded_at"], "documents.*.recorded_at"))
    visible = {}
    for key in sorted(documents):
        public, recorded = dates[key]
        if public <= cutoff and recorded <= cutoff:
            visible[key] = {field: documents[key][field] for field in _FIELDS}
    if claim not in visible:
        raise ValueError("Thiếu công bố doanh nghiệp đủ căn cứ tại mốc")
    masses = {}
    for key, doc in visible.items():
        masses[key] = _mass(doc, key == claim, factors, dates[key])
    return visible, dates, masses, _local_day(cutoff)


def _mass(doc, is_claim, factors, dates):
    method, parent, unit = doc["method_id"], doc["quoted_doc"], doc["unit"]
    if method is not None and (type(method) is not str or method not in _METHODS):
        raise ValueError("Mã phương pháp ngoài hợp đồng")
    if parent is not None:
        _identifier(parent)
    if (method == "QUOTE") != (parent is not None) or is_claim != (method == "FIRM"):
        raise ValueError("Quan hệ dẫn lại hoặc nguồn doanh nghiệp mâu thuẫn")
    publisher = doc["publisher"]
    if (type(publisher) is not str or not publisher.isprintable() or not publisher.strip()
            or publisher != publisher.strip()):
        raise ValueError("Thiếu hoặc sai nơi công bố")
    if is_claim and publisher != _SCOPE["entity"]:
        raise ValueError("Sai pháp nhân công bố")
    if method not in (None, "QUOTE", "FIRM") and publisher == _SCOPE["entity"]:
        raise ValueError("Chưa tách được bên đo ngoài khỏi doanh nghiệp")
    start, end = q06.iso_date(doc["start"]), q06.iso_date(doc["end"])
    if start > end or end > _local_day(min(dates)):
        raise ValueError("Kỳ đo đảo ngày hoặc kết thúc sau ngày có số liệu")
    basis, coverage = doc["basis"], doc["coverage"]
    if basis not in ("DEALER_RECEIPT", "RETAIL_SALE") or coverage not in ("ALL", "NORTH"):
        raise ValueError("Bước giao nhận hoặc phạm vi ngoài hợp đồng")
    if is_claim and (start, end, coverage) != ("2026-01-01", "2026-03-31", "ALL"):
        raise ValueError("Cần số doanh nghiệp cho quý I/2026 trên toàn thị trường")
    if type(unit) is not str or unit not in factors:
        raise ValueError("Đơn vị chưa khai báo")
    if method not in (None, "QUOTE"):
        if ((method == "CHECKOUT") != (basis == "RETAIL_SALE")
                or (method == "COUNT") != (unit == "box")
                or (method == "LOCAL" and coverage != "NORTH")):
            raise ValueError("Cách đo không phù hợp với kênh, đơn vị hoặc độ bao phủ")
    amount = _quantity(doc["amount"])
    if unit == "box" and amount.denominator != 1:
        raise ValueError("Số thùng phải nguyên")
    factor = factors[unit]
    return None if factor is None else amount * factor


def _origins(docs, dates, masses):
    """Duyệt từng cạnh một lần. Không nhìn qua mắt xích thiếu tại mốc."""
    roots = {}
    for key in docs:
        node, path = key, set()
        while node not in roots:
            if node in path:
                raise ValueError("Chu trình trích dẫn")
            path.add(node)
            doc = docs[node]
            parent = doc["quoted_doc"]
            if parent is None:
                roots[node] = node if doc["method_id"] is not None else None
                break
            if parent not in docs:
                # Trỏ bản không có và bản chưa đủ hai mốc cho cùng kết quả.
                roots[node] = None
                break
            source = docs[parent]
            if (dates[parent][0] > dates[node][0] or
                    any(doc[k] != source[k] for k in ("start", "end", "basis", "coverage"))):
                raise ValueError("Dẫn lại trước công bố gốc hoặc đổi cơ sở đo")
            if doc["unit"] == source["unit"]:
                same = _quantity(doc["amount"]) == _quantity(source["amount"])
            else:
                same = masses[node] is not None and masses[node] == masses[parent]
            if not same:
                raise ValueError("Không chứng minh được bản dẫn giữ đúng lượng gốc")
            node = parent
        for item in path:
            roots[item] = roots[node]
    return roots


def _reject(doc, claim, mass):
    if (doc["start"], doc["end"]) != (claim["start"], claim["end"]):
        return "PERIOD_MISMATCH"
    if doc["basis"] != claim["basis"]:
        return "RETAIL_NOT_DEALER_RECEIPT"
    if doc["coverage"] != claim["coverage"]:
        return "COVERAGE_MISMATCH"
    if mass is None:
        return "UNKNOWN_KG_PER_BOX"
    return None


def _compare(claim, docs, roots, masses):
    groups, rejected, eligible = {}, {}, []
    seen = set()
    for key, doc in docs.items():
        root = roots[key]
        if root is None:
            rejected[key] = "UNKNOWN_ORIGIN"
            continue
        group = groups.setdefault(root, [root])
        if key != root:
            group.append(key)
        else:
            # Không có mã phép đo thứ hai để phân biệt các bản gốc cùng cách đo.
            signature = tuple(doc[k] for k in ("method_id", "basis", "start", "end", "coverage"))
            if signature in seen:
                raise ValueError("Trùng căn cứ đo, cần quan hệ dẫn lại rõ ràng")
            seen.add(signature)
        reason = _reject(docs[root], docs[claim], masses[root])
        if reason:
            rejected[key] = reason
        elif root == key and root != claim:
            eligible.append(root)
    if len(eligible) > 1:
        raise ValueError("Vượt phạm vi một gốc ngoài đủ điều kiện")
    other = eligible[0] if eligible else None
    amount = masses[claim]
    row = dict(origin_groups=groups, unusable=rejected, claim_kg=str(amount),
               compared_origin=other, external_kg=None, difference_kg=None)
    if other is not None:
        difference = amount - masses[other]
        row.update(status="DIFFERENT" if difference else "MATCH",
                   external_kg=str(masses[other]), difference_kg=str(difference))
    elif any(reason.startswith("UNKNOWN_") for reason in rejected.values()):
        row["status"] = "UNKNOWN"
    elif rejected:
        row["status"] = "NOT_COMPARABLE"
    else:
        row["status"] = "NO_EXTERNAL_ORIGIN"
    return row


def _question(claim, row, as_of):
    raw = (Path(__file__).resolve().parents[1] / NOTEBOOK).read_bytes()
    if sha256(raw).hexdigest() != _BOOK:
        raise ValueError("Sai dấu sổ kinh nghiệm")
    book = {item.id: item for item in parse_lessons(raw.decode("utf-8"))}
    ref = book.get("BH-7")
    author, title = "Philip Fisher", "Common Stocks and Uncommon Profits"
    if (ref is None or ref.line_number != 32 or sha256(ref.original_line.encode()).hexdigest() != _ROW
            or ref.source != author + ", " + title or ref.source_tier != "NHỚ"):
        raise ValueError("Sai nguồn BH-7")
    rule = exp.ExperienceRule(
        "TEST_" + ref.id, (ref.id,), ref.question, exp.SourceAttribution(ref.source_tier, author, title),
        ("VN",), ("MANUFACTURING",), ("NON_FINANCIAL",), ("FUNDAMENTAL_RESEARCH",), 90, 90,
        "Chỉ đối chiếu sản lượng đại lý nhận trong quý I/2026 tại Việt Nam.",
        (exp.ExceptionCondition("SCOPE", "Tất cả phép đo ngoài đều khác kỳ, kênh hoặc độ bao phủ."),),
        "Nhiều báo đăng cùng một thông cáo có thể cùng khớp với một số liệu sai.",
        "Kiểm tra xem còn phép cân hoặc đếm riêng cùng cơ sở sau khi rút hết các bản dẫn lại.",
        (claim,), (), "BH-7 ghi dấu gạch ngang ở cột Ngược với.",
    )
    context = exp.ApplicabilityContext("VN", "MANUFACTURING", "NON_FINANCIAL",
                                       "FUNDAMENTAL_RESEARCH", 90, as_of)
    # Gốc khác phạm vi chỉ làm căn cứ loại. Thiếu gốc hoặc hệ số thì để ngỏ.
    other = row["compared_origin"]
    support = (claim,) if other is None else (claim, other)
    outside = True if row["status"] == "NOT_COMPARABLE" else None
    if other is not None:
        outside = False
    available = tuple(sorted(row["origin_groups"]))
    checked = available if outside else support
    app = exp.ExperienceApplication(rule.id, context, support,
                                    (exp.ExceptionCheck("SCOPE", outside, checked),), ())
    result = exp.evaluate_application(rule, app, available_fact_ids=available, known_lesson_ids=tuple(book))
    expected = {None: "INSUFFICIENT_EVIDENCE", True: "EXCLUDED", False: "APPLICABLE_FOR_RESEARCH"}
    if (result.status != expected[outside] or result.question != (ref.question if other else None)
            or result.execution_authorized or result.financial_fact_verified
            or result.attribution_status != "UNVERIFIED" or result.profitability_status != "UNTESTED"):
        raise ValueError("Kết quả BH-7 vượt phạm vi nghiên cứu")
    controls = dict(
        lesson_id=ref.id, source_label=ref.source, source_tier=ref.source_tier, question=ref.question,
        ledger_sha256=_BOOK, ledger_row_sha256=_ROW, namespace="SYNTHETIC",
        attribution_status=result.attribution_status, financial_fact_verified=result.financial_fact_verified,
        requested_output=app.requested_output, decision_effect="NONE", causal_attribution="NOT_IDENTIFIED",
        economic_edge="NOT_VALIDATED", profitability_status=result.profitability_status,
        execution_authorized=result.execution_authorized, build_authorized=False,
    )
    application = dict(rule_id=app.rule_id, as_of=context.as_of, horizon_days=context.horizon_days,
                       status=result.status, question=result.question, reasons=list(result.reasons),
                       supporting_case_fact_ids=list(support), scope_exception=outside,
                       exception_fact_ids=list(checked))
    return controls, application


def _trace(request, docs, roots, masses):
    sources = {}
    for key, doc in docs.items():
        if doc["method_id"] == "QUOTE" and roots[key] is None:
            # Không xuất đích, lượng hay dấu băm có chứa đích chưa đủ quyền.
            sources[key] = {k: doc[k] for k in ("method_id", "publisher", "available_at", "recorded_at")}
            continue
        factor = request["kg_per_unit"][doc["unit"]]
        sources[key] = dict(doc, origin=roots[key], method=_METHODS.get(doc["method_id"]),
                            kg_per_unit=factor, kg=None if masses[key] is None else str(masses[key]),
                            document_sha256=q06.sha(doc))
    return dict(_SCOPE, claim_doc=request["claim_doc"], cutoff=request["cutoff"],
                calendar="UTC+07:00", documents=sources)


def _explain(row, trace):
    claim = trace["claim_doc"]
    kept = [f"Tại {trace['cutoff']}, bản {claim} của doanh nghiệp giả lập {trace['entity']} "
            f"ghi nhận {row['claim_kg']} kg {trace['product']} giao tới đại lý toàn quốc trong quý I/2026. "
            "Tính khối lượng tịnh khi nhận, chưa trừ hàng trả về sau đó."]
    for root, members in row["origin_groups"].items():
        if len(members) > 1:
            kept.append(f"Các bản {', '.join(members)} cùng dùng một số gốc từ {root}.")
    other = row["compared_origin"]
    if other is not None:
        kept.append(f"Phép đo riêng tại {other} cho {row['external_kg']} kg trên cùng cơ sở. "
                    f"Số doanh nghiệp trừ số đo ngoài bằng {row['difference_kg']} kg.")
    elif row["status"] == "NO_EXTERNAL_ORIGIN":
        kept.append("Mọi bản tại mốc đều quy về doanh nghiệp. Thiếu phép đo ngoài.")
    else:
        kept.append("Chưa đủ căn cứ tính chênh lệch.")
    limits = [f"{key} bị loại vì {_REASONS[reason]}." for key, reason in row["unusable"].items()]
    limits.append("Cách đo là giả định. Chưa xác định bên sai, nguyên nhân hay động cơ. "
                  "BH-7 ở mức NHỚ, chưa xác minh nguyên tác, chỉ dùng để hỏi về sản lượng.")
    need = ("Đối chiếu từng phiếu nhận hàng với sổ đo riêng theo đại lý, ngày và lô hàng."
            if other else "Cần chứng từ đo riêng khi đại lý nhận hàng, cùng kỳ và phạm vi, quy được về kg.")
    return " ".join(kept), " ".join(limits), need


def build_report(request):
    """Đọc một tình huống SYNTHETIC tại cutoff. Không sửa lịch sử hay phát lệnh."""
    docs, dates, masses, as_of = _read(request)
    claim = request["claim_doc"]
    roots = _origins(docs, dates, masses)
    row = _compare(claim, docs, roots, masses)
    controls, application = _question(claim, row, as_of)
    trace = _trace(request, docs, roots, masses)
    evidence = {"claim_kg": [claim]}
    other = row["compared_origin"]
    if other is not None:
        evidence.update(external_kg=[other], difference_kg=[claim, other])
    owner, limits, need = _explain(row, trace)
    return dict(row, controls=controls, application=application, trace=trace, evidence=evidence,
                owner_text=owner, withdraw=limits, next_evidence=need)
