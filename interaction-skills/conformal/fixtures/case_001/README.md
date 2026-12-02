# case_001 — split-conformal, n=1000, alpha=0.1

Contract-tests the `conformal` skill: 1000 calibration nonconformity
scores + 5000 held-out test scores → the conformal quantile and its
marginal-coverage guarantee.

## The fixture

`inputs/gen_fixture.py` draws calibration and test scores as |N(0,1)| — a
half-normal, the shape of an absolute residual |y − ŷ| from a
well-specified regressor. Calibration and test are i.i.d. draws from the
one distribution, so they are exchangeable and Vovk's coverage guarantee
applies. The seed (20260522) is fixed; the inputs are frozen.

n = 1000, alpha = 0.1.

## Predicate anchors — external citations

| Predicate | Asserted | Anchor |
|---|---|---|
| `k` = 901 | the order-statistic index | ⌈(n+1)(1−α)⌉ = ⌈1001 × 0.9⌉ = 901 — the split-conformal quantile index (Angelopoulos & Bates 2023, §2; Vovk et al. 2005) |
| `coverage_target` = 0.9 | 1 − α | definition of the miscoverage level |
| `coverage_upper` ≈ 0.901 | 1 − α + 1/(n+1) | the upper end of Vovk's finite-sample coverage band |
| `empirical_coverage` ∈ [0.87, 0.93] | fraction of test scores ≤ q_hat | Vovk's marginal-coverage theorem: coverage ≥ 1−α, within finite-sample noise. Observed: 0.9014 |
| `q_hat` ∈ [1.55, 1.75] | the 901st-smallest calibration score | ≈ the 0.90 quantile of \|N(0,1)\| (analytic: 1.645). Observed: 1.6421 |

The remaining predicates assert the output contract — `n`, `n_test`,
`alpha`, and the full key set.

## Spoof matrix — what a wrong implementation breaks

- `⌈n(1−α)⌉` instead of `⌈(n+1)(1−α)⌉` → k = 900, fails `k`.
- `floor` instead of `ceil` → k = 900, fails `k`.
- Sorting descending → q_hat ≈ 0.12 (the 100th-smallest), fails `q_hat`.
- Returning the mean, not a quantile → ≈ 0.79, fails `q_hat`.
- A wrong q_hat or a `<` where `≤` belongs → empirical_coverage drifts
  out of the guaranteed band.

## Citations

- Vovk, Gammerman & Shafer, *Algorithmic Learning in a Random World*,
  Springer, 2005 — the conformal-prediction coverage theorem.
- Angelopoulos & Bates, "A Gentle Introduction to Conformal Prediction
  and Distribution-Free Uncertainty Quantification," 2023 — states the
  ⌈(n+1)(1−α)⌉ quantile and the [1−α, 1−α+1/(n+1)] band.
