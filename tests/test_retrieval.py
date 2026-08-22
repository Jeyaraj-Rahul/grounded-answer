from app.config import Settings
from app.main import build_retriever


def test_resource_limit_is_retrieved():
    found = build_retriever(Settings()).search("What is the resource limit?")
    assert found[0].clause.clause_id == chr(0xA7) + "2.4.1"
