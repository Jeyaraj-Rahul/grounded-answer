from app.config import Settings
from app.ingestion.parser import parse_manual


def test_clause_ids_and_hierarchy_are_preserved():
    clauses = parse_manual(Settings().manual_path)
    item = next(c for c in clauses if c.clause_id == chr(0xA7) + "4.3.2")
    assert "10 calendar days" in item.text
    assert item.part.startswith("Part 4")
    assert item.section.startswith("4.3")
