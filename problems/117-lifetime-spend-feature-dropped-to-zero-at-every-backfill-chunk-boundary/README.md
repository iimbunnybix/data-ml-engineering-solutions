# 117 · Lifetime-spend feature dropped to zero at every backfill chunk boundary

## Problem
A subscription business trains a churn model on daily feature rows. One of the strongest
features is `lifetime_spend`: everything a customer has spent up to that day. When the
feature was added, the team backfilled two years of history. A single job over all of it
ran out of memory, so the backfill was split into monthly jobs that could run in parallel.

The new model looked worse than the old one, and its feature-importance chart showed
`lifetime_spend` far below where it had been in exploration notebooks. A data scientist
plotted the feature for one loyal customer and saw a saw-tooth: it climbed during each month
and fell back near zero on the first day of the next. To the model, long-time customers
looked like new sign-ups every month.

In the tests, 500 simulated customers buy on about one day in ten over 90 days, giving
4,402 feature rows. With 30-day chunks, **2,863 rows (65%)** have the wrong value, and in
the third month the feature adds up to only 27% of the real lifetime spend.

## Root cause
A running total depends on everything before it. Each monthly job was written as if its
chunk were the whole history and started the totals at zero, so it silently left out all
spend before the chunk's first day. Splitting the work changed the result, which a correct
backfill must never do.

The daily production job did not have the bug: it added each day's spend to yesterday's
stored value. Only the backfill was wrong, so the training data and the live features
disagreed (training/serving skew).

## Solution
- Each chunk starts from an **opening balance**: the total spend per customer strictly
  before the chunk's first day (`spend_before`). The running total then continues from there.
- Because the opening balance is computed from the source data, not from the previous
  chunk's output, chunks do not depend on each other. They can run in parallel, in any
  order, or be re-run one at a time.
- Purchases are sorted by day inside a chunk, so the input order does not matter.

The tests check that chunk sizes of 1, 7, 30, 45, 90 and 365 days all give exactly the same
rows as one full pass, and that running the chunks newest-first gives the same result.

## Trade-offs
- Computing the opening balance scans all earlier data for every chunk, so the total work
  is the number of chunks times the size of the data. For long histories, first compute one small
  table of per-customer totals at each chunk boundary (a cumulative sum over monthly totals)
  and read the opening balance from it.
- Passing the previous chunk's final totals to the next chunk also works, but then the chunks
  must run one after another and a failed chunk blocks everything after it.
- Any feature with state has the same trap: counts since sign-up, "days since last order",
  exponential moving averages, and windows that start before the chunk (a 7-day window on
  the chunk's first day needs 6 earlier days).
- A good guard for any backfill is the test used here: run it with two different chunk sizes
  and require identical output.

## Run
```bash
python -m unittest -v test_solution.py
```
