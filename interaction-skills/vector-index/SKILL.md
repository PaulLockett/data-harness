# vector-index — approximate-nearest-neighbour index over embeddings

## What it does

Builds a cosine-similarity nearest-neighbour index over embedding
vectors. `kind` auto-picks by corpus size via `vector_index_kind` — an
exact Flat index for small corpora, HNSW upward. The returned index's
`.query(queries, k)` gives the k nearest by cosine similarity.

The typical use is the embedding-ANN blocking pass in record linkage:
scoring every candidate pair across two corpora of tens of thousands of
records directly is infeasible, so the index narrows each record to its
nearest handful before the expensive comparison runs.

## Inputs

- `inputs/vectors.json` — `{"vectors": [[...], ...], "labels": [...]}`,
  the corpus to index
- `inputs/queries.json` — the same shape, held-out query vectors

## Output

`n_vectors`, `dim`, `kind`, `n_queries`, `k`, `recall_at_k`,
`self_retrieval_ok`, `mean_top1_similarity`.

## Predicates

A Flat index is exact brute-force search, so it returns each indexed
vector as its own nearest neighbour (`self_retrieval_ok`), and over
well-separated clusters its `recall_at_k` is 1.0 — the retrieved
neighbours all share the query's cluster.

## External anchor

Exact brute-force nearest-neighbour search returns the true k nearest by
construction; the `vector_index_kind` size thresholds in `helpers.py`
(Flat below 10,000 vectors). The HNSW family is the Hierarchical
Navigable Small World graph index (Malkov & Yashunin 2018), via hnswlib.
