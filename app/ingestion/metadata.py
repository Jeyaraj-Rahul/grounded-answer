from app.models.schemas import Clause


def metadata(clause: Clause) -> dict[str, str | int]:
    return {"clause_id": clause.clause_id, "part": clause.part,
            "section": clause.section, "source": clause.source,
            "source_line": clause.source_line}
