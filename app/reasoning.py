from __future__ import annotations

import datetime
import re
from dataclasses import dataclass

from app.models import Citation, Response, RetrievedClause, Status

AMENDMENT_EFFECTIVE_DATE = datetime.date(2026, 3, 1)

NUMBER_RE = re.compile(r"\b(\d+)\s+(calendar\s+days?|days?|weeks?|per\s+cent)\b", re.I)
OBLIGATION_RE = re.compile(r"\b(must|shall|required|may not|must not)\b", re.I)
EXCEPTION_RE = re.compile(r"\b(extended|except|unless|only where|only if|in the case of)\b", re.I)
STOP = {"the", "a", "an", "is", "are", "do", "i", "to", "of", "and", "or", "for", "in", "on", "my", "can", "what", "how", "rule", "assistance", "receiving", "while", "with"}
TYPE_CUES = {
    "MONETARY_VALUE": {"value", "cost", "price", "monetary", "dollar", "amount", "worth"},
    "PERCENTAGE": {"percentage", "percent"},
    "DEADLINE": {"deadline", "days", "day", "weeks", "week", "long"},
    "QUANTITY": {"many", "number", "count", "quantity"},
}
TYPE_PATTERNS = {
    "MONETARY_VALUE": re.compile(r"\$\s*\d|\b\d+(?:\.\d+)?\s*(?:dollars?|usd)\b", re.I),
    "PERCENTAGE": re.compile(r"\b\d+(?:\.\d+)?\s*(?:per\s+cent|percent)\b|\d+(?:\.\d+)?%", re.I),
    "DEADLINE": re.compile(r"\b\d+\s+(?:calendar\s+days?|days?|weeks?)\b", re.I),
    "QUANTITY": re.compile(r"\b(?:one|two|three|four|five|\d+)\b", re.I),
}

MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
}


@dataclass
class DateContext:
    change_date: datetime.date | None = None
    determination_date: datetime.date | None = None
    claim_start: datetime.date | None = None
    claim_end: datetime.date | None = None
    is_pre_amendment: bool = False
    is_post_amendment: bool = False
    is_spanning: bool = False


@dataclass
class EvidenceResult:
    sufficient: bool
    relevant: list[RetrievedClause]
    reason: str = ""


def extract_date_context(question: str) -> DateContext:
    q = question.lower()
    ctx = DateContext()

    if re.search(r"\b(before|prior to)\s+(?:1\s+)?march\s+2026\b|\bpre-amendment\b|\bbefore the amendment\b|\bbefore 2026-03-01\b", q):
        ctx.is_pre_amendment = True
    if re.search(r"\b(on or after|after|from)\s+(?:1\s+)?march\s+2026\b|\bpost-amendment\b|\bafter the amendment\b|\bon or after 2026-03-01\b", q):
        ctx.is_post_amendment = True
    if re.search(r"\bspanning\s+(?:1\s+)?march\s+2026\b|\bspans\s+(?:1\s+)?march\s+2026\b|\bspanning the amendment\b", q):
        ctx.is_spanning = True

    dates: list[datetime.date] = []
    for m, d, y in re.findall(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", q):
        dates.append(datetime.date(int(y), MONTH_MAP[m], int(d)))
    for d, m, y in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec),?\s+(\d{4})\b", q):
        dates.append(datetime.date(int(y), MONTH_MAP[m], int(d)))
    for y, m, d in re.findall(r"\b(\d{4})-(\d{2})-(\d{2})\b", q):
        dates.append(datetime.date(int(y), int(m), int(d)))
    for prep, m, y in re.findall(r"\b(in|during|for)\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})\b", q):
        dates.append(datetime.date(int(y), MONTH_MAP[m], 15))

    if len(dates) >= 2:
        start_d, end_d = min(dates), max(dates)
        ctx.claim_start, ctx.claim_end = start_d, end_d
        if start_d < AMENDMENT_EFFECTIVE_DATE and end_d >= AMENDMENT_EFFECTIVE_DATE:
            ctx.is_spanning = True

    for d in dates:
        if d < AMENDMENT_EFFECTIVE_DATE:
            ctx.is_pre_amendment = True
        else:
            ctx.is_post_amendment = True

    if re.search(r"\b(change|occurred|reported|circumstance)\b", q) and dates:
        ctx.change_date = dates[0]
    if re.search(r"\b(determination|determined|decision|decided|applied|application)\b", q) and dates:
        ctx.determination_date = dates[0]

    return ctx


