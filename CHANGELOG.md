# Changelog

## Unreleased

### Helpers
- `conformal(scores, alpha, test_scores=None)`: split-conformal quantile `q_hat`, the order-statistic index `k`, the finite-sample coverage band, and empirical coverage when `test_scores` is given. It used to raise `NotImplementedError`.
- `crs_align(points, src_crs, dst_crs)`: reprojects (x, y) pairs with pyproj and `always_xy=True`. It used to raise `NotImplementedError`.
- `centrality(g, kind)`: `degree`, `betweenness`, `closeness`, `eigenvector` or `pagerank`, returned as `{node: score}`. It used to raise `NotImplementedError`.
- `vector_index(vectors, kind=None)`: cosine nearest-neighbour index, exact numpy for `Flat` and hnswlib above that. Returns an object with `.query(queries, k)` that gives `(similarities, indices)`. It used to raise `NotImplementedError`.
- `maxsim(query_mv, doc_mv)`: new. ColBERT late-interaction score over per-token embeddings.
- New dependency: `dbfread`.

### Skills
- Interaction skills: `centrality`, `conformal`, `crs-align`, `graph-build`, `late-interaction`, `vector-index`. Each is a contract fixture for one helper, anchored to an analytic value, with synthetic inputs.
- Domain skill: `plaid`. Normalizes Plaid API responses into one finance snapshot; the fixture is a Plaid Sandbox capture of a synthetic bank.
- 38 fixture cases in the repo, up from 31.

### Publishing skills
- A skill is private until promoted. `.gitignore` ignores every folder under `domain-skills/` and `interaction-skills/` that it does not name, so a skill written on your machine cannot be published by `git add .`.
- New: `dh publish-check <skill-path>` and `make publish-check`. Runs `dh check-skill`, then fails on home-directory paths, email addresses, provider keys, passwords, files over 5 MB, skills over 25 MB, and any term in `~/.data-harness/private-terms.txt`. An accepted exception goes in `<skill>/.publish-allow`.
- New: `CONTRIBUTING.md`, with the rules a published skill has to meet: the source's robots.txt and terms allow the capture, fixture data may be redistributed, no living person is identified, nothing about the author, no secrets, status claims are true, fixtures are small.
- `SKILL.md`: "Always contribute back" is now "Always write it down". The agent still records what it learns in `domain-skills/<domain>/`; opening a pull request is a separate step the user asks for. The hand-kept list of domain skills is replaced by `ls domain-skills/`.

### Behavior changes to know
- `graph_build(edges)` returns a `networkx.MultiDiGraph` (or a `MultiGraph` with `directed=False`). It used to return a plain undirected `Graph`, which merged parallel edges and dropped direction. Code that relied on one edge per node pair, or on undirected neighbours, must pass `directed=False` or collapse the graph itself. Edges may now be `(u, v)`, `(u, v, attrs)` or a dict with `src`/`dst`.
- A new folder under `domain-skills/` or `interaction-skills/` no longer shows up in `git status`. To publish one, add its `!/domain-skills/<name>/` line to `.gitignore`.

### Not yet checked
- The 12 public-data domain skills that predate `CONTRIBUTING.md` pass `dh publish-check`, but their sources' robots.txt and terms have not been re-read against the new source-access rules.
