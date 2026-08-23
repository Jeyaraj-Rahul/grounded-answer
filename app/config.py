from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    manual_path: Path = ROOT / "Data" / "policy-manual.md"
    amendment_path: Path = ROOT / "Data" / "Amendment No. 2026-01.md"
    index_path: Path = ROOT / "vectorstore" / "clauses.json"
    top_k: int = int(os.getenv("TOP_K", "8"))
    min_score: float = float(os.getenv("MIN_RELEVANCE_SCORE", "0.09"))
    ollama_host: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    ollama_timeout_seconds: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