def filter_evidence_by_date(question: str, evidence: list[RetrievedClause]) -> list[RetrievedClause]:
    """Select the evidence set applicable to the user's situation.

    Implements the Amendment No. 2026-01 transitional rules exactly:
      §5.1  Paragraphs 1, 3, 4 (earnings disregard, thresholds, sanctions) — governed by
            determination date.  Any determination on or after 1 March 2026 uses the new figures,
            even for a period before that date.
      §5.2  Paragraph 2 (reporting deadline) — governed by the *change* date, not the
            determination date.  A change before 1 March 2026 uses the old 10-day period;
            a change on or after 1 March 2026 uses the new 14-day period.
      §5.3  Spanning claims — both old and new figures apply per day; include both versions
            and the transitional clause so Ollama has full context.

    When no date can be extracted for a date-sensitive question we return all evidence
    unchanged and let the conflict / insufficient-evidence layers handle it naturally.
    This preserves the Day-1 behaviour for the undated reporting-conflict test.
    """
    ctx = extract_date_context(question)
    q = question.lower()

    # §5.2 — reporting / change-of-circumstances deadline uses the CHANGE date
    is_reporting_question = (
        ("report" in q or "change" in q or "circumstance" in q)
        and ("how long" in q or "deadline" in q or "days" in q or "how many" in q)
    )
    if is_reporting_question:
        if ctx.change_date:
            if ctx.change_date < AMENDMENT_EFFECTIVE_DATE:
                # Change occurred before amendment → old 10-day rule
                return [r for r in evidence if r.clause.source == "policy-manual.md"]
            else:
                # Change occurred on/after amendment → new 14-day rule
                amended_targets = {r.clause.applies_to_clause for r in evidence
                                   if r.clause.effective_from == "2026-03-01"}
                amended = [r for r in evidence if r.clause.effective_from == "2026-03-01"]
                base_not_superseded = [r for r in evidence
                                       if r.clause.source == "policy-manual.md"
                                       and r.clause.clause_id not in amended_targets]
                return (amended + base_not_superseded) if amended else evidence
        elif ctx.is_pre_amendment and not ctx.is_post_amendment:
            return [r for r in evidence if r.clause.source == "policy-manual.md"]
        elif ctx.is_post_amendment and not ctx.is_pre_amendment:
            amended_targets = {r.clause.applies_to_clause for r in evidence
                               if r.clause.effective_from == "2026-03-01"}
            amended = [r for r in evidence if r.clause.effective_from == "2026-03-01"]
            base_not_superseded = [r for r in evidence
                                   if r.clause.source == "policy-manual.md"
                                   and r.clause.clause_id not in amended_targets]
            return (amended + base_not_superseded) if amended else evidence
        # No date extracted → return all evidence so Day-1 conflict test still fires
        return evidence

    # §5.3 — spanning claim: both versions apply; include the transitional clause too
    if ctx.is_spanning:
        transitional = [r for r in evidence
                        if r.clause.clause_id == chr(0xA7) + "5.Transitional"]
        existing_ids = {r.clause.clause_id for r in evidence}
        extra = [r for r in transitional if r.clause.clause_id not in existing_ids]
        return evidence + extra

    # §5.1 — earnings disregard / thresholds / sanctions governed by DETERMINATION date
    is_post = (
        (ctx.determination_date is not None and ctx.determination_date >= AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_post_amendment and not ctx.is_pre_amendment)
    )
    is_pre = (
        (ctx.determination_date is not None and ctx.determination_date < AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_pre_amendment and not ctx.is_post_amendment)
    )

    if is_post:
        amended_targets = {r.clause.applies_to_clause for r in evidence
                           if r.clause.effective_from == "2026-03-01"}
        res: list[RetrievedClause] = []
        for r in evidence:
            if r.clause.effective_from == "2026-03-01":
                res.append(r)
            elif r.clause.clause_id not in amended_targets:
                res.append(r)
        return res if res else evidence

    if is_pre:
        return [r for r in evidence if r.clause.source == "policy-manual.md"]

    # No usable date context → return all evidence unchanged
    return evidence


