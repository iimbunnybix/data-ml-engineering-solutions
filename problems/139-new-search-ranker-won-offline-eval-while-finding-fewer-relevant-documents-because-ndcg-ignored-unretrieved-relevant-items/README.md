# 139 · New search ranker "won" offline evaluation with a perfect NDCG of 1.0 while finding fewer relevant products

## Problem
A shop's search team compares rankers offline before an A/B test. Each judged
query has graded relevance labels (3 = perfect, 2 = good, 1 = fair, 0 = not
relevant) and the gate is mean NDCG@10. A new ranker scored a perfect **1.00**
against the current ranker's **0.91**, so it went to the A/B test, where
search conversion dropped and "no results I wanted" feedback rose. For most
queries the new ranker returned one strong product and then unrelated ones.

The tests reproduce it with two queries ("running shoes", "rain jacket"):
the old ranker returns every relevant product in a slightly imperfect order;
the new ranker returns the best product first and then unjudged or
irrelevant items.

## Root cause
The metric normalised each query's DCG by the **ideal DCG of the retrieved
list re-sorted**, not of all relevant documents judged for the query. A list
with one relevant document at rank 1 is already "ideally sorted", so it scores
1.0 no matter how many relevant documents it missed. Missing relevant results
cost nothing; only ordering the retrieved ones mattered. Queries a ranker did
not answer at all were also left out of the average.

## Solution
`ndcg_at_k` in `solution.py`:

1. **Ideal DCG from the full judgments (qrels).** `ideal_dcg_from_judgments`
   sorts every relevant grade for the query and takes the top k, so a
   relevant document the ranker never returned lowers the score.
2. **Graded gain** `2^rel - 1` with the usual `1/log2(rank + 1)` discount.
   Unjudged documents count as 0.
3. **Queries with no relevant documents return `None`** and are listed in the
   report instead of being averaged in as 0 or 1.
4. **A query the ranker skipped scores 0** (an empty result list), so a
   ranker cannot improve its mean by not answering hard queries.

With the fix the old ranker scores **0.910** (0.860 and 0.959 per query) and
the new one **0.594** (0.647 and 0.542), so the evaluation now picks the
ranker that finds what users need. The old metric gave 0.910 vs 1.000.

## Trade-offs
- The score depends on how complete the judgments are. Relevant documents
  nobody judged still count as 0; pooling the top results of several rankers
  for judging, or condensed metrics that skip unjudged documents, reduce that
  bias.
- NDCG mixes "found it" and "ranked it well" into one number. Report recall@k
  alongside it so a drop in coverage is visible on its own.
- Excluding queries without relevant documents hides "no good answer exists"
  cases; track them separately (e.g. rate of zero-result or reformulated
  searches online).
- Offline metrics only approximate user behaviour; keep the A/B test as the
  final gate.

## Run
```bash
python -m unittest -v test_solution.py
```
