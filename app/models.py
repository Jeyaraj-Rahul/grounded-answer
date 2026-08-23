from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    ANSWERED = "ANSWERED"
    REFUSED = "REFUSED"
    CONFLICT = "CONFLICT"


@dataclass
class Clause:
    clause_id: str
    text: str
    part: str
    section: str
    source: str = "policy-manual.md"
    source_line: int = 0
    effective_from: str | None = None
    amendment_ref: str | None = None
    applies_to_clause: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RetrievedClause:
    clause: Clause
    score: float


@dataclass
class Citation:
    clause_id: str
    reason: str = ""


@dataclass
class Response:
    status: Status
    answer: str
    citations: list[Citation] = field(default_factory=list)
    refusal_reason: str | None = None
    next_action: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status.value, "answer": self.answer,
                "citations": [asdict(c) for c in self.citations],
                "refusal_reason": self.refusal_reason, "next_action": self.next_action}
