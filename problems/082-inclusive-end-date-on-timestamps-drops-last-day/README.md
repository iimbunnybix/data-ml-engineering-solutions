# 082 · November revenue report came in 9% short because every Cyber Monday order was missing

## Problem
An e-commerce company's finance team gets an automated monthly revenue
report on the 1st. The November 2026 report was about 9% below the
dashboards the trading team had watched all month. The gap was traced to
one day: **Monday 30 November, Cyber Monday, the busiest day of the month,
had zero orders** in the report. The CFO's board pack had to be redone,
and the trust in automated reports took a hit.

## Root cause
The job selected orders with
```sql
WHERE created_at BETWEEN '2026-11-01' AND '2026-11-30'
```
`created_at` is a timestamp, so `'2026-11-30'` means **2026-11-30
00:00:00**, and `BETWEEN` is inclusive of that one instant only. Everything
later on the last day falls outside the range. The Python re-implementation
(`naive_orders_between`) compared ISO strings and behaves the same way:
`"2026-11-30 10:00:00" <= "2026-11-30"` is false because a longer string with
the same prefix sorts after it. String comparison also depends on the
separator (`' '` sorts before `'T'`), and two exporters used different ones.

In the reproduction (30 orders a day, 90 on Cyber Monday), the naive filter
finds **870 of 960** November orders. All 90 missing orders are from
30 November: **8,414.00 of 95,497.00** revenue (8.8%).

## Solution
- `day_range` turns an inclusive *date* range into a **half-open timestamp
  range**: `[first_day 00:00, day after last_day 00:00)`. This covers every
  moment of the last day at any precision, which `<= 23:59:59` would not
  (it misses `23:59:59.5`).
- `orders_between` parses timestamps with `datetime.fromisoformat`, so `' '`
  and `'T'` separators give the same value, and compares datetimes, not
  strings.
- Timestamps with a UTC offset are rejected: this data is UTC without an
  offset, and silently mixing aware and naive values would raise later or
  shift rows across the day boundary.

The SQL equivalent is
`created_at >= '2026-11-01' AND created_at < '2026-12-01'`.

## Trade-offs
- Half-open ranges must be used everywhere, including in dashboards; a
  mix of conventions still produces mismatched totals.
- "A day" here is a UTC day. A business that reports in local time must
  build the range from local midnights converted to UTC, not from UTC
  dates.
- Parsing every timestamp is slower than a string compare. In a database,
  keep the column a real timestamp type and let the index serve the
  half-open range.

## Run
```bash
python -m unittest -v test_solution.py
```
