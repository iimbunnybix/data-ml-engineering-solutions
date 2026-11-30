"""Filter timestamped rows by a date range without losing the last day.

The monthly revenue job selected orders with
``'2026-11-01' <= created_at <= '2026-11-30'``. ``created_at`` is a timestamp,
so the end bound means 2026-11-30 00:00:00: every order placed later on the
last day, here Cyber Monday, was left out. Comparing ISO strings made it worse,
because '2026-11-30 10:00' sorts before '2026-11-30T00:00'. This module turns
a date range into a half-open timestamp range [start 00:00, day after end
00:00) and compares parsed datetimes, never strings.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class Order:
    """One order row as exported by the shop database (timestamps in UTC)."""

    order_id: int
    created_at: str        # ISO 8601, either "2026-11-30T10:00:00" or "2026-11-30 10:00:00"
    amount: Decimal


# --- original version ----------------------------------------------------
def naive_orders_between(orders: list[Order], first_day: str, last_day: str) -> list[Order]:
    """The bug: an inclusive end *date* compared against *timestamps* as strings.

    "2026-11-30" is less than "2026-11-30T09:15:00", so orders after midnight
    on the last day are excluded.
    """
    selected = []
    for order in orders:
        if first_day <= order.created_at <= last_day:
            selected.append(order)
    return selected


# --- fixed version -------------------------------------------------------
def parse_timestamp(text: str) -> datetime:
    """Parse an ISO timestamp, accepting a space or a 'T' between date and time."""
    # WHY: two exporters write different separators; fromisoformat accepts both.
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is not None:
        # WHY: mixing aware and naive datetimes raises TypeError later; this
        # job's data is UTC without an offset, so reject surprises loudly.
        raise ValueError(f"expected a UTC timestamp without offset, got {text!r}")
    return parsed


def day_range(first_day: date, last_day: date) -> tuple[datetime, datetime]:
    """Half-open [start, end) timestamps covering every moment of the given days."""
    if last_day < first_day:
        raise ValueError("last_day is before first_day")
    start = datetime.combine(first_day, time.min)
    # WHY: "up to the start of the next day" includes 23:59:59.999999 and any
    # finer precision, which "<= 23:59:59" would miss.
    end_exclusive = datetime.combine(last_day + ONE_DAY, time.min)
    return start, end_exclusive


def orders_between(orders: list[Order], first_day: date, last_day: date) -> list[Order]:
    """Orders created on any day from ``first_day`` to ``last_day``, inclusive."""
    start, end_exclusive = day_range(first_day, last_day)
    selected = []
    for order in orders:
        created = parse_timestamp(order.created_at)
        if start <= created < end_exclusive:
            selected.append(order)
    return selected


def total_revenue(orders: list[Order]) -> Decimal:
    """Sum of order amounts."""
    total = Decimal("0")
    for order in orders:
        total += order.amount
    return total
