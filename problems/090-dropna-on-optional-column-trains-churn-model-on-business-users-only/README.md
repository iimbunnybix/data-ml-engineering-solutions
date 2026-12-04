# 090 · The new churn model predicted almost no churn for consumers

## Problem
A subscription company retrains its churn model every month on the customer
table and uses the scores to target retention offers. After a signup-flow
redesign, the next retrained model scored consumers with churn
probabilities around 7%, while about one in five of them actually churned.
Retention offers went to almost nobody, and the miss showed up a quarter
later as lost subscribers.

The customer table has columns that only some signup flows fill:
`company_size` is set only by the business signup flow, and
`referral_code` only for users who arrived through a referral (30% of
signups). Neither was a problem for the warehouse; both were a problem for
the prep step.

In the simulation (10,000 customers, 60% consumer web, 25% consumer mobile,
15% business, 1% without a known label yet; seed 21), the original prep kept
**431** rows (4.3%). **All of them were business customers**, with a churn
rate of **6.7%**, against **21.7%** for the 9,904 customers with a known
label.

## Root cause
The prep step called the equivalent of `df.dropna()`: drop every row with a
missing value in *any* column. That treats "this signup flow never asks for
company size" and "this field is not referred" the same as "the label is
unknown". A row survived only if it had a company size (business) **and** a
referral code, so the training set became referred business customers, a
segment with a third of the real churn rate. Nothing failed: the job trained
happily on 431 rows, and the model's validation metrics, computed on the same
filtered data, looked fine.

`referral_code` was not even a model feature; the job dropped rows over a
column it never used.

## Solution
`solution.py` keeps `naive_dropna` and adds `prepare_training_rows` driven by
an explicit `ColumnSpec`:

- **Drop only for required columns.** The label and core features
  (`signup_flow`, `tenure_months`, `monthly_spend`, `churned`). On the
  incident data that drops exactly the 96 rows without a label, and the
  training set has the real segment mix and the real 21.7% churn rate.
- **Fill and flag optional columns.** `company_size` gets a default (0) plus a
  `company_size_missing` flag, so the model can still learn that "no company
  size" means a consumer, instead of losing those rows.
- **Ignore unused columns.** Only columns in the spec are checked or output,
  so a new, sparsely filled column in the source table can never shrink the
  training set again.
- **Report and guard.** `PrepReport.missing_by_column` counts how many rows
  each required column removed, and the prep raises `DataPrepError` when more
  than 5% of rows are dropped, naming the columns responsible.

## Trade-offs
- A default value plus a flag works for tree models and linear models alike,
  but the default must not collide with real values in a way that matters
  (a company size of 0 is impossible, so it is safe here). Mean/median
  imputation or model-based imputation are alternatives with their own bias.
- The 5% threshold has to come from the normal label-maturity rate; it is a
  guard against surprises, not a statistical test.
- The spec must be kept in sync with the feature list. Generating both from
  one feature definition (a feature store or shared config) avoids drift.
- Rows without labels are legitimately dropped, but if labels are missing
  more often for one segment (new mobile users), that is selection bias too;
  compare `segment_shares` before and after prep in monitoring.

## Run
```bash
python -m unittest -v test_solution.py
```
