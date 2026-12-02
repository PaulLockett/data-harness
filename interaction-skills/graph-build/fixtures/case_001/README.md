# case_001 — a six-person kinship fragment

Contract-tests `graph-build`: eight typed, weighted, provenanced edges
over six people become a MultiDiGraph with parallel edges intact.

## The fixture

`inputs/edges.json` is a hand-authored kinship fragment — a mother and
two children, a spouse, an enslaver, and one co-traveller, in the
shape of a group listed together on a coastwise ship manifest. It is not
captured data; it is a minimal structure chosen to exercise every edge
feature.

The decisive edge is the **parallel pair**: p002 and p003 are joined
twice — once `sibling` (inferred from co-manifest co-occurrence) and once
`same-manifest` (read directly off the manifest). A plain graph collapses
those to one edge; a MultiDiGraph keeps both. That is why `n_edges` is 8,
not 7, and `n_parallel_pairs` is 1.

## Predicate anchors

| Predicate | Asserted | Anchor |
|---|---|---|
| `graph_type` = MultiDiGraph | the graph class | the NetworkX MultiDiGraph contract — directed + parallel edges preserved |
| `n_edges` = 8, `n_parallel_pairs` = 1 | parallel edges survive | a non-multi graph would yield n_edges = 7, n_parallel_pairs = 0 |
| `n_nodes` = 6 | the six people p001–p006 | the frozen edge list |
| `edge_types` ⊂ relation vocabulary | every type is a known relation | the `in_set` list in `expected.json` |
| `n_typed_edges` = 8, `n_provenanced_edges` = 8 | every edge is a sourced claim | the frozen edge list — every edge carries `type` and `provenance` |
| `total_weight` ≈ 7.4 | the weight sum | the frozen edge list |

## Spoof matrix

- A plain `nx.Graph`/`nx.DiGraph` → `n_edges` 7, `n_parallel_pairs` 0,
  `is_multigraph` false — three predicates fail.
- An undirected build → `directed` false, `graph_type` MultiGraph.
- Dropping edge attributes → `n_typed_edges` / `n_provenanced_edges` /
  `total_weight` all fall.
- An edge type outside the relation vocabulary → fails the `edge_types[*]`
  `for_all` check.

## Citation

NetworkX `MultiDiGraph` — https://networkx.org/documentation/stable/
reference/classes/multidigraph.html.
