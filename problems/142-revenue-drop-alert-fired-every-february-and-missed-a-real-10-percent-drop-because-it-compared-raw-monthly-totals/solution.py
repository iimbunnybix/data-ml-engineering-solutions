"""Compare months by revenue per day, not by raw monthly totals.

The finance alert compared each month's revenue total with the previous
month's and paged when it fell more than 8%. February has 28 days to
January's 31, a 9.7% drop with no change in business, so it paged every
March 1st. A 31-day month after a 30-day month gets 3.3% for free, which hid
a real 10% fall in daily revenue.

The fix divides each month's total by the number of days it covers and
compares those daily averages. Using the days actually covered also makes
month-to-date comparisons work.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date

DROP_ALERT_THRESHOLD = 0.08  # page when revenue falls more than 8%


@dataclass(frozen=True)
class MonthTotal:
    year: int
    month: int
    revenue_cents: int
    days_covered: int  # days of the month that have data

    @property
    def calendar_days(self) -> int:
        return calendar.monthrange(self.year, self.month)[1]

    @property
    def is_complete(self) -> bool:
        return self.days_covered == self.calendar_days


def monthly_totals(daily_revenue: dict[date, int]) -> list[MonthTotal]:
    """Sum daily revenue per calendar month, remembering how many days it had."""
    sums: dict[tuple[int, int], int] = {}
    days: dict[tuple[int, int], int] = {}
    for day, cents in daily_revenue.items():
        month_key = (day.year, day.month)
        sums[month_key] = sums.get(month_key, 0) + cents
        days[month_key] = days.get(month_key, 0) + 1
    totals = []
    for (year, month) in sorted(sums):
        totals.append(MonthTotal(year, month, sums[(year, month)], days[(year, month)]))
    return totals


def relative_change(previous: float, current: float) -> float:
    """(current - previous) / previous; -0.1 means a 10% fall."""
    if previous <= 0:
        raise ValueError("previous value must be positive to compare against")
    return (current - previous) / previous


def naive_change(previous: MonthTotal, current: MonthTotal) -> float:
    """Original: compare raw totals, whatever the month lengths."""
    return relative_change(previous.revenue_cents, current.revenue_cents)


def average_daily_revenue(month: MonthTotal) -> float:
    """Revenue per covered day, so months of different length are comparable."""
    if month.days_covered <= 0:
        raise ValueError("month has no days of data")
    return month.revenue_cents / month.days_covered


def daily_rate_change(previous: MonthTotal, current: MonthTotal) -> float:
    """Fix: compare average revenue per day."""
    return relative_change(average_daily_revenue(previous), average_daily_revenue(current))


def months_that_alert(totals: list[MonthTotal], use_daily_rate: bool) -> list[tuple[int, int]]:
    """(year, month) of every month that would page, comparing with the month before."""
    alerts = []
    for index in range(1, len(totals)):
        previous, current = totals[index - 1], totals[index]
        if use_daily_rate:
            change = daily_rate_change(previous, current)
        else:
            change = naive_change(previous, current)
        if change < -DROP_ALERT_THRESHOLD:
            alerts.append((current.year, current.month))
    return alerts
