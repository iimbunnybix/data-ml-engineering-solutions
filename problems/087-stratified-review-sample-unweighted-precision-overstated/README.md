# 087 · The fraud model's weekly report said 68% precision while most blocked customers were legitimate

## Problem
A payments company's fraud model flags about 10,000 card transactions a
week. Analysts can review only 400, so the review queue takes **200 from
each score band**: 200 of the ~1,000 flags with score ≥ 0.9, and 200 of the
~9,000 flags between 0.5 and 0.9. The weekly model report took
"confirmed fraud ÷ cases reviewed" and published it as the model's
precision.

The report showed about 68% for months, so the team kept the 0.5 threshold.
Meanwhile customer support was flooded with legitimate customers whose
cards had been blocked; the real precision was under half.

In the simulation (band precisions 95% and 40%, seed 3), the actual
precision over all 10,000 flags is **46.5%**; the report says **68.0%**.
Over 100 simulated weeks the report averages 67.4%, and in every one of the
20 weeks the tests check it is more than 15 points too high.

## Root cause
The review sample is **stratified with unequal sampling rates**: 20% of the
high band is reviewed but only 2.2% of the mid band. Pooling the counts
gives each band equal say (200 cases each), while in reality the mid band
is 90% of all flags. Because the oversampled band is also the precise one,
the pooled number is biased upwards, and more reviews do not shrink that
bias.

## Solution
`stratified_precision` in `solution.py` uses the standard stratified
estimator: each band's sample precision, weighted by the band's share of
all flags,

    precision = Σ (N_band / N_total) × (confirmed_band / reviewed_band)

and a 95% interval from the per-band variances, with the finite-population
correction (a band that was fully reviewed adds no uncertainty). For seed 3
it gives **46.4% (40.3%–52.5%)**, and over 100 weeks it averages 45.4%
against a true 45.5%.

It refuses inputs it cannot estimate honestly: a band with flags but no
reviews (skipping it would silently reweight the rest), more reviews than
flags, and more confirmations than reviews. `naive_precision` keeps the
original calculation for comparison; with proportional sampling the two
agree, which the tests check.

## Trade-offs
- The interval uses a normal approximation. In the simulation it covers
  the week's actual precision in 90 of 100 weeks, a little below the
  nominal 95%; with very few reviews or precision near 0 or 1 in a band,
  use a Wilson or bootstrap interval per band.
- Weights need the true band sizes. If the population counts come from a
  different table or time window than the sample, the estimate is wrong
  in a new way; snapshot both together.
- Stratifying by score is still the right design: it gives precise
  estimates for the bands where the threshold decision is made. The fix is
  in the analysis, not the sampling.
- The same weighting applies to recall, label-noise audits and any metric
  computed from a non-uniform review sample (compare problem 018, where the
  training sample, not the review sample, was rebalanced).

## Run
```bash
python -m unittest -v test_solution.py
```
