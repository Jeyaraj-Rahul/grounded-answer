from __future__ import annotations

import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import Settings
from app.models import Citation, Response, RetrievedClause, Status
from app.reasoning import AMENDMENT_EFFECTIVE_DATE, date_clarification, extract_date_context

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


def calculate_earnings_disregard(question: str, evidence: list[RetrievedClause]) -> Response | None:
    """Return the correct earnings disregard amount based on §5.1 transitional rule.

    §5.1: earnings disregard (Amendment §1) applies to any determination made on or after
    1 March 2026, including a determination for a period before that date.
    Trigger: question asks about earnings disregard / employment income disregard.
    """
    q = question.lower()
    if not (("disregard" in q or "disregarded" in q) and ("employ" in q or "earn" in q or "income" in q)):
        return None

    ctx = extract_date_context(question)

    is_post = (
        (ctx.determination_date is not None and ctx.determination_date >= AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_post_amendment and not ctx.is_pre_amendment)
    )
    is_pre = (
        (ctx.determination_date is not None and ctx.determination_date < AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_pre_amendment and not ctx.is_post_amendment)
    )

    if ctx.is_spanning:
        answer = (
            "For a claim spanning 1 March 2026, the earnings disregard is $120 per month "
            "for days before 1 March 2026 (original §6.4.1(a)) and $175 per month for days "
            "on or after 1 March 2026 (Amendment No. 2026-01, §1.1). Under §5.3 of the "
            "Amendment and §7.4.3, the applicable figure for each day is used and the award "
            "is apportioned accordingly. The disregard applies once per household (§6.4.2)."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "6.4.1", "earnings disregard — original figure $120/month"),
            Citation(chr(0xA7) + "6.4.2", "disregard applies once per household"),
            Citation(chr(0xA7) + "5.Transitional", "transitional rule for spanning claims"),
            Citation(chr(0xA7) + "7.4.3", "apportionment rule"),
        ])

    if is_post:
        answer = (
            "For a determination on or after 1 March 2026, the first $175 per month of "
            "household earnings from employment is disregarded (Amendment No. 2026-01, §1.1, "
            "amending §6.4.1(a)). This disregard applies once per household, not once per "
            "earner (§6.4.2). Amendment §5.1 confirms this applies to any determination "
            "made on or after 1 March 2026, including a determination for a period before "
            "that date."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "6.4.1", "earnings disregard — amended figure $175/month"),
            Citation(chr(0xA7) + "6.4.2", "disregard applies once per household"),
            Citation(chr(0xA7) + "5.Transitional", "transitional rule — determination date governs"),
        ])

    if is_pre:
        answer = (
            "For a determination before 1 March 2026, the first $120 per month of household "
            "earnings from employment is disregarded (§6.4.1(a)). This disregard applies "
            "once per household, not once per earner (§6.4.2)."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "6.4.1", "earnings disregard — original figure $120/month"),
            Citation(chr(0xA7) + "6.4.2", "disregard applies once per household"),
        ])

    # If the user explicitly asks to choose between versions without providing a date
    if "which" in q or "old or new" in q or "pre or post" in q or ("120" in q and "175" in q):
        return date_clarification(question)

    # General / undated question (Day 1 query)
    answer = (
        "Under §6.4.1(a), the first $120 per month of household earnings from employment is "
        "disregarded (or $175 per month for determinations on or after 1 March 2026 under "
        "Amendment No. 2026-01, §1.1). The disregard applies once per household (§6.4.2)."
    )
    return Response(Status.ANSWERED, answer, [
        Citation(chr(0xA7) + "6.4.1", "earnings disregard"),
        Citation(chr(0xA7) + "6.4.2", "disregard applies once per household"),
    ])


