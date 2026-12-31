"""Attribute a purchase only to a click that happened before it.

The marketing pipeline credited each purchase to the user's click that was
closest in time, measured as an absolute difference. A retargeting campaign
that shows ads to people who just bought something got clicks minutes AFTER
purchases and was credited with them, while the email that really brought
the customer (a day earlier) lost the credit.

The fix is a backward-looking "as-of" join: for each purchase take the
latest click by the same user at or before the purchase time, and only if it
is inside the attribution window. Purchases without such a click stay
unattributed instead of borrowing a later click.
"""
from __future__ import annotations

import bisect
from collections import Counter, defaultdict
from dataclasses import dataclass

HOUR = 3600
DAY = 24 * HOUR
ATTRIBUTION_WINDOW_SECONDS = 7 * DAY
UNATTRIBUTED = "(unattributed)"


@dataclass(frozen=True)
class Click:
    user_id: str
    timestamp: int  # seconds since epoch
    campaign: str


@dataclass(frozen=True)
class Purchase:
    user_id: str
    timestamp: int
    order_id: str


def clicks_by_user(clicks: list[Click]) -> dict[str, list[Click]]:
    """Group clicks per user, sorted by time, so each lookup is a binary search."""
    grouped: dict[str, list[Click]] = defaultdict(list)
    for click in clicks:
        grouped[click.user_id].append(click)
    for user_clicks in grouped.values():
        user_clicks.sort(key=lambda click: click.timestamp)
    return grouped


def naive_attribute(purchases: list[Purchase], clicks: list[Click]) -> dict[str, str]:
    """Original join: the click nearest in time, before OR after the purchase."""
    grouped = clicks_by_user(clicks)
    result = {}
    for purchase in purchases:
        best_campaign = UNATTRIBUTED
        best_distance = None
        for click in grouped.get(purchase.user_id, []):
            # Bug: abs() lets a click after the purchase win.
            distance = abs(purchase.timestamp - click.timestamp)
            if best_distance is None or distance < best_distance:
                best_campaign, best_distance = click.campaign, distance
        result[purchase.order_id] = best_campaign
    return result


def last_click_before(user_clicks: list[Click], timestamp: int) -> Click | None:
    """Latest click at or before timestamp (user_clicks must be sorted by time)."""
    click_times = [click.timestamp for click in user_clicks]
    # bisect_right puts a click at exactly the purchase time on the "before" side.
    position = bisect.bisect_right(click_times, timestamp)
    if position == 0:
        return None
    return user_clicks[position - 1]


def fixed_attribute(purchases: list[Purchase], clicks: list[Click],
                    window_seconds: int = ATTRIBUTION_WINDOW_SECONDS) -> dict[str, str]:
    """Backward as-of join: last click before the purchase, within the window."""
    grouped = clicks_by_user(clicks)
    result = {}
    for purchase in purchases:
        click = last_click_before(grouped.get(purchase.user_id, []), purchase.timestamp)
        if click is None or purchase.timestamp - click.timestamp > window_seconds:
            result[purchase.order_id] = UNATTRIBUTED
        else:
            result[purchase.order_id] = click.campaign
    return result


def credit_per_campaign(attribution: dict[str, str]) -> dict[str, int]:
    """How many purchases each campaign is credited with."""
    return dict(Counter(attribution.values()))
