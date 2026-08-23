from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import Citation, Response, RetrievedClause, Status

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


@dataclass
class EvidenceResult:
    sufficient: bool
    relevant: list[RetrievedClause]
    reason: str = ""


def assess(question: str, retrieved: list[RetrievedClause], min_score: float) -> EvidenceResult:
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
        # List items and sentences are separate policy propositions. A dollar in
        # the life-insurance list item cannot answer a vehicle-value question.
        units = re.split(r"\n\s*\n|(?<=;)\s*|(?<=\.)\s+", item.clause.text.lower())
        for unit in units:
            unit_words = set(re.findall(r"[a-zA-Z]{3,}", unit))
            if pattern.search(unit) and (not subjects or subjects & unit_words):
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
    # A narrower extension/exception does not displace its general rule.
    if (EXCEPTION_RE.search(left_text) or EXCEPTION_RE.search(right_text)) and not _directly_references_required_rule(left_text, right_text):
        return False
    # A clause that calls a different period "required under" the same rule is
    # an explicit incompatible cross-reference, not complementary detail.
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
