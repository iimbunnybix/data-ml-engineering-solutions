# 109 · Lookalike audience for our best customers was nearly half lapsing customers, matched on spend alone

## Problem
An online retailer builds "lookalike" audiences for its loyalty campaign: for
each of its best customers, find the 20 most similar customers with
k-nearest neighbours and send them the premium offer. Similarity uses four
features: yearly spend in dollars, orders per month, days since the last
order and average review rating.

The campaign converted far worse than planned. When an analyst opened the
audience, many "lookalikes" of frequent, recent, happy buyers had not ordered
in months and rated the shop poorly. In the simulation in the tests (2,000
customers, half loyal and half lapsing, with spend spread evenly from $500 to
$50,000 in both groups), only **56%** of the lookalikes of 50 loyal seed
customers were loyal themselves: barely better than picking at random (50%).
The offer budget was effectively spent on a random sample.

## Root cause
The search used plain Euclidean distance on the raw feature values. Spend
varies by tens of thousands of dollars, orders per month by single digits
and rating by fractions of a point, so the spend difference is hundreds or
thousands of times larger than any other term in the distance. The nearest
neighbours were simply the customers with the closest spend; a customer who
spent $50 more but ordered once in 200 days counted as "closer" than one who
spent $500 more and ordered every few days. Distance-based methods (kNN,
k-means, cosine similarity on raw values) all have this property: units
decide the weights unless you decide them yourself.

## Solution
- `fit_standardiser` learns each feature's mean and standard deviation from
  the customer base, and `Standardiser.transform` rewrites every value as
  "standard deviations from the average customer". Every feature now
  contributes on the same scale.
- The scaler is fitted once and reused for both the seed and the candidates,
  so a query is measured with the same ruler as the population. Persist it
  next to the audience job rather than refitting on each query batch.
- A feature that is identical for everyone gets a deviation of 1.0 instead of
  dividing by zero; it cannot separate customers anyway.
- With scaled features, 100% of the lookalikes of the same 50 seeds are
  loyal customers.

## Trade-offs
- Standardising gives every feature equal weight, which is a choice too. If
  the business cares more about recency than rating, multiply the scaled
  features by explicit weights, or learn a metric from labelled pairs.
- Mean and standard deviation are pulled by outliers (one $2M wholesale
  account). Robust scaling (median and interquartile range) or a log
  transform of spend is safer for heavy-tailed money columns.
- The scaler must be refitted as the customer base changes and versioned
  with the audience; a stale scaler quietly re-weights features.

## Run
```bash
python -m unittest -v test_solution.py
```
