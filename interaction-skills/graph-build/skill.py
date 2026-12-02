"""graph-build — typed, weighted, provenanced graph construction.

Exercises the `graph_build` substrate primitive (helpers.py): an edge
list of typed/weighted/provenanced edges becomes a NetworkX MultiDiGraph
that preserves parallel typed edges between a node pair — the substrate
kinship graphs and linkage graphs are both built on. The skill
returns a structural summary of the graph for predicate checking.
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
    import networkx as nx
    from helpers import graph_build

    edges = json.loads((inputs_dir / "edges.json").read_text())
    g = graph_build(edges)

    types: list = []
    n_typed = n_prov = 0
    total_weight = 0.0
    for _u, _v, data in g.edges(data=True):
        if "type" in data:
            types.append(data["type"])
            n_typed += 1
        if "provenance" in data:
            n_prov += 1
        total_weight += float(data.get("weight", 0.0))

    pair_counts: dict = {}
    for u, v in g.edges():
        pair_counts[(u, v)] = pair_counts.get((u, v), 0) + 1
    n_parallel = sum(1 for c in pair_counts.values() if c > 1)

    return {
        "graph_type": type(g).__name__,
        "directed": g.is_directed(),
        "is_multigraph": g.is_multigraph(),
        "n_nodes": g.number_of_nodes(),
        "n_edges": g.number_of_edges(),
        "edge_types": sorted(set(types)),
        "n_typed_edges": n_typed,
        "n_provenanced_edges": n_prov,
        "total_weight": round(total_weight, 6),
        "n_parallel_pairs": n_parallel,
        "self_loops": nx.number_of_selfloops(g),
    }
