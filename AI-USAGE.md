# AI Usage Declaration

This document details the AI tools utilized throughout the development of **The Grounded Answer**, their specific roles, human review procedures, and integrity constraints.

---

## 1. AI Tools Utilized

- **Antigravity (AI Coding Assistant)**: Used as the primary pair-programming and developer tool for code scaffolding, logic implementation, test authoring, debugging, and documentation maintenance.
- **Ollama (`llama3.2`)**: Integrated into the runtime application pipeline as a local, offline LLM for structured policy explanation generation and JSON schema output formatting.

---

## 2. Scope of AI Assistance

AI tools were employed in the following specific areas:

1. **Code Generation & Scaffolding**:
   - Initial module architecture (`app/ingestion.py`, `app/retrieval.py`, `app/reasoning.py`, `app/generation.py`, `app/main.py`).
   - Implementation of TF-IDF indexing, cosine search ranking, and structured response schemas.
   - Streamlit interface (`ui/streamlit_app.py`) for caseworker interaction.

2. **Temporal & Policy Reasoning Implementation**:
   - Extraction of date signals from natural language queries (`DateContext`).
   - Implementation of Amendment No. 2026-01 transitional rules (§5.1 determination dates, §5.2 change dates, and §5.3 spanning claim apportionments).
   - Deterministic handlers for household income threshold calculation, earnings disregard, and sanction exceptions.

3. **Testing & Quality Assurance**:
   - Scaffolding of unit and regression tests across `tests/` (`test_parser.py`, `test_retrieval.py`, `test_refusal.py`, `test_generation.py`, `test_day2_amendment.py`).
   - Creation of the Day 1 and Day 2 benchmark evaluation suites (`evaluation/evaluate.py` and `evaluation/evaluate_day2.py`).

4. **Debugging & Resolution**:
   - Identifying and resolving module discovery issues during pytest collection.
   - Diagnosing and refining date-clarification boundaries to eliminate regressions on Day 1 general policy queries.
   - Resolving UTF-8 BOM encoding compatibility in evaluation scripts.

5. **Documentation**:
   - Structuring `README.md`, `DECISIONS.md`, and technical architectural diagrams.

---

## 3. Human Review and Validation

All code, tests, and configuration generated with AI assistance were subjected to developer oversight:
- Every logic change was verified through targeted unit test runs in `pytest`.
- Retrieval thresholds and contradiction heuristics were reviewed against the actual manual text.
- Fallback mechanisms were validated to ensure zero hallucinations when Ollama is unavailable.

---

## 4. Policy Source Integrity

- **Strict Source Treatment**: The policy documents (`Data/policy-manual.md` and `Data/Amendment No. 2026-01.md`) were treated as immutable, authoritative ground truth.
- **No Policy Fabrication**: No policy rules, numerical values, deadlines, or statutory citations were invented, rewritten, or altered by AI.
- **Citation Traceability**: All answered questions are strictly linked to verbatim section and clause identifiers present in the source files.
