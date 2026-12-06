# 094 · Every retrain of the click-trained search ranker put the same old products back at the top

## Problem
An online store's search team replaced its hand-tuned product ranking with a
score learned from click logs: each product's click-through rate (clicks /
impressions) on a query's results page. The new launches and better-reviewed
products that merchandising had added lower down never rose, and each weekly
retrain reproduced almost exactly the legacy order. A/B tests of "new" rankers
showed no gain, and merchandising escalated that products customers clearly
preferred in surveys were stuck on the bottom half of the page.

The reproduction shows one results page of 10 products. The legacy order puts
the five most relevant products at the bottom; users look at position *p*
with probability 1/*p*; 90,000 sessions see the legacy order and 10,000 see a
shuffled page (seed 42). Ranked by plain click rate, **item-0** (clicked 20% of
the times it is seen) scores **0.186** and stays first, while **item-9**
(clicked 54% of the times it is seen) scores **0.065** and comes third,
behind item-1. With position-debiased scores the ranking becomes item-9,
item-8, item-7, ..., the true order of relevance for the top five.

## Root cause
A click needs two things: the user **looks** at the result, and then finds
it relevant. How often users look depends mostly on the position, not the
product. Plain click rate multiplies relevance by the examination rate of
wherever the old ranking happened to put the item, so it measured the
legacy ranking's layout. Training on it and serving the result fed the same
positions back into the next week's logs, a self-reinforcing loop.

## Solution
- **Measure position bias with a little randomization.** A small slice of
  traffic (10% here) sees the results shuffled. In that slice every position
  sees the same mix of products, so the click rate at position *p* divided by
  the rate at position 1 estimates how likely users are to look at position
  *p* (`estimate_propensities`). On the fixture it gives 0.499 for position 2
  and 0.091 for position 10, against the simulated 0.5 and 0.1.
- **Inverse propensity scoring.** `ips_item_ctr` divides an item's clicks by
  its *expected examinations* (the sum of propensities over its impressions),
  which equals weighting each click by 1 / propensity. A click from position
  10 counts about ten times as much as a click from position 1.
- **Clip small propensities** at 0.05 so a few lucky clicks deep in the list
  cannot produce huge, noisy scores.
- `naive_item_ctr` keeps the original scoring for comparison.

## Trade-offs
- Randomized traffic costs some user experience and revenue; teams often
  shuffle only adjacent pairs (swap interventions) or estimate propensities
  from natural variation when the same item appears at different positions.
- The 1/propensity model assumes examination depends only on position.
  Attractive thumbnails, ads, and the "user stops after a good click" effect
  (cascade behaviour) break that assumption; click models like the cascade or
  DBN model handle them better.
- Clipping adds bias for very deep positions, and items that were never shown
  still have no data: exploration is needed to learn about them at all.
- Propensities drift with UI changes (a new layout, mobile vs desktop), so
  they must be re-estimated per surface and after redesigns.

## Run
```bash
python -m unittest -v test_solution.py
```
