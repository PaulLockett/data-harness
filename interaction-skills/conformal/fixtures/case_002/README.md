# case_002 — split-conformal, n=500, alpha=0.05

A second `(n, alpha)` pair. case_001 and case_002 together prove the
skill's `k` tracks ⌈(n+1)(1−alpha)⌉ across distinct inputs — 901 here
would be 476 — rather than returning a hard-coded constant.

## The fixture

Same construction as case_001 — calibration and test scores drawn i.i.d.
as |N(0,1)|, so exchangeability holds and Vovk's guarantee applies. The
seed (771) is fixed; the inputs are frozen.

n = 500, alpha = 0.05.

## Predicate anchors — external citations

| Predicate | Asserted | Anchor |
|---|---|---|
| `k` = 476 | the order-statistic index | ⌈(n+1)(1−α)⌉ = ⌈501 × 0.95⌉ = ⌈475.95⌉ = 476 (Angelopoulos & Bates 2023, §2; Vovk et al. 2005) |
| `coverage_target` = 0.95 | 1 − α | definition of the miscoverage level |
| `coverage_upper` ≈ 0.952 | 1 − α + 1/(n+1) | the upper end of Vovk's finite-sample coverage band |
| `empirical_coverage` ∈ [0.92, 0.98] | fraction of test scores ≤ q_hat | Vovk's marginal-coverage theorem: coverage ≥ 1−α, within finite-sample noise. Observed: 0.9558 |
| `q_hat` ∈ [1.9, 2.2] | the 476th-smallest calibration score | ≈ the 0.95 quantile of \|N(0,1)\| (analytic: 1.960). Observed: 2.0371 |

The remaining predicates assert the output contract — `n`, `n_test`,
`alpha`, and the full key set.

## Spoof matrix — what a wrong implementation breaks

- `⌈n(1−α)⌉` instead of `⌈(n+1)(1−α)⌉` → k = 475, fails `k`.
- A hard-coded `k` carried over from case_001 → k = 901, fails `k`
  (901 > n = 500 — q_hat would be `inf`, also failing `q_hat`).
- Sorting descending → q_hat ≈ 0.06, fails `q_hat`.

## Citations

- Vovk, Gammerman & Shafer, *Algorithmic Learning in a Random World*,
  Springer, 2005 — the conformal-prediction coverage theorem.
- Angelopoulos & Bates, "A Gentle Introduction to Conformal Prediction
  and Distribution-Free Uncertainty Quantification," 2023 — states the
  ⌈(n+1)(1−α)⌉ quantile and the [1−α, 1−α+1/(n+1)] band.
