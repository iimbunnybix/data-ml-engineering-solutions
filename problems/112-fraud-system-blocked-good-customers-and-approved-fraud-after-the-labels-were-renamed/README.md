# 112 · Fraud system blocked good customers and approved fraud after the labels were renamed

## Problem
A payments team cleaned up its training data and replaced the labels `0` and
`1` with the clearer names `legit` and `fraud`. The weekly retraining finished
normally and the offline accuracy report was unchanged. Within minutes of the
release, regular customers with known devices were declined, while payments from
new devices with foreign cards went through.

On the test data (1,000 payments, 50 of them fraud), the service blocks **940 of
950** good payments and only **10 of 50** frauds. Before the rename it blocked 10
good payments and 40 frauds.

## Root cause
The service read `predict_proba(...)[1]` and called it the fraud score. Column 1
is not "the positive class"; it is the **second class name in sorted order**,
which is how scikit-learn, for example, arranges `classes_`. Sorted, `"0"` comes
before `"1"`, but `"fraud"` comes before `"legit"`. The rename moved fraud to
column 0, so the service used the probability of *legit* as the fraud score.

The offline report did not notice, because it compared predicted label names and
never used the column number. Both columns contain valid probabilities, so there
was no error either.

## Solution
- `find_class_column` looks up the column **by name** in the model's own class
  list. The order no longer matters, and adding a class cannot shift the score.
- If the name does not exist (including `Fraud` instead of `fraud`), the model is
  refused with `ModelRejected` and the previous one stays in use.
- `load_scorer` also scores two **known cases** before the model goes live. Known
  fraud must score higher than known legit. This finds mistakes a name lookup
  cannot, such as training data with swapped labels.

After the fix the renamed model makes the same decisions as the old one: 40
frauds and 10 good payments blocked.

## Trade-offs
- The label name is now a contract between training and serving. Keep it in the
  model's metadata, not in two separate code bases.
- Known cases must be really obvious, or a good model may be refused. They check
  the direction, not the quality, of a model.
- Exporting a single `fraud_probability` output removes the question completely,
  but needs a change to every training pipeline.
- Comparing the new model's block rate with the old model's on live traffic
  before switching would also have caught this, and catches other faults too.

## Run
```bash
python -m unittest -v test_solution.py
```
