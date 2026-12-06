"""A ranker retrained on clicks kept putting the old top results first.

The product-search team retrained its ranking on click-through rate (clicks /
impressions per item). But users mostly click near the top of the list, so an
item shown at position 1 collects far more clicks than an equally good item at
position 8. The click rate measured the old ranking's positions, not item
quality, and every retrain reproduced the old order. This module estimates how
likely each position is to be examined from a small slice of randomly shuffled
traffic, and then weights every click by 1 / that propensity (inverse
propensity scoring) to recover each item's position-free click rate.
"""
from __future__ import annotations

from dataclasses import dataclass

# Positions this rarely examined would get huge weights from a handful of
# clicks; clipping trades a little bias for much lower variance.
MIN_PROPENSITY = 0.05


@dataclass
class ClickCounts:
    """How often an item was shown at one position, and how often clicked."""

    impressions: int = 0
    clicks: int = 0


# (item_id, position) -> counts. Positions start at 1 (the top result).
ClickLog = dict[tuple[str, int], ClickCounts]


def record(log: ClickLog, item_id: str, position: int, clicked: bool) -> None:
    """Add one impression (and maybe a click) to the log."""
    counts = log.setdefault((item_id, position), ClickCounts())
    counts.impressions += 1
    if clicked:
        counts.clicks += 1


def naive_item_ctr(log: ClickLog) -> dict[str, float]:
    """Original scoring: clicks / impressions per item, ignoring position."""
    impressions: dict[str, int] = {}
    clicks: dict[str, int] = {}
    for (item_id, _position), counts in log.items():
        impressions[item_id] = impressions.get(item_id, 0) + counts.impressions
        clicks[item_id] = clicks.get(item_id, 0) + counts.clicks
    return {item_id: clicks[item_id] / impressions[item_id] for item_id in impressions}


def estimate_propensities(randomized_log: ClickLog) -> dict[int, float]:
    """Estimate P(examined | position), relative to position 1.

    In randomly shuffled traffic every position sees the same mix of items,
    so any difference in click rate between positions is caused by the
    position alone.
    """
    impressions: dict[int, int] = {}
    clicks: dict[int, int] = {}
    for (_item_id, position), counts in randomized_log.items():
        impressions[position] = impressions.get(position, 0) + counts.impressions
        clicks[position] = clicks.get(position, 0) + counts.clicks
    if clicks.get(1, 0) == 0:
        raise ValueError("randomized log has no clicks at position 1")
    top_ctr = clicks[1] / impressions[1]
    propensities = {}
    for position in sorted(impressions):
        position_ctr = clicks[position] / impressions[position]
        propensities[position] = max(MIN_PROPENSITY, min(1.0, position_ctr / top_ctr))
    return propensities


def ips_item_ctr(log: ClickLog, propensities: dict[int, float]) -> dict[str, float]:
    """Position-debiased click rate: clicks / expected examinations per item.

    Dividing clicks by the sum of propensities over the item's impressions is
    the same as weighting each click by 1 / propensity, normalised so an
    item always shown at position 1 keeps its plain click rate.
    """
    examinations: dict[str, float] = {}
    clicks: dict[str, int] = {}
    for (item_id, position), counts in log.items():
        if position not in propensities:
            raise ValueError(f"no propensity estimate for position {position}")
        examined = counts.impressions * propensities[position]
        examinations[item_id] = examinations.get(item_id, 0.0) + examined
        clicks[item_id] = clicks.get(item_id, 0) + counts.clicks
    return {item_id: clicks[item_id] / examinations[item_id] for item_id in examinations}


def merge_logs(first: ClickLog, second: ClickLog) -> ClickLog:
    """Combine two click logs (e.g. normal and randomized traffic)."""
    merged: ClickLog = {}
    for log in (first, second):
        for key, counts in log.items():
            total = merged.setdefault(key, ClickCounts())
            total.impressions += counts.impressions
            total.clicks += counts.clicks
    return merged


def rank_items(scores: dict[str, float]) -> list[str]:
    """Order items best first; ties broken by item id so results are stable."""
    return sorted(scores, key=lambda item_id: (-scores[item_id], item_id))
