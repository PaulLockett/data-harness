# case_001 — MaxSim over a name / place / enslaver / age record

Contract-tests `late-interaction`: a four-token query record scored
against five documents by the ColBERT MaxSim operator.

## The fixture

`inputs/gen_fixture.py` builds token embeddings as standard basis
vectors in 16 dimensions — so two distinct tokens have cosine exactly 0,
a token with itself exactly 1, and every MaxSim value is therefore exact
and hand-verifiable. One token, `t_name_variant`, is constructed with
cosine exactly 0.8 to `t_name` (it is `0.8·e₀ + 0.6·e₁₀`) — a deliberate
near-synonym, "Sary" for "Sarah", so the fixture exercises late
interaction's soft per-token matching as well as its exact matching.

The query is a record of four tokens — name, place, enslaver, age. The
five documents:

| Doc | Tokens | MaxSim |
|---|---|---|
| `doc-exact` | the four query tokens | 4.0 |
| `doc-superset` | the four query tokens + three fillers | 4.0 |
| `doc-namevariant` | name-variant + place + enslaver + age | 3.8 |
| `doc-partial` | name + enslaver + two fillers | 2.0 |
| `doc-unrelated` | four filler tokens | 0.0 |

## Predicate anchors — external citations

| Predicate | Asserted | Anchor |
|---|---|---|
| `self_maxsim` = 4.0 | MaxSim(Q, Q) = n_query_tokens | each query token's self-similarity is 1.0; MaxSim sums them |
| `scores.doc-exact` = 4.0 | a perfect match scores n_query_tokens | the MaxSim operator (Khattab & Zaharia 2020) |
| `scores.doc-superset` = 4.0 | extra document tokens do not change the score | MaxSim takes a per-query-token max — extra doc tokens cannot lower a max |
| `scores.doc-namevariant` = 3.8 | a 0.8-cosine name variant + three exact = 0.8 + 3 | per-token MaxSim — the soft match lands on exactly the one varying token |
| `scores.doc-partial` = 2.0 | two of four query tokens matched | absent query tokens contribute a max-similarity of 0 |
| `variant_beats_partial` = true | 3.8 > 2.0 | **the linkage payoff** — a soft full-record match outranks a partial exact match, which a single pooled vector cannot reliably do |

## Spoof matrix

- A single-vector (mean-pooled) embedding instead of MaxSim → the
  per-token structure collapses; `doc-namevariant` and `doc-partial`
  scores blur and `variant_beats_partial` can fail.
- Summing per-*document*-token maxima instead of per-query-token →
  `doc-superset` ≠ 4.0 (the extra tokens add spurious mass).
- A min or mean in place of the max → every score collapses.

## Citation

Khattab & Zaharia, "ColBERT: Efficient and Effective Passage Search via
Contextualized Late Interaction over BERT," SIGIR 2020 —
arXiv:2004.12832. The MaxSim late-interaction operator.
