# 095 · The new "you may like" carousel scored 0.60 recall@10 offline, then filled half its slots with things customers already owned and CTR dropped

## Problem
An outdoor-gear store replaced the "you may like" carousel on its home page
with an item-to-item co-occurrence recommender. In the offline report the new
model reached **recall@10 = 0.60**, far ahead of anything the team had tried
before, so it went straight to 100% of traffic. Within a week the carousel's
click-through rate was below the old hand-curated list. Support tickets
read "why are you showing me the tent I bought last month?". Most of the
store's catalogue is durable goods that people buy once.

The reproduction uses 600 users, a catalogue of 1,000 items in 10
categories, and 10 distinct purchases per user over 90 days (seed 7, 80% from
one favourite category). Days 0-59 train the model (3,986 purchases) and days
60-89 are what users bought next (2,014 purchases, 590 users).

| Measurement | Value |
|---|---|
| Original offline recall@10 | **0.603** |
| Slots in the shipped carousel taken by items the user already owns | **51.6%** |
| Share of next-month new purchases the shipped carousel showed | 0.257 |
| Honest offline recall@10 (time holdout, owned items excluded) | **0.327** |
| Same, for the fixed model in production (owned items filtered) | 0.327 |
| Popularity baseline, honest recall@10 | 0.147 |

## Root cause
Two mistakes made each other look fine:

1. **The relevance set included training purchases.** The offline job scored
   each user's top 10 against *everything they ever bought*, including the
   purchases the model had just been trained on. Those items count as hits
   for free.
2. **Candidates were not filtered.** A co-occurrence score (the X^T X matrix)
   has its largest values on the diagonal, so a user's own past purchases
   always rank first. Offline that produced exactly the "hits" from mistake 1.
   Online the same items took half the carousel, and for one-time purchases
   those slots can never earn a click.

The metric was measuring "can the model remember what you bought", not "can
it predict what you will buy next".

## Solution
- `split_by_time` splits by date at a cutoff, not at random, so the model
  only knows the past and is judged on what users do next, as in production.
- `honest_offline_recall` takes the relevance set to be the items a user
  first bought **in the test period**, minus anything they owned in training.
  Candidates also exclude training items. Users with nothing new to find are
  skipped, because recall is undefined for them; if no user is left it raises
  instead of returning a made-up number.
- `CooccurrenceRecommender.recommend` applies the **same exclusion at serving
  time**, so the offline number predicts production. On the fixture the two
  agree (0.327 and 0.327), and the share of new purchases surfaced rises from
  0.257 to 0.327.
- `PopularityRecommender` is reported next to the model. Without a baseline,
  0.60 looked impressive. With the honest metric, the model (0.327) is still
  more than twice as good as "most popular items you don't own" (0.147),
  which is a claim the team can trust.
- `naive_recommend` and `naive_offline_recall` keep the original logic for
  comparison, and `owned_share` measures how much of the carousel is
  already-owned items.

## Trade-offs
- Excluding everything a user owns is wrong for consumables (coffee,
  filters, dog food), where "buy again" is the point. Those need a separate
  repurchase model or per-category rules (exclude a tent for years, coffee for
  a week), and the evaluation has to match whatever the serving rule is.
- A single cutoff gives one estimate, from one season. Rolling several
  cutoffs (walk-forward) gives a spread and catches seasonal effects.
- Recall@k only counts purchases. It ignores items users would have liked but
  never found, and a model that recommends what users would buy anyway gets
  credit without changing anything. Only an online A/B test measures the lift.
- Users who bought nothing new in the test window are dropped from the
  average, so the metric covers active users only. Report how many users
  were evaluated next to the score.
- The popularity baseline here also excludes owned items. Comparing the model
  with an unfiltered baseline would be unfair in the other direction.

## Run
```bash
python -m unittest -v test_solution.py
```
