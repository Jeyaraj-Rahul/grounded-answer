from __future__ import annotations

import argparse
from pathlib import Path

from app.config import Settings
from app.generation.answer_generator import generate_deterministic, validate_response
from app.ingestion.parser import parse_manual
from app.models.schemas import Response
from app.reasoning.contradiction_detector import find_conflicts
from app.reasoning.evidence_checker import assess
from app.reasoning.refusal_logic import conflict, insufficient
from app.retrieval.retriever import ClauseRetriever
from app.retrieval.vector_store import save_clauses


def build_retriever(settings: Settings) -> ClauseRetriever:
    if not settings.manual_path.exists():
        raise FileNotFoundError(f"Policy manual not found: {settings.manual_path}")
    clauses = parse_manual(settings.manual_path)
    if not clauses:
        raise ValueError("No numbered clauses were found in the policy manual.")
    save_clauses(clauses, settings.index_path)
    return ClauseRetriever(clauses)


def answer(question: str, retriever: ClauseRetriever, settings: Settings) -> Response:
    retrieved = retriever.search(question, settings.top_k)
    evidence = assess(question, retrieved, settings.min_score)
    if not evidence.sufficient:
        return insufficient(evidence.reason, [r.clause.clause_id for r in evidence.relevant])
    conflicts = find_conflicts(question, evidence.relevant)
    if conflicts:
        return conflict([r.clause.clause_id for r in conflicts])
    result = generate_deterministic(question, evidence.relevant)
    if not validate_response(result, evidence.relevant):
        return insufficient("Generated response failed citation validation.", [r.clause.clause_id for r in evidence.relevant])
    return result


def render(response: Response, retriever: ClauseRetriever) -> str:
    heading = "Answer" if response.status.value == "ANSWERED" else f"REFUSED — {response.refusal_reason or response.status.value}"
    lines = [heading + ":", response.answer, "", "Sources:"]
    by_id = {c.clause_id: c for c in retriever.clauses}
    lines.extend(f"{c.clause_id} — {by_id[c.clause_id].section} ({c.reason})" for c in response.citations)
    if response.next_action:
        lines.extend(["", "Next step:", response.next_action])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="The Grounded Answer")
    parser.add_argument("question", nargs="*", help="Policy question")
    args = parser.parse_args()
    settings, retriever = Settings(), build_retriever(Settings())
    if args.question:
        print(render(answer(" ".join(args.question), retriever, settings), retriever))
        return
    print("The Grounded Answer\nPolicy Assistant\nType Ctrl+C to exit.")
    while True:
        try:
            question = input("\nAsk a policy question:\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question:
            print("\n" + render(answer(question, retriever, settings), retriever))


if __name__ == "__main__":
    main()
