"""Daily refund rate computed per order-date cohort instead of per calendar day.

The dashboard divided the refunds issued on a day by the orders placed on that
same day. Refunds arrive days after the order, so a week after a big sale the
sale's refunds were divided by a slow day's orders (rates over 100%), while the
sale day itself looked almost refund-free.

The fix joins every refund back to its order and counts it in the cohort of the
order date, so numerator and denominator describe the same orders. Cohorts whose
refund window has not closed yet are flagged as not final instead of being shown
as a (too low) final rate.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

# Customers can ask for a refund up to this many days after ordering.
REFUND_WINDOW_DAYS = 14


@dataclass(frozen=True)
class Order:
    order_id: str
    order_date: date


@dataclass(frozen=True)
class Refund:
    order_id: str
    refund_date: date


@dataclass(frozen=True)
class CohortRate:
    order_date: date
    orders: int
    refunded_orders: int
    rate: float
    is_final: bool  # False while the cohort's refund window is still open


# --- the original, buggy version ---------------------------------------------
def naive_daily_refund_rate(orders: list[Order], refunds: list[Refund]) -> dict[date, float]:
    """Original: refunds issued on day D divided by orders placed on day D."""
    orders_per_day: dict[date, int] = {}
    for order in orders:
        orders_per_day[order.order_date] = orders_per_day.get(order.order_date, 0) + 1
    refunds_per_day: dict[date, int] = {}
    for refund in refunds:
        refunds_per_day[refund.refund_date] = refunds_per_day.get(refund.refund_date, 0) + 1
    rates = {}
    for day, order_count in orders_per_day.items():
        # The numerator and denominator are different groups of orders.
        rates[day] = refunds_per_day.get(day, 0) / order_count
    return rates


# --- the fix -------------------------------------------------------------------
def order_dates_by_id(orders: list[Order]) -> dict[str, date]:
    """Look-up table from order id to order date."""
    return {order.order_id: order.order_date for order in orders}


def check_refund(refund: Refund, order_dates: dict[str, date]) -> None:
    """Reject refunds that cannot be joined back to a real, earlier order.

    Dropping them silently would lower the rate without anyone noticing.
    """
    if refund.order_id not in order_dates:
        raise ValueError(f"refund for unknown order {refund.order_id!r}")
    if refund.refund_date < order_dates[refund.order_id]:
        raise ValueError(f"refund for {refund.order_id!r} is dated before its order")


def refunded_order_ids(orders: list[Order], refunds: list[Refund], as_of: date) -> set[str]:
    """Orders refunded within their window and known by ``as_of``.

    A set, so an order refunded in two partial refunds counts once. Refunds
    after the window are left out so a final rate never changes later.
    """
    order_dates = order_dates_by_id(orders)
    refunded = set()
    for refund in refunds:
        check_refund(refund, order_dates)
        days_after_order = (refund.refund_date - order_dates[refund.order_id]).days
        if refund.refund_date <= as_of and days_after_order <= REFUND_WINDOW_DAYS:
            refunded.add(refund.order_id)
    return refunded


def is_cohort_final(order_date: date, as_of: date) -> bool:
    """True once every order from ``order_date`` is past its refund window."""
    return order_date + timedelta(days=REFUND_WINDOW_DAYS) <= as_of


def cohort_refund_rates(orders: list[Order], refunds: list[Refund],
                        as_of: date) -> list[CohortRate]:
    """Refund rate per order date: refunded orders of that day / orders of that day."""
    refunded = refunded_order_ids(orders, refunds, as_of)
    orders_per_day: dict[date, int] = {}
    refunded_per_day: dict[date, int] = {}
    for order in orders:
        if order.order_date > as_of:
            continue  # not placed yet from the point of view of as_of
        day = order.order_date
        orders_per_day[day] = orders_per_day.get(day, 0) + 1
        if order.order_id in refunded:
            refunded_per_day[day] = refunded_per_day.get(day, 0) + 1
    cohorts = []
    for day in sorted(orders_per_day):
        refunded_count = refunded_per_day.get(day, 0)
        cohorts.append(CohortRate(day, orders_per_day[day], refunded_count,
                                  refunded_count / orders_per_day[day],
                                  is_cohort_final(day, as_of)))
    return cohorts


def final_cohorts(cohorts: list[CohortRate]) -> list[CohortRate]:
    """Only the cohorts whose rate will not change any more."""
    return [cohort for cohort in cohorts if cohort.is_final]
