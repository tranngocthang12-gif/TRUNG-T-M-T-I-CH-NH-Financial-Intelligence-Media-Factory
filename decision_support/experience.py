"""Apply remembered investment experience to research questions, without promoting it.

This is a pure validation layer. It does not read books, verify a page's meaning,
train model weights, establish profitability, write a ledger, or authorize orders.
Even a complete page-review record attests attribution only. Company evidence and
empirical investment results must be established through their own workflows.
"""
from dataclasses import dataclass
from datetime import date
import re
import unicodedata
from typing import Collection


@dataclass(frozen=True)
class AttributionVerification:
    author: str
    title: str
    edition: str
    page: int
    quote: str
    source_ref: str
    source_sha256: str
    reader_provider: str
    verifier_provider: str


@dataclass(frozen=True)
class SourceAttribution:
    tier: str  # MODEL_PRIOR, NHỚ, CÓ TRANG; never an investment-validity rating.
    claimed_author: str = ""
    claimed_title: str = ""
    verification: AttributionVerification | None = None


@dataclass(frozen=True)
class ApplicabilityContext:
    market: str
    sector: str
    business_type: str
    strategy_family: str
    horizon_days: int
    as_of: str


@dataclass(frozen=True)
class ExceptionCondition:
    id: str
    description: str


@dataclass(frozen=True)
class ExperienceRule:
    id: str
    lesson_ids: tuple[str, ...]
    question: str
    source: SourceAttribution
    markets: tuple[str, ...]
    sectors: tuple[str, ...]
    business_types: tuple[str, ...]
    strategy_families: tuple[str, ...]
    min_horizon_days: int
    max_horizon_days: int
    applicability: str
    exceptions: tuple[ExceptionCondition, ...]
    counterexample: str
    observable_test: str
    required_fact_ids: tuple[str, ...]
    conflicting_lesson_ids: tuple[str, ...]
    conflict_search_note: str


@dataclass(frozen=True)
class ExceptionCheck:
    exception_id: str
    triggered: bool | None
    case_fact_ids: tuple[str, ...]


@dataclass(frozen=True)
class ConflictResolution:
    lesson_id: str
    rationale: str
    case_fact_ids: tuple[str, ...]


@dataclass(frozen=True)
class ExperienceApplication:
    rule_id: str
    context: ApplicabilityContext
    supporting_case_fact_ids: tuple[str, ...]
    exception_checks: tuple[ExceptionCheck, ...]
    conflict_resolutions: tuple[ConflictResolution, ...]
    requested_output: str = "RESEARCH_QUESTION"
    claimed_profitability: str = "UNTESTED"


@dataclass(frozen=True)
class ExperienceEvaluation:
    status: str
    reasons: tuple[str, ...]
    question: str | None = None
    attribution_status: str = "UNVERIFIED"
    profitability_status: str = "UNTESTED"
    financial_fact_verified: bool = False
    execution_authorized: bool = False


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _strings(value, *, nonempty=False):
    return (isinstance(value, tuple) and (bool(value) or not nonempty)
            and all(_text(item) for item in value) and len(set(value)) == len(value))


def _normal(value):
    return unicodedata.normalize("NFC", value).strip().casefold()


