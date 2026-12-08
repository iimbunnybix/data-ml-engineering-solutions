# 098 · Backtest said the merchant-risk rule caught 100% of fraud; live it caught about half and most flags were false alarms

## Problem
A payments risk team built a rule on a daily merchant feature,
`fraud_reports` ("confirmed fraud reports for that merchant on day D"):
flag any payment at a merchant with at least one report. The feature comes
from a nightly batch job; the row for day D lands in the feature store at
about 06:00 on day D+1. The backtest over a month of payments reported 100%
recall and 50% precision, so the rule went live and the manual-review team
was sized from those numbers. Live, it caught roughly half the fraud, and
almost three out of four flags were legitimate payments: compromised
merchants were flagged a day late, after the attack had already moved on.

In the tests' synthetic month (20 merchants, one payment every 2 hours,
each merchant compromised 3 days in every 10, half its payments fraud on
those days), the backtest scores recall 100% / precision 50%, and the same
rule scored with what was actually readable at payment time gets recall
53.3% / precision 27.8%.

## Root cause
**The point-in-time join used the feature's event time, not the time it
became available.** The backtest picked, for each payment, the latest row
with `feature_date <= payment time`. Day D's row has `feature_date` =
midnight of day D, so a payment at 14:00 on day D was joined to the full
day's fraud count, including frauds that happened after it and a total
that would not be written until the next morning. The join was "point in
time" on paper but still leaked the future, because a batch feature is
only real once it has been published.

## Solution
`available_feature_value` joins on `published_at`: it picks the most recent
row (by `feature_date`) whose `published_at <= payment time`. A 14:00
payment on day D sees day D-1; a 04:00 payment sees day D-2, because day
D-1's job has not landed yet. Rows that were published late, or never,
are handled the same way the live scorer experienced them. The backtest
built this way reproduces the live recall and precision exactly in the
simulation.

`build_feature_rows` stamps every row with when it became readable; in a
real pipeline that is the feature store's write/commit time, recorded by
the job, not computed from the date.

## Trade-offs
- It needs a trustworthy `published_at` per row. If the store overwrites
  rows in place (backfills, re-runs), keep every version with its own
  publish time, or the backtest sees a corrected value the live system
  never had.
- When history has no publish times, a fixed assumed lag (e.g. "+1 day 6
  hours") is a reasonable fallback, but it misses late or failed runs.
- The honest numbers are worse. The real fix for this rule is a fresher
  feature (streaming counts over the last hour); the backtest only tells
  you so if it joins on availability.
- Scanning all rows per payment is O(rows) for clarity; at scale, sort rows
  by `published_at` and do an as-of merge per merchant.

## Run
```bash
python -m unittest -v test_solution.py
```
