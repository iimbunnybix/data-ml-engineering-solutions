# 083 · The sampled analytics dashboard showed EU traffic at 0% and APAC at double its real share

## Problem
A consumer app with users in four regions (US, EU, APAC, LATAM) builds its
product dashboards from a 10% user sample, because joining the full event
tables every hour is too expensive. After the id service moved to sharded
allocation, the regional dashboards went strange overnight: **EU and LATAM
dropped to 0%** of active users, while **US and APAC roughly doubled**. The
EU growth team spent a week chasing a non-existent outage, and a planned
APAC marketing budget increase was justified with inflated numbers.

In the reproduction (100,000 users: 40% US, 30% EU, 20% APAC, 10% LATAM),
the sample has **12,000 users (12%)**: US is **66.7%** of it, APAC
**33.3%** (true share 20%), and EU and LATAM have **no users at all**.

## Root cause
The sample was `WHERE user_id % 10 = 0`, which treats the last digit of an
id as random. It is not: each region shard has its own sequence and ids are
allocated as `id = sequence * 4 + region_index`. So `id % 4` *is* the
region, and `id % 10 == 0` requires an even id, which only regions 0 (US)
and 2 (APAC) produce. Within those two regions every fifth sequence number
matches, so 20% of their users are sampled and 0% of the other two.

Any rule built on the id's arithmetic (`% N`, last digit, id ranges) breaks
the same way whenever ids encode structure: shard, region, creation time
or a stride.

## Solution
`solution.py` decides membership from a **salted hash** of the id:

- `sample_bucket` computes `blake2b(f"{salt}:{user_id}") % 10_000`. A
  cryptographic hash scatters ids regardless of how they were allocated, and
  unlike Python's built-in `hash()` it is the same in every process and on
  every machine (the tests pin one bucket value).
- `in_sample` keeps a user when the bucket is below `rate * 10_000`. The
  sample is stable (the same users every run, so trends are comparable day
  to day), and raising the rate from 10% to 20% only *adds* users.
- **The salt names this use.** Analytics uses `"analytics-user-sample-v1"`;
  a holdout or an A/B test must use its own salt, otherwise the same users
  would be in every sample (see problem 060). In the test, samples with two
  different salts overlap on 10.1%, as independent 10% samples should.
- User ids, rates and salts are validated (negative ids, `True`, strings,
  NaN or out-of-range rates and empty salts are rejected).

With the fix the sample has **9,895 users (9.9%)** and region shares of
40.4% US, 29.9% EU, 20.0% APAC and 9.7% LATAM, all within 0.5 points of the
population.

This is a different problem from problem 026 (taking the first N rows of a
sorted file): there the rows were biased by order; here they are biased by
the id's digits even though every row is considered.

## Trade-offs
- Hashing every id costs more than a modulo, and a database cannot use an
  index for it. Large tables usually store the bucket as a column at write
  time (or compute it in a materialised view) and filter on that.
- A hash sample is random only at the *user* level. Metrics dominated by a
  few heavy users still have high variance; stratified sampling by region
  guarantees exact shares if that matters more than simplicity.
- Changing the salt (for example to `v2`) reshuffles everyone, which breaks
  day-over-day comparisons. Only change it deliberately.
- Rates are rounded to 1/10,000; a 0.001% sample would need more buckets.

## Run
```bash
python -m unittest -v test_solution.py
```
