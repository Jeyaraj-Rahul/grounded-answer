# The Grounded Answer

**The Grounded Answer** is a deterministic, hallucination-resistant policy assistant for the **Calder County Household Support Program Policy Manual** and **Amendment No. 2026-01**.

Designed for caseworkers and program administrators, it answers policy inquiries only when substantiated by clause-level evidence, validates exact citations, flags contradictory policies, handles temporal amendment rules, and refuses ambiguous or out-of-scope questions.

---

## Architecture & Pipeline Flow

The query execution pipeline guarantees strict grounding through layered safety gates:

```text
User Question
  │
  ▼
1. Clause Retrieval (TF-IDF Vector Store, Top-K=8, Cosine Similarity)
  │
  ▼
2. Evidence Assessment & Relevance Filtering (Relevance Gate ≥ 0.09, Keyword Overlap & Type Validation)
  │
  ▼
3. Date Extraction & Temporal Filtering (Determination date, Change date, Spanning claims)
  │
  ▼
4. Deterministic Calculation Handlers (Earnings disregard, Reporting deadlines, Thresholds, Sanctions)
  │
  ▼
5. Date Clarification Check (Refuses with DATE_REQUIRED if explicit version choice lacks date)
  │
  ▼
6. Contradiction & Conflict Detection (Flags competing mandatory rules on same subject)
  │
  ▼
7. Structured LLM Generation (Local Ollama / Llama 3.2 with strict JSON Schema) or Grounded Fallback
  │
  ▼
8. Citation Validation (Validates all citations against retrieved source clauses)
  │
  ▼
Output Formatting (CLI / Streamlit UI)
```

- **Clause Units**: Documents are parsed by numbered policy clauses (`§X.Y.Z`) rather than arbitrary token chunks, preserving section hierarchy, table continuity, and citation provenance.
- **Zero-Hallucination Fallback**: If the local LLM is unreachable or fails schema validation, the pipeline falls back to verbatim grounded clause quotes.

---

## Day 2 Support: Amendment No. 2026-01

The system fully supports **Amendment No. 2026-01** (effective 1 March 2026) and its transitional rules under §5:

1. **Earnings Disregard (§1 / §5.1)**:
   - Determinations before 1 March 2026: **$120/month** (`§6.4.1(a)`).
   - Determinations on or after 1 March 2026: **$175/month** (amended `§6.4.1(a)`).
   - General undated queries provide the standard policy rule grounded in `§6.4.1`.
2. **Reporting Deadlines (§2 / §5.2)**:
   - Change occurred before 1 March 2026: **10 calendar days** (`§4.3.2`).
   - Change occurred on or after 1 March 2026: **14 calendar days** (amended `§4.3.2`).
   - Undated reporting queries preserve the Day 1 baseline conflict (`§4.3.2` 10 days vs. `§9.1.4` 30 days).
3. **Income Thresholds (§3 / §5.1)**:
   - Pre-amendment determinations: base table ($1,180 for 1 member, +$410/additional).
   - Post-amendment determinations: amended table ($1,225 for 1 member, +$425/additional).
4. **Sanction Rates & Exceptions (§4 / §5.1)**:
   - Pre-amendment: **20%** reduction (`§10.5.2`).
   - Post-amendment: **15%** reduction (`§10.5.2`) plus the new exception under **§10.5.3A** (no sanction if failure to report would have increased award).
5. **Spanning Claims (§5.3 & §7.4.3)**:
   - For claim periods crossing 1 March 2026, daily pro-rata apportionment applies across both policy periods, citing both the base rule, `§5.Transitional`, and `§7.4.3`.

---

## Setup & Running Locally

> **Note**: Docker is **NOT** required. The system runs directly on Python 3.11+.

### 1. Prerequisites & Dependencies

Clone the repository and install required Python packages:

```bash
python -m pip install -r requirements.txt
```

**Required packages** (`requirements.txt`):
- `scikit-learn==1.5.2` (TF-IDF vector indexing and similarity search)
- `pytest==8.3.3` (Test suite runner)
- `streamlit==1.41.1` (Interactive Web UI)

### 2. Ollama Setup (Local LLM Generation)

Local generation uses Ollama (`llama3.2`). No external API keys are required:

1. Install and start [Ollama](https://ollama.ai/):
   ```bash
   ollama serve
   ```
2. Pull the configured model:
   ```bash
   ollama pull llama3.2
   ```

*(Optional)*: Copy `.env.example` to `.env` to adjust configuration:
```env
TOP_K=8
MIN_RELEVANCE_SCORE=0.09
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2
OLLAMA_TIMEOUT_SECONDS=120
```

---

## Usage

### Command Line Interface (CLI)

- **One-shot question**:
  ```bash
  python -m app.main "What is the resource limit?"
  ```
- **Dated query (Day 2 Amendment)**:
  ```bash
  python -m app.main "How much employment income is disregarded for a claim determined on 15 March 2026?"
  ```
- **Interactive Shell**:
  ```bash
  python -m app.main
  ```

### Streamlit Web Interface

Launch the interactive web UI:

```bash
streamlit run ui/streamlit_app.py
```

The Streamlit UI displays formatted answers, status badges (`ANSWERED`, `CONFLICTING POLICY`, `REFUSED`), verified source clauses, and next recommended actions for caseworkers.

---

## Testing & Evaluation

### 1. Automated Test Suite (pytest)

Run the full 31-test regression and unit test suite:

```bash
pytest -q
```

Tests cover:
- `test_parser.py`: Clause extraction, hierarchical indexing, and metadata.
- `test_retrieval.py`: TF-IDF cosine ranking and relevance thresholding.
- `test_refusal.py`: Insufficient evidence gates, off-policy refusals, and malformed model fallback.
- `test_generation.py`: Ollama prompt generation, JSON parsing, and grounded citations.
- `test_evaluation.py`: Integrity of benchmark datasets.
- `test_day2_amendment.py`: 12 date-aware amendment scenarios (pre/post amendment, spanning claims, date clarification, conflict preservation).

### 2. Benchmark Evaluation Suites

- **Day 1 Evaluation (10 Core Scenarios)**:
  ```bash
  python evaluation/evaluate.py
  ```
  Evaluates standard benefit rules, edge cases, off-policy refusals, and base manual contradictions.

- **Day 2 Evaluation (12 Amendment Scenarios)**:
  ```bash
  python evaluation/evaluate_day2.py
  ```
  Evaluates pre/post amendment figures, date-dependent reporting deadlines, spanning claim apportionments, sanction exceptions, and version disambiguation.

---

## Examples

| Query | Status | Output / Citation |
| :--- | :--- | :--- |
| `What is the resource limit?` | **ANSWERED** | $4,000 limit (`§2.4.1`) |
| `How long do I have to report a change of circumstances?` | **CONFLICT** | Conflicting 10-day (`§4.3.2`) vs 30-day (`§9.1.4`) rules; directs caseworker to supervisor |
| `My change occurred on 5 March 2026. How long to report?` | **ANSWERED** | 14 calendar days (`§4.3.2`, `§5.Transitional`) |
| `Which earnings disregard applies, $120 or $175?` | **REFUSED** | `DATE_REQUIRED` — requests determination date |
| `What is the policy on pets?` | **REFUSED** | `INSUFFICIENT_EVIDENCE` — off-policy query |
