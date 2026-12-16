"""Roll daily balance snapshots up to a month without counting the same money daily.

A wallet company stores one row per account per day with that day's balance. The
monthly dashboard used SUM(balance), like every other tile, and so counted the
same money once for each day of the month. A balance is a level, not a flow: it
can be added across accounts but not across days. This module reports the
closing balance and the average daily balance instead.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class BalanceSnapshot:
    """The balance of one account at the end of one day."""
    account_id: str
    day: date
    balance: int  # whole rupees


def naive_month_total(snapshots: list[BalanceSnapshot], first_day: date, last_day: date) -> int:
    """Original tile: SUM(balance) over every row of the month."""
    total = 0
    for snapshot in snapshots:
        if first_day <= snapshot.day <= last_day:
            total += snapshot.balance
    return total


def latest_balances(snapshots: list[BalanceSnapshot], as_of: date) -> dict[str, int]:
    """Each account's most recent balance on or before `as_of`.

    Using the latest row, not only rows dated `as_of`, matters when a snapshot
    is missing: the account still has its money on that day.
    """
    latest: dict[str, BalanceSnapshot] = {}
    for snapshot in snapshots:
        if snapshot.day > as_of:
            continue
        known = latest.get(snapshot.account_id)
        if known is None or snapshot.day > known.day:
            latest[snapshot.account_id] = snapshot
    return {account_id: snapshot.balance for account_id, snapshot in latest.items()}


def closing_balance(snapshots: list[BalanceSnapshot], last_day: date) -> int:
    """Money held at the end of the period: add across accounts, never across days."""
    return sum(latest_balances(snapshots, last_day).values())


def average_daily_balance(snapshots: list[BalanceSnapshot],
                          first_day: date, last_day: date) -> float:
    """Average of the daily totals, for metrics such as interest earned.

    It divides by the days in the calendar, not by the number of rows, so an
    account opened in the middle of the month counts only for its own days.
    """
    if last_day < first_day:
        raise ValueError("last_day must not be before first_day")
    sum_of_daily_totals = 0
    day_count = 0
    day = first_day
    while day <= last_day:
        sum_of_daily_totals += closing_balance(snapshots, day)
        day_count += 1
        day += ONE_DAY
    return sum_of_daily_totals / day_count
