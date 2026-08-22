from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.schemas import RetrievedClause


@dataclass
class EvidenceResult:
    sufficient: bool
    relevant: list[RetrievedClause]
    reason: str = ""


STOP = {"the", "a", "an", "is", "are", "do", "i", "to", "of", "and", "or", "for", "in", "on", "my", "can", "what", "how", "rule", "assistance", "receiving", "while", "with"}


def assess(question: str, retrieved: list[RetrievedClause], min_score: float) -> EvidenceResult:
    terms = {x.lower() for x in re.findall(r"[a-zA-Z]{3,}", question) if x.lower() not in STOP}
    relevant = [r for r in retrieved if r.score >= min_score]
    if not relevant:
        return EvidenceResult(False, [], "No retrieved clause is sufficiently relevant to the question.")
    # Require meaningful term overlap: similarity alone must not close a policy gap.
    best_terms = set(re.findall(r"[a-zA-Z]{3,}", " ".join(r.clause.text.lower() for r in relevant[:3])))
    age_question = bool(re.search(r"\b(16|17)\b", question))
    age_supported = age_question and any("aged" in r.clause.text.lower() for r in relevant)
    if terms and len(terms & best_terms) == 0 and not age_supported:
        return EvidenceResult(False, relevant, "Related text does not establish the requested rule.")
    return EvidenceResult(True, relevant)
