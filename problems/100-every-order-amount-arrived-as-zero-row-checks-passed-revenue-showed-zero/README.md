# 100 · Revenue dashboard showed ₹0 for a whole day although 5,000 orders loaded and every check was green

## Problem
A nightly job loads the day's orders (about 5,000 rows in the simulation)
from the checkout service and publishes them to the revenue dashboard. The
ingestion gate checked the row count and that every `amount` was present,
numeric and not negative. A checkout release changed how the order total was
serialised, and the new code wrote `amount = 0.0` on every order. The row
count was normal, every value passed, the partition was published, and the
morning dashboard showed ₹0 revenue. Finance escalated, the day had to be
re-exported and every downstream aggregate rebuilt.

## Root cause
**The gate validated values one row at a time, never the column as a
whole.** `0.0` is a perfectly valid amount for one order (a fully discounted
order), so row-level rules cannot reject it. What was impossible was 5,000
orders that *all* had the same amount. This is different from a missing or
renamed column (caught by a schema contract, see problem 001), from too few
rows (problem 016) and from sentinel values mixed into real data (problem
022): the schema, the volume and each value were fine; the distribution had
collapsed.

## Solution
`profile_gate` runs after load and before publish:

- `profile_column` computes, per column, the number of distinct values and
  the share of rows holding the most common value.
- Today's profile is compared with each of the trailing days (7 in the
  tests). A column fails if its distinct count drops below half of the
  smallest baseline count, or if its most common value covers 20 percentage
  points more of the rows than on any baseline day.
- Comparing with the column's own history means a column that always has 4
  values (`payment_method`) is not a false alarm, while `amount`, which has
  about 4,970 distinct values on a normal day in the tests, fails with 1
  distinct value covering 100% of rows.
- With fewer than 3 baseline days the gate reports that, instead of passing
  silently.

## Trade-offs
- Exact distinct counts need memory proportional to the column; on large
  tables use a HyperLogLog estimate or a sample.
- Real shifts (a new default payment method, a big promotion with many
  identical prices) can trip the top-value check. Thresholds need tuning per
  column and a quick, audited override.
- The checks catch collapses, not subtle drift such as all amounts being
  10x too small; that needs mean/quantile comparisons (or a PSI check like
  problem 004) on top.
- Profiling every column of a wide table costs time; start with the columns
  that feed money and model features.
- Tools such as Great Expectations, Soda or dbt tests provide these checks
  ready-made; the logic here is what they do underneath.

## Run
```bash
python -m unittest -v test_solution.py
```
