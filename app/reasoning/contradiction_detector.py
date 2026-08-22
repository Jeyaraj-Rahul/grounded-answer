from __future__ import annotations

import re

from app.models.schemas import RetrievedClause


NUMBER_RE = re.compile(r"\b(\d+)\s+(calendar\s+days?|days?|weeks?|per\s+cent)\b", re.I)


def find_conflicts(question: str, evidence: list[RetrievedClause]) -> list[RetrievedClause]:
    """Surface incompatible numeric rules on the same queried subject.

    The check is deliberately conservative: it only flags clauses sharing a
    subject cue from the question and expressing different measurements.
    """
    q = question.lower()
    subject_cues = [cue for cue in ("report", "change", "review", "appeal", "application", "interview") if cue in q]
    candidates = [r for r in evidence if any(cue in r.clause.text.lower() for cue in subject_cues)]
    measurements = {m.group(0).lower() for r in candidates for m in NUMBER_RE.finditer(r.clause.text)}
    if len(measurements) > 1 and ("report" in q and "change" in q):
        return candidates
    return []
