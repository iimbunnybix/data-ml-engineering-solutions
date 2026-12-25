"""Keep "no data" separate from "zero sales" so pipeline outages do not drag forecasts down.

A store-replenishment forecast predicts each day's sales as the average of the
same weekday over the last four weeks. The job that builds the daily series
filled every day without rows with 0. One Monday the sales export failed, that
Monday became "0 sales", and the next Monday's forecast (and order quantity)
came in 25% low. The fix marks a day as known only if its load finished, keeps
other days as missing (None), and averages only known days.
"""
from __future__ import annotations

from datetime import date, timedelta

WEEKS_OF_HISTORY = 4      # same-weekday values averaged by the forecast
MIN_KNOWN_WEEKS = 2       # fewer known values than this is too little to forecast
DAYS_PER_WEEK = 7

SaleRow = tuple[date, float]          # (sale date, amount) from the sales export
DailySeries = dict[date, float | None]


class NotEnoughHistory(Exception):
    """Too many recent days are missing to make a trustworthy forecast."""


def days_between(start: date, end: date) -> list[date]:
    """Every date from start to end, inclusive."""
    days = []
    current = start
    while current <= end:
        days.append(current)
        current += timedelta(days=1)
    return days


def naive_daily_series(rows: list[SaleRow], start: date, end: date) -> DailySeries:
    """Original code: a day with no rows is assumed to have sold nothing."""
    series: DailySeries = {day: 0.0 for day in days_between(start, end)}
    for sale_date, amount in rows:
        if sale_date in series:
            series[sale_date] += amount
    return series


def daily_series(rows: list[SaleRow], completed_loads: set[date],
                 start: date, end: date) -> DailySeries:
    """Sum sales per day, but only for days whose load is known to have finished.

    A day without a completed load is None ("unknown"), even if some rows exist,
    because a half-finished load would look like a slow day.
    """
    series: DailySeries = {}
    for day in days_between(start, end):
        series[day] = 0.0 if day in completed_loads else None
    for sale_date, amount in rows:
        current = series.get(sale_date)
        if current is not None:
            series[sale_date] = current + amount
    return series


def same_weekday_history(series: DailySeries, target: date) -> list[float | None]:
    """The values for target's weekday in each of the previous WEEKS_OF_HISTORY weeks."""
    history = []
    for weeks_back in range(1, WEEKS_OF_HISTORY + 1):
        day = target - timedelta(days=DAYS_PER_WEEK * weeks_back)
        history.append(series.get(day))
    return history


def naive_forecast(series: DailySeries, target: date) -> float:
    """Original forecast: plain average, where a fake 0 counts like a real day."""
    history = same_weekday_history(series, target)
    total = 0.0
    for value in history:
        total += value or 0.0
    return total / len(history)


def forecast(series: DailySeries, target: date) -> float:
    """Average only the known same-weekday values; refuse if too few are known."""
    known_values = []
    for value in same_weekday_history(series, target):
        # None means "we do not know", which must not be averaged in as 0.
        if value is not None:
            known_values.append(value)
    if len(known_values) < MIN_KNOWN_WEEKS:
        raise NotEnoughHistory(f"only {len(known_values)} known values for {target}")
    return sum(known_values) / len(known_values)
