# 146 · Revenue from orders with no sales channel vanished from the channel report, because the group-by silently dropped missing keys

## Problem
An online retailer's finance team reads a weekly "revenue by sales channel"
report (web, app, store). The week after a checkout release, total revenue
in the report fell by about a quarter and the app channel disappeared
entirely. Finance escalated a "sales collapse" to leadership, and marketing
paused app campaigns, before anyone checked the orders table: order volume
and payments were normal.

In the test week there are 1,000 orders worth **40,775.00**: 500 web orders,
200 store orders and 300 app orders. The release stopped sending the channel
for app orders, so it arrived as `None`, `NaN` (from a CSV round-trip) or an
empty string. The report showed **31,100.00**; **9,675.00** of revenue was
simply gone.

## Root cause
The report grouped orders by channel with a group-by that skips rows whose
key is missing, just like pandas' default `groupby(..., dropna=True)` and
`value_counts()`. Nothing errors and nothing warns: the rows are not in any
group, so their revenue is not in any total. Once the channel went missing
upstream, a data-quality problem turned into a silent revenue loss in the
report. `NaN` makes it worse: `NaN == NaN` is false, so code that tries to
compare with it never finds it.

## Solution
- `is_missing` treats `None`, `NaN` and blank strings as missing, with an
  explicit `math.isnan` check instead of `==`.
- `revenue_by_channel` puts every missing key into an explicit
  `"(missing)"` bucket, so the lost revenue shows up as its own row
  (9,675.00 here, 23.73% of revenue via `missing_share`) and channel names
  are trimmed so `" web "` joins `"web"`.
- `reconcile` compares the report total with the source total computed
  separately, using `Decimal` so the comparison is exact. Any difference
  (dropped or duplicated rows) raises `ReconciliationError` and the report
  is not published.

## Trade-offs
- A "(missing)" row is honest but not an answer: someone still has to fix
  the checkout and backfill the channel. Alerting when `missing_share` jumps
  gets that started on day one instead of at month end.
- Reconciliation only proves totals match. Rows moved to the wrong channel
  still add up; per-channel checks against another source (e.g. the
  payment provider's channel tags) catch that.
- Exact equality works for `Decimal`; with floats the check needs a small
  tolerance, which can hide a few lost cents.
- In pandas the same fix is `groupby(..., dropna=False)` plus a
  `fillna("(missing)")`, and the same reconciliation after the aggregate.

## Run
```bash
python -m unittest -v test_solution.py
```
