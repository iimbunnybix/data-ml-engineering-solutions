# 108 · Anomaly detector flagged every new store as a sales spike for its first two weeks

## Problem
A retail chain runs a daily revenue anomaly detector per store. It keeps an
exponential moving average (EMA, smoothing 0.1) of each store's revenue and
pages the regional analytics team when a day comes in more than 50% above
that baseline. Real anomalies it is meant to catch include pricing errors that
sell stock at a loss and duplicated POS uploads.

During an expansion quarter, 20 new stores opened. For two weeks the alert
channel was flooded with "revenue spike" alerts for every new store. The team
muted the channel, and a genuine pricing-error spike at an older store went
unnoticed for three days.

In the simulation (20 new stores, 60 days each, seeded ±10% daily noise, one
real 2x spike on day 30) the original detector raises **222 false alerts**,
the last on **day 12** after opening. Even a perfectly steady store alerts on
each of its **first 11 days**.

## Root cause
**The EMA was initialised to 0.** After n days of constant revenue S, a
zero-started EMA equals S × (1 − 0.9ⁿ): after five days it is only 41% of S
(409.51 for S = 1,000). Each normal day therefore looked like a spike until
0.9ⁿ fell below 1/3, i.e. for 11 days. The baseline was not "no history";
it was a confident claim that the store normally sells nothing.

## Solution
`BiasCorrectedEmaDetector`:

1. **Bias correction.** It keeps the same zero-started EMA but divides it by
   `1 − 0.9ⁿ`, the share of weight that real days carry after n days (the
   same correction the Adam optimiser uses). For a constant series the
   corrected baseline equals S from day one; later it converges to the plain
   EMA because the correction tends to 1.
2. **Warm-up.** No alert is raised until 3 days of history exist, because one
   or two days are not a baseline, whatever the arithmetic says.

On the same opening wave it raises **0 false alerts** and still catches the
real spike on day 30. A spike right after the warm-up is caught.

## Trade-offs
- Anomalies in a store's first 3 days are not judged. If launches need
  monitoring, compare new stores with a cohort prior (similar stores' opening
  weeks) instead of their own short history.
- Seeding the EMA with the first observation is a simpler alternative, but it
  lets one unusual opening day (grand-opening promotions are common) dominate
  the baseline for weeks.
- A ratio threshold on an EMA ignores weekly seasonality and variance; a
  production detector would compare against the same weekday and use a
  robust spread (median absolute deviation) rather than a fixed 1.5x.

## Run
```bash
python -m unittest -v test_solution.py
```
