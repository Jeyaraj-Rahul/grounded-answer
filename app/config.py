from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    manual_path: Path = ROOT / "Data" / "policy-manual.md"
    index_path: Path = ROOT / "vectorstore" / "clauses.json"
    top_k: int = int(os.getenv("TOP_K", "8"))
    min_score: float = float(os.getenv("MIN_RELEVANCE_SCORE", "0.09"))
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    use_llm: bool = os.getenv("USE_LLM", "false").lower() == "true"
