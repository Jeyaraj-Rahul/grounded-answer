# AI Usage Declaration

This document explains how AI tools were used during the development of **The Grounded Answer**.

## 1. AI Tools Used

* **Antigravity**: Used as a coding assistant for suggestions, debugging help, code review, and documentation support.
* **Ollama (`llama3.2`)**: Used by the application to generate grounded policy responses from retrieved evidence.

---

## 2. How AI Was Used

AI was mainly used as a **development assistant**, not as an autonomous developer.

AI assistance included:

* Suggesting implementation approaches and code improvements.
* Helping debug errors and identify possible issues.
* Explaining unfamiliar code and technical concepts.
* Helping write and improve tests.
* Assisting with README and technical documentation.
* Reviewing parts of the retrieval, reasoning, and generation pipeline.

The overall project design, policy interpretation, feature requirements, and final implementation decisions were reviewed and controlled by the developer.

---

## 3. Human Review

AI-generated suggestions were reviewed before being used in the project.

The developer:

* Tested implemented changes.
* Checked results against the policy documents.
* Reviewed retrieval and conflict-detection behaviour.
* Verified amendment and date-related rules.
* Decided which suggested changes should be accepted or rejected.

AI suggestions were therefore treated as **assistance and recommendations**, rather than automatically accepted output.

---

## 4. Policy Source Integrity

The following documents were treated as the authoritative sources:

```text
Data/policy-manual.md
Data/Amendment No. 2026-01.md
```

The AI was not used to invent policy rules, deadlines, amounts, or citations.

Policy answers are based on the provided policy documents and their clause references.

The main principle of the system is:

> **If the policy evidence is insufficient or conflicting, the system should not guess.**
