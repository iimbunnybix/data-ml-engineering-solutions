# 144 · The retargeting campaign was credited with sales made before anyone clicked its ads, because attribution joined the nearest click in either direction

## Problem
A fashion retailer's marketing dashboard credits every purchase to one
campaign and is used to split the monthly ad budget. After a retargeting
campaign launched, it quickly became the "best" channel and the email team's
budget was cut. Then someone noticed that retargeting was being credited
with orders from customers who had **never clicked a retargeting ad before
buying**. The ads were being shown to people who had just bought something,
and some of them clicked.

In the tests four purchases are attributed. The original join gives
retargeting **2 of the 4** purchases. Both of those clicks happened **after**
the purchase (one 30 minutes later, one an hour later).

## Root cause
The attribution job matched each purchase to the same user's click with the
smallest `abs(purchase_time - click_time)`. The absolute value treats a click
an hour after the purchase as closer than the email click a day before it.
A click cannot cause a purchase that already happened, but the join had no
idea of direction:
- order-1: email click 24 hours before, retargeting click 1 hour after: the
  retargeting click "wins".
- order-3: no click before the purchase at all, retargeting click 30
  minutes after: the order is credited to retargeting instead of staying
  unattributed.

The same "nearest match" join also had no window, so a click 10 days
before still took credit.

## Solution
`fixed_attribute` does a **backward as-of join**:
1. Group clicks per user and sort them by time.
2. For each purchase, binary-search for the **latest click at or before**
   the purchase time (`bisect_right`, so a click in the same second counts).
3. Credit it only if it is inside the 7-day attribution window (inclusive);
   otherwise the purchase is `(unattributed)`.

On the test data the credit becomes email 2, unattributed 2, retargeting 0.

## Trade-offs
- Last-click attribution ignores every earlier touch; multi-touch models
  share the credit, but they need this same "before the purchase" rule.
- Unattributed purchases now show up as their own row. That is honest, but
  stakeholders used to every sale having a campaign need it explained.
- Clicks and purchases come from different systems whose clocks can differ
  by seconds; a small tolerance is sometimes allowed, but never minutes.
- Even correctly attributed retargeting often reaches people who would have
  bought anyway; only a holdout experiment measures true lift.

## Run
```bash
python -m unittest -v test_solution.py
```
