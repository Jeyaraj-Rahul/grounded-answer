# Engineering decisions

## Clause units

Each numbered clause is the indexing unit. Its numbered subparagraphs and table/list
continuation remain with it, preserving a reviewable policy source and exact citation.

## Retrieval

The prototype uses reproducible local TF-IDF vectors and cosine search. This was chosen
over a downloaded sentence-transformer/FAISS dependency so `docker compose up --build`
works without a model-download step. Policy queries commonly depend on exact terms,
modality, amounts, and deadlines. `Embedder` is isolated for a sentence-transformer
replacement; `ClauseRetriever` is independent of that choice.

The default top-K is 8, which is broad enough to retrieve cross-referenced rules. A
0.09 relevance gate is only an evidence filter, never shown as confidence. Evidence
also needs material keyword overlap; otherwise semantic-looking text cannot close a gap.

## Safety decisions

The system refuses when no clause clears the relevance/evidence checks. It scans relevant
retrieval for differing numeric rules on the question's subject and returns a conflict,
not a selected rule. Citations are validated against retrieved clauses before output.
Offline explanations quote the most relevant supplied clause rather than generate new
policy prose. This does not prove the system is hallucination-free; retrieval and simple
conflict heuristics have limits and difficult cases should be referred to a supervisor.
