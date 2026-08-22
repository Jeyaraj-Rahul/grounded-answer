import json
from pathlib import Path


def test_exactly_ten_evaluation_cases():
    cases = json.loads((Path(__file__).parents[1] / "evaluation" / "questions.json").read_text())
    assert len(cases) == 10
