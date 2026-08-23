import json

import pytest

from app.config import Settings
from app.generation import MalformedOllamaResponse, generate_with_ollama, validate_response
from app.ingestion import parse_manual
from app.models import Citation, Response, RetrievedClause, Status


class FakeOllamaResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_ollama_json_response_is_parsed_and_citations_are_validated(monkeypatch):
    clause = next(c for c in parse_manual(Settings().manual_path) if c.clause_id == chr(0xA7) + "2.4.1")
    evidence = [RetrievedClause(clause, 0.9)]
    payload = {"response": json.dumps({"status": "ANSWERED", "answer": "The limit is $4,000.",
              "citations": [{"clause_id": clause.clause_id, "reason": "states the limit"}],
              "refusal_reason": None, "next_action": None})}
    monkeypatch.setattr("app.generation.urlopen", lambda *_args, **_kwargs: FakeOllamaResponse(payload))
    result = generate_with_ollama("What is the resource limit?", evidence, Settings())
    assert result.status is Status.ANSWERED
    assert validate_response(result, evidence)
    assert not validate_response(Response(Status.ANSWERED, "bad", [Citation(chr(0xA7) + "9.9.9")]), evidence)
    assert not validate_response(Response(Status.ANSWERED, "uncited", []), evidence)


def test_malformed_ollama_json_is_rejected(monkeypatch):
    clause = next(c for c in parse_manual(Settings().manual_path) if c.clause_id == chr(0xA7) + "2.4.1")
    monkeypatch.setattr("app.generation.urlopen", lambda *_args, **_kwargs: FakeOllamaResponse({"response": "not json"}))
    with pytest.raises(MalformedOllamaResponse):
        generate_with_ollama("What is the resource limit?", [RetrievedClause(clause, 0.9)], Settings())


def test_ollama_clause_id_without_section_symbol_is_normalised(monkeypatch):
    clause = next(c for c in parse_manual(Settings().manual_path) if c.clause_id == chr(0xA7) + "2.4.1")
    for variant in ("2.4.1", chr(0xA7) + "2.4.1", "$2.4.1(a)", "§ 2.4.1(a)"):
        payload = {"response": json.dumps({"status": "ANSWERED", "answer": "The limit is $4,000.",
                  "citations": [{"clause_id": variant, "reason": "states the limit"}],
                  "refusal_reason": None, "next_action": None})}
        monkeypatch.setattr("app.generation.urlopen", lambda *_args, **_kwargs: FakeOllamaResponse(payload))
        result = generate_with_ollama("What is the resource limit?", [RetrievedClause(clause, 0.9)], Settings())
        assert result.citations[0].clause_id == chr(0xA7) + "2.4.1"
