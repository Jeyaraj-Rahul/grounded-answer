from app.config import Settings
from app.generation import MalformedOllamaResponse
from app.ingestion import parse_manual
from app.main import answer, build_retriever, render
from app.models import Citation, Response, RetrievedClause, Status
from app.reasoning import assess, find_conflicts


def test_conflicting_reporting_periods_are_not_resolved():
    retriever = build_retriever(Settings())
    result = answer("How long do I have to report a change of circumstances?", retriever, Settings())
    assert result.status.value == "CONFLICT"
    assert {c.clause_id for c in result.citations} >= {chr(0xA7) + "4.3.2", chr(0xA7) + "9.1.4"}
    assert "CONFLICTING POLICY" in render(result, retriever)
    assert "Conflicting clauses:" in render(result, retriever)


def test_uncovered_subject_is_refused():
    retriever = build_retriever(Settings())
    result = answer("What is the rule for caring for a pet?", retriever, Settings())
    assert result.status.value == "REFUSED"
    assert "REFUSED — INSUFFICIENT_EVIDENCE" in render(result, retriever)
    assert "Next step:" in render(result, retriever)


def test_vehicle_quantity_rule_cannot_answer_a_vehicle_value_question():
    retriever = build_retriever(Settings())
    result = answer("What is the maximum value of a vehicle a household can own while still qualifying?", retriever, Settings())
    assert result.status is Status.REFUSED
    assert result.refusal_reason == "INSUFFICIENT_EVIDENCE"


def test_reporting_deadline_wording_still_surfaces_the_conflict():
    result = answer("How many days does a recipient have to report a change of circumstances?", build_retriever(Settings()), Settings())
    assert result.status is Status.CONFLICT
    assert {c.clause_id for c in result.citations} >= {chr(0xA7) + "4.3.2", chr(0xA7) + "9.1.4"}


def test_review_request_and_panel_deadline_are_not_cross_section_conflicts():
    clauses = parse_manual(Settings().manual_path)
    selected = [RetrievedClause(next(c for c in clauses if c.clause_id == chr(0xA7) + clause_id), 0.9)
                for clause_id in ("11.1.2", "8.2.3", "12.3.2", "12.3.3")]
    assert find_conflicts("How long do I have to request a review?", selected) == []
    assert find_conflicts("What is the deadline for the Panel to issue reasons?", selected) == []


def test_valid_income_and_determination_questions_pass_type_check():
    retriever = build_retriever(Settings())
    for question in ("How much employment income is disregarded?", "When must the Department determine an application?"):
        evidence = assess(question, retriever.search(question), Settings().min_score)
        assert evidence.sufficient, evidence.reason


def test_resource_limit_and_resource_exclusions_are_complementary():
    clauses = parse_manual(Settings().manual_path)
    relevant = [RetrievedClause(next(c for c in clauses if c.clause_id == chr(0xA7) + clause_id), 0.9)
                for clause_id in ("2.4.1", "2.4.2")]
    assert find_conflicts("What is the resource limit?", relevant) == []


def test_scoped_medical_absence_extension_is_not_a_conflict():
    clauses = parse_manual(Settings().manual_path)
    relevant = [RetrievedClause(next(c for c in clauses if c.clause_id == chr(0xA7) + clause_id), 0.9)
                for clause_id in ("3.2.1", "3.2.2")]
    assert find_conflicts("How long may a recipient be away for medical treatment?", relevant) == []


def test_resource_limit_reaches_generation_as_a_consistent_answer(monkeypatch):
    clause_id = chr(0xA7) + "2.4.1"
    monkeypatch.setattr("app.main.generate_with_ollama", lambda *_args: Response(
        Status.ANSWERED, "The limit is $4,000.", [Citation(clause_id, "states the resource limit")]))
    retriever = build_retriever(Settings())
    result = answer("What is the resource limit?", retriever, Settings())
    assert result.status is Status.ANSWERED
    assert [citation.clause_id for citation in result.citations] == [clause_id]
    output = render(result, retriever)
    assert output.startswith("ANSWER\n")
    assert "- " + clause_id + " — 2.4 Resources" in output


def test_unjustified_ollama_refusal_falls_back_to_valid_evidence(monkeypatch):
    monkeypatch.setattr("app.main.generate_with_ollama", lambda *_args: Response(
        Status.REFUSED, "I cannot answer.", [], "INSUFFICIENT_EVIDENCE", "Refer to a supervisor."))
    result = answer("What is the resource limit?", build_retriever(Settings()), Settings())
    assert result.status is Status.ANSWERED
    assert result.citations[0].clause_id == chr(0xA7) + "2.4.1"


def test_malformed_ollama_response_becomes_a_safe_refusal(monkeypatch):
    def malformed(*_args):
        raise MalformedOllamaResponse("bad JSON")

    monkeypatch.setattr("app.main.generate_with_ollama", malformed)
    retriever = build_retriever(Settings())
    result = answer("What is the resource limit?", retriever, Settings())
    assert result.status is Status.REFUSED
    assert result.refusal_reason == "INVALID_MODEL_RESPONSE"
    assert "REFUSED — INVALID_MODEL_RESPONSE" in render(result, retriever)


def test_household_threshold_uses_the_cumulative_table_not_a_sum(monkeypatch):
    def unexpected_model_call(*_args):
        raise AssertionError("A directly calculable policy table should not be delegated to the model.")

    monkeypatch.setattr("app.main.generate_with_ollama", unexpected_model_call)
    result = answer("What income threshold applies to a household with 6 members?", build_retriever(Settings()), Settings())
    assert result.status is Status.ANSWERED
    assert "$3,230" in result.answer
    assert result.citations[0].clause_id == chr(0xA7) + "6.6.1"


def test_invalid_model_citation_uses_a_policy_facing_refusal_reason(monkeypatch):
    monkeypatch.setattr("app.main.generate_with_ollama", lambda *_args: Response(
        Status.ANSWERED, "Unsupported answer.", [Citation(chr(0xA7) + "9.9.9", "not retrieved")]))
    result = answer("What is the resource limit?", build_retriever(Settings()), Settings())
    assert result.status is Status.REFUSED
    assert "Generated response failed citation validation" not in result.answer
    assert "retrieved policy clauses" in result.answer
