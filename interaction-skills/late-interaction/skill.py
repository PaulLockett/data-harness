"""late-interaction — ColBERT-style MaxSim retrieval over multi-vector embeddings.

Exercises the `maxsim` substrate primitive (helpers.py): a query and
each document are matrices of per-token embeddings, not single vectors,
and relevance is Σ_i max_j (q_i · d_j) — late interaction. It suits
record linkage, where a record is a short bag of name / place /
enslaver / age tokens: keeping the tokens distinct lets a record match
on its discriminative tokens regardless of the rest.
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
    from helpers import maxsim

    data = json.loads((inputs_dir / "records.json").read_text())
    query = data["query"]
    docs = data["docs"]

    scores = {doc_id: round(maxsim(query, mv), 6) for doc_id, mv in docs.items()}
    ranking = sorted(scores, key=lambda d: -scores[d])

    return {
        "n_query_tokens": len(query),
        "n_docs": len(docs),
        "dim": len(query[0]),
        "scores": scores,
        "ranking": ranking,
        "top_doc": ranking[0],
        "top_score": scores[ranking[0]],
        "self_maxsim": round(maxsim(query, query), 6),
        "variant_beats_partial": scores["doc-namevariant"] > scores["doc-partial"],
    }
