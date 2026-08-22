"""Markdown parsing and clause metadata for the policy manual."""
from __future__ import annotations

import re
from pathlib import Path

from app.models import Clause

PART_RE = re.compile(r"^# (Part \d+[^\n]*)$", re.M)
SECTION_RE = re.compile(r"^## (\d+\.\d+[^\n]*)$", re.M)
CLAUSE_RE = re.compile(r"^\*\*(\d+\.\d+\.\d+)\*\*\s*(.*)$", re.M)


def parse_manual(path: Path) -> list[Clause]:
    """Return clause-level documents while preserving list continuations verbatim."""
    text = path.read_text(encoding="utf-8")
    matches = list(CLAUSE_RE.finditer(text))
    clauses: list[Clause] = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = (match.group(2) + text[match.end():end]).strip()
        body = re.split(r"^#{1,2}\s+", body, maxsplit=1, flags=re.M)[0].strip()
        prefix = text[:match.start()]
        parts = PART_RE.findall(prefix)
        sections = SECTION_RE.findall(prefix)
        clauses.append(Clause(
            clause_id=chr(0xA7) + match.group(1), text=body,
            part=parts[-1] if parts else "", section=sections[-1] if sections else "",
            source=path.name, source_line=text.count("\n", 0, match.start()) + 1,
        ))
    return clauses


def metadata(clause: Clause) -> dict[str, str | int]:
    return {"clause_id": clause.clause_id, "part": clause.part, "section": clause.section,
            "source": clause.source, "source_line": clause.source_line}
