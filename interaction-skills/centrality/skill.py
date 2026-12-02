"""centrality — node centrality on a graph.

Exercises the `centrality` substrate primitive (helpers.py) over a graph
built by `graph_build`. Centrality finds the structurally
load-bearing people in a kinship graph and flags the fragile
single-edge bridges that most need human review. The fixture is a
six-person star — the canonical maximum-centralization graph — so the
hub's centrality scores have exact, externally-citable values.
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
    from helpers import centrality, graph_build

    edges = json.loads((inputs_dir / "edges.json").read_text())
    g = graph_build(edges, directed=False)

    degree = centrality(g, "degree")
    betweenness = centrality(g, "betweenness")
    closeness = centrality(g, "closeness")

    def _top(d):
        node = max(d, key=d.get)
        return node, d[node]

    top_deg_node, top_deg = _top(degree)
    top_bet_node, top_bet = _top(betweenness)
    top_clo_node, top_clo = _top(closeness)

    return {
        "n_nodes": g.number_of_nodes(),
        "n_edges": g.number_of_edges(),
        "kinds": ["degree", "betweenness", "closeness"],
        "top_degree_node": top_deg_node,
        "top_degree_score": round(top_deg, 6),
        "top_betweenness_node": top_bet_node,
        "top_betweenness_score": round(top_bet, 6),
        "top_closeness_node": top_clo_node,
        "top_closeness_score": round(top_clo, 6),
        "min_degree_score": round(min(degree.values()), 6),
        "degree": {k: round(v, 6) for k, v in degree.items()},
    }