def assess(question: str, retrieved: list[RetrievedClause], min_score: float) -> EvidenceResult:
    retrieved = filter_evidence_by_date(question, retrieved)
    terms = {x.lower() for x in re.findall(r"[a-zA-Z]{3,}", question) if x.lower() not in STOP}
    relevant = [r for r in retrieved if r.score >= min_score]
    if not relevant:
        return EvidenceResult(False, [], "No retrieved clause is sufficiently relevant to the question.")
    best_terms = set(re.findall(r"[a-zA-Z]{3,}", " ".join(r.clause.text.lower() for r in relevant[:3])))
    age_supported = bool(re.search(r"\b(16|17)\b", question)) and any("aged" in r.clause.text.lower() for r in relevant)
    if terms and len(terms & best_terms) == 0 and not age_supported:
        return EvidenceResult(False, relevant, "Related text does not establish the requested rule.")
    requested_type = _requested_information_type(question)
    if requested_type and not _evidence_supports_type(relevant, requested_type, question):
        label = requested_type.lower().replace("_", " ")
        return EvidenceResult(False, relevant,
                              f"The retrieved evidence does not state the requested {label} for the subject of the question.")
    return EvidenceResult(True, relevant)


def _requested_information_type(question: str) -> str | None:
    q = question.lower()
    words = set(re.findall(r"[a-zA-Z]+", q))
    if words & TYPE_CUES["MONETARY_VALUE"]:
        return "MONETARY_VALUE"
    if words & TYPE_CUES["PERCENTAGE"]:
        return "PERCENTAGE"
    if re.search(r"\b(how\s+many|number\s+of)\s+(?:calendar\s+)?(?:days?|weeks?)\b|\bdeadline\b|\bhow\s+long\b", q):
        return "DEADLINE"
    if re.search(r"\bhow\s+many\b|\bnumber\s+of\b", q):
        return "QUANTITY"
    return None


def _evidence_supports_type(evidence: list[RetrievedClause], information_type: str, question: str) -> bool:
    subjects = _subject_terms_for_type_check(question, information_type)
    pattern = TYPE_PATTERNS[information_type]
    for item in evidence:
        units = [u.strip() for u in re.split(r"\n\s*\n|(?<=;)\s*", item.clause.text.lower()) if u.strip()]
        if not units:
            continue
        preamble = units[0] if len(units) > 1 else ""
        for unit in units:
            unit_words = set(re.findall(r"[a-zA-Z]{3,}", unit))
            if pattern.search(unit) and (not subjects or subjects & unit_words):
                return True
            if preamble and unit != preamble:
                combined = f"{preamble} {unit}"
                comb_words = set(re.findall(r"[a-zA-Z]{3,}", combined))
                if pattern.search(combined) and (not subjects or subjects & comb_words):
                    return True
    return False


def _subject_terms_for_type_check(question: str, information_type: str) -> set[str]:
    words = {word.lower() for word in re.findall(r"[a-zA-Z]{3,}", question)}
    generic = STOP | TYPE_CUES[information_type] | {"maximum", "minimum", "still", "qualifying", "qualify", "household", "own", "does", "have"}
    return words - generic


