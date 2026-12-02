"""vector-index — approximate-nearest-neighbour index over embeddings.

Exercises the `vector_index` substrate primitive (helpers.py): embedding
vectors are indexed for cosine-similarity nearest-neighbour search — the
embedding-ANN blocking pass that makes large-scale record linkage tractable
(scoring every candidate pair directly is infeasible). The fixture is
four well-separated clusters, so an exact index must return recall@k 1.0.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
if str(_HERE.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent.parent.parent))


def run(inputs_dir: Path) -> dict:
    inputs_dir = Path(inputs_dir)
    from helpers import vector_index

    vdata = json.loads((inputs_dir / "vectors.json").read_text())
    qdata = json.loads((inputs_dir / "queries.json").read_text())
    vectors, vlabels = vdata["vectors"], vdata["labels"]
    queries, qlabels = qdata["vectors"], qdata["labels"]
    k = 10

    index = vector_index(vectors)  # kind auto-picked by corpus size

    # Self-retrieval: an exact index returns each indexed vector as its
    # own nearest neighbour.
    _sims, idx_self = index.query(vectors, k=1)
    self_ok = all(int(idx_self[i][0]) == i for i in range(len(vectors)))

    # Cluster recall@k on held-out queries.
    sims, idx = index.query(queries, k=k)
    hits = total = 0
    top1 = []
    for qi in range(len(queries)):
        top1.append(float(sims[qi][0]))
        for j in range(k):
            total += 1
            if vlabels[int(idx[qi][j])] == qlabels[qi]:
                hits += 1

    return {
        "n_vectors": len(vectors),
        "dim": index.dim,
        "kind": index.kind,
        "n_queries": len(queries),
        "k": k,
        "recall_at_k": round(hits / total, 6),
        "self_retrieval_ok": self_ok,
        "mean_top1_similarity": round(sum(top1) / len(top1), 6),
    }
