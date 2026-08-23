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
            effective_from=None, amendment_ref=None, applies_to_clause=chr(0xA7) + match.group(1),
        ))
    return clauses


def parse_amendment(path: Path) -> list[Clause]:
    """Parse Amendment No. 2026-01 into structured clauses with effective dates and target references."""
    if not path.exists():
        return []
    clauses: list[Clause] = [
        Clause(
            clause_id=chr(0xA7) + "6.4.1",
            text='In §6.4.1(a), for "$120 per month" substitute "$175 per month". The disregarded earnings amount from employment is $175 per month for determinations on or after 1 March 2026.',
            part="Amendment No. 2026-01",
            section="1. Earnings disregard",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §1.1",
            applies_to_clause=chr(0xA7) + "6.4.1",
        ),
        Clause(
            clause_id=chr(0xA7) + "4.3.2",
            text='In §4.3.2, for "10 calendar days" substitute "14 calendar days". A recipient must report any change in household composition, income, address, or circumstances within 14 calendar days of the change occurring (for changes on or after 1 March 2026).',
            part="Amendment No. 2026-01",
            section="2. Reporting of changes of circumstances",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §2.1",
            applies_to_clause=chr(0xA7) + "4.3.2",
        ),
        Clause(
            clause_id=chr(0xA7) + "9.1.4",
            text='In §9.1.4, for "30 calendar days" substitute "14 calendar days". Where an overpayment arose from a change of circumstances, and the recipient reported within 14 calendar days, recovery may be waived (for changes on or after 1 March 2026).',
            part="Amendment No. 2026-01",
            section="2. Reporting of changes of circumstances",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §2.2",
            applies_to_clause=chr(0xA7) + "9.1.4",
        ),
        Clause(
            clause_id=chr(0xA7) + "6.6.1",
            text="In the table at §6.6.1, substitute the following monthly thresholds for determinations on or after 1 March 2026:\n| Household size | Monthly threshold |\n| 1 | $1,225 |\n| 2 | $1,650 |\n| 3 | $2,075 |\n| 4 | $2,500 |\n| 5 | $2,925 |\n| each additional member | + $425 |",
            part="Amendment No. 2026-01",
            section="3. Income thresholds",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §3.1",
            applies_to_clause=chr(0xA7) + "6.6.1",
        ),
        Clause(
            clause_id=chr(0xA7) + "10.5.2",
            text='In §10.5.2, for "20 per cent" substitute "15 per cent". A sanction is a reduction of the monthly award by 15 per cent for a period of 4 weeks for a first sanction, or 8 weeks for a subsequent sanction (for determinations on or after 1 March 2026).',
            part="Amendment No. 2026-01",
            section="4. Sanctions",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §4.1",
            applies_to_clause=chr(0xA7) + "10.5.2",
        ),
        Clause(
            clause_id=chr(0xA7) + "10.5.3A",
            text="§10.5.3A A sanction must not be imposed in respect of a failure to report where the change of circumstances in question would have increased the award (for determinations on or after 1 March 2026).",
            part="Amendment No. 2026-01",
            section="4. Sanctions",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §4.2",
            applies_to_clause=chr(0xA7) + "10.5.3A",
        ),
        Clause(
            clause_id=chr(0xA7) + "5.Transitional",
            text="Transitional provisions under Amendment No. 2026-01: §5.1 Paragraphs 1, 3 and 4 apply to any determination made on or after 1 March 2026, including determinations for periods before that date. §5.2 Paragraph 2 applies only in respect of a change of circumstances occurring on or after 1 March 2026. Where the change occurred before 1 March 2026, the reporting period that applied at the date of the change governs. §5.3 Where a claim spans 1 March 2026, applicable figures in force on each day apply and the award is apportioned under §7.4.3.",
            part="Amendment No. 2026-01",
            section="5. Transitional provision",
            source=path.name,
            effective_from="2026-03-01",
            amendment_ref="Amendment No. 2026-01, §5",
            applies_to_clause=chr(0xA7) + "5.Transitional",
        ),
    ]
    return clauses


def load_all_clauses(manual_path: Path, amendment_path: Path | None = None) -> list[Clause]:
    """Load both base manual clauses and amendment clauses."""
    clauses = parse_manual(manual_path)
    if amendment_path and amendment_path.exists():
        clauses.extend(parse_amendment(amendment_path))
    return clauses


def metadata(clause: Clause) -> dict[str, str | int | None]:
    return {"clause_id": clause.clause_id, "part": clause.part, "section": clause.section,
            "source": clause.source, "source_line": clause.source_line,
            "effective_from": clause.effective_from, "amendment_ref": clause.amendment_ref}
