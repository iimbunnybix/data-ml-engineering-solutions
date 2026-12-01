# 084 · Offline evaluation reported AUC 0.98 for a fraud model that gave almost every transaction the same score

## Problem
A fintech team retrains its fraud model weekly and gates each release on
offline AUC and precision@500 (analysts review the top 500 cases a day).
A new version scored **AUC 0.976 and precision@500 of 0.80**, the best
numbers the team had ever seen, and it went to production. Within a day
the review queue was full of ordinary transactions and caught fraud fell
sharply. The model had a broken feature join: **97% of rows were missing
their features and got the fallback score 0.5**.

In the reproduction (10,000 rows, 5% fraud, 97% of rows at the fallback
score, the other 3% only mildly informative), the naive metrics report
**AUC 0.976** and **precision@500 = 0.802**. With the same rows shuffled
they drop to about **0.50** and **0.04-0.06** (three shuffles). The tie-aware metrics give
**AUC 0.507** and **precision@500 = 0.059** for either order.

## Root cause
The evaluation code sorted rows by score with Python's `sort`, which is
**stable**: rows with equal scores keep their original order. Then it
walked the ranking and counted "positives above negatives".

The eval file was exported **sorted by label, positives first**. Inside the
huge block of 0.5 scores, the stable sort therefore put every fraud row
above every legitimate one, and the metric counted those as correct
orderings. The model contributed nothing; the file's row order did. A
fully constant model gets AUC **1.0** on a positives-first file and **0.0**
on a negatives-first file.

## Solution
`solution.py` groups rows into blocks of equal score (`tied_blocks`), so
nothing inside a block depends on row order:

- `auc` is the Mann-Whitney statistic: the probability that a random
  positive outscores a random negative, with a tied pair counting **0.5**.
  It is equivalent to the average-ranks formula and is checked against a
  brute-force pair count in the tests. A constant model gets exactly 0.5.
- `precision_at_k` returns the **expected** precision when tied rows are
  ordered at random: whole blocks above the cut count fully, and the block
  that straddles position k contributes `positives * taken / block_size`.
  This is deterministic and needs no random seed.
- Inputs are validated: mismatched lengths, empty input, NaN or infinite
  scores (which make sorting arbitrary), labels other than the ints 0/1,
  a single-class label set (AUC undefined) and k outside `[1, rows]`.

The tests show a constant model gets 0.5 in any row order, a perfect model
gets 1.0, and both metrics are identical after shuffling the rows.

## Trade-offs
- Expected precision@k is a fraction of a positive for a straddling
  block, so it is not a count you can audit row by row. The alternative,
  random tie-breaking with a fixed seed, gives a concrete top-k list but
  adds noise that depends on the seed.
- Tie-aware metrics stop the inflation, but they do not flag *why* a model
  is tied. A release gate should also check the share of rows sharing the
  most common score (here 97%) and fail on it.
- Shuffling the eval file before evaluation hides the bias on average but
  still leaves seed-dependent results; fixing the metric is more robust.
- Scores that differ only by float noise (0.5 vs 0.5000001) are not ties
  here. Round scores to the model's real precision first if that matters.

## Run
```bash
python -m unittest -v test_solution.py
```
