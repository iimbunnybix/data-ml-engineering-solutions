# 105 · Blank income fields were the best fraud signal and mean imputation erased it: reviewers caught 7% of fraud

## Problem
A lender scores every loan application for fraud and sends the riskiest 5% to
a manual review team. Income is optional on the form. The feature pipeline
filled blank incomes with the mean income of the batch being scored, a common
default ("we can't feed None to the model").

Fraud analysts kept escalating applications that skipped the income field,
yet the model ranked them as ordinary. In the simulation (6,000 training and
4,000 scoring applications, 5% fraud, seed 105) 61% of fraudulent
applications in the scoring batch left income blank against 5% of real ones.
With mean imputation the top-5% review queue (200 applications) caught **13 of
197 frauds (6.6% recall)**. The same applicant with a blank income also got a
different score depending on which other applications happened to be in the
batch.

## Root cause
The data is *missing not at random*: being blank is itself correlated with
fraud. Mean imputation replaces every blank with the most average value
possible, so a fraudster who skipped the field looks exactly like a typical
applicant and the model has no way to tell the two apart. Computing the mean
over the scoring batch adds a second bug: the fill value, and so the score,
depends on unrelated rows.

## Solution
- `naive_imputer_for_batch` keeps the original behaviour for comparison.
- `fit_imputer` learns the fill value from **training rows only** and stores
  it, so an applicant's score never depends on the rest of the batch.
- With `add_missing_indicator=True`, `features` adds an `income_missing` 0/1
  column next to the imputed value. The model learns a large positive weight
  for it (about 2.4 here), meaning "blank income is risky".
- On the same scoring batch the review queue now catches **103 of 197 frauds
  (52.3% recall)**, with no new data source.

## Trade-offs
- The indicator is only useful while missingness keeps meaning the same thing.
  If the form makes income mandatory, or a partner integration starts sending
  blanks for everyone, the weight becomes wrong; monitor the missing rate per
  feature and retrain when it shifts.
- Fraudsters adapt: once blanks are punished they may type a plausible number.
  Treat the indicator as one signal among many, not a rule.
- An indicator per feature doubles the feature count for wide tables. Tree
  models (e.g. gradient boosting with native missing-value handling) learn a
  branch for missing values without explicit indicators.
- Mean imputation is fine when data is missing completely at random; check
  the fraud/label rate among missing vs. present rows before deciding.
- The logistic regression here is deliberately tiny (stdlib gradient descent)
  to show the effect; the same pattern applies to any model.

## Run
```bash
python -m unittest -v test_solution.py
```