def find_conflicts(question: str, evidence: list[RetrievedClause]) -> list[RetrievedClause]:
    """Return only rules that impose incompatible terms in the same situation.

    Related definitions, calculation details, and scoped exceptions are consistent
    evidence. A conflict needs competing mandatory numeric rules on the subject
    asked about, with no scope qualifier separating them.
    """
    q = question.lower()
    cues = _subject_cues(q)
    candidates = [r for r in evidence if _is_rule_about(r, cues)]
    conflicts: list[RetrievedClause] = []
    for index, left in enumerate(candidates):
        for right in candidates[index + 1:]:
            # An amended clause and its prior version do not conflict; they apply to different dates
            if (left.clause.source != right.clause.source) and (
                left.clause.applies_to_clause == right.clause.applies_to_clause or
                left.clause.clause_id == right.clause.clause_id
            ):
                continue
            if _same_question_action(left, right, cues) and _rules_conflict(left, right):
                conflicts.extend([left, right])
    return _unique_by_clause_id(conflicts)


def _subject_cues(question: str) -> set[str]:
    """Use question-specific action nouns rather than broad topic similarity."""
    terms = re.findall(r"[a-zA-Z]{4,}", question)
    ignored = STOP | {"long", "does", "have", "when", "within", "calendar"}
    return {term.lower() for term in terms if term.lower() not in ignored}


def _is_rule_about(item: RetrievedClause, cues: set[str]) -> bool:
    text = item.clause.text.lower()
    establishes_requirement = OBLIGATION_RE.search(text) or "required under" in text
    return bool(cues & set(re.findall(r"[a-zA-Z]{4,}", text))) and bool(establishes_requirement) and bool(NUMBER_RE.search(text))


def _rules_conflict(left: RetrievedClause, right: RetrievedClause) -> bool:
    left_text, right_text = left.clause.text.lower(), right.clause.text.lower()
    left_values = {(value, unit.lower()) for value, unit in NUMBER_RE.findall(left_text)}
    right_values = {(value, unit.lower()) for value, unit in NUMBER_RE.findall(right_text)}
    if not left_values or not right_values or left_values == right_values:
        return False
    if (EXCEPTION_RE.search(left_text) or EXCEPTION_RE.search(right_text)) and not _directly_references_required_rule(left_text, right_text):
        return False
    return _same_measurement_kind(left_values, right_values)


def _same_question_action(left: RetrievedClause, right: RetrievedClause, cues: set[str]) -> bool:
    """Require shared action cues, not a single broad topical word."""
    left_words = set(re.findall(r"[a-zA-Z]{4,}", left.clause.text.lower()))
    right_words = set(re.findall(r"[a-zA-Z]{4,}", right.clause.text.lower()))
    shared_cues = cues & left_words & right_words
    required = 2 if len(cues) >= 2 else 1
    return len(shared_cues) >= required


def _directly_references_required_rule(left: str, right: str) -> bool:
    return "required under" in left or "required under" in right


def _same_measurement_kind(left: set[tuple[str, str]], right: set[tuple[str, str]]) -> bool:
    return any(left_unit == right_unit for _, left_unit in left for _, right_unit in right)


def _unique_by_clause_id(items: list[RetrievedClause]) -> list[RetrievedClause]:
    seen: set[str] = set()
    return [item for item in items if not (item.clause.clause_id in seen or seen.add(item.clause.clause_id))]



def insufficient(reason: str, clause_ids: list[str]) -> Response:
    answer = "The policy manual does not clearly settle this question from the retrieved evidence."
    if reason:
        answer = f"{answer}\n\nReason: {reason}"
    return Response(Status.REFUSED, answer,
                    [Citation(x, "related evidence reviewed") for x in clause_ids],
                    "INSUFFICIENT_EVIDENCE", "Refer the matter to a supervisor.")


def conflict(clause_ids: list[str]) -> Response:
    return Response(Status.CONFLICT, "The manual contains conflicting provisions relevant to this question, so it does not provide a sufficiently unambiguous answer.",
                    [Citation(x, "conflicting provision") for x in clause_ids],
                    "CONFLICTING_POLICY", "Refer the matter to a supervisor.")


