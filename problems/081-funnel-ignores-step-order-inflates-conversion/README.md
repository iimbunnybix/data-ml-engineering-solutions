# 081 · Dashboard said 38% of product viewers bought, but the checkout A/B test planned on it found nothing like that

## Problem
An online shop's growth dashboard showed the monthly funnel
"view product → add to cart → purchase". For months it reported that about
**38%** of users who viewed a product went on to buy. The checkout team sized
an A/B test on that rate and planned for 14,000 conversions a week. The test
saw about a third of that, and the experiment had to be re-planned and run
for three times longer. Finance had also used the rate in a revenue forecast.

## Root cause
`naive_funnel_counts` counted a user for a step if they had that event
**anywhere in the month**, then divided the purchase count by the view count.
Nothing checked that the steps happened in order or that the purchase
belonged to the visit:
- repeat customers buy through "buy again" without viewing the product
  page, and half of them open the page a day later to check delivery. They
  count as "viewed" and "purchased";
- a purchase three weeks after an unrelated view counts the same as one
  minutes later.

In the reproduction (1,000 browsing users plus 300 repeat buyers, seeded),
the naive funnel reports `1150 → 626 → 441`, a **38.3%** conversion rate.
Counted in order within 7 days it is `1150 → 326 → 141`, **12.3%**.

## Solution
`funnel_counts`:
1. groups events per user and sorts them by time. Trackers deliver events
   out of order, and a funnel only makes sense on each user's own timeline.
   On equal timestamps funnel order breaks the tie;
2. starts a funnel attempt at each `view_product` and advances one step at a
   time, only on the next expected step, and only while the event is within
   `CONVERSION_WINDOW` (7 days) of that view;
3. keeps the user's best attempt, so a fresh view after an expired one
   starts a new window;
4. counts a user at every step up to the deepest one reached, so the counts
   can only shrink step by step.

## Trade-offs
- The result depends on the window. 7 days fits this shop; a car dealer
  would need months. Report the window next to the number.
- This is a "strict order, intermediate events allowed" funnel. Some teams
  want "no other step in between" or "any order"; each answers a different
  question, so the definition must be written down.
- Repeat buyers are real revenue that this funnel deliberately excludes.
  They need their own metric, not a hidden place in this one.
- Trying every view is O(views × events) per user. That is fine for normal
  users but can be slow for bots with thousands of views; filter bots first
  or cap the events per user.

## Run
```bash
python -m unittest -v test_solution.py
```
