# 097 · Churn model forecast 64 cancellations for the year and 220 customers actually left

## Problem
A subscription business trained a churn model to size its retention budget.
The training set came straight from the `customer_daily` snapshot table:
one row for every day a customer was active, each row labelled with whether
that customer cancelled during the year. Offline the model looked fine, and
its precision/recall plots raised no flags. But when finance summed its
churn probabilities over the customer base, it forecast about 64
cancellations; 220 customers actually left. The retention team was staffed
and budgeted for less than a third of the real churn, and the monthly-plan
segment, the one that needed the most attention, was under-forecast by 4×.

In the tests' synthetic base of 1,000 customers (400 monthly, 40% churn;
600 annual, 10% churn), the snapshot table produces 302,650 training rows
and the model learns a churn rate of 9.8% for monthly and 4.1% for annual.

## Root cause
**The unit of the training data was customer-days, but the label was per
customer.** A customer who stays all year contributes 365 rows; one who
cancels on day 10 contributes 10. So each customer's weight is proportional
to how long they stayed, which is the very thing being predicted: churners
are systematically under-represented, and the model's probabilities are
biased low. No single row is wrong, and no join is broken, which is why
nothing looked off until the forecast was compared with reality.

## Solution
`per_customer_training_rows` builds **exactly one row per customer active
on the observation date** (day 0), with the label "cancelled within the
horizon" measured over the window that follows. The positive share in the
training data then equals the real churn rate (40% and 10% per plan in the
tests), and the summed forecast matches the 220 actual churners.

`check_one_row_per_customer` is a guard for the training job: it raises if
any customer appears more than once, so a future refactor that rejoins the
snapshot table fails loudly instead of quietly re-weighting customers.

## Trade-offs
- One observation date gives one row per customer and throws away the
  other 364 days of history. To use more data, take several observation
  dates (e.g. the 1st of each month), each with its own forward-looking
  label window and features as of that date; the label then means "churns
  in the next 30 days" for every row, so repeated customers are no longer
  biased.
- Alternatively, keep daily rows but weight each by 1 / (rows for that
  customer). That fixes the base rate but gives very noisy gradients from
  customers with few rows.
- The "model" here is a per-plan rate so the bias is easy to see; a real
  classifier trained on the snapshot rows is biased in the same direction.
- Customers who signed up mid-year are not active on day 0 and are left out
  of this cohort; add later observation dates to cover them.

## Run
```bash
python -m unittest -v test_solution.py
```
