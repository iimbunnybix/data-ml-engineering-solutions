# 080 · Customers who added a phone number never got SMS alerts: the nightly diff never saw the change

## Problem
A bank's CRM is copied to the notifications platform by a nightly job that
diffs yesterday's and today's customer snapshots and sends only the changed
rows. Customers who added a mobile number in the app kept saying they got no
SMS fraud alerts. Customers who removed their number still got texts.
Changes to email or city synced fine. The data team found many
customers whose phone number differed between the CRM and the
notifications platform, some going back months.

## Root cause
The diff query was:

```sql
WHERE old.email <> new.email OR old.phone <> new.phone OR old.city <> new.city
```

SQL uses three-valued logic. `NULL <> '+91…'` is **UNKNOWN**, not TRUE.
`FALSE OR UNKNOWN` is still UNKNOWN, and `WHERE` keeps only rows that are
TRUE. So when the only change in a row was NULL → value (phone added) or
value → NULL (phone cleared), the row was dropped from the diff. A change in
another, non-NULL column was still caught, because `TRUE OR UNKNOWN` is
TRUE. That hid the bug in spot checks.

In the reproduction, the snapshots contain three updates (phone added,
phone cleared, city changed). The original diff reports only the city
change, customer `[3]`.

## Solution
Compare with **`IS DISTINCT FROM`**, which treats NULL as an ordinary value:
NULL vs NULL is "not distinct", and NULL vs a value is "distinct".
`row_changed` implements that rule column by column. The fixed diff reports
`[1, 2, 3]`, and it still reports the insert `[6]` and the delete `[5]`.
`solution.py` models SQL's `<>` and `OR` as Python functions, so the bug can
be reproduced without a database.

## Trade-offs
- `IS DISTINCT FROM` is standard SQL (PostgreSQL, Snowflake, BigQuery,
  DuckDB, SQL Server 2022+). MySQL uses `NOT (a <=> b)`. Older engines need
  `COALESCE(a, sentinel) <> COALESCE(b, sentinel)`, which breaks if the
  sentinel ever appears as real data.
- Comparing a hash of all columns (`md5(concat_ws(...))`) is faster on wide
  tables, but `concat_ws` skips NULLs, so `('a', NULL)` and `(NULL, 'a')`
  hash the same. Hash a NULL marker explicitly.
- Empty string and NULL are treated as different values here. If upstream
  systems use them interchangeably, normalise both sides first.
- Log-based CDC (reading the database's change log) avoids snapshot diffing
  completely, but costs more to run.

## Run
```bash
python -m unittest -v test_solution.py
```
