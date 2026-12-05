# 091 · New products sold about a third less than forecast, launch after launch

## Problem
A homeware retailer forecasts first-weeks demand for every new product to
decide how much stock to buy before launch. The forecast model is retrained
every month on two years of weekly sales joined to product attributes
(category, price band, launch date) from the catalog service.

For several quarters new launches kept selling well below forecast, and the
buying team was left with overstock and markdowns. Nothing in the pipeline
failed: the training job ran, the model's validation error looked fine, and
the training table had thousands of rows.

In the simulation (240 products launched over 80 weeks, weak launches
delisted 10 weeks after launch; seed 91), the catalog service returned only
**137** of the 240 products. The inner join kept **8,781** of **9,811**
weekly sales rows and silently dropped the other 1,030 (**4.3%** of units),
all of them from the 103 delisted products. The resulting launch prior was
**71.9 units/week** per product; the true average over every product ever
launched is **52.8**, so the model overestimated a typical launch by **36%**.

## Root cause
**Survivorship bias from joining history to the present.** The training job
joined historical sales to the *current* catalog with an inner join. A
product that launched badly was delisted, so it no longer appears in the
current catalog, and all of its sales vanished from the training set. The
model only ever saw products that succeeded, which is exactly the sample
that says nothing about how often launches fail. An inner join reports no
error for unmatched rows, so the loss was invisible.

## Solution
- `build_training_set` joins sales to the catalog **history**: every product
  ever listed, with `listed_from` and `listed_to`. A sale matches only when
  the product was listed in that week (an as-of join), so discontinued
  products stay in with their weak launches, and sales outside a listing
  period are not attached to the wrong product period.
- It also returns a `JoinLossReport` (rows and units the join could not
  match). `check_join_loss` raises `LossyJoinError` when more than 1% of
  units are lost. Running the fixed join against the current catalog only
  trips the check (4.3% of units lost), which is how this bug would have been
  caught on day one.
- `naive_build_training_set` keeps the original join for comparison, and
  `launch_demand_estimate` stands in for the model's prior for a new product.

## Trade-offs
- It needs a catalog history table (SCD2 or a daily snapshot). If the source
  system hard-deletes products, start keeping snapshots now; past history
  can only be rebuilt from sales and order records.
- A unit-loss threshold is a blunt guard: 1% is arbitrary, and a small loss
  can still be very biased if it is concentrated in one segment. Reporting
  the lost rows by category or launch cohort catches that.
- Keeping discontinued products changes what the model predicts: it now
  includes the risk that a launch flops. If buying decisions need "demand if
  it succeeds", model that separately rather than by filtering the data.
- A left join would also keep the rows, but with empty attributes; the
  as-of join keeps the attributes the product had at the time.

## Run
```bash
python -m unittest -v test_solution.py
```
