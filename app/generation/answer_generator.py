from __future__ import annotations

from app.models.schemas import Citation, Response, RetrievedClause, Status


def validate_response(response: Response, evidence: list[RetrievedClause]) -> bool:
    available = {item.clause.clause_id for item in evidence}
    return bool(response.answer.strip()) and all(c.clause_id in available for c in response.citations)


def generate_deterministic(question: str, evidence: list[RetrievedClause]) -> Response:
    """Safe local explanation when an LLM is not configured.

    Verbatim clause text is displayed rather than inferred prose, which keeps the
    offline mode strictly grounded and reviewable.
    """
    primary = evidence[0]
    answer = f"{primary.clause.text}\n\nThis clause is the most directly relevant provision to your question."
    return Response(Status.ANSWERED, answer, [Citation(primary.clause.clause_id, "directly relevant policy clause")])
