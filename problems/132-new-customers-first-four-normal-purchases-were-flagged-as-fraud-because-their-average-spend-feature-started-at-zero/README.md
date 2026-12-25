# 132 · New customers' first four normal purchases were flagged as fraud because their average-spend feature started at zero

## Problem
A grocery-delivery app's fraud rules include "flag a card payment above 3× the
customer's typical spend". Typical spend is a feature in the feature store: an
exponential moving average (EMA) of the customer's past payments with a smoothing
factor of 0.1, updated after every payment. After a big new-customer campaign, the
fraud review queue filled up with first orders from new sign-ups, most of them
perfectly ordinary weekly shops. Flagged payments were held for review, so new
customers' groceries arrived late, and many of them never ordered again.

In the tests a new customer pays 100 every week: payments **1, 2, 3 and 4 are all
flagged**, although every payment is identical.

## Root cause
The EMA was **initialised at 0** and updated as `ema = 0.9 · ema + 0.1 · amount`.
After n equal payments of 100 it is `100 · (1 − 0.9ⁿ)`: 10 after one payment,
40.95 after five. Each payment is compared with the average *before* it, so the
first payment is compared with 0, the second with 10, the third with 19, the fourth
with 27.1 — all below 100 / 3. A customer's "typical spend" stayed far below what
they actually spend for their first several payments, purely because of the zero
start. Every new customer looked like they had suddenly started spending more.

## Solution
- **Bias correction** (`typical_spend`): divide the raw EMA by `1 − 0.9ⁿ`, the total
  weight that real payments have received so far (the same correction the Adam
  optimiser uses). Equal payments now give exactly that amount from the first payment
  on, and newer payments still count more than older ones.
- **No history is unknown, not zero**: with no payments yet the feature is `None`, and
  this rule does not flag; there is nothing to compare against.
- The correction fades away by itself: after 200 payments it changes the value by less
  than one millionth, so long-standing customers are unaffected.
- Only `payments_seen` needs to be stored next to the EMA.

## Trade-offs
- With bias correction, the first payment *is* the typical spend, so a fraudster's
  first large payment is not caught by this rule. It never was caught meaningfully
  (everything was flagged), and first payments need other signals anyway: device,
  velocity, address and card checks.
- Initialising the EMA with the first payment gives the same value for the first step
  but weighs that first payment too heavily for a while; bias correction weights every
  payment as intended.
- A rule based on a ratio to one average ignores spread; a customer with very varied
  baskets may be better served by a deviation-based score or a model.

## Run
```bash
python -m unittest -v test_solution.py
```
