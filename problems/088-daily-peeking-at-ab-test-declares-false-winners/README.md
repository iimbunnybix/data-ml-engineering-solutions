# 088 · One in five "winning" A/B tests was a variant identical to control

## Problem
An e-commerce company runs dozens of A/B tests a quarter. The
experimentation dashboard shows a p-value that updates every morning, and
the documented rule was "significant at p < 0.05". In practice, teams
stopped a test and shipped the variant on the first morning the p-value
dipped below 0.05, often after two or three days.

A quarterly review re-ran a batch of "winners" as clean holdout tests and
most of the lifts disappeared. To check the process itself, the data team
ran A/A tests (both arms identical) through the same rule.

In the simulation (14-day tests, 1,000 visitors per arm per day, 5%
conversion, 1,000 A/A tests), daily peeking declares a winner in **21.5%**
of tests where nothing differs, more than four times the promised 5%.
110 of those false wins came by day 3.

## Root cause
A p-value threshold of 0.05 bounds the false-positive rate for **one** test
at a fixed sample size. Checking every day and stopping at the first
crossing turns it into 14 chances for random noise to cross the line. The
daily z statistics are correlated (each day includes all previous data),
so the rate does not grow to 14 × 5%, but it grows a lot, and stopping on a
crossing also picks the moment when noise happens to be largest.

## Solution
`solution.py` keeps `naive_peeking_decision` and adds two correct options:

1. **Fixed horizon** (`fixed_horizon_decision`): decide the sample size in
   advance and test once, at the end. It refuses to decide early. False wins:
   **5.7%** (the expected 5% plus simulation noise); a real 5% → 6% lift is
   detected in **95.1%** of tests.
2. **Planned sequential looks** (`sequential_decision`): look every day, but
   split the 5% error budget across the planned looks (each look uses
   α / 14). By the union bound, the chance of any false win across the whole
   test is at most 5% no matter how the looks are correlated. False wins:
   **2.1%**; the 20% lift is detected in **81.4%** of tests, and a large
   effect can stop the test early. Looking more often than planned raises an
   error, because that budget was never allocated.

## Trade-offs
- Bonferroni splitting is simple and always valid but conservative: it
  spent only 2.1% of the 5% budget here and lost power (81.4% vs 95.1%).
  Group-sequential boundaries (Pocock, O'Brien-Fleming via alpha-spending
  functions) or always-valid methods (mSPRT) keep the error guarantee with
  much less power loss; use a vetted library for those.
- The simulation uses a normal approximation to the binomial for daily
  conversions, which is accurate at 1,000 visitors and 5%.
- Stopping rules cover one metric. Checking many metrics, segments or
  variants is a separate multiple-comparisons problem.
- Early-stopped winners still overestimate the effect size (the "winner's
  curse"); report the estimate from a full-length run before forecasting
  revenue from it.

## Run
```bash
python -m unittest -v test_solution.py
```
