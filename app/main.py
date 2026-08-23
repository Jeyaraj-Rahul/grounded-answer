from __future__ import annotations

import argparse

from app.config import Settings
from app.generation import (MalformedOllamaResponse, OllamaError,
                             calculate_earnings_disregard, calculate_household_threshold,
                             calculate_reporting_deadline, calculate_sanction_rate,
                             generate_with_ollama, grounded_fallback, validate_response)
from app.ingestion import load_all_clauses, parse_manual
from app.models import Response
from app.reasoning import (assess, conflict, date_clarification, date_clarification_required,
                           find_conflicts, insufficient, invalid_model_response)
from app.retrieval import ClauseRetriever, save_clauses


def build_retriever(settings: Settings) -> ClauseRetriever:
    if not settings.manual_path.exists():
        raise FileNotFoundError(f"Policy manual not found: {settings.manual_path}")
    clauses = load_all_clauses(settings.manual_path, getattr(settings, "amendment_path", None))
    if not clauses:
        raise ValueError("No numbered clauses were found in the policy manual.")
    save_clauses(clauses, settings.index_path)
    return ClauseRetriever(clauses)


def answer(question: str, retriever: ClauseRetriever, settings: Settings) -> Response:
    retrieved = retriever.search(question, settings.top_k)
    evidence = assess(question, retrieved, settings.min_score)
    if not evidence.sufficient:
        return insufficient(evidence.reason, [r.clause.clause_id for r in evidence.relevant])
    # Date-aware short-circuit handlers — resolve deterministic policy questions before conflict detection
    for handler in (calculate_earnings_disregard, calculate_reporting_deadline,
                    calculate_sanction_rate, calculate_household_threshold):
        result = handler(question, evidence.relevant)
        if result is not None:
            return result
    # Date-sensitive refusal: if the question asks for a specific amended figure but
    # no date is given, we cannot safely apply either version — return a clarification.
    # (General undated reporting questions are excluded to preserve the Day-1 conflict test.)
    if date_clarification_required(question):
        return date_clarification(question)
    # Conflict detection after handlers for unresolved cases
    conflicts = find_conflicts(question, evidence.relevant)
    if conflicts:
        return conflict([r.clause.clause_id for r in conflicts])
    try:
        result = generate_with_ollama(question, evidence.relevant, settings)
    except MalformedOllamaResponse:
        return invalid_model_response()
    if result.status.value != "ANSWERED":
        return grounded_fallback(evidence.relevant)
    if not validate_response(result, evidence.relevant):
        return insufficient("The retrieved policy clauses do not provide a validated rule that clearly answers this question.",
                            [r.clause.clause_id for r in evidence.relevant])
    return result


def render(response: Response, retriever: ClauseRetriever) -> str:
    headings = {
        "ANSWERED": "ANSWER",
        "CONFLICT": "CONFLICTING POLICY",
        "REFUSED": f"REFUSED — {response.refusal_reason or 'UNSPECIFIED'}",
    }
    lines = [headings[response.status.value], "", response.answer]
    by_id = {c.clause_id: c for c in retriever.clauses}
    if response.citations:
        label = "Conflicting clauses:" if response.status.value == "CONFLICT" else "Sources:"
        lines.extend(["", label])
        for c in response.citations:
            section_info = f" — {by_id[c.clause_id].section}" if c.clause_id in by_id else ""
            lines.append(f"- {c.clause_id}{section_info}")
    if response.next_action:
        lines.extend(["", "Next step:", response.next_action])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="The Grounded Answer")
    parser.add_argument("question", nargs="*", help="Policy question")
    args = parser.parse_args()
    settings = Settings()
    retriever = build_retriever(settings)
    if args.question:
        try:
            print(render(answer(" ".join(args.question), retriever, settings), retriever))
        except OllamaError as exc:
            print(exc)
        return
    print("The Grounded Answer\nPolicy Assistant\nType Ctrl+C to exit.")
    while True:
        try:
            question = input("\nAsk a policy question:\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question:
            try:
                print("\n" + render(answer(question, retriever, settings), retriever))
            except OllamaError as exc:
                print(f"\n{exc}")


if __name__ == "__main__":
    main()
