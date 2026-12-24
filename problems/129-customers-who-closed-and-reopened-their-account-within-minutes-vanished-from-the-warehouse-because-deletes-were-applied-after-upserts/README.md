# 129 · Customers who closed and reopened their account within minutes vanished from the warehouse because deletes were applied after upserts

## Problem
A subscription business replicates its `customers` table into the analytics warehouse
with change data capture (CDC). Every five minutes the loader takes the change events
from that window (insert, update, delete, each with the full row after the change)
and merges them into the warehouse table.

Support noticed that customers who cancelled and then changed their mind straight away
(the app deletes the account row and creates a new one with the same customer id) were
missing from the warehouse. They were still active and paying in the product database,
but they were gone from the marketing audience, the churn dashboard counted them as
churned, and finance's revenue-by-customer report dropped their payments into an
"unknown customer" bucket. Nothing failed: every load reported success.

## Root cause
The loader applied each batch the way a set-based `MERGE` is usually written: one
statement for all inserts and updates, then one statement for all deletes. That throws
away the order of the events **inside** the batch. For a delete at LSN 101 followed by a
re-insert at LSN 102, the re-insert is applied first and the delete second, so the
customer is removed.

The same shortcut also applies upserts in arrival order instead of log order, so a batch
whose events arrive shuffled can keep an older version of a row. In the tests, 289 of 500
random shuffled batches end in a different state from replaying the source log event by
event.

## Solution
`apply_batch` makes the batch result equal to replaying the log:

1. **Collapse per key by LSN.** Each event carries the whole row after the change, so
   only the newest event per customer matters. `last_event_per_key` keeps the event with
   the highest log sequence number (LSN), not the one that arrived last, which handles
   out-of-order arrival and duplicate delivery.
2. **Apply the survivors in LSN order.** A final delete removes the row; a final insert
   or update writes it. Delete-then-insert keeps the customer, update-then-delete removes
   them, insert-delete-insert keeps the last row.
3. **Refuse bad input.** Unknown operations, upserts without a row, and two different
   events at the same LSN raise errors instead of being guessed at.

The tests check that the fixed loader matches `replay_one_by_one` on all 500 random
batches.

## Trade-offs
- Collapsing to the last event only works when events carry the full row. With
  partial (column-level) updates you must fold the events per key in LSN order instead.
- It needs a reliable ordering key from the source (LSN, binlog position, SCN). Ingestion
  timestamps are not enough: two changes in the same millisecond, or a slow producer,
  reorder them.
- In SQL the same fix is a `ROW_NUMBER() OVER (PARTITION BY key ORDER BY lsn DESC) = 1`
  filter before a single `MERGE` that handles `WHEN MATCHED AND op = 'delete' THEN DELETE`.
- Intermediate states inside a batch are lost. If you need history (for example an SCD2
  table of every account closure), keep every event in an append-only change table too.

## Run
```bash
python -m unittest -v test_solution.py
```
