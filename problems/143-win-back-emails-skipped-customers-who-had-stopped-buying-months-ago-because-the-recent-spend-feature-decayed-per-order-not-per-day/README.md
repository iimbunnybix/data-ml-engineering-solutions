# 143 · Win-back emails skipped customers who had stopped buying months ago, because the "recent spend" feature decayed per order, not per day

## Problem
An online pet-food shop runs a monthly win-back campaign: customers with
more than $1,000 of lifetime spend whose `recent_spend` feature has fallen
below $50 get a discount offer. The campaign's numbers kept getting worse,
and an analyst found that most customers who had cancelled their auto-ship
months earlier had **never** received it. The lapsed customers the campaign
existed for were invisible to it.

In the tests two customers place the same ten $120 orders a month apart.
One's last order was 125 days before the campaign, the other's 5 days
before. The original feature gives **both exactly 116.61**, so the lapsed
customer looks active and gets no offer.

## Root cause
`recent_spend` was an exponential moving average updated once per order:
`new = 0.3 * amount + 0.7 * old`. The decay step happens **per order**, not
per unit of time:
- When a customer stops ordering, nothing updates the value, so it stays at
  its last level forever.
- The gap between orders never enters the formula, so a burst of orders in
  one week and the same orders spread over a year give the same value.

The pipeline treated "events" as if they arrived at a fixed rate, which is
only true for evenly sampled data such as a daily metric.

## Solution
- `recent_spend(orders, as_of_day)` weights each order by its **age** at the
  as-of date: `amount * 0.5 ** (age / 30 days)`. An order counts half after
  30 days and a quarter after 60. The feature keeps falling while the
  customer is silent: the lapsed customer now scores **13.35** and gets the
  offer, while the active one scores **213.61** and does not.
- Orders after `as_of_day` are ignored, so the feature can be computed for
  any past date without leaking the future into training data.
- `DecayedSpend` is the streaming form: it stores one value plus the day it
  was last updated, decays it to the new order's day before adding, and
  decays it again when read. It produces the same numbers as the batch
  function, so online and offline features agree.

## Trade-offs
- The half-life is a modelling choice; it should come from how long
  customers usually go between orders (a few purchase cycles), and
  different products may need different values.
- A decayed sum mixes "how often" and "how much". Keeping a decayed order
  count alongside it lets a model tell many small orders from one large one.
- The streaming version needs orders in time order; late events have to be
  replayed in batch (it raises instead of silently computing a wrong value).
- Plain windowed sums ("spend in the last 90 days") are easier to explain
  but drop a customer's whole history at the window edge.

## Run
```bash
python -m unittest -v test_solution.py
```
