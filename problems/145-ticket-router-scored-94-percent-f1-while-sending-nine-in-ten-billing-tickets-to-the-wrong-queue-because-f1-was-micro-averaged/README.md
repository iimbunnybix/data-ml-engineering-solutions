# 145 · Ticket router scored 94% F1 while sending nine in ten billing tickets to the wrong queue, because F1 was micro-averaged

## Problem
A SaaS company routes incoming support tickets to three queues with a text
classifier: `general`, `technical` and `billing`. The new model was approved
because its evaluation report said **F1 = 0.936**, above the 0.90 release bar.
Two weeks after launch the billing team noticed their queue was almost
empty, while refund and invoice requests were sitting unanswered in the
general queue for days. Customers disputing charges waited so long that some
opened chargebacks with their bank.

The evaluation set in the tests has 1,000 tickets: 800 general, 140
technical, 60 billing. The model routes only **6 of the 60** billing tickets
to billing (recall 0.10); the other 54 go to general.

## Root cause
The report used **micro-averaged** F1: it pools all decisions before
computing precision and recall. With exactly one label per ticket, every
mistake is one false positive (for the predicted class) and one false
negative (for the true class), so micro precision = micro recall = micro F1
= **accuracy**. Accuracy is dominated by the 800 general tickets, which the
model gets right by predicting "general" for almost everything. Getting 54
billing tickets wrong costs only 5.4 points.

Per class, the same predictions look like this (from `per_class_scores`):

| class     | precision | recall | F1     | support |
|-----------|-----------|--------|--------|---------|
| billing   | 1.0000    | 0.1000 | 0.1818 | 60      |
| general   | 0.9259    | 1.0000 | 0.9615 | 800     |
| technical | 1.0000    | 0.9286 | 0.9630 | 140     |

## Solution
- `per_class_scores` computes precision, recall, F1 and support for every
  class, treating it as the positive class in turn.
- `macro_f1` averages per-class F1 with equal weight, so a small class
  counts as much as a big one: **0.7021** here instead of 0.936.
- `release_gate` replaces the single-number bar: every class that occurs in
  the evaluation set must reach recall ≥ 0.80, and the gate returns the
  failing classes (`["billing"]`) so the report says what is broken.
- Zero divisions (a class never predicted) score 0.0 instead of crashing,
  and a class that is only ever predicted (never true) is left out of the
  macro average and the gate because it has no recall to measure.

## Trade-offs
- A per-class recall floor ignores precision; a model that dumps every
  ticket into billing would pass for billing. Real gates usually check both
  or use per-class F1, and set floors per class from the cost of a mistake.
- Macro F1 gives a class with 5 examples as much weight as one with 5,000,
  so it becomes noisy when a class is tiny; report support next to it and
  use confidence intervals (e.g. bootstrap) before acting on small changes.
- Weighted F1 (weighted by support) is a middle ground but hides small
  classes almost as well as micro F1 does.
- The root fix for the model is often more billing examples or class
  weights; better metrics only stop a bad model from shipping.

## Run
```bash
python -m unittest -v test_solution.py
```
