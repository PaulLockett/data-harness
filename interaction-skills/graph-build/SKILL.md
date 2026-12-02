# graph-build — typed, weighted, provenanced graph construction

## What it does

Turns an edge list into a NetworkX **MultiDiGraph** — directed, and
multi so that parallel typed edges between one node pair are preserved.
Two enslaved people can stand in more than one documented relation at
once (siblings who also appear on the same manifest); a plain graph
collapses that to a single edge and loses it. This skill's graph does
not.

It is the substrate kinship graphs and linkage graphs are both built
on. Each edge carries its `type` (drawn from a fixed relation
vocabulary), a `weight`, a `provenance` string, and a `confidence` — so an edge is never just a connection, it
is a sourced, weighted claim.

## Inputs

- `inputs/edges.json` — a JSON array of edge objects, each with `src`
  and `dst` plus any edge attributes (`type`, `weight`, `provenance`,
  `confidence`, …).

## Output

A structural summary of the built graph: `graph_type`, `directed`,
`is_multigraph`, `n_nodes`, `n_edges`, `edge_types`, `n_typed_edges`,
`n_provenanced_edges`, `total_weight`, `n_parallel_pairs`, `self_loops`.

## Predicates

`n_parallel_pairs ≥ 1` together with the full `n_edges` count is the
proof that parallel edges survive — a non-multi graph would drop them.
`edge_types` is asserted to fall within the relation vocabulary listed
in `expected.json`.

## External anchor

The NetworkX `MultiDiGraph` contract — directed, parallel edges
preserved (networkx.org documentation).
