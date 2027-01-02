# 147 · Daily refund rate showed 140% a week after Black Friday and under 1% on Black Friday itself, because refunds were divided by orders placed on the refund day

## Problem
An online fashion retailer's operations dashboard shows a daily refund rate,
and the customer-care team staffs its returns desk from it. In the week after
Black Friday the chart went haywire: **140%** of orders refunded on 2 December,
**120%** on 4 December and **20%** on the quiet days in between, while Black
Friday itself showed **0.67%**. The merchandising team used that number to
claim the sale's discounted stock "never comes back" and planned a bigger sale
with the same products; meanwhile care leads escalated a "refund spike" that
was simply the expected Black Friday returns.

The period in the tests covers 16 November to 6 December: 8,300 orders and 505
refunds. Normal days have 400 orders with 5% refunded a week later. Black
Friday (27 November) has 3,000 orders with 8% refunded: 120 after 5 days and
120 after 7. After the sale, traffic drops to 100 orders a day.

## Root cause
The metric was `refunds issued on day D / orders placed on day D`. Refunds
come days after the order, so the numerator and the denominator describe
different customers. On 2 December, 120 Black Friday refunds and 20 refunds
from a normal 400-order day landed on top of only 100 new orders, giving 140%.
On Black Friday the 20 refunds that arrived (from an ordinary day a week
earlier) were divided by 3,000 sale orders, giving 0.67%. Any change in daily
volume shifts the rate in the wrong direction; the first week of the chart
even showed 0% simply because no refunds had arrived yet.

## Solution
- `cohort_refund_rates` joins every refund back to its order and counts it in
  the **order date's cohort**: refunded orders from day D / orders from day D.
  Black Friday now shows **8%** and 2 December shows its own **5%**; no cohort
  can exceed 100%.
- Refunded orders are counted as a set, so two partial refunds of one order
  count once.
- Each cohort carries `is_final`: it only becomes true once
  `REFUND_WINDOW_DAYS` (14) have passed since the order date. Asked on
  2 December, Black Friday shows **4%** (only the first 120 refunds have
  arrived) and is flagged not final; only 3 of 17 cohorts are final.
  `final_cohorts` gives the rows safe to report as settled.
- Refunds after the window or after `as_of` are not counted, so a final rate
  never changes later and the report can be rebuilt for any past date.
- A refund for an unknown order, or dated before its order, raises
  `ValueError` instead of silently lowering the rate.

## Trade-offs
- The cohort rate is late by design: yesterday's rate is not final for two
  weeks. For staffing, a separate "refunds issued per day" count is still
  useful, just not as a rate over the same day's orders.
- Immature cohorts can be shown with a projection (e.g. multiply by the
  share of refunds usually in by that age), but the projection must be
  labelled as such and checked against final values.
- Cutting refunds at the policy window hides exceptions granted by customer
  care; track those separately if they matter.
- The join needs the order date for every refund, so the refunds feed must
  keep the order id; the fix fails loudly when it does not.

## Run
```bash
python -m unittest -v test_solution.py
```
