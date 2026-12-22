"""Rank week-over-week "top movers" without letting tiny baselines win.

A weekly report ranked products by percent change in units sold. A product
that went from 0 to 40 units had infinite growth and one that went from 1 to
9 units had +800%, so the top of the list was new launches and one-unit
sellers, while a product that went from 120 to 300 units (+150%, a real
demand spike that needed restocking) was buried. This module puts new
products in their own list, leaves out products whose baseline is too small
for a percentage to mean anything, and ranks the rest by percent change.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Below this many units last week, a percentage is mostly noise: one extra
# sale moves it by 2% or more. Chosen by the merchandising team.
MIN_BASELINE_UNITS = 50


@dataclass(frozen=True)
class WeeklySales:
    product: str
    previous_units: int
    current_units: int


@dataclass(frozen=True)
class Mover:
    product: str
    previous_units: int
    current_units: int
    percent_change: float


@dataclass
class MoversReport:
    risers: list[Mover]
    new_products: list[WeeklySales]
    too_small_to_rank: list[WeeklySales]


def naive_percent_change(previous: int, current: int) -> float:
    """Original formula; a zero baseline becomes infinity, as in a dashboard tool."""
    if previous == 0:
        return math.inf
    return (current - previous) / previous * 100


def naive_top_movers(sales: list[WeeklySales], limit: int) -> list[str]:
    """Original report: every product ranked by raw percent change."""
    ranked = sorted(
        sales,
        key=lambda row: naive_percent_change(row.previous_units, row.current_units),
        reverse=True,
    )
    return [row.product for row in ranked[:limit]]


def percent_change(previous: int, current: int) -> float:
    """Percent change for a non-zero baseline; a zero baseline has no percentage."""
    if previous <= 0:
        raise ValueError("percent change needs a positive baseline")
    return (current - previous) / previous * 100


def classify(row: WeeklySales) -> str:
    """Put one product in exactly one bucket: 'new', 'small', 'idle' or 'rankable'."""
    if row.previous_units < 0 or row.current_units < 0:
        raise ValueError(f"negative units for {row.product}")
    if row.previous_units == 0 and row.current_units == 0:
        return "idle"
    if row.previous_units == 0:
        return "new"
    if row.previous_units < MIN_BASELINE_UNITS:
        return "small"
    return "rankable"


def build_movers_report(sales: list[WeeklySales], limit: int) -> MoversReport:
    """Top `limit` risers by percent change, plus new and too-small products listed apart."""
    rankable: list[Mover] = []
    new_products: list[WeeklySales] = []
    too_small: list[WeeklySales] = []
    for row in sales:
        bucket = classify(row)
        if bucket == "new":
            new_products.append(row)
        elif bucket == "small":
            too_small.append(row)
        elif bucket == "rankable":
            change = percent_change(row.previous_units, row.current_units)
            rankable.append(Mover(row.product, row.previous_units, row.current_units, change))
    risers = [mover for mover in rankable if mover.percent_change > 0]
    # Ties broken by the larger absolute gain, then by name, so the report is stable.
    risers.sort(key=lambda mover: (-mover.percent_change,
                                   -(mover.current_units - mover.previous_units),
                                   mover.product))
    new_products.sort(key=lambda row: (-row.current_units, row.product))
    return MoversReport(risers[:limit], new_products, too_small)
