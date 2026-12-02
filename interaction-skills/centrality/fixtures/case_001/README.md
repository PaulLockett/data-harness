# case_001 — a six-person star (one matriarch, five children)

Contract-tests `centrality`: the canonical maximum-centralization graph,
where the hub's centrality scores have exact, externally-citable values.

## The fixture

`inputs/edges.json` is a household star — a matriarch `m01` joined by a
`mother` edge to each of five children `c01`–`c05`, and the children not
joined to each other. The skill builds it undirected (kinship centrality
is a question about the family's connective structure, which the
undirected projection answers) and computes degree, betweenness, and
closeness centrality.

A star is Freeman's textbook example of maximum centralization: the hub
sits on every path between every pair of leaves. Its centrality is not
an observed number, it is an analytic one.

## Predicate anchors — external citations

| Predicate | Asserted | Anchor |
|---|---|---|
| `top_degree_score` = 1.0 | the hub's degree centrality | degree centrality = deg/(N−1); hub deg = N−1, so exactly 1.0 (Freeman 1978/79) |
| `top_betweenness_score` = 1.0 | the hub's betweenness | the hub lies on all C(5,2) leaf-pair shortest paths; Freeman-normalized betweenness = 1.0 |
| `top_closeness_score` = 1.0 | the hub's closeness | the hub is distance 1 from all five leaves; closeness = (N−1)/Σ(distances) = 1.0 |
| `min_degree_score` = 0.2 | a leaf's degree centrality | leaf deg = 1; 1/(N−1) = 1/5 = 0.2 |
| `top_*_node` = m01 | the hub is the most central node on every measure | the star's structure |

## Spoof matrix

- Computing centrality on the directed graph (matriarch→child only) →
  betweenness and closeness collapse to 0 (no leaf-to-leaf paths exist).
- A wrong normalization → the three top scores leave [0.999, 1.001].
- Returning raw degree, not centrality → top score 5, not 1.0.
- argmax over the wrong dict → `top_*_node` is a child, not m01.

## Citation

Freeman, L.C., "Centrality in social networks: conceptual
clarification," *Social Networks* 1 (1978/79), 215–239 — the definitions
of degree, betweenness, and closeness centrality and the star as the
maximum-centralization graph. NetworkX `algorithms.centrality`.
