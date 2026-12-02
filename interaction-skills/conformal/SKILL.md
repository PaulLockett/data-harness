# conformal — split-conformal prediction quantile + marginal coverage

## What it does

Given calibration nonconformity scores and a miscoverage level `alpha`,
compute the **conformal quantile** `q_hat` and the marginal-coverage
guarantee that comes with it. A new point whose nonconformity score is
≤ `q_hat` is admitted to the prediction set; under exchangeability of
calibration and test points, the set covers the truth with probability
in `[1 − alpha, 1 − alpha + 1/(n+1)]` — Vovk's finite-sample guarantee.

Conformal prediction *sets* are how a record-linkage step says "the
true match is in this set of candidates, at this coverage" instead of
forcing a brittle point match.

It is distinct from `uncertainty(kind="conformal")` — that produces a
conformal *interval on a scalar statistic*; this produces the conformal
*quantile and coverage* for set-valued, decision-time use.

## Inputs

- `inputs/calibration.json` — JSON array of calibration nonconformity
  scores (higher = more nonconforming)
- `inputs/test.json` — JSON array of held-out test scores
- `inputs/alpha.txt` — the miscoverage level (default 0.1 if absent)

## Output

```python
{
    "alpha":              float,
    "n":                  int,    # calibration set size
    "k":                  int,    # order-statistic index ⌈(n+1)(1−alpha)⌉
    "q_hat":              float,  # the conformal quantile
    "coverage_target":    float,  # 1 − alpha
    "coverage_upper":     float,  # 1 − alpha + 1/(n+1)
    "n_test":             int,
    "empirical_coverage": float,  # fraction of test scores ≤ q_hat
}
```

## Predicates

`k` is asserted exactly — it is the order statistic `⌈(n+1)(1−alpha)⌉`,
the analytical heart of split conformal. `empirical_coverage` is asserted
to land in the guaranteed band, the finite-sample coverage theorem.
case_001 and case_002 use different `(n, alpha)` pairs so the predicates
prove `k` tracks the formula rather than a hard-coded constant.

## External anchor

Vovk, Gammerman & Shafer, *Algorithmic Learning in a Random World*
(2005); Angelopoulos & Bates, "A Gentle Introduction to Conformal
Prediction and Distribution-Free Uncertainty Quantification" (2023),
which states the `⌈(n+1)(1−α)⌉` quantile and the coverage band.
