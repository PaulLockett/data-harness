# late-interaction — ColBERT-style MaxSim retrieval over multi-vector embeddings

## What it does

Scores a query against documents by **late interaction**: the query and
each document are matrices of per-token embeddings — one vector per
token — not single pooled vectors. Relevance is the MaxSim operator: for
each query token, the maximum similarity to any document token, summed
over query tokens. `score(Q, D) = Σ_i max_j (q_i · d_j)`.

"Late" because the fine-grained query↔document token interaction happens
at scoring time, not compressed away early into one vector. The payoff
for record linkage: a record is a short, noisy bag of tokens — a name, a
place, an enslaver, an age. A single pooled vector blends them, so a
shared distinctive surname and a differing place average into one
ambiguous point. Late interaction keeps every token distinct: the record
matches on its discriminative tokens independently of the rest, and —
the documented ColBERT behaviour — rare tokens (a distinctive surname,
an enslaver) match near-exactly while common tokens match softly,
tolerating the spelling variation endemic to historical name records.

It builds on `vector-index` (single-vector ANN as the per-token
candidate-generation stage) and the `embed_late` primitive.

## Inputs

- `inputs/records.json` — `{"query": [[...token vec...], ...],
  "docs": {"doc_id": [[...token vec...], ...], ...}}`. Each record is a
  list of L2-normalized token embeddings.

## Output

`n_query_tokens`, `n_docs`, `dim`, the `scores` map, the `ranking`, the
`top_doc` / `top_score`, `self_maxsim`, and `variant_beats_partial`.

## Predicates

Tokens in the fixture are standard basis vectors, so every MaxSim value
is exact: a self-match scores `n_query_tokens`, a superset scores the
same, a half-overlap scores half. One token is a deliberate near-synonym
(cosine 0.8) so the fixture also proves the headline linkage property —
a soft name-variant match outranks a partial exact match.

## External anchor

Khattab & Zaharia, "ColBERT: Efficient and Effective Passage Search via
Contextualized Late Interaction over BERT" (SIGIR 2020, arXiv:2004.12832)
— the MaxSim operator and the late-interaction architecture.
