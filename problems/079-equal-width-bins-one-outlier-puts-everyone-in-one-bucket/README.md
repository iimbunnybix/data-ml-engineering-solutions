# 079 · Churn model ignores the "spend bucket" feature after one wholesale account signs up

## Problem
A subscription retailer's churn model uses a `spend_bucket` feature: monthly
spend cut into 10 bins, fitted on each retraining run. After a wholesale
customer joined and spent 200,000 in a month (typical customers spend about
400), the next retrained model got worse on the holdout set. Feature importance showed
`spend_bucket` near zero. The retention team's "high spenders" campaign,
which targeted buckets 7-9, went to one account.

## Root cause
The pipeline built **equal-width** bins between the column's min and max. The
outlier stretched the range to about 0-200,000, so every bin was about 20,000
wide. In the reproduction (10,000 customers, median spend 404), 9,999
customers land in bin 0, 8 bins are empty and the wholesaler sits alone
in bin 9. A feature that has the same value for 99.99% of rows tells the
model nothing. Without the outlier, the same code put 45.5% of customers in
the fullest bin, which is why nobody noticed earlier.

## Solution
`quantile_edges` puts the inner edges at the 10th, 20th … 90th percentiles of
the training data (linear interpolation, the same rule as numpy's default):
- Each bin holds exactly 1,000 of the 10,000 customers in the reproduction.
- Adding or removing the outlier moves no edge by more than 1.0, because
  one value shifts a quantile by at most one position.
- Repeated edges are merged, and so is any edge equal to the minimum.
  A column with 600 zero-spend customers gets bins of
  `[600, 100, 100, 100, 100]` instead of empty bins.
- `assign_bin` uses `bisect_right`, so serving-time values below or above the
  training range fall into the first or last bin instead of failing.

## Trade-offs
- Quantile bins hide magnitude: the wholesaler and a customer spending
  2,000 share the top bin. If extreme spenders matter, add a separate
  `is_wholesale` flag or a log-scaled raw spend feature.
- Edges must be stored with the model and reused at serving time. Refitting
  them on serving data causes training/serving skew.
- Alternatives: clip at the 1st/99th percentile and then use equal width,
  bin on `log1p(spend)`, or let tree models split the raw value themselves.
- With heavy ties you get fewer than 10 bins, so downstream code must not
  assume a fixed bin count.

## Run
```bash
python -m unittest -v test_solution.py
```
