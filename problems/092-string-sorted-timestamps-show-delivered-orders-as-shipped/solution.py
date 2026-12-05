"""Pick each order's latest status by real time, not by timestamp text.

The order-status table took ``max()`` over ISO-8601 timestamp strings. That
only works when every string has the same UTC offset and the same format.
The courier feed sends UTC ("...Z") while the warehouse app sends India time
("...+05:30"), so "14:30+05:30" (09:00 UTC) sorts after "10:00Z" and an old
"shipped" event beats a newer "delivered" one. This module parses every
timestamp into an aware datetime, normalises it to UTC, rejects timestamps
with no offset, and breaks exact ties deterministically.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

# Lifecycle order, used only to break ties between events at the same instant:
# the later stage wins because it cannot happen before the earlier one.
STATUS_RANK = {"created": 0, "paid": 1, "packed": 2, "shipped": 3,
               "delivered": 4, "returned": 5, "refunded": 6}
UTC_SUFFIX = "Z"
UTC_OFFSET_TEXT = "+00:00"


@dataclass(frozen=True)
class StatusEvent:
    """One status change as it arrives from a source system."""

    order_id: str
    status: str
    occurred_at: str      # ISO-8601 text exactly as the source sent it
    event_id: str


class InvalidTimestampError(ValueError):
    """A timestamp that cannot be placed on the UTC timeline."""


def naive_latest_status(events: list[StatusEvent]) -> dict[str, str]:
    """Original job: the event with the greatest timestamp *string* wins."""
    latest: dict[str, StatusEvent] = {}
    for event in events:
        current = latest.get(event.order_id)
        if current is None or event.occurred_at > current.occurred_at:
            latest[event.order_id] = event
    return {order_id: event.status for order_id, event in latest.items()}


def parse_utc(text: str) -> datetime:
    """Parse ISO-8601 text into an aware datetime in UTC.

    A timestamp without an offset is rejected: guessing its zone is how
    hours-off bugs get into the data in the first place.
    """
    normalised = text.strip()
    # datetime.fromisoformat only accepts a trailing "Z" from Python 3.11.
    if normalised.endswith(UTC_SUFFIX):
        normalised = normalised[:-1] + UTC_OFFSET_TEXT
    try:
        parsed = datetime.fromisoformat(normalised)
    except ValueError:
        raise InvalidTimestampError(f"not ISO-8601: {text!r}") from None
    if parsed.tzinfo is None:
        raise InvalidTimestampError(f"timestamp has no UTC offset: {text!r}")
    return parsed.astimezone(timezone.utc)


def ordering_key(event: StatusEvent) -> tuple[datetime, int, str]:
    """Sort key: real instant first, then lifecycle stage, then event id.

    The event id makes the result independent of arrival order even when
    two events share an instant and a status.
    """
    rank = STATUS_RANK.get(event.status, -1)
    return parse_utc(event.occurred_at), rank, event.event_id


@dataclass
class LatestStatusResult:
    """Latest status per order, plus events that could not be ordered."""

    latest: dict[str, str]
    rejected: list[StatusEvent]


def latest_status(events: list[StatusEvent]) -> LatestStatusResult:
    """Fixed job: compare events by UTC instant; quarantine bad timestamps."""
    best_key: dict[str, tuple[datetime, int, str]] = {}
    best_status: dict[str, str] = {}
    rejected: list[StatusEvent] = []
    for event in events:
        try:
            key = ordering_key(event)
        except InvalidTimestampError:
            rejected.append(event)
            continue
        current = best_key.get(event.order_id)
        if current is None or key > current:
            best_key[event.order_id] = key
            best_status[event.order_id] = event.status
    return LatestStatusResult(best_status, rejected)
