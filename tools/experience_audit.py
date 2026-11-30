"""Read-only inventory of the investment notebook and its actual source evidence.

Run ``python -m tools.experience_audit``. JSON goes to stdout; this tool writes no
notebook, ledger, state, or training artifact. Names/titles below index claims in
the notebook, not verified bibliography and not evidence that a book was read.
"""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re

import yaml


SOURCE_SNAPSHOT = "c1b9b16f5afb3107760c02d95137cbbb3dfd4bee"
NOTEBOOK = "library/kinh_nghiem/SO_KINH_NGHIEM.md"
BASELINE_LESSON_IDS = frozenset(f"BH-{i}" for i in range(1, 57))

# Literal titles as written in the source column. Do not silently repair a title
# or add an author from model memory. In particular, the Sowell label below has
# not been independently checked against a publisher or an edition.
BOOK_TITLES = (
    "One Up on Wall Street", "Learn to Earn", "The Dhandho Investor", "Rule #1",
    "Payback Time", "Common Stocks and Uncommon Profits", "Poor Charlie's Almanack",
    "Damn Right!", "The Most Important Thing", "The Intelligent Investor",
    "The Alchemy of Finance", "Principles for Navigating Big Debt Crises",
    "How to Make Money in Stocks", "The Successful Investor",
    "How to Make Money in Stocks Getting Started", "Mastering the Market Cycle",
    "Irrational Exuberance", "Basic Economics", "Thinking, Fast and Slow",
    "Superforecasting", "Facts and Fallacies of Economics", "When Genius Failed",
    "Margin of Safety", "Momentum Masters", "How to Trade in Stocks",
    "Reminiscences of a Stock Operator", "A Man for All Markets", "Super Trader",
    "Market Wizards", "Unknown Market Wizards", "The Education of a Value Investor",
    "The Little Book of Common Sense Investing", "Encyclopedia of Chart Patterns",
    "Trade Like an O'Neil Disciple", "The Wyckoff Methodology in Depth",
    "Japanese Candlestick Charting Techniques", "Bollinger on Bollinger Bands",
    "Elliott Wave Principle",
)
NAMED_PEOPLE = (
    "Peter Lynch", "John Rothchild", "Warren Buffett", "Mohnish Pabrai", "Phil Town",
    "Philip Fisher", "Charlie Munger", "Janet Lowe", "Howard Marks", "Benjamin Graham",
    "George Soros", "Ray Dalio", "William O'Neil", "Matthew Galgani", "Robert Shiller",
    "Thomas Sowell", "Daniel Kahneman", "Philip Tetlock", "Dan Gardner", "Roger Lowenstein",
    "Seth Klarman", "Mark Minervini", "Jesse Livermore", "Edwin Lefèvre", "Edward Thorp",
    "Van Tharp", "Jack Schwager", "Guy Spier", "John Bogle", "Sir John Templeton",
    "Isaac Newton", "Thomas Bulkowski", "Gil Morales", "Chris Kacher", "Rubén Villahermosa",
    "Steve Nison", "John Bollinger", "Goichi Hosoda", "A. J. Frost", "Robert Prechter",
)
NON_BOOK_PEOPLE = frozenset({"Warren Buffett", "Sir John Templeton", "Isaac Newton", "Goichi Hosoda"})

