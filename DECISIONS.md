# Architectural & Engineering Decisions

This document records the chronological design decisions, rationale, and engineering trade-offs made during the development of **The Grounded Answer**.

---

## Chronological Decision History

```
[Day 1] ───► Clause Indexing ───► TF-IDF Retrieval ───► Evidence & Conflict Gates ───► Grounded Fallback
                                                                                            │
[Day 2] ◄─── Preservation ◄─── Spanning Claims ◄─── Date-Aware Handlers ◄─── Amendment Ingestion
```

---

## Day 1: Core Grounded Architecture

### 1. Numbered Clause as the Fundamental Indexing Unit
- **Decision**: Index policy content strictly by numbered clause (`§X.Y.Z`), keeping sub-clauses, tables, and list continuations together.
- **Why**: Arbitrary token chunking (e.g. 500-token windows) splits policy rules across paragraphs, severing sub-conditions from their parent clauses and losing exact citation traceability.
- **Trade-off**: Clause units vary in length, but preserve complete legal meaning and enable 100% accurate citation attribution.

### 2. Lexical TF-IDF Vector Retrieval over Heavy Embedding Models
- **Decision**: Implement a local TF-IDF vectorizer with cosine similarity (`scikit-learn`) instead of downloading dense embedding models (e.g. `sentence-transformers` or `FAISS`).
- **Why**: Policy manuals depend heavily on exact terminology, legal modality ("must" vs. "may"), section cross-references, and numeric amounts. TF-IDF is deterministic, fast, offline, and eliminates large model download dependencies.
- **Trade-off**: Purely semantic paraphrases without keyword overlap may receive lower similarity scores; compensated by keyword-overlap validation and isolated `Embedder`/`ClauseRetriever` abstraction.

### 3. Layered Evidence Validation & Relevance Gating
- **Decision**: Apply a relevance gate (`MIN_RELEVANCE_SCORE = 0.09`), keyword overlap verification, and information-type pattern matching (monetary, percentage, deadline) before generation.
- **Why**: Prevents hallucinated answers on off-policy questions (e.g. pet policies) where general similarity might return loose topical matches.
- **Trade-off**: Strict thresholds may refuse borderline questions where the user phrasing is vague; conservative refusal protects caseworkers from incorrect policy guidance.

### 4. Rule-Based Conflict & Contradiction Detection
- **Decision**: Detect competing mandatory rules (such as differing deadlines or amounts for the same circumstance) and return `Status.CONFLICT` instead of letting an LLM arbitrarily select one.
- **Why**: The base policy manual contained real contradictions (e.g. 10-day reporting under `§4.3.2` vs. 30-day reporting under `§9.1.4`). An automated system should flag policy ambiguity to supervisors rather than hallucinating an arbitrary reconciliation.
- **Trade-off**: Requires structured heuristics on numeric obligations; complex semantic contradictions without numeric values still rely on LLM reasoning.

### 5. Structured LLM Generation with Grounded Verbatim Fallback
- **Decision**: Query local Ollama (`llama3.2`) with a rigid JSON Schema (`RESPONSE_SCHEMA`) and strict prompt instructions. If Ollama fails, times out, or hallucinates an unretrieved citation, fall back immediately to verbatim extraction (`grounded_fallback`).
- **Why**: Guarantees system resilience even in air-gapped or low-compute environments without sacrificing citation grounding.
- **Trade-off**: Fallback outputs verbatim clause excerpts rather than synthesized conversational explanations, prioritizing safety over fluidity.

---

## Day 2: Amendment No. 2026-01 & Date-Aware Reasoning

### 6. Structured Amendment Ingestion with Effective Dates
- **Decision**: Ingest `Amendment No. 2026-01.md` separately from the base manual, tagging amended clauses with `effective_from="2026-03-01"`, `amendment_ref`, and `applies_to_clause`.
- **Why**: Enables dual-version storage where both historical and amended rules coexist in the index for historical determinations and spanning claims.
- **Trade-off**: Requires dedicated parsing for amendment structures while preserving base clause IDs.

### 7. Explicit Date-Context Extraction (`DateContext`)
- **Decision**: Extract date signals using structured regex matching across four distinct temporal concepts: determination date, change date, claim period (start/end), and explicit pre/post/spanning indicators.
- **Why**: Amendment No. 2026-01 governs rules by different dates depending on the topic (§5.1 determination date vs. §5.2 change date).
- **Trade-off**: Relies on date patterns in the query; compensated by date-clarification prompts when required dates are missing.

### 8. Topic-Specific Transitional Rule Application (§5.1 vs. §5.2)
- **Decision**: 
  - For earnings disregard, income thresholds, and sanction rates, evaluate based on the **determination date** (§5.1).
  - For change-of-circumstances reporting deadlines, evaluate strictly based on the **date the change occurred** (§5.2).
- **Why**: Directly reflects statutory intent where reporting deadlines depend on when an event happened, but benefit recalculations depend on the adjudication date.
- **Trade-off**: Two queries regarding the same calendar date may evaluate under different rules if one asks about an event and another about a determination.

### 9. Spanning Claim Apportionment (§5.3 & §7.4.3)
- **Decision**: When a claim period crosses 1 March 2026, include both pre- and post-amendment figures, cite `§5.Transitional`, and include `§7.4.3` (daily pro-rata apportionment).
- **Why**: Amendment §5.3 explicitly requires daily apportionment across the amendment boundary.
- **Trade-off**: Output provides two sets of figures and apportionment instructions rather than a single static value.

### 10. Deterministic Short-Circuit Calculation Handlers
- **Decision**: Implement deterministic calculation handlers for earnings disregard, reporting deadlines, sanction rates, and household thresholds in Python before invoking the LLM.
- **Why**: Numerical calculations (such as cumulative household income tiers and exact date arithmetic) are prone to LLM arithmetic errors. Computing them deterministically guarantees 100% accuracy and sub-millisecond execution.
- **Trade-off**: Requires dedicated handler logic for calculated figures; non-calculable policy questions remain delegated to the LLM.

### 11. Preserving Day 1 Baseline Conflict & General Queries
- **Decision**: 
  - Ensure undated reporting questions continue to return `Status.CONFLICT` (`§4.3.2` vs. `§9.1.4`) rather than prematurely selecting an amended rule.
  - Allow general undated policy queries (e.g. "How much employment income is disregarded?") to answer with the standard rule under `§6.4.1` rather than blocking on date clarification.
  - Require `DATE_REQUIRED` only when the user explicitly asks to disambiguate between historical and amended values without a determination date.
- **Why**: Maintains backward compatibility with the Day 1 benchmark suite while supporting all Day 2 temporal capabilities.
- **Trade-off**: Requires distinguishing general policy inquiries from explicit version-selection queries.
