from __future__ import annotations

from app.models import Citation, Response, RetrievedClause, Status

SYSTEM_PROMPT = """You are a policy assistant. Use only supplied clauses. Every substantive
claim needs a supplied clause citation. Do not invent policy or citations. Return JSON
with status, answer, citations, refusal_reason, next_action."""


def validate_response(response: Response, evidence: list[RetrievedClause]) -> bool:
    available = {item.clause.clause_id for item in evidence}
    return bool(response.answer.strip()) and all(c.clause_id in available for c in response.citations)


def generate_deterministic(question: str, evidence: list[RetrievedClause]) -> Response:
    """Produce the existing safe offline explanation from the best clause."""
    primary = evidence[0]
    answer = f"{primary.clause.text}\n\nThis clause is the most directly relevant provision to your question."
    return Response(Status.ANSWERED, answer, [Citation(primary.clause.clause_id, "directly relevant policy clause")])
