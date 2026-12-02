"""Generate case_001 inputs — clustered embedding vectors + held-out queries.

400 indexed vectors in 16 dimensions, in 4 well-separated clusters
(100 each), plus 40 held-out query vectors (10 per cluster). Cluster
centers are near-orthogonal random unit vectors; members are the center
plus small Gaussian noise. Well-separated clusters mean a query's true
nearest neighbours are all in its own cluster — so an exact (Flat) index
must return recall@k = 1.0. The seed is fixed; the inputs are frozen.
"""
import json
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
rng = random.Random(424242)
DIM, N_CLUSTERS, PER_CLUSTER, PER_QUERY, NOISE = 16, 4, 100, 10, 0.07


def unit():
    v = [rng.gauss(0.0, 1.0) for _ in range(DIM)]
    norm = math.sqrt(sum(x * x for x in v))
    return [x / norm for x in v]


def around(center):
    return [c + rng.gauss(0.0, NOISE) for c in center]


centers = [unit() for _ in range(N_CLUSTERS)]

vectors, vlabels = [], []
for ci, c in enumerate(centers):
    for _ in range(PER_CLUSTER):
        vectors.append(around(c))
        vlabels.append(ci)

queries, qlabels = [], []
for ci, c in enumerate(centers):
    for _ in range(PER_QUERY):
        queries.append(around(c))
        qlabels.append(ci)

(HERE / "vectors.json").write_text(json.dumps({"vectors": vectors, "labels": vlabels}))
(HERE / "queries.json").write_text(json.dumps({"vectors": queries, "labels": qlabels}))
print(f"wrote {len(vectors)} indexed vectors, {len(queries)} queries, dim={DIM}")
