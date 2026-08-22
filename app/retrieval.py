"""Local vector retrieval and persistent clause-index helpers."""
from __future__ import annotations

import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models import Clause, RetrievedClause


class Embedder:
    """Deterministic, lightweight lexical vectorizer for policy text."""
    def __init__(self) -> None:
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english",
                                          sublinear_tf=True, preprocessor=_normalise)

    def fit_transform(self, texts: list[str]):
        return self.vectorizer.fit_transform(texts)

    def transform(self, texts: list[str]):
        return self.vectorizer.transform(texts)


def _normalise(text: str) -> str:
    """Normalize the one policy-specific plural needed for resource queries."""
    return text.lower().replace("resources", "resource")


class ClauseRetriever:
    def __init__(self, clauses: list[Clause]) -> None:
        self.clauses = clauses
        self.embedder = Embedder()
        self.matrix = self.embedder.fit_transform([f"{c.part} {c.section} {c.clause_id} {c.text}" for c in clauses])

    def search(self, question: str, top_k: int = 8) -> list[RetrievedClause]:
        q = question.lower()
        scores = cosine_similarity(self.embedder.transform([_expand_question(question)]), self.matrix)[0]
        for i, clause in enumerate(self.clauses):
            text = f"{clause.section} {clause.text}".lower()
            if ("how long" in q or "deadline" in q) and ("days" in text or "weeks" in text):
                scores[i] += 0.08
            if "employment" in q and "income" in q and "disregard" in q and "employment" in text:
                scores[i] += 0.12
            if "resource" in q and "resource" in text and "countable" in text:
                scores[i] += 0.12
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [RetrievedClause(self.clauses[i], float(scores[i])) for i in order]


def _expand_question(question: str) -> str:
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


def save_clauses(clauses: list[Clause], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([c.to_dict() for c in clauses], indent=2), encoding="utf-8")


def load_clauses(path: Path) -> list[Clause]:
    return [Clause(**item) for item in json.loads(path.read_text(encoding="utf-8"))]
