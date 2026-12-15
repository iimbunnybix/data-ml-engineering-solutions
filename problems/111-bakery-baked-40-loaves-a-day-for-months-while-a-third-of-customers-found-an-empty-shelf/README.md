# 111 · Bakery baked 40 loaves a day for months while a third of customers found an empty shelf

## Problem
A bakery chain forecasts tomorrow's production per product from the average
units sold in the last 14 days. Demand for a new sourdough grew from 40 to
about 60 loaves a day after a local newspaper article. The system kept ordering
40, and the dashboard looked perfect: no waste and a forecast that matched
sales every day. Staff reported that the shelf was empty by the afternoon.

In a 180-day simulation with a true demand of 60 loaves a day, the order is
still **40 at the end**, and **33.6%** of demand (3,641 loaves) is lost.

## Root cause
Sales are not demand. Sales can never be higher than stock, so on a sold-out day
the record says only "at least 40 people wanted one". The forecast read it as
"exactly 40" (statisticians call such data *censored*). As stock was set from
past sales and sales were limited by stock, the forecast could never rise above
its own earlier value. Good accuracy figures hid this, because the forecast was
compared with the same limited sales.

## Solution
- Record when the shelf became empty (`minutes_in_stock`).
- `demand_from_time_in_stock` divides units sold by the **minutes the product
  was available**, then scales to a full opening day. Selling 20 loaves in half
  a day means a demand of 40, not 20.
- A day without any stock adds neither units nor minutes, so it is ignored. A
  full day with zero sales still counts as real, low demand.
- If the product was never in stock, the function raises `NoDemandEvidence`
  instead of forecasting zero, which would remove the product forever.

In the same simulation the order grows to **62** and lost demand falls to
**7.4%**. Over 500 days that nearly all sell out at 40 loaves, the old estimate
is 40.0 and the new one 60.7.

## Trade-offs
- Scaling assumes customers arrive evenly over the day. Bakeries are busier in
  the morning, so use a typical hourly sales curve from days that did not sell
  out, and divide by the share of demand covered instead of minutes.
- Some demand is still lost, because the order is set to the *average* demand.
  Add safety stock based on the cost of waste and of a lost sale.
- It needs a reliable sell-out time. Without stock events, the time of the last
  sale on a sold-out day is a usable substitute.
- Simply dropping sold-out days is tempting but wrong: those are the
  high-demand days, so the remaining average is too low.

## Run
```bash
python -m unittest -v test_solution.py
```
