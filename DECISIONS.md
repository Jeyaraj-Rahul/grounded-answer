# Architectural & Engineering Decisions

This document explains the main technical decisions made while building **The Grounded Answer**.

## Development Flow

```text
Day 1
Clause Indexing
      ↓
TF-IDF Retrieval
      ↓
Evidence & Conflict Checks
      ↓
Grounded Answer / Refusal

Day 2
Amendment Ingestion
      ↓
Date-Aware Rules
      ↓
Spanning Claims
      ↓
Preserve Day 1 Behaviour
```

---

## Day 1 — Core System

### 1. Clause-Based Indexing

**Decision:** Use policy clauses (`§X.Y.Z`) as the main retrieval unit.

**Why:** This keeps related rules, conditions, tables, and citations together.

---

### 2. TF-IDF Retrieval

**Decision:** Use TF-IDF with cosine similarity instead of large embedding models.

**Why:** It is fast, local, deterministic, and works well with policy terms, numbers, and section references.

---

### 3. Evidence Validation

**Decision:** Check relevance, keyword overlap, and important information such as amounts and deadlines before generating an answer.

**Why:** Prevents the system from answering questions that are not supported by the policy.

---

### 4. Conflict Detection

**Decision:** Detect conflicting policy rules and return `CONFLICT` instead of choosing one randomly.

**Example:** The manual contains both a 10-day and a 30-day reporting deadline.

**Why:** Policy conflicts should be flagged instead of guessed.

---

### 5. Grounded LLM Answers

**Decision:** Use Ollama (`llama3.2`) to generate answers from retrieved evidence.

If the LLM fails or produces an invalid citation, the system falls back to the original policy text.

**Why:** Keeps the system reliable and grounded.

---

## Day 2 — Amendment Support

### 6. Amendment Ingestion

**Decision:** Store `Amendment No. 2026-01` separately while keeping the original policy.

**Why:** Both old and amended rules may be needed.

---

### 7. Date-Aware Reasoning

**Decision:** Extract important dates from user questions.

The system considers:

* Determination date
* Change date
* Claim period
* Pre/post-amendment context

**Why:** Different rules apply depending on the date.

---

### 8. Transitional Rules

**Decision:**

* Income and thresholds → use the **determination date**
* Reporting deadlines → use the **date the change happened**

**Why:** The amendment defines different date rules for different situations.

---

### 9. Claims Crossing the Amendment Date

**Decision:** If a claim crosses **1 March 2026**, apply both the old and new rules where required.

**Why:** The amendment requires the claim to be divided across the amendment date.

---

### 10. Deterministic Calculations

**Decision:** Calculate values such as income thresholds, reporting deadlines, and sanction rates using Python instead of relying on the LLM.

**Why:** This avoids calculation and date-arithmetic errors.

---

### 11. Preserve Day 1 Behaviour

**Decision:** Keep the original conflict handling and general-question behaviour while adding the new amendment features.

**Why:** This ensures the Day 2 changes do not break the working Day 1 system.

---

## Key Design Principle

> **When the policy is clear, answer with evidence. When the policy conflicts or evidence is insufficient, do not guess.**
