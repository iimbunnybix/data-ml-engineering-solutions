# 142 · The revenue-drop alert paged finance every March 1st and stayed silent through a real 10% fall, because it compared raw monthly totals

## Problem
An online shop's finance team gets a page when a month's revenue falls more
than 8% below the previous month's. The check runs on the 1st of each month
over the warehouse's monthly revenue table.

It paged every year on March 1st, for February. Everyone learned to ignore
the "February alert". Then in October 2026 a payment provider silently
declined one card type for the whole month, cutting daily revenue by 10%,
and the alert did not fire at all; the loss was found weeks later in a
reconciliation.

The tests simulate two years of steady revenue ($10,000 a weekday, $14,000
a weekend day, ±2% noise). Comparing raw totals, February 2025 shows
**-9.2%** and February 2026 **-9.9%**, both pages, with no change in the
business. With the October incident added, October's total is only
**-5.8%** below September's, under the threshold, so nobody was paged.

## Root cause
A monthly total is revenue per day **times the number of days in the
month**, and months have 28 to 31 days. Going from 31 days to 28 is a 9.7%
fall in the total with no change at all, more than the 8% threshold. Going
from a 30-day month to a 31-day month adds 3.3%, which hid most of a real
fall. The same mistake makes month-to-date numbers useless: ten days of
April compared with all of March always looks like a collapse.

## Solution
- `monthly_totals` keeps, for each month, both the revenue and the number
  of days that actually have data (`days_covered`).
- `average_daily_revenue` divides by those days, and `daily_rate_change`
  compares the two months' revenue per day. February with the same daily
  revenue as January now shows 0% change.
- On the simulation the fixed alert never pages for steady business (month
  to month changes stay between -2.6% and +3.0%) and pages exactly once,
  for October 2026 at **-8.9%**.
- Because it uses the days covered, a month-to-date figure compares fairly
  with a full month, and `is_complete` tells a dashboard whether a month is
  missing days (a broken load) rather than letting a gap look like a drop.

## Trade-offs
- Days are not all equal: the October drop shows as -8.9% rather than -10%
  because October and September have a different mix of weekdays and
  weekends. Where that mix matters, compare against an expected value built
  from weekday averages, or compare with the same month last year.
- Seasonality (December peaks, January dips) is not removed by per-day
  averages; a forecast-based expectation or year-over-year comparison
  handles it better than month-over-month.
- A monthly check is slow to detect anything; the October incident would
  have been visible within days on a daily check against a weekday-aware
  baseline, with the monthly comparison kept for reporting.

## Run
```bash
python -m unittest -v test_solution.py
```
