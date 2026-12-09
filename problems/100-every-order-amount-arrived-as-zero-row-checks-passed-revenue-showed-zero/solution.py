"""Catch a column that collapsed to one value, using a trailing profile.

An upstream checkout service shipped a serializer bug that wrote
``amount = 0.0`` on every order. The ingestion contract checked each row on
its own (amount present, numeric, >= 0) and the row count was normal, so the
partition was published and the revenue dashboard showed 0 for the day.
Every single value was valid; the column as a whole was not. This module
profiles each column (distinct values, share of the most common value) and
compares today's profile with the trailing days before publishing.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

Row = dict[str, object]

# A column fails when its distinct-value count drops below this fraction of
# the smallest count seen in the baseline days.
MIN_DISTINCT_RATIO = 0.5
# ...or when its most common value takes this many percentage points more of
# the rows than it ever did in the baseline days.
MAX_TOP_SHARE_INCREASE = 0.20
# Days of history needed before the comparison means anything.
BASELINE_DAYS_REQUIRED = 3


@dataclass(frozen=True)
class ColumnProfile:
    """Shape of one column on one day."""

    distinct_count: int
    top_value_share: float  # fraction of rows holding the most common value


def naive_row_checks(rows: list[Row], expected_min_rows: int) -> list[str]:
    """Original gate: row count plus per-row validity of ``amount``."""
    problems = []
    if len(rows) < expected_min_rows:
        problems.append(f"only {len(rows)} rows")
    for index, row in enumerate(rows):
        amount = row.get("amount")
        if not isinstance(amount, (int, float)) or amount < 0:
            problems.append(f"row {index}: bad amount {amount!r}")
    return problems


def profile_column(rows: list[Row], column: str) -> ColumnProfile:
    """Count distinct values and the share held by the most common one."""
    counts = Counter(row.get(column) for row in rows)
    if not rows:
        return ColumnProfile(distinct_count=0, top_value_share=0.0)
    _value, top_count = counts.most_common(1)[0]
    return ColumnProfile(distinct_count=len(counts),
                         top_value_share=top_count / len(rows))


def check_column(today: ColumnProfile, baseline: list[ColumnProfile],
                 column: str) -> list[str]:
    """Compare one column's profile today with its trailing profiles."""
    problems = []
    smallest_distinct = min(profile.distinct_count for profile in baseline)
    if today.distinct_count < MIN_DISTINCT_RATIO * smallest_distinct:
        problems.append(f"{column}: {today.distinct_count} distinct values, "
                        f"baseline minimum {smallest_distinct}")
    largest_share = max(profile.top_value_share for profile in baseline)
    if today.top_value_share > largest_share + MAX_TOP_SHARE_INCREASE:
        problems.append(f"{column}: most common value covers "
                        f"{today.top_value_share:.0%} of rows, baseline max "
                        f"{largest_share:.0%}")
    return problems


def profile_gate(today_rows: list[Row], baseline_days: list[list[Row]],
                 columns: list[str]) -> list[str]:
    """Fixed gate: fail columns whose shape changed versus the trailing days.

    Without enough history there is nothing to compare with, so the gate
    refuses to pass silently and reports that instead.
    """
    if len(baseline_days) < BASELINE_DAYS_REQUIRED:
        return [f"need {BASELINE_DAYS_REQUIRED} baseline days, "
                f"have {len(baseline_days)}"]
    problems = []
    for column in columns:
        baseline = [profile_column(day, column) for day in baseline_days]
        today = profile_column(today_rows, column)
        problems.extend(check_column(today, baseline, column))
    return problems


def daily_revenue(rows: list[Row]) -> float:
    """What the dashboard shows."""
    total = 0.0
    for row in rows:
        total += float(row["amount"])
    return total