# Exact source labels make a changed or unrecognized attribution visible. A loose
# substring match alone could count an old title in a completely different claim.
KNOWN_SOURCE_LABELS = frozenset({
    "A. J. Frost, Robert Prechter, Elliott Wave Principle (sóng Elliott, Fibonacci)",
    "Benjamin Graham, The Intelligent Investor",
    "Benjamin Graham, The Intelligent Investor (Nhà đầu tư thông minh)",
    "Benjamin Graham, The Intelligent Investor; Seth Klarman, Margin of Safety",
    "Bong bóng South Sea (Anh, 1720); Isaac Newton",
    "Charlie Munger, Poor Charlie's Almanack",
    "Charlie Munger, Poor Charlie's Almanack; Damn Right! (Janet Lowe)",
    "Daniel Kahneman, Thinking, Fast and Slow (Tư duy nhanh và chậm)",
    "Edward Thorp, A Man for All Markets (Người đàn ông đánh bại mọi thị trường)",
    "Enron (Mỹ, 2001)",
    "George Soros, The Alchemy of Finance",
    "Gil Morales, Chris Kacher, Trade Like an O'Neil Disciple",
    "Guy Spier, The Education of a Value Investor (Lột xác để trở thành nhà đầu tư giá trị)",
    "Howard Marks, Mastering the Market Cycle",
    "Howard Marks, The Most Important Thing (Điều quan trọng nhất)",
    "Ichimoku Kinko Hyo, do Goichi Hosoda xây dựng",
    "Jack Schwager, Market Wizards; Unknown Market Wizards (Các phù thủy chứng khoán ẩn danh)",
    "Jesse Livermore, How to Trade in Stocks; Reminiscences of a Stock Operator (Edwin Lefèvre)",
    "John Bogle, The Little Book of Common Sense Investing",
    "John Bollinger, Bollinger on Bollinger Bands",
    "Long-Term Capital Management (Mỹ, 1998)",
    "Long-Term Capital Management (Mỹ, 1998); When Genius Failed (Roger Lowenstein)",
    "Mohnish Pabrai, The Dhandho Investor",
    "Mohnish Pabrai, The Dhandho Investor (Nghệ thuật đầu tư Dhandho)",
    "Peter Lynch, One Up on Wall Street",
    "Peter Lynch, One Up on Wall Street; Learn to Earn (Peter Lynch, John Rothchild)",
    "Peter Lynch, One Up on Wall Street; Warren Buffett, thư gửi cổ đông",
    "Phil Town, Rule #1; Payback Time (Ngày đòi nợ)",
    "Philip Fisher, Common Stocks and Uncommon Profits",
    "Philip Tetlock, Dan Gardner, Superforecasting",
    "Ray Dalio, Principles for Navigating Big Debt Crises",
    "Robert Shiller, Irrational Exuberance (Lạc quan tếu)",
    "Rubén Villahermosa, The Wyckoff Methodology in Depth (phương pháp Wyckoff, VSA)",
    "Sir John Templeton, qua các sách viết về ông",
    "Steve Nison, Japanese Candlestick Charting Techniques (Nến Nhật)",
    "Thomas Bulkowski, Encyclopedia of Chart Patterns",
    "Thomas Sowell, Basic Economics",
    "Thomas Sowell, Facts and Fallacies of Economics (Những sự thật và ngụy biện trong kinh tế học)",
    "Van Tharp, Super Trader",
    "Warren Buffett, thư gửi cổ đông Berkshire Hathaway",
    "William O'Neil, How to Make Money in Stocks (Làm giàu từ chứng khoán); The Successful Investor (Nhà đầu tư thành công); Matthew Galgani, How to Make Money in Stocks Getting Started (Hướng dẫn thực hành CANSLIM)",
    "William O'Neil, How to Make Money in Stocks; The Successful Investor (Nhà đầu tư thành công); Mark Minervini và cộng sự, Momentum Masters",
    "Wirecard (Đức, 2020)",
})


class AuditError(ValueError):
    """An input is missing, malformed, or outside the reviewed catalog."""


@dataclass(frozen=True)
class LessonRow:
    id: str
    group: str
    source: str
    lesson: str
    question: str | None
    dossier_sections: str | None
    opposing_view: str
    source_tier: str
    line_number: int
    original_line: str


