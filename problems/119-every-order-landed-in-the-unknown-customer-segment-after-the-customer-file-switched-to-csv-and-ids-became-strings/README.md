# 119 · Every order landed in the "unknown customer" segment after the customer file switched to CSV and IDs became strings

## Problem
An e-commerce analytics pipeline enriches each day's orders with the customer's segment
(retail, business, VIP) before loading the revenue-by-segment dashboard. Orders arrive as JSON
lines from the checkout service; the customer table is a daily export from the CRM.

The CRM team moved their export from JSON to CSV. The pipeline kept running green, and the
next morning the dashboard showed 100% of revenue under "unknown customer". Finance had
already sent the daily report to leadership, and the marketing team paused a VIP campaign
because VIP revenue appeared to have dropped to zero.

In the tests, 1,000 orders from 100 customers are enriched: the original join puts **all
1,000** in the `unknown` segment.

## Root cause
JSON keeps numbers as numbers, so `customer_id` in orders is the int `42`. CSV has no types,
so every field read from the new export is the string `"42"`. The join was a dictionary
lookup, and `42` and `"42"` are different keys, so every lookup missed. A missed lookup was
deliberately mapped to `unknown` (a few new customers per day are normal), so a 100% miss
looked exactly like a lot of new customers, and nothing failed.

The same thing happens in SQL engines that compare a string column to an integer column
without casting, or in Spark joins after a schema inference change.

## Solution
- **Declare the key type and parse at ingestion.** `parse_customer_id` turns ints and digit
  strings (spaces trimmed) into `int` and rejects anything else (`"42.0"`, `42.0`, `True`,
  `""`), so a different upstream change fails loudly instead of being coerced.
- **Use the same parser on both sides of the join**, so the types cannot drift apart again.
- **Check the match rate before publishing.** If fewer than 99% of orders find their
  customer, `enrich` raises `JoinMatchRateTooLow` instead of producing a dashboard full of
  `unknown`. One new customer in 1,001 orders is still allowed through as `unknown`.

## Trade-offs
- The 99% threshold is a guess that has to fit the business: a shop with many first-time
  customers per day needs a lower one, or a match rate compared with the last few days.
- Rejecting `"42.0"` is strict. If an upstream system really sends ids as floats, the fix is
  to agree on a schema with it, not to widen the parser silently.
- A schema registry or typed file format (Parquet, Avro) on the CRM export would have
  prevented the type change at the source; the parse-and-check step is still worth keeping,
  because exports change in other ways too.

## Run
```bash
python -m unittest -v test_solution.py
```
