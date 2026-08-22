from app.config import Settings
from app.main import answer, build_retriever


def test_conflicting_reporting_periods_are_not_resolved():
    result = answer("How long do I have to report a change of circumstances?", build_retriever(Settings()), Settings())
    assert result.status.value == "CONFLICT"
    assert {c.clause_id for c in result.citations} >= {chr(0xA7) + "4.3.2", chr(0xA7) + "9.1.4"}


def test_uncovered_subject_is_refused():
    result = answer("What is the rule for caring for a pet?", build_retriever(Settings()), Settings())
    assert result.status.value == "REFUSED"
