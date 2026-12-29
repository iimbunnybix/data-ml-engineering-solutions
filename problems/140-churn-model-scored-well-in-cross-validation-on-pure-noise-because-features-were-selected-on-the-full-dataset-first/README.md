# 140 · Churn model scored 81% in cross-validation on features that were pure noise, then predicted no better than a coin flip in production

## Problem
A subscription app's data team built a churn model from about a thousand
behavioural features per customer. Cross-validated accuracy was 81%, so the
model was used to target retention discounts. A month later its predictions
matched real churn no better than chance, and the discount budget had gone to
customers who were never going to leave.

The tests reproduce this with 100 customers, 1,000 features of seeded random
noise and a random churn label (52 churned), so no model can honestly beat
about 50%. The original procedure still reports **81%** accuracy.

## Root cause
Before cross-validation, the pipeline kept the 10 features with the largest
absolute correlation with the churn label, computed on **all 100 customers**.
With 1,000 noise features and 100 rows, some features correlate with the
label by chance, including on the rows that later became test folds. The
held-out folds had already influenced which features were chosen, so the
"unseen" data was not unseen: the selection step leaked the test labels into
the model. Cross-validation only protects the steps it re-runs per fold.

## Solution
`SelectThenClassify` in `solution.py` is a small pipeline: feature selection
and a nearest-centroid classifier are fitted together, on one dataset.
`honest_cross_validation` refits the whole pipeline inside every fold, using
only that fold's training rows, and uses the held-out rows for scoring only.

On the same noise data the honest estimate is **50%**, the chance level it
should be. On a dataset where one feature really carries the label, the
honest pipeline still picks that feature and scores 96%, so the fix removes
the leak without hiding real signal.

## Trade-offs
- Every data-dependent step must sit inside the pipeline: scaling,
  imputation, target encoding and threshold tuning leak the same way when
  fitted on all rows.
- Selection is repeated per fold, so each fold may keep different features;
  the score estimates the *procedure*, and the final model is refitted on all
  data afterwards. Report how stable the chosen features are across folds.
- If the number of features or the selection size is itself tuned, use nested
  cross-validation (or a separate untouched test set), otherwise the tuning
  leaks in turn.
- With far more features than rows, prefer regularised models or domain-based
  feature lists over pure correlation ranking.

## Run
```bash
python -m unittest -v test_solution.py
```
