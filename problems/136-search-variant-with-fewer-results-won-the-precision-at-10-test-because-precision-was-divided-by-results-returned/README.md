# 136 · Search variant with fewer results won the precision@10 test, because precision was divided by the number of results returned

## Problem
An online shop's search team evaluates every ranking change offline on a set of labelled
queries before running an A/B test. A new "high-confidence" retrieval variant returned
only the results it was very sure about: between zero and three per query. On the
evaluation dashboard its precision@10 jumped from 0.49 to 0.77, the biggest win the team
had ever recorded, and it went straight to production. Within days, the share of
searches ending on an empty page rose sharply, shoppers saw far fewer relevant products,
and search-driven revenue fell until the variant was rolled back.

## Root cause
The evaluation code computed precision@10 per query as
`relevant results / results returned`, and skipped queries that returned nothing to
avoid dividing by zero. Under that formula a variant that shows one relevant product
and nothing else scores a perfect 1.0, and an empty page does not count at all. Both
effects reward showing less. On the 200 simulated queries the baseline (ten results
each) scores 0.487 and the strict variant 0.771 with the naive formula, although the
strict variant shows the user only about a fifth as many relevant products.

## Solution
`precision_at_k` uses the standard definition: relevant results among the top `k`
divided by `k`, averaged over **all** queries. Empty slots count as not relevant, and a
query with no results scores 0 instead of vanishing from the average.
- On the same data the baseline scores 0.487 and the strict variant 0.106, so the
  ranking of the two variants flips to the right order.
- When every query fills all ten slots the two formulas agree (tested on the baseline),
  so earlier results for full-page variants stay valid.
- `evaluate` reports precision@k, recall@k and the zero-result rate together: the strict
  variant's recall@10 is 0.106 against 0.487 and 29% of its result pages are empty
  against 0%. A ship decision should never rest on one number.

## Trade-offs
- With precision over `k` slots, a query that has only three relevant products in the
  whole catalogue can score at most 0.3. Report R-precision (precision at `R`, the
  number of relevant documents) or NDCG if that bothers you; both normalise per query.
- Some products deliberately show fewer results (a "did you mean" page, exact SKU
  search). Evaluate those query classes separately rather than bending the metric.
- Offline labels are incomplete: unlabelled results count as not relevant, which
  penalises variants that surface good but unjudged products. Pool and label the top
  results of every variant before comparing them.
- The zero-result rate and recall need labels or logs the team may not have for every
  query; track the zero-result rate in production either way, since it needs no labels.

## Run
```bash
python -m unittest -v test_solution.py
```