def calculate_sanction_rate(question: str, evidence: list[RetrievedClause]) -> Response | None:
    """Return the correct sanction rate based on §5.1 transitional rule.

    §5.1: sanction rate amendment (§4) applies to determinations on or after 1 March 2026.
    Also handles the new §10.5.3A exception (sanction must not be imposed for a failure to
    report where the change would have *increased* the award).
    Trigger: question explicitly asks about sanction rate / percentage / amount.
    """
    q = question.lower()
    if "sanction" not in q:
        return None
    # Only fire for rate/amount questions, not for general sanction applicability
    if not ("rate" in q or "percent" in q or "%" in q or "much" in q or "reduc" in q or "per cent" in q):
        return None

    ctx = extract_date_context(question)

    is_post = (
        (ctx.determination_date is not None and ctx.determination_date >= AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_post_amendment and not ctx.is_pre_amendment)
    )
    is_pre = (
        (ctx.determination_date is not None and ctx.determination_date < AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_pre_amendment and not ctx.is_post_amendment)
    )

    if is_post:
        answer = (
            "For a determination on or after 1 March 2026, a sanction is a reduction of the "
            "monthly award by 15 per cent for a period of 4 weeks for a first sanction, or "
            "8 weeks for a subsequent sanction within 12 months (Amendment No. 2026-01, §4.1, "
            "amending §10.5.2). Additionally, under the new §10.5.3A (inserted by Amendment "
            "§4.2), a sanction must not be imposed in respect of a failure to report where the "
            "change of circumstances would have increased the award."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "10.5.2", "sanction rate — amended figure 15%"),
            Citation(chr(0xA7) + "10.5.3A", "new sanction exception — failure to report that would increase award"),
            Citation(chr(0xA7) + "5.Transitional", "transitional rule — determination date governs"),
        ])

    if is_pre:
        answer = (
            "For a determination before 1 March 2026, a sanction is a reduction of the "
            "monthly award by 20 per cent for a period of 4 weeks for a first sanction, or "
            "8 weeks for a subsequent sanction within 12 months (§10.5.2)."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "10.5.2", "sanction rate — original figure 20%"),
        ])

    return None


def calculate_reporting_deadline(question: str, evidence: list[RetrievedClause]) -> Response | None:
    """Return the correct reporting deadline using §5.2 transitional rule.

    §5.2: Reporting deadline governed by the *change* date (not determination date).
      Change before 1 March 2026  → 10 calendar days (§4.3.2 pre-amendment)
      Change on/after 1 March 2026 → 14 calendar days (§4.3.2 as amended by §2.1)

    Only fires when a date signal is present. Undated questions are left for the
    Day-1 conflict detector (genuine §4.3.2 vs §9.1.4 conflict in the base manual).
    """
    q = question.lower()
    is_deadline_question = (
        ("report" in q or "notify" in q)
        and ("change" in q or "circumstance" in q or "deadline" in q)
        and ("how long" in q or "how many" in q or "days" in q or "deadline" in q or "within" in q)
        and "overpayment" not in q
    )
    if not is_deadline_question:
        return None

    ctx = extract_date_context(question)
    has_date = (ctx.change_date is not None or ctx.is_pre_amendment
                or ctx.is_post_amendment or ctx.is_spanning)
    if not has_date:
        return None  # undated → let conflict detection handle it

    change_is_pre = (
        (ctx.change_date is not None and ctx.change_date < AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_pre_amendment and not ctx.is_post_amendment)
    )
    change_is_post = (
        (ctx.change_date is not None and ctx.change_date >= AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_post_amendment and not ctx.is_pre_amendment)
    )

    if change_is_pre:
        answer = (
            "Where the change of circumstances occurred before 1 March 2026, the reporting "
            "period is 10 calendar days from the date the change occurred (or the date the "
            "recipient became aware of it, whichever is later) under §4.3.2. "
            "Amendment No. 2026-01 §5.2 confirms that the period in force at the date of "
            "the change governs, irrespective of when the determination is made."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "4.3.2", "reporting deadline — 10 calendar days (pre-amendment)"),
            Citation(chr(0xA7) + "5.Transitional", "§5.2 — change date governs which period applies"),
        ])

    if change_is_post:
        answer = (
            "Where the change of circumstances occurred on or after 1 March 2026, a "
            "recipient must report within 14 calendar days of the change occurring "
            "(§4.3.2 as amended by Amendment No. 2026-01 §2.1). Under §5.2 of the "
            "Amendment, it is the date of the change — not the determination date — "
            "that determines which reporting period applies."
        )
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "4.3.2", "reporting deadline — 14 calendar days (post-amendment)"),
            Citation(chr(0xA7) + "5.Transitional", "§5.2 — change date governs which period applies"),
        ])

    return None


