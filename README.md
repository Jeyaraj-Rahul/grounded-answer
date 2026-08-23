# Calder County Policy Assistant

A grounded, citation-based AI assistant for answering questions about the **Calder County Household Support Program** policy manual.

The system uses **Retrieval-Augmented Generation (RAG)** to retrieve relevant policy clauses and generate answers that are grounded in the provided policy documents.

It also supports **Amendment No. 2026-01**, including date-aware rules and transitional provisions effective from **1 March 2026**.

The assistant is designed to avoid making unsupported assumptions. When the available policy evidence is insufficient or conflicting, the system refuses to provide a definitive answer and indicates the appropriate next step.

---

## Features

* **Retrieval-Augmented Generation (RAG)**
* Clause-level policy retrieval
* Grounded answers based only on retrieved evidence
* Clause-level citations
* Support for the original policy manual and Amendment No. 2026-01
* Date-aware policy reasoning
* Transitional-rule handling
* Conflict detection
* Evidence sufficiency checks
* Safe refusal when evidence is insufficient
* Local LLM inference using Ollama


## Policy Documents

The system uses two policy sources:

```text
Data/
├── policy-manual.md
└── Amendment No. 2026-01.md
```

### Original Policy Manual

Contains the original rules and provisions of the Calder County Household Support Program.

### Amendment No. 2026-01

Contains changes and additional provisions introduced by the 2026 amendment.

The amendment does **not automatically replace the entire original policy**.

The system determines which provision applies by considering:

* The relevant policy clause
* The date mentioned in the question
* The effective date of the amendment
* Transitional provisions
* Potential conflicts between provisions

---

## Requirements

Before running the project, make sure the following are installed:

* Python **3.11+**
* Git
* Ollama

---

## Installation

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

Move into the project directory:

```bash
cd Brite
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Virtual Environment

#### Windows

```bash
.venv\Scripts\activate
```

#### Linux / macOS

```bash
source .venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Ollama Setup

The application uses **Ollama** to run the local language model.

Install Ollama and make sure it is running.

Pull the required model:

```bash
ollama pull llama3.2
```

Verify that the model is available:

```bash
ollama list
```

You should see `llama3.2` in the list of installed models.

---

## Running the Application

Run the application from the project root:

```bash
python -m app.main
```

The application will display something similar to:

```text
The Grounded Answer
Policy Assistant
Type Ctrl+C to exit.

Ask a policy question:
>
```

You can then enter a policy question.

For example:

```text
What is the resource limit for a household?
```

### Passing a Question Directly

You can also provide the question as a command-line argument:

```bash
python -m app.main "What is the resource limit for a household?"
```

---

## How the System Works

The application follows a grounded question-answering pipeline:

```text
                    ┌─────────────────────┐
                    │   Policy Documents  │
                    │                     │
                    │  Policy Manual      │
                    │  Amendment 2026-01  │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │   Clause Ingestion   │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  Clause Retrieval    │
                    │                     │
                    │ Find relevant policy│
                    │ evidence             │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ Evidence & Conflict  │
                    │ Analysis             │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ Date & Amendment     │
                    │ Reasoning             │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │  Grounded Answer     │
                    │                     │
                    │  + Citations        │
                    │  or Refusal         │
                    └─────────────────────┘
```

### Step 1 — Policy Ingestion

The policy documents are parsed into individual policy clauses.

Each clause can be associated with information such as:

* Clause ID
* Policy text
* Source document
* Relevant dates
* Amendment information

### Step 2 — Clause Retrieval

When the user asks a question, the system identifies and retrieves the most relevant policy clauses.

Only relevant policy evidence is passed to the answer-generation stage.

### Step 3 — Evidence and Conflict Analysis

The retrieved clauses are checked to determine whether they provide sufficient evidence to answer the question.

The system also checks for potentially conflicting provisions.

### Step 4 — Date and Amendment Reasoning

If the question involves a date or a rule affected by the amendment, the system considers:

* Effective dates
* Amendment provisions
* Transitional rules
* Whether the original or amended provision applies

### Step 5 — Grounded Answer Generation

The language model generates an answer using the retrieved policy evidence.

The answer should not introduce unsupported policy information.

### Step 6 — Citation or Refusal

The final response either provides a grounded answer with clause citations or refuses to answer when the evidence is inadequate or conflicting.

---

## Response States

The system can produce three main outcomes.

### ANSWERED

Used when sufficient and relevant policy evidence is available.

```text
ANSWERED

[Grounded answer]

Sources:
- Clause ...
- Clause ...
```

### CONFLICT

Used when relevant policy provisions conflict and the system cannot safely determine which provision applies.

The system avoids choosing an answer based on an unsupported assumption.

### REFUSED

Used when the retrieved evidence is insufficient to answer the question reliably.

Instead of guessing, the system indicates that the available policy evidence is not sufficient.

---

## Grounding and Safety

A key design principle of the project is:

> **If the policy evidence does not support an answer, the system should not guess.**

The assistant therefore attempts to ensure that:

1. The answer is based on retrieved policy evidence.
2. Citations refer to available policy clauses.
3. Unsupported claims are avoided.
4. Conflicting provisions are detected.
5. Date-sensitive rules are considered.
6. Questions with insufficient evidence can be refused.

This makes the system more suitable for policy-related question answering where incorrect assumptions could lead to misleading results.

---

## Example Questions

Example policy questions include:

```text
What is the resource limit for a household?
```

```text
Who is eligible for the Household Support Program?
```

```text
What changes were introduced by Amendment No. 2026-01?
```

```text
Which rule applies after 1 March 2026?
```

```text
Does the transitional provision apply to this case?
```

The exact answer depends on the policy evidence retrieved by the system.

---

## Technology Stack

| Component            | Technology                           |
| -------------------- | ------------------------------------ |
| Programming Language | Python                               |
| AI Architecture      | Retrieval-Augmented Generation (RAG) |
| Language Model       | Ollama / Llama 3.2                   |
| Policy Format        | Markdown                             |
| Retrieval            | Policy clause retrieval              |
| Environment          | Python Virtual Environment           |
| Version Control      | Git / GitHub                         |

---

## Design Principles

### Grounded Generation

The LLM is provided with retrieved policy evidence instead of being allowed to answer purely from its general knowledge.

### Evidence First

Relevant policy clauses are retrieved before generating the answer.

### No Unsupported Guessing

If the system cannot establish an answer from the available evidence, it refuses instead of inventing information.

### Amendment Awareness

The system treats the amendment as an additional source of policy rules and considers its effective and transitional provisions.

### Citation Traceability

Answers can be traced back to the policy clauses used as evidence.

---

## Troubleshooting

### Ollama model not found

If you receive an error indicating that the model is unavailable, run:

```bash
ollama pull llama3.2
```

Then verify:

```bash
ollama list
```

### Virtual environment is not activated

On Windows:

```bash
.venv\Scripts\activate
```

On Linux/macOS:

```bash
source .venv/bin/activate
```

### Dependencies are missing

Run:

```bash
pip install -r requirements.txt
```

### Application does not start

Make sure you are running the command from the project root:

```bash
python -m app.main
```

Also verify that the policy files are present inside:

```text
Data/
```

---

## Future Improvements

Possible future improvements include:

* Web-based user interface
* Improved semantic retrieval
* Persistent vector database
* Better citation visualization
* Automated policy conflict detection
* Expanded evaluation dataset
* Retrieval and answer-quality metrics
* Support for additional policy amendments
* API-based deployment
* Authentication and access control

---

