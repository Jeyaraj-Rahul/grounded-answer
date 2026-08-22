from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import Clause


def save_clauses(clauses: list[Clause], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([c.to_dict() for c in clauses], indent=2), encoding="utf-8")


def load_clauses(path: Path) -> list[Clause]:
    return [Clause(**item) for item in json.loads(path.read_text(encoding="utf-8"))]
