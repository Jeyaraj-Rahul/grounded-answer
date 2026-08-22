"""Local vectorisation. No remote model or API is required for safe retrieval."""
from __future__ import annotations

import re

from sklearn.feature_extraction.text import TfidfVectorizer


class Embedder:
    """A lightweight lexical embedding fallback with deterministic, reproducible output.

    Policy questions often turn on exact terms, amounts, and modality. TF-IDF is
    intentionally used here instead of a network-downloaded model so the clean
    Docker build remains reliable. The component can be swapped for a sentence
    transformer without changing retrieval or reasoning interfaces.
    """
    def __init__(self) -> None:
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2), stop_words="english", sublinear_tf=True,
            preprocessor=_normalise,
        )

    def fit_transform(self, texts: list[str]):
        return self.vectorizer.fit_transform(texts)

    def transform(self, texts: list[str]):
        return self.vectorizer.transform(texts)


def _normalise(text: str) -> str:
    """Light normalization lets a query for 'resource' match 'resources'."""
    text = text.lower().replace("resources", "resource")
    return re.sub(r"\b([a-z]{4,})s\b", r"\1", text)
