# 122 · Daily revenue in the warehouse was off by hundreds of dollars because amounts were stored as float32

## Problem
An online retailer's pipeline loads every order into the warehouse, and finance reads daily
revenue from it. To halve the size of the largest fact table, an engineer changed the
`amount` column from a 64-bit type to **float32**, and the daily job summed it with a float32
accumulator (the column's own type). Every row-level spot check still matched the payment
system, but the daily totals finance reconciled against the payment provider's settlement
report stopped matching — by different amounts every day — and month-end close was delayed
while people hunted for "missing" orders that did not exist.

In the tests, one busy day of 200,000 orders between $1 and $500 totals **$50,144,935.65** in
the source system. The float32 pipeline reports **$50,145,724.00**, which is **$788.35** too
high. Large B2B invoices go wrong on their own row: $131,072.37, $250,000.01 and
$999,999.99 are all stored as values that no longer round back to the right cents
($999,999.99 becomes exactly $1,000,000).

## Root cause
float32 has a 24-bit significand: about 7 significant decimal digits. The gap between
neighbouring float32 values grows with the magnitude — it is 1/64 dollar around $250,000 and
4 dollars around $50 million. So:
- **On write**, amounts above about $131,072 (2^17) have steps bigger than a cent and are
  rounded to the wrong cents.
- **On sum**, once the running total is in the millions, every order added to it is rounded
  to a multiple of several dollars. The errors do not cancel out reliably, so the total
  drifts by hundreds of dollars a day while every individual row still looks right.

## Solution
- **Store integer minor units.** `store_cents` writes cents into an 8-byte integer column.
  Integers are exact up to 2^63, so storage and summing never round. (A `DECIMAL(18,2)`
  column is the equivalent in a SQL warehouse.)
- **Sum with integers.** `daily_total_cents` adds integers, so the total equals the source
  exactly: $50,144,935.65.
- **Reconcile before publishing.** `publish_daily_revenue` compares the warehouse total with
  the source total and raises `ReconciliationError` on any difference, even one cent or one
  dropped row. Exact arithmetic is what makes a zero-tolerance check possible.

## Trade-offs
- An 8-byte integer is twice the size of float32. Columnar compression usually shrinks
  integer cents well, which is a better way to save space than a lossy type.
- Currencies differ in minor units (JPY has 0 decimals, KWD has 3); store the currency and
  its exponent with the amount, not a hard-coded 100.
- Prices with sub-cent precision (fuel, FX, unit prices) need more decimal places; use a
  decimal type with enough scale rather than cents.
- Even float64 is not exact (see problem 034 on summation order); keep floats for
  measurements and ML features, not for money that must reconcile.

## Run
```bash
python -m unittest -v test_solution.py
```