def parse_lessons(text: str, *, require_baseline=True) -> tuple[LessonRow, ...]:
    """Keep exact source text and row IDs; reject partial or corrupted tables."""
    if not isinstance(text, str):
        raise AuditError("notebook must be UTF-8 text")
    rows, ids, group, groups_seen = [], set(), None, set()
    for number, line in enumerate(text.splitlines(), 1):
        heading = re.match(r"^## Nhóm ([A-G]|KL)\b", line)
        if line.startswith("## Nhóm ") and not heading:
            raise AuditError(f"line {number}: unknown lesson group")
        if heading:
            group = heading.group(1)
            if group in groups_seen:
                raise AuditError(f"line {number}: duplicate lesson group")
            groups_seen.add(group)
        if not re.match(r"^\s*\|\s*BH-", line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        expected = 5 if group == "KL" else 7
        if group is None or len(cells) != expected or not line.rstrip().endswith("|"):
            raise AuditError(f"line {number}: malformed lesson row or missing group")
        lesson_id, source, lesson = cells[:3]
        if not re.fullmatch(r"BH-[1-9][0-9]*", lesson_id) or lesson_id in ids:
            raise AuditError(f"line {number}: invalid or duplicate lesson ID {lesson_id}")
        if not all(cells):
            raise AuditError(f"line {number}: empty lesson cell")
        if cells[-1] not in {"NHỚ", "CÓ TRANG"}:
            raise AuditError(f"line {number}: unknown source tier {cells[-1]}")
        if source not in KNOWN_SOURCE_LABELS:
            raise AuditError(f"line {number}: unclassified or changed source attribution; review catalog: {source}")
        # CÓ TRANG needs a separate reviewed edition/page record; a changed label
        # alone cannot count as proof. The current notebook has no such records.
        if cells[-1] == "CÓ TRANG":
            raise AuditError(f"line {number}: CÓ TRANG needs a reviewed source locator; notebook label alone is insufficient")
        question, sections = (None, None) if group == "KL" else (cells[3], cells[4])
        rows.append(LessonRow(lesson_id, group, source, lesson, question, sections,
                              cells[-2], cells[-1], number, line))
        ids.add(lesson_id)
    if not rows:
        raise AuditError("no lesson rows")
    if require_baseline and not BASELINE_LESSON_IDS <= ids:
        raise AuditError("missing baseline lesson IDs: " + ", ".join(sorted(BASELINE_LESSON_IDS - ids)))
    if sorted(int(x[3:]) for x in ids) != list(range(1, len(ids) + 1)):
        raise AuditError("lesson IDs contain a gap; retired lessons must not disappear")
    for row in rows:
        referenced = set(re.findall(r"\bBH-[1-9][0-9]*\b", row.opposing_view))
        if not referenced <= ids:
            raise AuditError(f"{row.id}: opposing view references unknown lesson IDs")
    return tuple(rows)


def index_sources(rows: tuple[LessonRow, ...]) -> dict:
    title_refs, people_refs = {}, {}
    for row in rows:
        remainder = row.source
        # Longest first prevents "Unknown Market Wizards" being miscounted as
        # "Market Wizards", and the Getting Started title as its shorter name.
        for title in sorted(BOOK_TITLES, key=len, reverse=True):
            if title in remainder:
                title_refs.setdefault(title, []).append(row.id)
                remainder = remainder.replace(title, "")
        for person in NAMED_PEOPLE:
            if person in row.source:
                people_refs.setdefault(person, []).append(row.id)
    book_people = set(people_refs) - NON_BOOK_PEOPLE
    return {
        "classification": "UNVERIFIED_ATTRIBUTIONS_AS_WRITTEN",
        "distinct_source_labels": len({row.source for row in rows}),
        "distinct_named_book_titles": len(title_refs),
        "distinct_named_people": len(people_refs),
        "book_associated_named_people": len(book_people),
        "verified_author_count": None,
        "counting_note": "People include authors, investors, method proponents, and a case subject; unnamed coauthors and unspecified books cannot be counted. These are mentions, not books read.",
        "titles": [{"title_as_written": name, "lesson_ids": ids} for name, ids in sorted(title_refs.items())],
        "people": [{"name_as_written": name, "lesson_ids": ids,
                    "role_scope": "NON_BOOK_REFERENCE" if name in NON_BOOK_PEOPLE else "BOOK_ASSOCIATED_NAME_NOT_VERIFIED_AUTHORSHIP"}
                   for name, ids in sorted(people_refs.items())],
        "nonbook_references": ["Buffett shareholder letters (unspecified editions)",
                               "Templeton books (unspecified titles)", "Ichimoku method",
                               "Enron", "Wirecard", "LTCM", "South Sea / Newton"],
    }


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AuditError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _bounded_path(root, path, *, directory=False):
    """Resolve every input before opening it or enumerating a directory.

    ``root`` is canonicalized once by audit_repository. A symlink within that
    root is acceptable only when its resolved target also stays within it.
    """
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    label = str(candidate.relative_to(root)) if candidate.is_relative_to(root) else str(candidate)
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise AuditError(f"audited input unavailable: {label}") from exc
    if not resolved.is_relative_to(root):
        raise AuditError(f"audited input is outside repository: {label}")
    if not (resolved.is_dir() if directory else resolved.is_file()):
        raise AuditError(f"audited input has wrong file type: {label}")
    return resolved


def _read_bytes(root, path):
    return _bounded_path(root, path).read_bytes()


def _read_text(root, path):
    return _read_bytes(root, path).decode("utf-8")


def _load_json(root, path):
    def reject_constant(value):
        raise AuditError(f"non-finite JSON value: {value}")
    try:
        result = json.loads(_read_text(root, path), object_pairs_hook=_unique_object,
                            parse_constant=reject_constant)
    except (OSError, UnicodeError, ValueError) as exc:
        raise AuditError(f"{path.name}: {exc}") from exc
    if not isinstance(result, dict):
        raise AuditError(f"{path.name}: object required")
    return result


def _require_records(value, name):
    if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
        raise AuditError(f"{name}: list of objects required")
    return value


def _required_text(record, field, name):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise AuditError(f"{name}: nonempty {field} required")
    return value


def _hash(root, path):
    return hashlib.sha256(_read_bytes(root, path)).hexdigest()


def _pinned_original(root, record):
    relative = _required_text(record, "original_path", "original source")
    path = _bounded_path(root, root / relative)
    expected = _required_text(record, "original_sha256", relative)
    if not re.fullmatch(r"[0-9a-f]{64}", expected) or _hash(root, path) != expected:
        raise AuditError(f"original source SHA-256 mismatch: {relative}")
    return {"path": relative, "sha256": expected, "bytes": path.stat().st_size}


def _academy(root):
    class UniqueLoader(yaml.SafeLoader):
        pass

    def mapping(loader, node):
        return _unique_object(loader.construct_pairs(node, deep=True))

    UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    path = root / "academy/competency_map.yaml"
    try:
        data = yaml.load(_read_text(root, path), Loader=UniqueLoader)
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise AuditError(f"competency map: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("competencies"), dict):
        raise AuditError("competency map requires competencies object")
    values = list(data["competencies"].values())
    if not all(isinstance(x, dict) for x in values):
        raise AuditError("competency entries must be objects")
    levels = Counter(_required_text(x, "level", "competency") for x in values)
    return {"declared_count": len(values), "declared_levels": dict(sorted(levels.items())),
            "last_reviewed": str(data.get("last_reviewed")),
            "interpretation": "Historical project metadata; not a test of base-model knowledge or a new competence assessment."}


def audit_repository(root: Path) -> dict:
    """Audit current files; failures return no partial counts that could appear valid."""
    try:
        root = Path(root).resolve(strict=True)
        if not root.is_dir():
            raise AuditError("audit root must be a directory")
        notebook_path = root / NOTEBOOK
        rows = parse_lessons(_read_text(root, notebook_path))
        queue = _load_json(root, root / "library/reading_queue.yaml")  # Existing file is JSON-formatted YAML.
        queue_items = _require_records(queue.get("items"), "reading queue")
        queue_ids = [_required_text(x, "doc_id", "queue item") for x in queue_items]
        if len(queue_ids) != len(set(queue_ids)):
            raise AuditError("duplicate reading_queue doc_id")
        queue_statuses = Counter(_required_text(x, "status", "queue item") for x in queue_items)
        queue_kinds = Counter(_required_text(x, "kind", "queue item") for x in queue_items)
        manifest = _load_json(root, root / "library/SOURCE_MANIFEST.json")
        sources = manifest.get("files")
        if not isinstance(sources, dict) or not all(isinstance(x, dict) for x in sources.values()):
            raise AuditError("manifest.files must be an object of source objects")
        source_kinds, originals, source_rows = Counter(), [], []
        for doc_id, item in sorted(sources.items()):
            kind = _required_text(item, "kind", doc_id)
            source_kinds[kind] += 1
            parts = item.get("original_parts", [])
            _require_records(parts, f"{doc_id}.original_parts")
            if "original_path" in item:
                parts = [item, *parts]
            if not parts:
                raise AuditError(f"{doc_id}: no original source asset")
            pinned = [_pinned_original(root, part) for part in parts]
            originals.extend(pinned)
            source_rows.append({"doc_id": doc_id, "kind": kind, "originals": pinned,
                                "declared_pdf_check": item.get("crosscheck", {}).get("pdf_check", {}).get("result")})
        notes_dir = _bounded_path(root, root / "library/notes", directory=True)
        notes, note_ids, note_paths = [], set(), []
        for path in sorted(notes_dir.glob("*.json")):
            note_paths.append(path)
            item = _load_json(root, path)
            note_id = _required_text(item, "id", path.name)
            if note_id in note_ids:
                raise AuditError(f"duplicate note id {note_id}")
            note_ids.add(note_id)
            docs = item.get("doc_ids")
            if (not isinstance(docs, list) or not docs or not all(isinstance(x, str) for x in docs)
                    or not set(docs) <= set(sources)):
                raise AuditError(f"{note_id}: invalid or unpinned source references")
            points = _require_records(item.get("points"), f"{note_id}.points")
            notes.append({"id": note_id, "status": _required_text(item, "status", note_id),
                          "doc_ids": docs, "point_count": len(points),
                          "testable_implication_count": len(_require_records(item.get("testable_implications", []), note_id)),
                          "path": str(path.relative_to(root))})
        book_doc_ids = {key for key, value in sources.items() if value["kind"].upper() == "BOOK"}
        book_notes = [item for item in notes if set(item["doc_ids"]) & book_doc_ids]
        missing_sourced = [x["doc_id"] for x in queue_items if x["status"] == "SOURCED" and x["doc_id"] not in sources]
        if missing_sourced:
            raise AuditError("SOURCED queue items absent from manifest: " + ", ".join(missing_sourced))
        pending_pinned = [x["doc_id"] for x in queue_items if x["status"] == "QUEUED" and x["doc_id"] in sources]
        groups = Counter(row.group for row in rows)
        tiers = Counter(row.source_tier for row in rows)
        report = {
            "ok": True,
            "schema": "ttc-experience-audit/v1",
            "catalog_source_snapshot": SOURCE_SNAPSHOT,
            "read_only": True,
            "scope": "Current public repository files only; no claim about unprovided private Project files or foundation-model training data.",
            "inputs_sha256": {str(path.relative_to(root)): _hash(root, path) for path in
                              (notebook_path, root / "library/reading_queue.yaml", root / "library/SOURCE_MANIFEST.json",
                               root / "academy/competency_map.yaml", *note_paths)},
            "lessons": {"count": len(rows), "groups": dict(groups), "declared_source_tiers": dict(tiers),
                        "research_question_rows": sum(row.question is not None for row in rows),
                        "kl_rows": groups.get("KL", 0), "verified_book_page_locators": 0,
                        "legacy_scope": "ADR27 A–G: reading only pending gate and later ADR; KL excluded even after that gate. New research validation does not silently alter this history.",
                        "rows": [asdict(row) for row in rows]},
            "bibliography": index_sources(rows),
            "reading_queue": {"count": len(queue_items), "status_counts": dict(queue_statuses),
                              "kind_counts": dict(queue_kinds),
                              "book_items": sum(x["kind"].upper() == "BOOK" for x in queue_items),
                              "pinned_but_still_queued": pending_pinned},
            "source_manifest": {"work_count": len(sources), "kind_counts": dict(source_kinds),
                                "original_asset_count": len({x["path"] for x in originals}), "book_works": len(book_doc_ids),
                                "sources": source_rows},
            "notes": {"count": len(notes), "status_counts": dict(Counter(x["status"] for x in notes)),
                      "book_note_count": len(book_notes), "items": notes},
            "academy": _academy(root),
            "learning_evidence": {
                "book_attribution": "REMEMBERED_NOT_PAGE_VERIFIED",
                "whole_book_reading": "NOT_ESTABLISHED_BY_AVAILABLE_ARTIFACTS",
                "book_principle_profitability": "NOT_ESTABLISHED",
                "base_model_knowledge": "NOT_MEASURED_AND_NOT_REQUIRED_TO_BE_RELEARNED",
                "model_weight_training": "NO_TRAINING_PERFORMED_BY_THIS_AUDIT",
                "note": "Inventory, attribution, applicability, executable tests, and measured investment benefit are separate claims. A unit test is not evidence of alpha.",
            },
            "warnings": (["Pinned source remains QUEUED; pinning a PDF is not completion of reading/review."] if pending_pinned else []),
        }
        return report
    except (AuditError, OSError, UnicodeError, TypeError, AttributeError, RuntimeError) as exc:
        return {"ok": False, "schema": "ttc-experience-audit/v1", "read_only": True,
                "errors": [str(exc)], "counts_available": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--summary", action="store_true", help="omit original lesson rows and name/title lists from stdout")
    args = parser.parse_args(argv)
    report = audit_repository(args.root)
    if args.summary and report["ok"]:
        report["lessons"].pop("rows")
        report["bibliography"].pop("titles")
        report["bibliography"].pop("people")
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
