from app.models.schemas import Citation, Response, Status


def insufficient(reason: str, clause_ids: list[str]) -> Response:
    return Response(Status.REFUSED,
        "The policy manual does not clearly settle this question from the retrieved evidence.",
        [Citation(x, "related evidence reviewed") for x in clause_ids],
        "INSUFFICIENT_EVIDENCE", "Refer the matter to a supervisor.")


def conflict(clause_ids: list[str]) -> Response:
    return Response(Status.CONFLICT,
        "The manual contains conflicting provisions relevant to this question, so it does not provide a sufficiently unambiguous answer.",
        [Citation(x, "conflicting provision") for x in clause_ids],
        "CONFLICTING_POLICY", "Refer the matter to a supervisor.")