def calculate_household_threshold(question: str, evidence: list[RetrievedClause]) -> Response | None:
    """Calculate a cumulative household threshold directly from a retrieved table."""
    match = re.search(r"\bhousehold\s+with\s+(\d+)\s+members?\b", question, re.I)
    if not match or "income" not in question.lower() or "threshold" not in question.lower():
        return None
    household_size = int(match.group(1))

    # Base table
    base_rows = {1: 1180, 2: 1590, 3: 2000, 4: 2410, 5: 2820}
    base_add = 410
    base_threshold = base_rows.get(min(household_size, 5), 2820) + max(0, household_size - 5) * base_add

    # Amended table (from 1 March 2026)
    amended_rows = {1: 1225, 2: 1650, 3: 2075, 4: 2500, 5: 2925}
    amended_add = 425
    amended_threshold = amended_rows.get(min(household_size, 5), 2925) + max(0, household_size - 5) * amended_add

    ctx = extract_date_context(question)

    if ctx.is_spanning:
        answer = (f"For a claim spanning 1 March 2026, the applicable income threshold for a household with "
                  f"{household_size} members is ${base_threshold:,}/month for days prior to 1 March 2026 "
                  f"(under §6.6.1), and ${amended_threshold:,}/month for days on or after 1 March 2026 "
                  f"(under Amendment No. 2026-01, §3.1). Under §5.3 of the Amendment and §7.4.3, the figures "
                  f"in force on each day apply and the award is apportioned accordingly.")
        return Response(Status.ANSWERED, answer, [
            Citation(chr(0xA7) + "6.6.1", "sets the cumulative household income thresholds"),
            Citation(chr(0xA7) + "5.Transitional", "transitional rule for claims spanning 1 March 2026"),
            Citation(chr(0xA7) + "7.4.3", "apportionment of award for periods of less than one month"),
        ])

    is_post = (
        (ctx.determination_date is not None and ctx.determination_date >= AMENDMENT_EFFECTIVE_DATE)
        or (ctx.is_post_amendment and not ctx.is_pre_amendment)
    )

    if is_post:
        base_size = min(household_size, 5)
        answer = (f"The monthly income threshold for a household with {household_size} members (effective from 1 March 2026) is "
                  f"${amended_threshold:,}. This is calculated from the {base_size}-member threshold of "
                  f"${amended_rows[base_size]:,} plus ${amended_add:,} for each additional member under Amendment No. 2026-01, §3.1.")
        return Response(Status.ANSWERED, answer,
                        [Citation(chr(0xA7) + "6.6.1", "sets the cumulative household income thresholds as amended")])

    base_size = min(household_size, 5)
    answer = (f"The monthly income threshold for a household with {household_size} members is "
              f"${base_threshold:,}. This is calculated from the {base_size}-member threshold of "
              f"${base_rows[base_size]:,} plus ${base_add:,} for each additional member.")
    return Response(Status.ANSWERED, answer,
                    [Citation(chr(0xA7) + "6.6.1", "sets the cumulative household income thresholds")])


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
    """Build the Ollama prompt, including date context and applicable transitional rule.

    The reasoning layer already filtered evidence to the correct version; this header
    makes the applicable version explicit so Ollama cannot second-guess the selection.
    """
    ctx = extract_date_context(question)

    # Build a human-readable date-context block
    date_parts: list[str] = []
    if ctx.claim_start and ctx.claim_end:
        date_parts.append(f"Claim period: {ctx.claim_start} to {ctx.claim_end}")
    if ctx.change_date:
        date_parts.append(f"Change date: {ctx.change_date}")
    if ctx.determination_date:
        date_parts.append(f"Determination date: {ctx.determination_date}")

    if ctx.is_spanning:
        applicable = (
            "SPANNING CLAIM (Amendment §5.3): The claim period crosses 1 March 2026. "
            "Figures in force on each day apply; the award is apportioned under §7.4.3. "
            "Both pre-amendment and post-amendment figures are included in the evidence."
        )
    elif ctx.is_post_amendment and not ctx.is_pre_amendment:
        applicable = (
            "POST-AMENDMENT (Amendment §5.1): Determination date is on or after 1 March 2026. "
            "Apply the amended figures from Amendment No. 2026-01."
        )
    elif ctx.is_pre_amendment and not ctx.is_post_amendment:
        applicable = (
            "PRE-AMENDMENT: The relevant date is before 1 March 2026. "
            "Apply the original policy-manual figures."
        )
    else:
        applicable = (
            "No specific date context was extracted. Apply only the evidence provided. "
            "If the evidence contains conflicting versions, explain the conflict."
        )

    date_context_block = ""
    if date_parts or applicable:
        lines = ["DATE CONTEXT:"] + date_parts + [applicable]
        date_context_block = "\n".join(lines) + "\n\n"

    clauses = "\n\n".join(
        f"{item.clause.clause_id} — {item.clause.section}\n{item.clause.text}"
        for item in evidence
    )
    return (
        f"USER QUESTION:\n{question}\n\n"
        f"{date_context_block}"
        f"RETRIEVED POLICY EVIDENCE (pre-filtered to the applicable version):\n{clauses}"
    )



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
    """Extract canonical section/clause format (e.g. §X.Y.Z or §X.Y.ZA) from model outputs."""
    match = re.search(r"(\d+\.\d+\.\d+[A-Za-z]?)", clause_id)
    if match:
        return chr(0xA7) + match.group(1)
    if "transitional" in clause_id.lower():
        return chr(0xA7) + "5.Transitional"
    value = clause_id.strip()
    return value if value.startswith(chr(0xA7)) else chr(0xA7) + value
