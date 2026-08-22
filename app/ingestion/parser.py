"""Markdown parser which preserves each numbered policy clause verbatim."""
from __future__ import annotations

import re
from pathlib import Path

from app.models.schemas import Clause

PART_RE = re.compile(r"^# (Part \d+[^\n]*)$", re.M)
SECTION_RE = re.compile(r"^## (\d+\.\d+[^\n]*)$", re.M)
CLAUSE_RE = re.compile(r"^\*\*(\d+\.\d+\.\d+)\*\*\s*(.*)$", re.M)


def parse_manual(path: Path) -> list[Clause]:
    """Return clause-level documents; continuations such as lists stay with a clause."""
    text = path.read_text(encoding="utf-8")
    matches = list(CLAUSE_RE.finditer(text))
    clauses: list[Clause] = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = (match.group(2) + text[match.end():end]).strip()
        # A following section/part heading is document structure, not clause text.
        body = re.split(r"^#{1,2}\s+", body, maxsplit=1, flags=re.M)[0].strip()
        prefix = text[:match.start()]
        parts = PART_RE.findall(prefix)
        sections = SECTION_RE.findall(prefix)
        clause_id = chr(0xA7) + match.group(1)
        clauses.append(Clause(
            clause_id=clause_id, text=body, part=parts[-1] if parts else "",
            section=sections[-1] if sections else "", source=path.name,
            source_line=text.count("\n", 0, match.start()) + 1,
        ))
    return clauses
