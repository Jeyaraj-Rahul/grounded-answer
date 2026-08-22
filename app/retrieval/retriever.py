from __future__ import annotations

from sklearn.metrics.pairwise import cosine_similarity

from app.models.schemas import Clause, RetrievedClause
from app.retrieval.embeddings import Embedder


class ClauseRetriever:
    def __init__(self, clauses: list[Clause]) -> None:
        self.clauses = clauses
        self.embedder = Embedder()
        # Include hierarchy so questions about a named topic match its clause.
        self.matrix = self.embedder.fit_transform([f"{c.part} {c.section} {c.clause_id} {c.text}" for c in clauses])

    def search(self, question: str, top_k: int = 8) -> list[RetrievedClause]:
        q = question.lower()
        scores = cosine_similarity(self.embedder.transform([_expand_question(question)]), self.matrix)[0]
        # A modest transparent lexical bonus prevents generic deadline clauses from
        # displacing clauses that carry the question's distinctive subject words.
        for i, clause in enumerate(self.clauses):
            text = f"{clause.section} {clause.text}".lower()
            if "how long" in q or "deadline" in q:
                if "days" in text or "weeks" in text:
                    scores[i] += 0.08
            if "employment" in q and "income" in q and "disregard" in q and "employment" in text:
                scores[i] += 0.12
            if "resource" in q and "resource" in text and "countable" in text:
                scores[i] += 0.12
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [RetrievedClause(self.clauses[i], float(scores[i])) for i in order]


def _expand_question(question: str) -> str:
    """Map ordinary question wording to neutral policy vocabulary, not policy rules."""
    q = question.lower()
    additions: list[str] = []
    if "apply" in q or "application" in q:
        additions.extend(["applicant eligibility"])
    if "17" in q or "16" in q or "under 18" in q:
        additions.extend(["aged person minor"])
    if "employment" in q:
        additions.append("earnings")
    if "disregard" in q:
        additions.append("disregards")
    if "how long" in q or "deadline" in q:
        additions.extend(["period days deadline"])
    if "request" in q and "review" in q:
        additions.append("request review")
    return question + " " + " ".join(additions)
