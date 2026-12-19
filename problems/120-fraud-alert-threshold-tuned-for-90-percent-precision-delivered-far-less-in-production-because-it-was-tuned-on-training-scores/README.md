# 120 · Fraud alert threshold tuned for 90% precision delivered far less in production because it was tuned on training scores

## Problem
A payments company flags risky payments for manual review. The analysts can only handle a
limited queue, so the risk team promised that at least **90%** of alerts would be real fraud.
They built a simple model (score = the merchant's fraud rate in historical data), then picked
the lowest score threshold that gave 90% precision when they scored the training data.

In production, most alerts were false. Reviewers spent the week clearing legitimate payments,
real fraud waited in the queue, and the team had to explain why the promised precision was
nowhere to be seen.

In the tests (5,000 merchants, 51,198 training payments, a new production period from the same
merchants), in-sample tuning picks threshold **0.75** with **94.2%** precision on the training
data. On production payments the same threshold gives **32.2%**.

## Root cause
The threshold was chosen on scores from a model that had already seen those exact rows. A
merchant with one fraudulent training payment gets score 1.0, and that one payment is
exactly what the score is being checked against, so it is "caught" with certainty. Most
merchants are small, so in-sample scores are full of these memorised answers and precision
looks excellent. New payments from the same merchants are not memorised: a merchant that had
one fraud out of one payment is usually an ordinary merchant that got unlucky.

Any flexible model (trees, nearest neighbours, target encoding) does the same on its own
training rows; this lookup just makes it easy to see.

## Solution
- **Tune on out-of-fold scores.** Split training data into 5 folds and score each fold with a
  model fit on the other four, so every training row is scored the way a new payment would
  be. At the old threshold of 0.75, out-of-fold precision is 21.3%, nowhere near 94%.
- **Report whether the target is reachable.** `choose_threshold` returns the threshold, the
  precision it should achieve, and `target_met`. Here no threshold reaches 90% (the riskiest
  merchants are only 40% fraud), so it returns the most precise cut-off and
  `target_met=False`, expecting 38.3% (production gets 28.4%). The team learns this before
  promising anything.
- When a target is reachable (30% in the tests), it returns the lowest threshold that meets it,
  which catches the most fraud at that precision.

## Trade-offs
- The out-of-fold estimate is far closer than in-sample, but still somewhat optimistic:
  picking the best of many thresholds on the same data favours lucky ones. Confirm on a
  held-out time period before committing to a number.
- Use a time-based split instead of random folds when fraud patterns drift; random folds
  let the model see the future.
- Out-of-fold tuning makes the estimate honest; it does not make the model better. Smoothing
  the merchant rate towards the overall rate (or a proper model with more features) is what
  raises the precision that can actually be reached.
- Cross-validation costs `FOLD_COUNT` extra model fits, which is cheap here and usually
  affordable for threshold tuning.

## Run
```bash
python -m unittest -v test_solution.py
```
