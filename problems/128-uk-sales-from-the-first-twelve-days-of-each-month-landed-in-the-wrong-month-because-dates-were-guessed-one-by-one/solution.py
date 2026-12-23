"""UK sales from the 1st-12th of each month were booked in the wrong month.

Store files arrive with dates written as "03/04/2024". US stores mean month/day,
UK stores mean day/month. The loader parsed each value on its own: it tried
month/day first and fell back to day/month only when that failed. For a UK date
like "25/04/2024" the fallback worked, but "03/04/2024" (3 April) parsed fine as
4 March, so every UK sale from the first twelve days of a month moved silently.

The fix decides the date order once per file from all of its values, refuses a
file whose order cannot be told apart, and lets a known store override it.
"""
from __future__ import annotations

from datetime import date

MONTH_FIRST = "month_first"
DAY_FIRST = "day_first"
HIGHEST_MONTH = 12


class AmbiguousDateOrder(ValueError):
    """The file's dates fit both orders, or neither; a human must say which."""


def split_date(text: str) -> tuple[int, int, int]:
    """Split "NN/NN/YYYY" into its three numbers."""
    parts = text.strip().split("/")
    if len(parts) != 3:
        raise ValueError(f"not a NN/NN/YYYY date: {text!r}")
    first, second, year = (int(part) for part in parts)
    return first, second, year


def parse_with_order(text: str, order: str) -> date:
    """Parse one date with a known field order."""
    first, second, year = split_date(text)
    if order == MONTH_FIRST:
        return date(year, first, second)
    return date(year, second, first)


def naive_parse(text: str) -> date:
    """Original parser: guess per value, month/day first, day/month as fallback."""
    try:
        return parse_with_order(text, MONTH_FIRST)
    except ValueError:
        return parse_with_order(text, DAY_FIRST)


def possible_orders(text: str) -> set[str]:
    """Which field orders give a valid calendar date for this one value."""
    orders = set()
    for order in (MONTH_FIRST, DAY_FIRST):
        try:
            parse_with_order(text, order)
            orders.add(order)
        except ValueError:
            pass
    return orders


def detect_file_order(values: list[str]) -> str:
    """Pick the one order that fits every value in the file.

    A file is one store's export, so all its dates share one order. A single
    "25/04" proves day-first for the whole file, including its "03/04".
    """
    candidates = {MONTH_FIRST, DAY_FIRST}
    for text in values:
        candidates &= possible_orders(text)
    if len(candidates) == 1:
        return candidates.pop()
    if not candidates:
        raise AmbiguousDateOrder("dates fit neither order; the file mixes formats")
    raise AmbiguousDateOrder("every date fits both orders; set the store's date order")


def parse_file_dates(values: list[str], known_order: str | None = None) -> list[date]:
    """Parse a whole file's dates with one order, detected or configured."""
    order = known_order if known_order is not None else detect_file_order(values)
    parsed = []
    for text in values:
        parsed.append(parse_with_order(text, order))
    return parsed


def sales_by_month(dates: list[date], amounts: list[float]) -> dict[str, float]:
    """Total sales per "YYYY-MM" month."""
    totals: dict[str, float] = {}
    for sale_date, amount in zip(dates, amounts):
        month = f"{sale_date.year:04d}-{sale_date.month:02d}"
        totals[month] = totals.get(month, 0.0) + amount
    return totals
