# 096 · Fraud model's "flagged on this card in the last 24h" feature gave 0.999 AUC offline and caught about a third of fraud in production

## Problem
A card issuer's real-time fraud model added a feature everyone expected to
be strong: **how many of this card's transactions in the last 24 hours have
been flagged as fraud**. Stolen cards are used in quick bursts, so a card
with a recent confirmed fraud is very likely to be in the middle of one.
Analysts in the review queue confirm or clear flagged payments, usually
within half an hour to twelve hours.

In the offline report this one feature alone reached **AUC 0.999**, and the
rule "flag if feature ≥ 1" caught **100%** of fraud. After launch the same
rule caught about a third of it, and the model's live score distribution
looked nothing like the validation set.

The reproduction uses 2,000 cards over 30 days (seed 11): 16,366
transactions, 102 cards with a burst of 2-6 fraudulent payments 10 minutes
to 4 hours apart (435 fraud rows), and review decisions 0.5-12 hours after
each payment.

| Feature computed as | AUC | Fraud caught by "feature ≥ 1" | Rows that differ from serving |
|---|---|---|---|
| Original training pipeline | **0.999** | **100%** | 453 |
| Only excluding the current row | 0.881 | 76.6% | 321 |
| Fixed training pipeline | 0.673 | 34.7% | **0** |
| Serving path (what production sees) | 0.673 | 34.7% | - |

## Root cause
The training SQL counted fraud-labelled rows per card over the 24 hours
**ending at and including** the current transaction, joined to the
**final** label table. That leaks in two ways:

1. **Self-inclusion.** The window contains the transaction being scored, so
   every fraud row counts its own label and has a feature of at least 1.
   At serving time this payment has no label yet; that is why it is being
   scored.
2. **Labels from the future.** Earlier payments in the same burst were
   still in the review queue when the current one was scored, but the final
   label table already marks them as fraud. Excluding only the current row
   still leaves AUC at 0.881 instead of 0.673.

Neither problem shows up in a train/validation split, because both splits
are built with the same leaky SQL.

How this differs from similar problems in this repo:
- **050 (centered rolling mean)** leaks future *values of the target series*
  through a window centred on the prediction day. Here the window is
  trailing, but its end is inclusive and the thing being counted is the
  *label*, including the row's own label.
- **069 (lag features across customers)** is a partitioning bug: the
  "previous row" belongs to another customer. Here the partition (card) is
  correct; the time boundary and label availability are wrong.
- **003 (latest-value join)** and **021 (label maturity)** are close
  relatives. 003 joins a stored aggregate as of "now"; 021 is about which
  rows get labels for training. Here the label is used *as a feature*, so
  the label's availability time has to be part of the feature's window.

## Solution
- `point_in_time_features` counts a card's transactions with
  `t - 24h < timestamp < t` (**exclusive upper bound**: nothing at or after
  the scored instant), **and only if `label_known_at < t`**: the review
  decision existed before we had to score.
- `serving_features` replays the production path: one online store,
  scoring events and label-arrival events processed in time order, and a
  label arriving at exactly the scoring instant is applied after scoring.
  It is a separate implementation that follows how serving works, not a copy
  of the training function.
- `parity_mismatches` compares the two per transaction. The original
  pipeline differs on 453 rows, the fixed one on **0**. Running this check
  in CI on a replay sample is what would have caught the bug before launch.
- `naive_training_features` and `build_features(include_current=False,
  only_known_labels=False)` keep the original and the half fix for
  comparison.

The honest AUC of 0.673 is lower, but it is the number the model actually
delivers. The feature still adds value, and the threshold can now be tuned
on scores production will really produce.

## Trade-offs
- Every label used as a feature needs a recorded availability time
  (`label_known_at`). If the warehouse only keeps the final label,
  reconstruct it from review-queue events or delay the label by a
  conservative fixed lag (for example its 99th-percentile review time).
  A fixed lag is simpler but drops some real signal.
- The replay parity check only proves both paths implement the same rule on
  the replayed data. Real serving also has ingestion lag (problem 029,
  stale features): a label recorded at 10:00 may reach the online store at
  10:02. Measure that lag and subtract it in training too.
- Excluding same-timestamp transactions also drops genuinely earlier
  payments recorded with the same second. Millisecond timestamps or a
  sequence number reduce this.
- Counting only *confirmed* fraud ignores the strongest real-time signal:
  payments still in review. "Transactions currently in the review queue" is
  a legitimate serving-time feature in its own right and needs the same
  point-in-time treatment.
- The per-card scan is O(n²) per card, fine for a few dozen payments a day;
  heavy cards need a sorted window (deque) or the feature store's
  time-travel query.

## Run
```bash
python -m unittest -v test_solution.py
```
