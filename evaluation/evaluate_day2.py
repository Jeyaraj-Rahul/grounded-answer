from __future__ import annotations
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings
from app.main import answer, build_retriever

def main() -> int:
    root = Path(__file__).resolve().parent
    cases = json.loads((root / "questions_day2.json").read_text(encoding="utf-8-sig"))
    settings = Settings()
    retriever = build_retriever(settings)
    passed = 0
    for case in cases:
        response = answer(case["question"], retriever, settings)
        actual = response.status.value
        cited = {c.clause_id for c in response.citations}
        ok = actual == case["expected_status"] and set(case.get("expected_clauses", [])).issubset(cited)
        print(f"{'PASS' if ok else 'FAIL'}: {case['question']} [{actual}]")
        passed += ok
    print(f"{passed}/{len(cases)} passed")
    return 0 if passed == len(cases) else 1

if __name__ == "__main__":
    raise SystemExit(main())
