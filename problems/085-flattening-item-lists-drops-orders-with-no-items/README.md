# 085 · Order count in the finance report was 3% below the orders table, and the "cancelled by stock-out" tile showed 0%

## Problem
A grocery delivery app stores orders in a nested table: order-level fields
(id, delivery fee) plus an `items` array. A nightly job flattens the table to
one row per item and builds the daily dashboard from those rows: order count,
item revenue, delivery fee revenue, and the share of orders that ended up
with no items because every product was out of stock.

Finance noticed the dashboard's order count was always a few percent below
the orders table, and delivery fee revenue did not match the payment
provider. Operations, meanwhile, saw a "fully cancelled by stock-out" rate of
exactly 0% during a week of severe supply problems, so nobody escalated.

In the reproduction (10,000 orders, about 3% emptied by stock-outs, a
$4.99 delivery fee), the original job reports **9,699 orders**, **$48,398.01**
of delivery fees and **0** empty orders. The true numbers are **10,000
orders**, **$49,900.00** of fees and **301** empty orders.

## Root cause
A plain explode turns each array element into a row. **An empty array has no
elements, so its order produces no rows at all** and silently leaves the
dataset, together with its order-level fields. It behaves like an inner join
between orders and items. The orders that vanish are not random: they are
exactly the stock-out orders the operations tile is supposed to count, so the
metric can never be anything but 0%.

## Solution
`solution.py`:

- **Outer flatten.** `flatten_keep_empty` emits one placeholder row
  (`sku=None`, quantity and price 0) for an order with no items, like
  Spark's `explode_outer` or `pandas.explode`, which keeps empty lists as NaN.
  The placeholder adds nothing to item revenue but keeps the order id and fee.
- **Order-level fields once per order.** `build_report` takes the delivery fee
  once per order id, because it repeats on every item row (summing it per row
  would be the join fan-out bug from problem 012).
- **Reconcile before publishing.** `reconcile` compares the set of order ids
  before and after flattening and raises `ReconciliationError` if any are
  missing, so a future plain explode fails loudly instead of under-reporting.

## Trade-offs
- Every consumer of the flattened table must now handle placeholder rows
  (`sku is None`); a careless `count(*)` of item rows would count them as
  items. An alternative is to keep order-level metrics on the unflattened
  orders table and use the flattened table only for item metrics.
- Reconciling by order id needs the full id set in memory; at larger scale
  compare counts per partition, or an anti-join, instead.
- The same trap exists for every nested field (tags, payments, addresses)
  and for `LATERAL VIEW` / `CROSS JOIN UNNEST` in SQL; their outer variants
  (`LATERAL VIEW OUTER`, `LEFT JOIN UNNEST ... ON TRUE`) keep the parent row.

## Run
```bash
python -m unittest -v test_solution.py
```
