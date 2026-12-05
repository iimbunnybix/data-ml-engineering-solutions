# 092 · Delivered orders still showed "Shipped" in the app, and support got "where is my parcel?" tickets

## Problem
An e-commerce company builds an `order_current_status` table every 15
minutes from status events sent by three systems: the warehouse app
(created, packed, shipped), the courier integration (delivered) and the
payments service (refunded). The app's order page and the support console
read from that table.

Customers whose parcel arrived quickly kept seeing "Shipped" long after
they had signed for it. Support agents saw the same stale status, told
customers the parcel was still on its way, and some opened courier claims
for parcels that had already been delivered.

In the simulation (5,000 orders, 15,492 events, deliveries 1 to 48 hours
after shipping, 10% refunded; seed 92), the original job showed the wrong
final status for **473 orders (9.5%)**. Every one of them was a delivered
order shown as "shipped", and every one was delivered less than 5.5 hours
after it shipped.

## Root cause
The job picked the latest event per order with `max()` over the
`occurred_at` **strings**. ISO-8601 text sorts in time order only when every
value has the same offset and the same format. The warehouse app sends India
time (`2026-11-20T14:30:00+05:30`, which is 09:00 UTC) and the courier sends
UTC (`2026-11-20T10:00:00Z`). As text, `T14:30` is greater than `T10:00`, so
the older "shipped" event wins whenever delivery happens within 5.5 hours
(the offset difference) of shipping.

The same trap exists without any offset difference: `10:00:00Z` sorts after
`10:00:00.500Z`, because `Z` comes after `.` in ASCII.

## Solution
- `parse_utc` turns each timestamp into an aware `datetime` in UTC. A
  trailing `Z` is accepted, and a timestamp **without** an offset raises
  `InvalidTimestampError` instead of being assumed to be UTC or local time.
- `latest_status` compares events by `(utc instant, lifecycle rank, event
  id)`. The lifecycle rank breaks ties between events at the same instant
  (a refund recorded in the same second as the delivery wins), and the event
  id makes the result identical in any arrival order.
- Events with unusable timestamps are returned in `rejected` so they can be
  quarantined and fixed at the source rather than silently dropped or
  misordered.
- `naive_latest_status` keeps the original string comparison for
  comparison. On the simulated feed the fixed job gets all 5,000 orders right.

## Trade-offs
- Parsing every timestamp costs more than comparing strings. In SQL the
  equivalent is casting to `TIMESTAMP WITH TIME ZONE` (or storing that type
  in the first place), which is the real long-term fix: store instants, not
  text.
- Rejecting offset-less timestamps can drop events from a source that has
  always sent local time. If that source's zone is known and fixed, convert
  it explicitly at ingestion with a named zone (not a fixed offset, because
  of DST).
- Ordering by event time trusts the source clocks. A source with a skewed
  clock can still produce impossible sequences; a per-source sequence number
  or a state machine that refuses backward transitions is stronger.
- The lifecycle tie-break assumes a linear lifecycle; branching flows
  (cancel before ship, return after refund) need explicit precedence rules.

## Run
```bash
python -m unittest -v test_solution.py
```
