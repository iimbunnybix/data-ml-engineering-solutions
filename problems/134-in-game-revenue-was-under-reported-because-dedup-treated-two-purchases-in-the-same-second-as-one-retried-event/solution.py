"""Deduplicate events by the id the client gave them, not by who and when.

A mobile game's SDK retries purchase events when the network drops, so the
pipeline receives some events twice. The original dedup treated events with
the same user, event type and timestamp (truncated to the second) as copies.
Players who bought two coin packs within one second, which the shop's
"buy again" button makes common, lost the second purchase from the revenue
tables. This module dedups on the client-generated ``event_id`` that a
retry re-sends unchanged, and never drops an event it cannot identify.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PurchaseEvent:
    event_id: str | None       # UUID created once by the SDK; retries reuse it
    user_id: str
    event_type: str
    timestamp_ms: int          # client time in milliseconds
    amount_cents: int


@dataclass
class DedupResult:
    kept: list[PurchaseEvent]
    duplicates_removed: int
    missing_id_count: int      # kept, but worth alerting on: an SDK bug


def naive_dedup(events: list[PurchaseEvent]) -> list[PurchaseEvent]:
    """Original job: same user, type and second means 'retry', keep the first."""
    seen: set[tuple[str, str, int]] = set()
    kept = []
    for event in events:
        # BUG: two real purchases in one second share this key.
        key = (event.user_id, event.event_type, event.timestamp_ms // 1000)
        if key in seen:
            continue
        seen.add(key)
        kept.append(event)
    return kept


def dedup_by_event_id(events: list[PurchaseEvent]) -> DedupResult:
    """Fixed job: a duplicate is an event whose event_id we have already kept.

    Events without an id are kept. Dropping them could delete real revenue;
    counting them lets an alert catch the SDK version that stopped sending ids.
    """
    seen_ids: set[str] = set()
    kept = []
    duplicates = 0
    missing_ids = 0
    for event in events:
        if event.event_id is None:
            missing_ids += 1
            kept.append(event)
            continue
        if event.event_id in seen_ids:
            duplicates += 1
            continue
        seen_ids.add(event.event_id)
        kept.append(event)
    return DedupResult(kept, duplicates, missing_ids)


def total_revenue_cents(events: list[PurchaseEvent]) -> int:
    """Sum of purchase amounts, the number finance reads every morning."""
    total = 0
    for event in events:
        total += event.amount_cents
    return total
