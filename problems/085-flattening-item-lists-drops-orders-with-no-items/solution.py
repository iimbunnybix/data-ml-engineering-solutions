"""Flatten nested order items without losing orders whose item list is empty.

A grocery app's nightly report flattened each order into one row per item
(an "explode") and then counted orders and summed delivery fees from those
rows. Orders whose items were all removed by stock-outs have an *empty* item
list, so they produced zero rows and disappeared: order counts and delivery
fee revenue came out low, and the "fully cancelled by stock-out" rate read 0%.
This module flattens with an "outer" explode that emits one placeholder row
for an empty order, and reconciles the order count before publishing.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Item:
    """One line of an order as stored in the nested orders table."""

    sku: str
    quantity: int
    price_cents: int


@dataclass(frozen=True)
class Order:
    """An order with order-level fields and a nested list of items."""

    order_id: str
    delivery_fee_cents: int
    items: list[Item] = field(default_factory=list)


@dataclass(frozen=True)
class OrderLine:
    """One flattened row. Item fields are None on a placeholder row."""

    order_id: str
    delivery_fee_cents: int
    sku: str | None
    quantity: int
    price_cents: int


@dataclass(frozen=True)
class DailyReport:
    """The numbers the finance and operations dashboards show."""

    order_count: int
    item_revenue_cents: int
    delivery_fee_cents: int
    empty_order_count: int


class ReconciliationError(Exception):
    """Raised when the flattened table does not cover every source order."""


# --- Original job: plain explode, one row per item -------------------------

def naive_flatten(orders: list[Order]) -> list[OrderLine]:
    """One row per item. An order with no items yields no rows at all."""
    lines = []
    for order in orders:
        for item in order.items:
            lines.append(OrderLine(order.order_id, order.delivery_fee_cents,
                                   item.sku, item.quantity, item.price_cents))
    return lines


# --- Fixed job: outer explode keeps every order -----------------------------

def flatten_keep_empty(orders: list[Order]) -> list[OrderLine]:
    """One row per item, plus one placeholder row for each order with no items.

    The placeholder has sku=None and zero quantity/price, so it adds nothing
    to item revenue but still carries the order's id and delivery fee.
    """
    lines = []
    for order in orders:
        if not order.items:
            lines.append(OrderLine(order.order_id, order.delivery_fee_cents, None, 0, 0))
            continue
        for item in order.items:
            lines.append(OrderLine(order.order_id, order.delivery_fee_cents,
                                   item.sku, item.quantity, item.price_cents))
    return lines


def build_report(lines: list[OrderLine]) -> DailyReport:
    """Aggregate flattened rows into the daily numbers.

    Order-level fields repeat on every item row, so the delivery fee is taken
    once per order id; summing it per row would multiply it by item count.
    """
    fee_by_order: dict[str, int] = {}
    orders_with_items: set[str] = set()
    item_revenue = 0
    for line in lines:
        fee_by_order[line.order_id] = line.delivery_fee_cents
        if line.sku is not None:
            orders_with_items.add(line.order_id)
            item_revenue += line.quantity * line.price_cents
    return DailyReport(
        order_count=len(fee_by_order),
        item_revenue_cents=item_revenue,
        delivery_fee_cents=sum(fee_by_order.values()),
        empty_order_count=len(fee_by_order) - len(orders_with_items),
    )


def reconcile(orders: list[Order], lines: list[OrderLine]) -> None:
    """Fail loudly if any source order is missing from the flattened rows."""
    source_ids = {order.order_id for order in orders}
    flattened_ids = {line.order_id for line in lines}
    missing = source_ids - flattened_ids
    if missing:
        sample = sorted(missing)[:5]
        raise ReconciliationError(f"{len(missing)} orders missing after flatten, e.g. {sample}")


def daily_report(orders: list[Order]) -> DailyReport:
    """The fixed pipeline: outer flatten, reconcile, then aggregate."""
    lines = flatten_keep_empty(orders)
    reconcile(orders, lines)
    return build_report(lines)


def naive_daily_report(orders: list[Order]) -> DailyReport:
    """The original pipeline: plain flatten, no reconciliation."""
    return build_report(naive_flatten(orders))
