# 134 · In-game revenue was under-reported, because dedup treated two purchases in the same second as one retried event

## Problem
A mobile game sells coin packs. Its SDK sends a `purchase` event to the analytics
pipeline and **retries when the network drops**, so some events arrive twice; a dedup
step removes those copies before revenue tables are built. After the shop added a
"buy again" button, finance found that analytics revenue was about 7% below the app
store payout reports, and the gap grew with every promotion. Marketing had been cutting
budget on campaigns that looked unprofitable only because their repeat buyers vanished.

## Root cause
The dedup key was **(user, event type, timestamp truncated to the second)**: the idea was
that a retry has the same content and time as the original. But two *different*
purchases by the same player within one second share that key too, and the second one
was thrown away as a "retry". In the reproduction, 1,000 real purchases arrive as 1,168
events (168 retried copies). 98 purchases are a second pack bought 300 ms after the first;
68 of them land in the same clock second and are dropped, so revenue is short by
68 × $4.99 = $339.32 (6.8%). The other 30 happen to cross a second boundary, which is why
the loss looked random and was hard to reproduce.

## Solution
- **Dedup on an identity, not on content**: the SDK creates a UUID `event_id` once when
  the purchase happens and sends the same id on every retry. `dedup_by_event_id` keeps the
  first event with each id. In the reproduction it removes exactly the 168 copies and
  keeps all 1,000 purchases.
- A retry is recognised however late it arrives, because the id does not depend on time.
- **Never drop what you cannot identify**: events without an `event_id` are kept and
  counted in `missing_id_count`, so an alert can catch an SDK version that stopped
  sending ids, instead of silently deleting revenue.

## Trade-offs
- Old SDK versions without `event_id` cannot be deduplicated this way. If you must,
  use the most specific key available (millisecond timestamp plus a per-device sequence
  number) and accept a few duplicates rather than a few lost purchases.
- The set of seen ids grows with traffic; in a streaming job keep it per time window
  (a retry window of a day or two is plenty) or use the warehouse's `MERGE` on
  `event_id`, which is the same idea at table scale.
- For money, the app store's or payment provider's transaction id is the best key of all:
  it identifies the purchase itself, not the event about it, and allows reconciliation
  against payouts.

## Run
```bash
python -m unittest -v test_solution.py
```