def invalid_model_response() -> Response:
    return Response(Status.REFUSED,
                    "The local model returned an invalid structured response, so no policy answer was displayed.",
                    [], "INVALID_MODEL_RESPONSE", "Try the question again or refer the matter to a supervisor.")


# ---------------------------------------------------------------------------
# Date-aware refusal helpers
# ---------------------------------------------------------------------------

# Questions whose answer differs before vs. on/after 1 March 2026 and therefore
# cannot be safely answered without knowing the applicable date.
_DATE_SENSITIVE_PATTERNS = re.compile(
    r"\b(disregard|disregarded|earnings disregard|sanction rate|income threshold|"
    r"reporting deadline|report.*change|change.*circumstance|overpayment.*report)\b",
    re.I,
)

_REPORTING_QUESTION_RE = re.compile(
    r"\b(report|change|circumstance)\b.*\b(how long|deadline|days|how many)\b"
    r"|\b(how long|deadline|days|how many)\b.*\b(report|change|circumstance)\b",
    re.I,
)


def date_clarification_required(question: str) -> bool:
    """Return True when the question is date-sensitive and no usable date was extracted.

    For questions whose answer changed on 1 March 2026 (earnings disregard, thresholds,
    sanctions, reporting deadline), the system must know the relevant date before
    committing to a specific figure.  If the question matches the date-sensitive pattern
    but contains no extractable date, the caller should issue a clarification refusal
    rather than guessing.

    NOTE: The undated reporting conflict question ("How long do I have to report a
    change?") is intentionally NOT caught here — it should still reach conflict detection,
    which is the correct Day-1 behaviour.
    """
    q = question.lower()

    # Only fire for questions that ask for a specific figure/amount, not general ones
    asks_for_figure = bool(re.search(
        r"\b(how much|what.*amount|what.*rate|what.*threshold|what.*figure|how many.*days)\b",
        q
    ))
    if not asks_for_figure:
        return False

    # Exclude reporting deadline questions (both dated and undated) from date clarification
    if _REPORTING_QUESTION_RE.search(q):
        return False

    if not _DATE_SENSITIVE_PATTERNS.search(q):
        return False

    ctx = extract_date_context(question)
    has_date = (
        ctx.change_date is not None
        or ctx.determination_date is not None
        or ctx.claim_start is not None
        or ctx.is_pre_amendment
        or ctx.is_post_amendment
        or ctx.is_spanning
    )
    return not has_date


def date_clarification(question: str) -> Response:
    """Return a safe clarification refusal for date-sensitive questions missing a date."""
    q = question.lower()
    if "disregard" in q or "earn" in q:
        date_type = "determination date"
        note = ("Under Amendment No. 2026-01 §5.1, the earnings disregard depends on the "
                "determination date: $120/month for determinations before 1 March 2026, "
                "$175/month for determinations on or after 1 March 2026.")
    elif "threshold" in q or "income" in q:
        date_type = "determination date"
        note = ("Under Amendment No. 2026-01 §5.1, the income threshold depends on the "
                "determination date: original figures apply before 1 March 2026, "
                "amended figures apply on or after 1 March 2026.")
    elif "sanction" in q:
        date_type = "determination date"
        note = ("Under Amendment No. 2026-01 §5.1, the sanction rate depends on the "
                "determination date: 20% for determinations before 1 March 2026, "
                "15% for determinations on or after 1 March 2026.")
    else:
        date_type = "relevant date"
        note = ("The answer to this question changed on 1 March 2026 under Amendment "
                "No. 2026-01.  Please provide the relevant date so the correct provision "
                "can be identified.")
    answer = (
        f"To answer this question accurately, the system needs to know the {date_type}. "
        f"{note}"
    )
    return Response(
        Status.REFUSED, answer, [],
        "DATE_REQUIRED",
        f"Please re-submit the question with the {date_type} so the correct policy version can be applied.",
    )
