# centrality — node centrality on a graph

## What it does

Computes node centrality — `degree`, `betweenness`, `closeness`,
`eigenvector`, or `pagerank` — over a graph built by `graph_build`.
Returns a `{node: score}` map.

On a kinship or linkage graph it does two jobs: it names the
structurally load-bearing people (the person whose removal fragments a
family network), and it flags the fragile single-edge bridges — a family
joined to another by exactly one inferred link, high in betweenness and
low in redundancy, is exactly where a review hour changes the most.

## Inputs

- `inputs/edges.json` — a JSON array of edge objects (see `graph-build`).

## Output

`n_nodes`, `n_edges`, `kinds`, and for each of degree / betweenness /
closeness the `top_*_node` and `top_*_score`, plus `min_degree_score`
and the full `degree` map.

## Predicates

The fixture is a star — the canonical maximum-centralization graph — so
the hub's degree, betweenness, and closeness centrality are all exactly
1.0 by definition, and a leaf's degree centrality is exactly 1/(N−1).

## External anchor

Freeman, "Centrality in social networks: conceptual clarification"
(1978/79) — the centrality definitions and the star as the
maximum-centralization graph. NetworkX `algorithms.centrality`.
