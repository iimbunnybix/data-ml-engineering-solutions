"""Estimate demand correctly when the shelf sometimes runs empty.

A bakery chain ordered each day's stock from the average units sold in the
last two weeks. On a sold-out day, sales stop at the stock level, so the
average can never rise above what was ordered, and the forecast never noticed
that demand had grown. This module divides units sold by the time the product was actually
on the shelf, so the hours after a sell-out are treated as "unknown" and not as
"nobody wanted any".
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable

OPEN_MINUTES_PER_DAY = 720  # 12 opening hours
HISTORY_DAYS = 14


@dataclass(frozen=True)
class SalesDay:
    """What the till and stock system record for one product on one day."""
    units_sold: int
    minutes_in_stock: float  # time from opening until the shelf was empty


class NoDemandEvidence(Exception):
    """The product was never on the shelf, so sales say nothing about demand."""


def naive_daily_demand(history: list[SalesDay]) -> float:
    """Original forecast: average units sold, as if sales were the same as demand."""
    total_units = sum(day.units_sold for day in history)
    return total_units / len(history)


def demand_from_time_in_stock(history: list[SalesDay]) -> float:
    """Units sold per minute on the shelf, scaled up to a full opening day.

    Totals are divided once instead of averaging each day's rate, so a day that
    was in stock for ten minutes does not count as much as a full day.
    """
    total_units = sum(day.units_sold for day in history)
    total_minutes = sum(day.minutes_in_stock for day in history)
    if total_minutes <= 0:
        raise NoDemandEvidence("product was out of stock for the whole history")
    return total_units / total_minutes * OPEN_MINUTES_PER_DAY


def simulate_day(stock: int, daily_demand: float, rng: random.Random) -> tuple[SalesDay, int]:
    """Let customers arrive at random; return the recorded day and the unseen lost sales."""
    if stock == 0:
        minutes_in_stock = 0.0
    else:
        minutes_in_stock = float(OPEN_MINUTES_PER_DAY)
    units_sold = 0
    lost_sales = 0
    arrivals_per_minute = daily_demand / OPEN_MINUTES_PER_DAY
    minute = rng.expovariate(arrivals_per_minute)
    while minute < OPEN_MINUTES_PER_DAY:
        if units_sold < stock:
            units_sold += 1
            if units_sold == stock:
                minutes_in_stock = minute
        else:
            lost_sales += 1
        minute += rng.expovariate(arrivals_per_minute)
    return SalesDay(units_sold, minutes_in_stock), lost_sales


@dataclass(frozen=True)
class SimulationResult:
    final_order: int
    units_sold: int
    lost_sales: int


def simulate_ordering(forecast: Callable[[list[SalesDay]], float], days: int,
                      daily_demand: float, first_order: int, seed: int) -> SimulationResult:
    """Order each day's stock from a forecast that only sees recorded sales."""
    rng = random.Random(seed)
    history: list[SalesDay] = []
    order = first_order
    total_sold = 0
    total_lost = 0
    for _ in range(days):
        day, lost_sales = simulate_day(order, daily_demand, rng)
        history.append(day)
        total_sold += day.units_sold
        total_lost += lost_sales
        if len(history) >= HISTORY_DAYS:
            order = math.ceil(forecast(history[-HISTORY_DAYS:]))
    return SimulationResult(order, total_sold, total_lost)
