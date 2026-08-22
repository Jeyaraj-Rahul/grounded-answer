# The Grounded Answer

A command-line assistant for the Calder County Household Support Program policy manual.
It answers only when clause-level evidence is adequate, prints exact citations, and
refuses ambiguous or unsupported questions.

## Architecture

`question → TF-IDF vector retrieval → evidence validation → contradiction detection → safe explanation → citation validation → CLI`

The manual is parsed by numbered clause, not arbitrary-size chunks. The vector layer and
answer layer are separate, so either can be replaced independently.

## Run with Docker

The only requirement is Docker Desktop. From this directory:

```bash
docker compose up --build
```

For a one-shot question:

```bash
docker compose run --rm grounded-answer python -m app.main "What is the resource limit?"
```

## Local run and checks

```bash
python -m pip install -r requirements.txt
python -m app.main "How long do I have to report a change of circumstances?"
python evaluation/evaluate.py
pytest -q
```

## Configuration

Copy `.env.example` to `.env` if you want to record local settings. `TOP_K` defaults to
8; `MIN_RELEVANCE_SCORE` defaults to 0.09. These are safety gates, not confidence scores.
Generation uses local Ollama; no API key is required. Install and start Ollama, then pull
the configured model:

```bash
ollama serve
ollama pull llama3.2
python -m app.main "What is the resource limit?"
```

Set `OLLAMA_HOST` or `OLLAMA_MODEL` in `.env` to use a different local endpoint or model.

## Examples

Question: `What is the resource limit?`

The tool returns the $4,000 limit with `§2.4.1`.

Question: `How long do I have to report a change of circumstances?`

The tool returns **REFUSED — CONFLICTING_POLICY**, citing `§4.3.2` (10 days) and
`§9.1.4` (30 days), then directs the caseworker to a supervisor.

Question: `What is the policy on pets?`

The tool refuses because the manual does not clearly establish such a rule.

## Evaluation and limitations

`evaluation/questions.json` contains exactly ten meaningful cases: ordinary, multi-rule,
edge, conflict, and gap scenarios. Run `python evaluation/evaluate.py` to receive honest
pass/fail output. Retrieval uses lightweight lexical vectors rather than a pretrained
semantic model, so unusual paraphrases may require a better interchangeable embedder.
The numeric conflict detector is conservative and does not replace supervisory review.
See [DECISIONS.md](DECISIONS.md) for thresholds and trade-offs.
