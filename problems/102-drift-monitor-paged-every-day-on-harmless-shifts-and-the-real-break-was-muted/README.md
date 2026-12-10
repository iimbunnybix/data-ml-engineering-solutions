# 102 · The drift monitor alerted on most features every day, the channel was muted, and a real unit bug went unnoticed

## Problem
A grocery delivery company's ranking and ETA models are monitored by a
nightly job that compares each feature's values from the last day with the
training sample. Each day has hundreds of thousands of rows per feature. The
job ran a two-sample Kolmogorov-Smirnov (KS) test and alerted when the
p-value was below 0.01. Within weeks the drift channel had dozens of alerts
per night, almost all for shifts nobody could act on (a small price rise, a
holiday week, a new city). The team muted it. When a client release started
sending 30% of basket values in cents instead of dollars, the alert fired
like all the others and was ignored for four days, while the ETA model's
error grew.

In the simulation (20,000 rows a day, basket values with mean 50 and
standard deviation 10, shifted up by a harmless 0.5) the original rule
**alerted on all 5 of 5 days**: KS statistics between 0.023 and 0.029, with
p-values from 5.2e-05 down to 9.0e-08.

## Root cause
A p-value answers "could this difference be sampling noise?", not "is this
difference big?". The KS statistic needed for significance shrinks with the
square root of the sample size, so with tens of thousands of rows a gap of
2-3 points between two distributions is "significant", and with millions
almost any real-world change is. Real feature distributions are never
exactly stationary, so a p-value-only rule eventually alerts on everything,
and an alert that always fires carries no information.

## Solution
`check_drift` in `solution.py` alerts only when the shift is **both large
and real**:

1. **Effect size first.** The KS statistic is the largest gap between the
   two cumulative distributions (0 = identical, 1 = no overlap). The alert
   needs a gap of at least 0.10. The harmless 0.5 shift stays below 0.03 and
   is reported as "shift too small to matter"; the cents bug gives a gap of
   0.30 and alerts.
2. **p-value second.** In small samples a gap of 0.10 or more appears by
   chance (in the tests, two 120-row samples from the same distribution have
   a gap of 0.158 and p ≈ 0.09), so the p-value still has to be below 0.01.
3. **Minimum sample size.** Under 100 rows the check reports "not enough data"
   instead of guessing.

`ks_statistic` handles tied values correctly, and `ks_p_value` uses the
standard asymptotic Kolmogorov formula; a test checks it against the known
5% critical value of 1.358.

## Trade-offs
- The 0.10 threshold is a judgment call. Tune it per feature from history
  (e.g. the largest gap seen in a month of healthy days) and from how much
  shift the model tolerates, ideally measured as its effect on model error.
- KS is insensitive in the tails: a change in the top 1% of values can stay
  under any reasonable gap. Pair it with checks on quantiles, null rates and
  value ranges (problem 100 covers the collapse checks), or use PSI
  (problem 004), which also has an effect-size scale.
- Comparing with a fixed training sample flags slow seasonal change forever.
  Some teams also compare with a recent window to separate "different from
  training" from "changed this week".
- Testing many features each day still produces chance alerts; grouping by
  feature and requiring two consecutive days cuts noise further.

## Run
```bash
python -m unittest -v test_solution.py
```
