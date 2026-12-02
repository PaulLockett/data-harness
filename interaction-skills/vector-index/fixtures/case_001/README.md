# case_001 — four clusters, exact-index recall

Contract-tests `vector-index`: 400 embedding vectors in four
well-separated clusters, indexed for cosine-similarity nearest-neighbour
search, with 40 held-out queries.

## The fixture

`inputs/gen_fixture.py` draws four near-orthogonal random unit vectors
as cluster centers, then 100 indexed members and 10 held-out queries per
cluster, each member the center plus small Gaussian noise (σ = 0.07).
Near-orthogonal centers plus tight noise mean the clusters barely
overlap: a query's true ten nearest neighbours are all in its own
cluster. The seed (424242) is fixed; the inputs are frozen.

n = 400 indexed vectors, dim = 16, 40 queries, k = 10.

## Predicate anchors — external citations

| Predicate | Asserted | Anchor |
|---|---|---|
| `kind` = Flat | the auto-picked index family | `vector_index_kind` returns Flat below 10,000 vectors (helpers.py) |
| `self_retrieval_ok` = true | each indexed vector is its own nearest neighbour | exact brute-force search returns the true nearest neighbour by construction |
| `recall_at_k` = 1.0 | every retrieved neighbour shares the query's cluster | exact search over well-separated clusters retrieves only true neighbours |
| `mean_top1_similarity` ≈ 0.97 | a query's nearest neighbour is a near-duplicate | tight clusters (σ = 0.07) ≫ the ~0 inter-cluster cosine baseline. Observed: 0.9733 |

## Spoof matrix

- A non-exact or broken index → `self_retrieval_ok` false, `recall_at_k`
  falls below 1.0.
- A Euclidean metric without normalization, or a sign error → recall
  collapses and `mean_top1_similarity` drifts toward 0.
- Wrong `vector_index_kind` thresholds → `kind` ≠ Flat.

## Citation

Exact brute-force cosine nearest-neighbour search (the Flat kind). The
HNSW family — Malkov & Yashunin, "Efficient and robust approximate
nearest neighbor search using Hierarchical Navigable Small World
graphs," IEEE TPAMI 2018 — via hnswlib. Index-family thresholds:
`vector_index_kind` in `helpers.py`.