def _source_errors(source):
    if not isinstance(source, SourceAttribution):
        return ["source must be a SourceAttribution record"]
    if source.tier not in ("MODEL_PRIOR", "NHỚ", "CÓ TRANG"):
        return ["unknown source tier"]
    if not isinstance(source.claimed_author, str) or not isinstance(source.claimed_title, str):
        return ["attribution names must be strings"]
    if source.tier == "MODEL_PRIOR":
        return (["MODEL_PRIOR must not impersonate an attributed or verified book source"]
                if source.claimed_author or source.claimed_title or source.verification is not None else [])
    if not _text(source.claimed_author) or not _text(source.claimed_title):
        return ["attributed experience needs the claimed author and title"]
    if source.tier == "NHỚ":
        return ["NHỚ cannot carry a verified-page claim"] if source.verification is not None else []
    proof = source.verification
    if not isinstance(proof, AttributionVerification):
        return ["CÓ TRANG requires a page-review record, not a label alone"]
    errors = []
    for name in ("author", "title", "edition", "quote", "source_ref", "source_sha256",
                 "reader_provider", "verifier_provider"):
        if not _text(getattr(proof, name)):
            errors.append(f"page review requires {name}")
    if errors:
        return errors
    if (_normal(proof.author) != _normal(source.claimed_author)
            or _normal(proof.title) != _normal(source.claimed_title)):
        errors.append("attribution disagrees with the reviewed source's author or title")
    if type(proof.page) is not int or proof.page < 1:
        errors.append("page locator must be a positive integer")
    if len(proof.quote.split()) > 15:
        errors.append("page quote exceeds ADR27's 15-word limit")
    if not re.fullmatch(r"[a-f0-9]{64}", proof.source_sha256):
        errors.append("page review requires the source's SHA-256")
    providers = {"anthropic", "openai", "google", "xai", "owner"}
    reader, reviewer = _normal(proof.reader_provider), _normal(proof.verifier_provider)
    if reader not in providers or reviewer not in providers or reader == reviewer:
        errors.append("page review requires two recognized, different providers")
    return errors


