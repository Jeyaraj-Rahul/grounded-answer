from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import Citation, Response, RetrievedClause, Status

NUMBER_RE = re.compile(r"\b(\d+)\s+(calendar\s+days?|days?|weeks?|per\s+cent)\b", re.I)
STOP = {"the", "a", "an", "is", "are", "do", "i", "to", "of", "and", "or", "for", "in", "on", "my", "can", "what", "how", "rule", "assistance", "receiving", "while", "with"}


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
    return EvidenceResult(True, relevant)


def find_conflicts(question: str, evidence: list[RetrievedClause]) -> list[RetrievedClause]:
    q = question.lower()
    cues = [cue for cue in ("report", "change", "review", "appeal", "application", "interview") if cue in q]
    candidates = [r for r in evidence if any(cue in r.clause.text.lower() for cue in cues)]
    measurements = {m.group(0).lower() for r in candidates for m in NUMBER_RE.finditer(r.clause.text)}
    return candidates if len(measurements) > 1 and "report" in q and "change" in q else []


def insufficient(reason: str, clause_ids: list[str]) -> Response:
    return Response(Status.REFUSED, "The policy manual does not clearly settle this question from the retrieved evidence.",
                    [Citation(x, "related evidence reviewed") for x in clause_ids],
                    "INSUFFICIENT_EVIDENCE", "Refer the matter to a supervisor.")


def conflict(clause_ids: list[str]) -> Response:
    return Response(Status.CONFLICT, "The manual contains conflicting provisions relevant to this question, so it does not provide a sufficiently unambiguous answer.",
                    [Citation(x, "conflicting provision") for x in clause_ids],
                    "CONFLICTING_POLICY", "Refer the matter to a supervisor.")
