from __future__ import annotations

import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import Settings
from app.models import Citation, Response, RetrievedClause, Status

SYSTEM_PROMPT = """You are a policy assistant.

The policy evidence provided to you is the only source of truth. Answer the user's
question only using the supplied policy evidence. Do not use outside knowledge, invent
facts, requirements, or clause numbers, or cite clauses outside the evidence. Every
substantive policy claim must be supported by a provided clause. Preserve exact policy
meaning, including the distinction between must, may, and should. If the evidence does
not clearly answer the question, refuse. If it contains conflicting provisions applicable
to the same situation, do not choose silently: identify the conflict and explain that the
manual is ambiguous. Refuse questions outside the evidence; never fill gaps with
assumptions. Return only JSON matching the requested schema.

The evidence checker has already found the supplied evidence sufficient and
consistent. Therefore, return status ANSWERED with at least one citation. Copy each
provided clause ID exactly, including its § symbol. Do not independently declare a
conflict merely because clauses are related, provide calculation details, or
describe an exception."""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["ANSWERED", "REFUSED", "CONFLICT"]},
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "object", "properties": {
            "clause_id": {"type": "string"}, "reason": {"type": "string"}},
            "required": ["clause_id", "reason"]}},
        "refusal_reason": {"type": ["string", "null"]},
        "next_action": {"type": ["string", "null"]},
    },
    "required": ["status", "answer", "citations", "refusal_reason", "next_action"],
}


class OllamaError(RuntimeError):
    """A clear, user-safe failure when local Ollama cannot produce an answer."""


class MalformedOllamaResponse(OllamaError):
    """Ollama responded, but did not comply with the required response schema."""


def validate_response(response: Response, evidence: list[RetrievedClause]) -> bool:
    available = {item.clause.clause_id for item in evidence}
    has_required_citation = response.status is not Status.ANSWERED or bool(response.citations)
    return bool(response.answer.strip()) and has_required_citation and all(c.clause_id in available for c in response.citations)


def grounded_fallback(evidence: list[RetrievedClause]) -> Response:
    """Return verbatim validated evidence if Ollama wrongly declines a clear answer."""
    primary = evidence[0]
    return Response(Status.ANSWERED,
                    f"{primary.clause.text}\n\nThis clause is the most directly relevant provision to your question.",
                    [Citation(primary.clause.clause_id, "directly relevant policy clause")])


def calculate_household_threshold(question: str, evidence: list[RetrievedClause]) -> Response | None:
    """Calculate a cumulative household threshold directly from a retrieved table."""
    match = re.search(r"\bhousehold\s+with\s+(\d+)\s+members?\b", question, re.I)
    if not match or "income" not in question.lower() or "threshold" not in question.lower():
        return None
    household_size = int(match.group(1))
    for item in evidence:
        text = item.clause.text
        rows = {int(size): int(amount.replace(",", ""))
                for size, amount in re.findall(r"\|\s*(\d+)\s*\|\s*\$([\d,]+)\s*\|", text)}
        additional = re.search(r"\|\s*each additional member\s*\|\s*\+\s*\$([\d,]+)\s*\|", text, re.I)
        if not rows or not additional:
            continue
        base_size = max((size for size in rows if size <= household_size), default=None)
        if base_size is None:
            continue
        threshold = rows[base_size] + (household_size - base_size) * int(additional.group(1).replace(",", ""))
        answer = (f"The monthly income threshold for a household with {household_size} members is "
                  f"${threshold:,}. This is calculated from the {base_size}-member threshold of "
                  f"${rows[base_size]:,} plus ${int(additional.group(1).replace(',', '')):,} for each additional member.")
        return Response(Status.ANSWERED, answer,
                        [Citation(item.clause.clause_id, "sets the cumulative household income thresholds")])
    return None


def generate_with_ollama(question: str, evidence: list[RetrievedClause], settings: Settings) -> Response:
    """Ask local Ollama to explain already-validated evidence in structured JSON."""
    payload = {
        "model": settings.ollama_model,
        "system": SYSTEM_PROMPT,
        "prompt": _prompt(question, evidence),
        "format": RESPONSE_SCHEMA,
        "stream": False,
    }
    try:
        request = Request(f"{settings.ollama_host.rstrip('/')}/api/generate",
                          data=json.dumps(payload).encode("utf-8"),
                          headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=settings.ollama_timeout_seconds) as raw_response:
            body = json.loads(raw_response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            raise OllamaError(f"Ollama model '{settings.ollama_model}' is not installed. Run: ollama pull {settings.ollama_model}") from exc
        raise OllamaError(f"Ollama returned HTTP {exc.code}. Check that model '{settings.ollama_model}' is installed.") from exc
    except (URLError, TimeoutError, ConnectionError) as exc:
        raise OllamaError("Unable to connect to Ollama. Please make sure Ollama is running and the configured model is installed.") from exc
    except (json.JSONDecodeError, OSError) as exc:
        raise MalformedOllamaResponse("Ollama returned an invalid response.") from exc
    if not isinstance(body, dict):
        raise MalformedOllamaResponse("Ollama returned an invalid response.")
    return _parse_response(body.get("response"))


def _prompt(question: str, evidence: list[RetrievedClause]) -> str:
    clauses = "\n\n".join(f"{item.clause.clause_id} — {item.clause.section}\n{item.clause.text}" for item in evidence)
    return f"USER QUESTION:\n{question}\n\nRETRIEVED POLICY EVIDENCE:\n{clauses}"


def _parse_response(content: object) -> Response:
    try:
        data = json.loads(content) if isinstance(content, str) else None
        if not isinstance(data, dict):
            raise ValueError("response is not an object")
        citations = data.get("citations")
        if data.get("status") not in Status._value2member_map_ or not isinstance(data.get("answer"), str) or not isinstance(citations, list):
            raise ValueError("response has an invalid schema")
        parsed_citations = [Citation(_normalise_clause_id(item["clause_id"]), item.get("reason", "")) for item in citations
                            if isinstance(item, dict) and isinstance(item.get("clause_id"), str)]
        if len(parsed_citations) != len(citations):
            raise ValueError("citation has an invalid schema")
        return Response(Status(data["status"]), data["answer"], parsed_citations,
                        data.get("refusal_reason"), data.get("next_action"))
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise MalformedOllamaResponse("Ollama returned an invalid structured response.") from exc


def _normalise_clause_id(clause_id: str) -> str:
    """Accept an Ollama citation that omitted the section symbol, then validate it."""
    value = clause_id.strip()
    return value if value.startswith(chr(0xA7)) else chr(0xA7) + value