def evaluate_application(rule: ExperienceRule, application: ExperienceApplication, *,
                         available_fact_ids: Collection[str],
                         known_lesson_ids: Collection[str]) -> ExperienceEvaluation:
    """Validate scope and evidence references, then permit a research question only.

    ``available_fact_ids`` must come from the caller's already validated evidence
    inventory. This function checks referential integrity, not financial truth.
    Unknown exception results or unresolved school conflicts never count as a pass.
    No outcome of this function changes historical ADR27 permissions or source tiers.
    """
    invalid = lambda *why: ExperienceEvaluation("INVALID_RECORD", tuple(why))
    if not isinstance(rule, ExperienceRule) or not isinstance(application, ExperienceApplication):
        return invalid("typed rule and application records are required")
    for inventory, name in ((available_fact_ids, "available_fact_ids"),
                            (known_lesson_ids, "known_lesson_ids")):
        if (not isinstance(inventory, (tuple, list, set, frozenset))
                or not all(_text(item) for item in inventory)):
            return invalid(f"{name} must be a collection of explicit IDs")
    known, available = set(known_lesson_ids), set(available_fact_ids)
    errors = _source_errors(rule.source)
    for name in ("id", "question", "applicability", "counterexample", "observable_test", "conflict_search_note"):
        if not _text(getattr(rule, name)):
            errors.append(f"rule requires {name}")
    for name in ("lesson_ids", "markets", "sectors", "business_types", "strategy_families", "required_fact_ids"):
        value = getattr(rule, name)
        if not _strings(value, nonempty=True):
            errors.append(f"rule requires distinct, explicit {name}")
        elif any(_normal(item) in {"*", "all", "any"} for item in value):
            errors.append(f"{name} cannot silently claim universal applicability")
    if not _strings(rule.conflicting_lesson_ids):
        errors.append("conflicting_lesson_ids must be an explicit tuple")
    for name in ("lesson_ids", "conflicting_lesson_ids"):
        values = getattr(rule, name)
        if _strings(values) and any(not re.fullmatch(r"BH-[1-9][0-9]*", item) or item not in known for item in values):
            errors.append(f"{name} contains unknown lesson IDs")
    if (_strings(rule.lesson_ids) and _strings(rule.conflicting_lesson_ids)
            and set(rule.lesson_ids) & set(rule.conflicting_lesson_ids)):
        errors.append("a lesson cannot be its own competing lesson")
    if (type(rule.min_horizon_days) is not int or type(rule.max_horizon_days) is not int
            or rule.min_horizon_days < 1 or rule.max_horizon_days < rule.min_horizon_days):
        errors.append("rule requires a finite, ordered positive horizon range")
    if (not isinstance(rule.exceptions, tuple) or not rule.exceptions
            or not all(isinstance(x, ExceptionCondition) and _text(x.id) and _text(x.description) for x in rule.exceptions)):
        errors.append("rule requires explicit exceptions")
    elif len({x.id for x in rule.exceptions}) != len(rule.exceptions):
        errors.append("exception IDs must be unique")
    if application.rule_id != rule.id:
        errors.append("application rule_id mismatch")
    if application.requested_output != "RESEARCH_QUESTION":
        errors.append("experience cannot emit a verified fact, execution authorization, or proof of profitability")
    if application.claimed_profitability != "UNTESTED":
        errors.append("source attribution is not evidence of profitability")
    if not _strings(application.supporting_case_fact_ids):
        errors.append("supporting_case_fact_ids must be explicit, distinct IDs")
    if (not isinstance(application.exception_checks, tuple)
            or not all(isinstance(x, ExceptionCheck) and _text(x.exception_id)
                       and (x.triggered is None or type(x.triggered) is bool)
                       and _strings(x.case_fact_ids) for x in application.exception_checks)):
        errors.append("exception checks are malformed")
    elif len({x.exception_id for x in application.exception_checks}) != len(application.exception_checks):
        errors.append("duplicate exception check")
    if (not isinstance(application.conflict_resolutions, tuple)
            or not all(isinstance(x, ConflictResolution) and _text(x.lesson_id)
                       and _text(x.rationale) and _strings(x.case_fact_ids, nonempty=True)
                       for x in application.conflict_resolutions)):
        errors.append("conflict resolutions require a rationale and case evidence")
    elif len({x.lesson_id for x in application.conflict_resolutions}) != len(application.conflict_resolutions):
        errors.append("duplicate conflict resolution")
    context = application.context
    if not isinstance(context, ApplicabilityContext):
        errors.append("typed applicability context required")
    else:
        if not all(_text(getattr(context, key)) for key in ("market", "sector", "business_type", "strategy_family")):
            errors.append("context dimensions cannot be missing")
        if type(context.horizon_days) is not int or context.horizon_days < 1:
            errors.append("context requires a positive horizon")
        try:
            if not isinstance(context.as_of, str) or date.fromisoformat(context.as_of).isoformat() != context.as_of:
                raise ValueError
        except (TypeError, ValueError):
            errors.append("context as_of must be YYYY-MM-DD")
    if errors:
        return invalid(*errors)
    scopes = ((context.market, rule.markets), (context.sector, rule.sectors),
              (context.business_type, rule.business_types), (context.strategy_family, rule.strategy_families))
    if (any(value not in choices for value, choices in scopes)
            or not rule.min_horizon_days <= context.horizon_days <= rule.max_horizon_days):
        return ExperienceEvaluation("UNSUPPORTED_CONTEXT", ("outside the declared market, sector, business type, strategy, or horizon",))
    checks = {item.exception_id: item for item in application.exception_checks}
    exception_ids = {item.id for item in rule.exceptions}
    resolutions = {item.lesson_id: item for item in application.conflict_resolutions}
    if set(checks) - exception_ids or set(resolutions) - set(rule.conflicting_lesson_ids):
        return invalid("exception or conflict record refers to an undeclared condition")
    if set(checks) != exception_ids or any(x.triggered is None for x in checks.values()):
        return ExperienceEvaluation("INSUFFICIENT_EVIDENCE", ("every exception must be assessed; missing or unknown does not mean false",))
    refs = set(application.supporting_case_fact_ids)
    for item in (*application.exception_checks, *application.conflict_resolutions):
        refs.update(item.case_fact_ids)
    if (not application.supporting_case_fact_ids
            or not set(rule.required_fact_ids) <= set(application.supporting_case_fact_ids)
            or not refs <= available or any(not x.case_fact_ids for x in checks.values())):
        return ExperienceEvaluation("INSUFFICIENT_EVIDENCE", ("required or supporting case facts are unavailable",))
    if any(x.triggered for x in checks.values()):
        return ExperienceEvaluation("EXCLUDED", ("a declared exception applies to this case",))
    if set(resolutions) != set(rule.conflicting_lesson_ids):
        return ExperienceEvaluation("CONFLICT_UNRESOLVED", ("competing lessons require a context-specific, evidence-linked resolution",))
    attribution = "PAGE_REVIEW_ATTESTED" if rule.source.tier == "CÓ TRANG" else "UNVERIFIED"
    return ExperienceEvaluation("APPLICABLE_FOR_RESEARCH", ("scope, exceptions, and case references passed structural checks only",),
                                question=rule.question, attribution_status=attribution)
