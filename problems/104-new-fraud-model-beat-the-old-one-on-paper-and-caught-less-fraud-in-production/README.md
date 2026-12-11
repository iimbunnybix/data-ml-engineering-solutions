# 104 · New fraud model beat the old one on paper and caught less fraud in production

## Problem
A payments company retrains its card-fraud model monthly. An automated
promotion job compares the new model (the challenger) with the model in
production (the champion) and promotes the challenger if its AUC is higher.
In November the challenger reported AUC 0.86 against the champion's 0.75 and
was promoted automatically. Over the next weeks, chargebacks rose and the
fraud team found the new model was missing cases the old one used to catch.
When an analyst re-scored both models on the same recent data, the old model
was clearly better.

The simulation reproduces it (2,000 transactions per evaluation set, about
10% fraud):

| | champion | worse challenger |
|---|---|---|
| AUC on champion's 2025 holdout (subtle fraud) | **0.751** (logged) | 0.731 |
| AUC on November 2026 holdout (cruder fraud) | 0.903 | **0.862** |

The job compared the two bold numbers: 0.862 > 0.751, so it promoted.

## Root cause
The two AUCs were measured on **different data**. The champion's number was
logged a year earlier on its own holdout; the challenger's was computed on
last month's holdout. AUC depends on how separable the data is, not only on
the model: in November, fraud was cruder and easier to detect, so every
model scored higher. The difference between the two numbers was mostly a
difference between the two months, and it hid that the challenger was worse
by 0.04 AUC on identical data. Nothing recorded which examples a metric came
from, so the comparison looked valid.

## Solution
`solution.py`:
1. `should_promote` scores **both** models on the same, current evaluation
   set, so the data's difficulty affects both equally.
2. It decides with a **paired bootstrap**: resample the rows, compute both
   AUCs on each resample, and look at the distribution of the difference.
   Promote only if the lower end of the 95% interval is above zero. For the
   worse challenger the interval is [-0.074, -0.015] (not promoted); for a
   genuinely better one it is [+0.009, +0.052] (promoted). A copy of the
   champion is not promoted.
3. Every `EvalResult` carries a fingerprint of its example ids, and
   `compare_results` refuses to compare results with different fingerprints,
   so the old mistake raises an error instead of producing a number.

## Trade-offs
- Re-scoring the champion costs one batch prediction per promotion; keep the
  champion's artifact and feature code runnable for that.
- The bootstrap adds about two seconds here; on millions of rows, sample or
  use a closed-form test for paired AUCs (DeLong's test).
- AUC is a proxy. For fraud, the decision usually depends on recall at a
  fixed alert budget or on money caught; compare that metric the same way.
- A recent holdout still differs from next month's traffic. A shadow period
  (challenger scores live traffic without acting) is the strongest check
  before promotion.

## Run
```bash
python -m unittest -v test_solution.py
```
