"""Decay a "recent spend" feature by elapsed time, not by number of orders.

The CRM's recent_spend feature was an exponential moving average updated once
per order: new = ALPHA * amount + (1 - ALPHA) * old. It only changed when an
order arrived, so a customer who stopped buying kept their last value forever,
and two customers with the same orders a week or a year apart got the same
score. The win-back campaign, which targets high-value customers whose recent
spend has dropped, never saw the customers who had actually left.

The fix makes the weight of every order depend on its age: an order counts
half as much after HALF_LIFE_DAYS. The feature is read "as of" a date, so it
keeps falling while a customer is silent, and orders after that date are
ignored (point-in-time correct). An incremental version gives the same result
for streaming updates.
"""
from __future__ import annotations

from dataclasses import dataclass

ALPHA = 0.3  # smoothing factor of the original per-order average
HALF_LIFE_DAYS = 30.0
WIN_BACK_LIFETIME_SPEND = 1000.0  # "high value" customers
WIN_BACK_RECENT_SPEND_BELOW = 50.0


@dataclass(frozen=True)
class Order:
    day: float  # days since an arbitrary epoch
    amount: float


def naive_recent_spend(orders: list[Order]) -> float:
    """Original feature: per-order EMA. Time between orders is ignored."""
    value = 0.0
    for order in sorted(orders, key=lambda item: item.day):
        value = ALPHA * order.amount + (1 - ALPHA) * value
    return value


def decay_factor(age_days: float, half_life_days: float = HALF_LIFE_DAYS) -> float:
    """Weight of something age_days old: 1.0 now, 0.5 after one half-life."""
    return 0.5 ** (age_days / half_life_days)


def recent_spend(orders: list[Order], as_of_day: float,
                 half_life_days: float = HALF_LIFE_DAYS) -> float:
    """Sum of order amounts, each weighted by how long ago it happened."""
    total = 0.0
    for order in orders:
        # Orders after the as-of date did not exist yet: using them would leak the future.
        if order.day > as_of_day:
            continue
        total += order.amount * decay_factor(as_of_day - order.day, half_life_days)
    return total


class DecayedSpend:
    """Streaming version: keeps one number and the time it was last brought up to date."""

    def __init__(self, half_life_days: float = HALF_LIFE_DAYS) -> None:
        self.half_life_days = half_life_days
        self.value = 0.0
        self.as_of_day: float | None = None

    def add(self, order: Order) -> None:
        """Decay the stored value to the order's day, then add the order."""
        if self.as_of_day is not None and order.day < self.as_of_day:
            raise ValueError("orders must arrive in time order; replay late ones in batch")
        self.value = self.value_at(order.day) + order.amount
        self.as_of_day = order.day

    def value_at(self, day: float) -> float:
        """Read the feature on a later day without changing the state."""
        if self.as_of_day is None:
            return 0.0
        return self.value * decay_factor(day - self.as_of_day, self.half_life_days)


def needs_win_back(orders: list[Order], as_of_day: float, use_fixed: bool = True) -> bool:
    """High lifetime spend but little recent spend: send the win-back offer."""
    lifetime = sum(order.amount for order in orders if order.day <= as_of_day)
    if use_fixed:
        recent = recent_spend(orders, as_of_day)
    else:
        recent = naive_recent_spend(orders)
    return lifetime >= WIN_BACK_LIFETIME_SPEND and recent < WIN_BACK_RECENT_SPEND_BELOW
