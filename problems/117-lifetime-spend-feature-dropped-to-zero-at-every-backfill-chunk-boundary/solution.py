"""Backfilling a running-total feature in chunks without losing earlier history.

A churn model uses "lifetime spend so far" per customer per day. The feature
was backfilled one month at a time to keep each job small, and every job
started its running totals at zero, so on the first day of each month every
customer looked brand new. This version gives each chunk an opening balance:
the total of all spend before the chunk's first day. Then any chunk size, and
any order of running the chunks, produces the same values as one full pass.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

DAYS_PER_CHUNK = 30
PURCHASE_CHANCE_PER_DAY = 0.1
MIN_PURCHASE_CENTS = 100
MAX_PURCHASE_CENTS = 20_000


@dataclass(frozen=True)
class Purchase:
    customer_id: str
    day: int            # days since the start of the data
    amount_cents: int


# Feature rows: (customer_id, day) -> lifetime spend up to and including that day.
FeatureRows = dict[tuple[str, int], int]


def chunk_ranges(first_day: int, last_day: int, days_per_chunk: int) -> list[tuple[int, int]]:
    """Split [first_day, last_day] into inclusive (start, end) ranges of days_per_chunk."""
    ranges = []
    start = first_day
    while start <= last_day:
        end = min(start + days_per_chunk - 1, last_day)
        ranges.append((start, end))
        start = end + 1
    return ranges


def running_totals(purchases: list[Purchase], start_day: int, end_day: int,
                   opening_totals: dict[str, int]) -> FeatureRows:
    """Running spend per customer for days in [start_day, end_day], starting from opening_totals."""
    totals = dict(opening_totals)
    rows: FeatureRows = {}
    in_chunk = [p for p in purchases if start_day <= p.day <= end_day]
    # Sorting by day makes the running sum follow time, whatever the input order.
    for purchase in sorted(in_chunk, key=lambda p: p.day):
        totals[purchase.customer_id] = totals.get(purchase.customer_id, 0) + purchase.amount_cents
        rows[(purchase.customer_id, purchase.day)] = totals[purchase.customer_id]
    return rows


def naive_backfill_chunk(purchases: list[Purchase], start_day: int, end_day: int) -> FeatureRows:
    """Original job: every chunk starts counting from zero."""
    return running_totals(purchases, start_day, end_day, opening_totals={})


def spend_before(purchases: list[Purchase], day: int) -> dict[str, int]:
    """Total spend per customer strictly before `day`: the chunk's opening balance."""
    totals: dict[str, int] = {}
    for purchase in purchases:
        if purchase.day < day:
            totals[purchase.customer_id] = totals.get(purchase.customer_id, 0) + purchase.amount_cents
    return totals


def backfill_chunk(purchases: list[Purchase], start_day: int, end_day: int) -> FeatureRows:
    """Fixed job: start from all spend before the chunk, so the chunk stands on its own."""
    opening = spend_before(purchases, start_day)
    return running_totals(purchases, start_day, end_day, opening)


def run_backfill(chunk_job, purchases: list[Purchase], first_day: int, last_day: int,
                 days_per_chunk: int = DAYS_PER_CHUNK,
                 reverse_order: bool = False) -> FeatureRows:
    """Run `chunk_job` over every chunk (optionally newest first) and merge the rows."""
    ranges = chunk_ranges(first_day, last_day, days_per_chunk)
    if reverse_order:
        ranges.reverse()
    rows: FeatureRows = {}
    for start_day, end_day in ranges:
        rows.update(chunk_job(purchases, start_day, end_day))
    return rows


def full_history_reference(purchases: list[Purchase]) -> FeatureRows:
    """What the feature should be: one pass over all history from day 0."""
    if not purchases:
        return {}
    last_day = max(p.day for p in purchases)
    return running_totals(purchases, 0, last_day, opening_totals={})


def count_wrong_rows(rows: FeatureRows, reference: FeatureRows) -> int:
    """Number of feature rows that differ from the full-history values."""
    wrong = 0
    for key, expected in reference.items():
        if rows.get(key) != expected:
            wrong += 1
    return wrong


def simulate_purchases(rng: random.Random, customer_count: int, day_count: int) -> list[Purchase]:
    """Each customer buys on about one day in ten, for a random amount."""
    purchases = []
    for customer_index in range(customer_count):
        customer_id = f"c{customer_index}"
        for day in range(day_count):
            if rng.random() < PURCHASE_CHANCE_PER_DAY:
                purchases.append(Purchase(customer_id, day, rng.randint(MIN_PURCHASE_CENTS, MAX_PURCHASE_CENTS)))
    return purchases
