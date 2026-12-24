"""Apply a micro-batch of CDC events in log order instead of by operation type.

A warehouse loader received change events (insert, update, delete) from the
customer database in five-minute micro-batches and applied each batch the way a
set-based MERGE does: all inserts and updates first, then all deletes. A
customer who closed and reopened an account inside one batch (delete, then
insert of the same key) therefore ended up deleted. This module collapses the
batch to the last event per key, chosen by log sequence number (LSN), and
applies those events in LSN order, so the warehouse matches the source.
"""
from __future__ import annotations

from dataclasses import dataclass, field

INSERT = "insert"
UPDATE = "update"
DELETE = "delete"
UPSERT_OPERATIONS = (INSERT, UPDATE)


@dataclass(frozen=True)
class ChangeEvent:
    lsn: int                       # position in the source database's log
    operation: str                 # INSERT, UPDATE or DELETE
    customer_id: str
    row: dict = field(default_factory=dict)   # full row after the change; empty for DELETE


Table = dict[str, dict]            # customer_id -> row


def validate(event: ChangeEvent) -> None:
    """Reject events the loader does not understand instead of guessing."""
    if event.operation not in (INSERT, UPDATE, DELETE):
        raise ValueError(f"unknown operation {event.operation!r} at LSN {event.lsn}")
    if event.operation in UPSERT_OPERATIONS and not event.row:
        raise ValueError(f"{event.operation} at LSN {event.lsn} carries no row")


def naive_apply_batch(table: Table, batch: list[ChangeEvent]) -> Table:
    """Original loader: upserts first, then deletes, like a set-based MERGE."""
    result = dict(table)
    for event in batch:
        if event.operation in UPSERT_OPERATIONS:
            result[event.customer_id] = event.row
    # Deletes run as a separate statement after the upserts, so a delete that
    # happened *before* a re-insert still wins.
    for event in batch:
        if event.operation == DELETE:
            result.pop(event.customer_id, None)
    return result


def last_event_per_key(batch: list[ChangeEvent]) -> dict[str, ChangeEvent]:
    """Keep only the newest event (highest LSN) for each customer.

    Each event carries the full row after the change, so the newest event alone
    decides the final state. Comparing LSNs rather than list positions handles
    events that arrive out of order and duplicates delivered twice.
    """
    latest: dict[str, ChangeEvent] = {}
    for event in batch:
        validate(event)
        current = latest.get(event.customer_id)
        if current is None or event.lsn > current.lsn:
            latest[event.customer_id] = event
        elif event.lsn == current.lsn and event != current:
            # Two different changes can never share a log position.
            raise ValueError(f"conflicting events at LSN {event.lsn}")
    return latest


def apply_batch(table: Table, batch: list[ChangeEvent]) -> Table:
    """Fixed loader: collapse to the last event per key, then apply in LSN order."""
    result = dict(table)
    final_events = sorted(last_event_per_key(batch).values(), key=lambda event: event.lsn)
    for event in final_events:
        if event.operation == DELETE:
            result.pop(event.customer_id, None)
        else:
            result[event.customer_id] = event.row
    return result


def replay_one_by_one(table: Table, batch: list[ChangeEvent]) -> Table:
    """Reference answer: apply every event individually in LSN order."""
    result = dict(table)
    for event in sorted(batch, key=lambda event: event.lsn):
        if event.operation == DELETE:
            result.pop(event.customer_id, None)
        else:
            result[event.customer_id] = event.row
    return result
