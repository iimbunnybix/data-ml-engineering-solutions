"""Revenue-by-channel report that keeps orders whose channel is missing.

The report summed order revenue per sales channel with a group-by that, like
pandas' default ``groupby(dropna=True)``, silently skips rows whose key is
missing (None, NaN or blank). When a checkout release stopped sending the
channel for app orders, their revenue vanished from the report instead of
showing up anywhere, and the total looked like a sales drop.

The fix puts every missing key into an explicit "(missing)" bucket and
reconciles the report total against the source total, failing loudly if any
revenue went unaccounted for.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

MISSING_CHANNEL = "(missing)"


@dataclass(frozen=True)
class Order:
    order_id: str
    channel: str | float | None  # float only because NaN sneaks in from CSV/pandas
    revenue: Decimal


class ReconciliationError(Exception):
    """The report does not add up to the source data."""


def is_missing(channel: str | float | None) -> bool:
    """True for None, NaN and empty or whitespace-only strings."""
    if channel is None:
        return True
    if isinstance(channel, float):
        # NaN != NaN, so it must be checked explicitly, never with ==.
        return math.isnan(channel)
    return channel.strip() == ""


# --- the original, buggy version ---------------------------------------------
def naive_revenue_by_channel(orders: list[Order]) -> dict[str, Decimal]:
    """Original: group-by that drops rows with a missing key, like dropna=True."""
    totals: dict[str, Decimal] = {}
    for order in orders:
        if is_missing(order.channel):
            continue  # the row disappears from the report without a trace
        totals[order.channel] = totals.get(order.channel, Decimal("0")) + order.revenue
    return totals


# --- the fix -------------------------------------------------------------------
def channel_key(channel: str | float | None) -> str:
    """The group key for a channel: the channel itself, or the missing bucket."""
    if is_missing(channel):
        return MISSING_CHANNEL
    return channel.strip()


def revenue_by_channel(orders: list[Order]) -> dict[str, Decimal]:
    """Revenue per channel, with missing channels kept in "(missing)"."""
    totals: dict[str, Decimal] = {}
    for order in orders:
        key = channel_key(order.channel)
        totals[key] = totals.get(key, Decimal("0")) + order.revenue
    return totals


def source_total(orders: list[Order]) -> Decimal:
    """Total revenue in the input, computed independently of the grouping."""
    total = Decimal("0")
    for order in orders:
        total += order.revenue
    return total


def reconcile(orders: list[Order], report: dict[str, Decimal]) -> None:
    """Raise ReconciliationError if the report total differs from the source total.

    Decimal sums are exact, so any difference means rows were lost or
    duplicated, not rounding noise.
    """
    expected = source_total(orders)
    reported = sum(report.values(), Decimal("0"))
    if reported != expected:
        raise ReconciliationError(
            f"report total {reported} != source total {expected} "
            f"(unaccounted {expected - reported})")


def build_channel_report(orders: list[Order]) -> dict[str, Decimal]:
    """Fixed job: group with a missing bucket, then prove nothing was lost."""
    report = revenue_by_channel(orders)
    reconcile(orders, report)
    return report


def missing_share(report: dict[str, Decimal]) -> Decimal:
    """Share of revenue with no channel; worth alerting on when it jumps."""
    total = sum(report.values(), Decimal("0"))
    if total == 0:
        return Decimal("0")
    return report.get(MISSING_CHANNEL, Decimal("0")) / total
