# 110 · Fraud review queue skipped most of the riskiest payments because a few NaN scores broke the sort

## Problem
A payments company scores every card payment with a fraud model overnight.
Analysts have capacity to review 200 payments a day, so the pipeline sorts
the day's scores and puts the top 200 in the review queue.

After a partner started sending some payments without a merchant category,
the model returned NaN for those rows. Nothing crashed, the queue still had
200 rows and the dashboards looked normal, but chargebacks for confirmed
fraud rose and the analysts noticed queues containing payments with fairly
ordinary scores. In the simulation in the tests (10,000 payments, 20 of them
NaN, i.e. 0.2%), the queue held only **15** of the 200 truly highest-scored
payments. It included a payment scored 0.756 while the real cut-off for the
top 200 was 0.981, plus one NaN row.

## Root cause
Sorting needs a consistent "less than". NaN compares False with everything
(`nan < 0.9`, `nan > 0.9` and `nan == nan` are all False), so when Python's
sort compares a NaN key it concludes "not smaller" and moves on. Runs of the
list that the algorithm thinks are already ordered are not, merges are done
on wrong assumptions, and the result is only partly sorted. No exception is
raised. The same happens with `max`, `heapq.nlargest` and many sort routines
in other languages and libraries, so a handful of bad scores scrambles the
order of all the good ones.

## Solution
- `split_unscored` takes NaN scores out first, so only real numbers ever
  reach `sorted`. The queue then contains exactly the 200 highest scores,
  ordered highest first, with ties broken by payment id so reruns match.
- The NaN payments are returned as `unscored` instead of being dropped: a
  payment the model could not judge is not a low-risk payment, so it goes to
  a separate review list and an alert.
- If more than 1% of the day is unscored, `build_review_queue` raises
  `TooManyUnscoredPayments`; at that point an input feed or the model is
  broken and a "top 200" means little.

## Trade-offs
- Separating NaN rows treats the symptom in ranking; the cause (a missing
  feature) still needs a fix upstream, ideally a schema check that rejects
  or imputes missing inputs before scoring.
- Mapping NaN to a fixed score (0 or 1) would also make the sort correct,
  but it silently decides the risk of payments nobody scored. Keeping them
  visible is safer.
- The 1% threshold is a judgement call; tune it from how often NaN appears
  in healthy runs.

## Run
```bash
python -m unittest -v test_solution.py
```
