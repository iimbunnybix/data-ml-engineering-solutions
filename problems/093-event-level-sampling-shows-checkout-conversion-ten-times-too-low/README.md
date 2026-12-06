# 093 · The sampled product dashboard showed checkout conversion at 0.8% when the real number was 8%

## Problem
A shopping app logs about 150 million events a day. To keep the hourly
dashboards cheap, the ingestion job writes a 10% sample of each event table
(page views, orders) to the analytics warehouse, and product analysts compute
funnels on that sample. After the sampled tables replaced the full ones, the
"product page → order" conversion on the dashboard fell from about 8% to under
1% overnight, while finance's revenue numbers (computed from the full orders
table) did not move. The checkout team was asked to explain a "90% drop", a
redesign that had just launched was nearly rolled back, and the same dashboard
reported more than twice as many daily visitors as the app actually had.

In the reproduction (50,000 users with 1-5 page views each, 8% of whom place
an order, seed 11) the full data gives **8.19%** conversion. The event-level
sample gives **0.81%** (10x too low) and, scaled up by 10, estimates
**132,720** visitors for **50,000** real ones. Sampling by user gives
**8.24%** conversion and **50,870** visitors.

## Root cause
The job sampled **events**, each kept independently with probability 10%. A
funnel conversion needs the same user's page view *and* order to be in the
data. Their survival is independent: a user lands in the denominator when
any of their page views survives, but only counts as converted if their single
order *also* survives its own 10% coin, so the measured conversion shrinks by
about 10x. Every per-user metric breaks the same way: a user with five
page views has five chances to appear, so heavy users are over-represented
and distinct-user counts do not scale back up by 1/rate. The sampling unit
(the event) did not match the unit of analysis (the user).

## Solution
- `sample_by_user` decides **once per user** whether all of that user's events
  are kept, using a SHA-256 hash of a salt plus the user id mapped to one of
  10,000 buckets.
- The decision is deterministic, so independent jobs sampling the page-view
  table and the orders table pick the **same users** and joins between
  sampled tables still work.
- Because every sampled user is complete, funnel conversion, events per user
  and distinct-user counts are unbiased, and `estimated_user_count` can scale
  a count back up by 1/rate.
- A salt lets the team rotate to a fresh set of users without changing code.
- `naive_sample_events` keeps the original approach for comparison.

## Trade-offs
- User-level samples have more variance than event-level ones of the same
  size, because a few very heavy users are either fully in or fully out.
  Totals of events (not users) are still best taken from the full table.
- Every table must be keyed by the same user id. Anonymous traffic needs a
  device or session id, and stitching anonymous to logged-in users requires
  sampling on the stitched id.
- A fixed salt means the same users are always sampled; experiments that also
  hash user ids must use a different salt or they will be correlated with the
  sample.
- Alternatives: keep full data for a few key tables and sample only the noisy
  ones, or use sketches (HyperLogLog) for distinct counts.

## Run
```bash
python -m unittest -v test_solution.py
```
