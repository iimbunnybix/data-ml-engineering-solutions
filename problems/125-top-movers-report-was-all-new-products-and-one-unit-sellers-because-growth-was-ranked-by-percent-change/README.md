# 125 · Top movers report was all new products and one-unit sellers because growth was ranked by percent change

## Problem
A home-goods retailer emails a "Top movers" report every Monday. Buyers use it to reorder
stock for products whose demand is rising. It ranks products by the percent change in units
sold this week compared with last week.

In the first cold week of winter, the top of the report was a mug launched that week, a lamp
that had been retired and sold nothing, and a keychain that went from 1 to 9 units. Scarves,
which went from 120 to 300 units, were not in the top three. Nobody reordered them, they sold
out by Wednesday, and the next delivery was two weeks away.

## Root cause
Percent change divides by last week's units, so it explodes for small baselines:

- From **0 units** the dashboard tool showed infinity. In the tests both the new mug (0 → 40)
  and the retired lamp (0 → 0) get `inf` and sort to the top.
- From **1 unit**, one sale is +100%. The keychain (1 → 9) gets +800% and the sticker
  (2 → 10) +400%, far above the scarf's +150% and the heater's +125%.

The ranking measured "how small was the baseline" more than "how much did demand grow".

## Solution
`build_movers_report` puts every product in exactly one bucket before ranking:

- **New** (0 last week, sales this week): listed separately as new products, sorted by units.
- **Idle** (0 both weeks): not listed at all.
- **Too small** (fewer than `MIN_BASELINE_UNITS = 50` last week): listed separately, not ranked.
- **Rankable**: ranked by percent change; only rising products are risers. Equal percentages
  are ordered by the larger unit gain, then by name, so the report does not change order
  between runs.

On the test week the top three become scarf (+150%), heater (+125%) and blanket (+50%).

## Trade-offs
- The threshold is a judgement call: too high and a fast-growing niche product never shows
  up; too low and noise comes back. Review it against how many units a reorder decision needs.
- An alternative to a hard threshold is to shrink small baselines towards zero change, for
  example `(current - previous) / (previous + k)`, or to rank by a statistical test (a Poisson
  rate test) that accounts for how noisy small counts are. They avoid a cliff at 50 units but
  are harder to explain to buyers.
- Ranking by absolute unit change instead favours products that are already big sellers. Many
  teams show both columns.
- Week-over-week comparisons also swing with holidays and promotions; comparing with the same
  week last year, or with a four-week average, gives a steadier baseline.

## Run
```bash
python -m unittest -v test_solution.py
```
