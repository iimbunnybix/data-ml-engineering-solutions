"""Revenue pipeline that stores money as integer cents instead of float32.

To halve storage, the pipeline wrote order amounts to a float32 column and the
daily job summed that column in float32. float32 keeps only 24 bits of
precision (about 7 significant digits), so large amounts lost cents on write
and the running total lost whole dollars once it reached millions. Finance saw
daily revenue that did not match the payment system. This version stores
integer minor units (cents), sums them exactly, and reconciles the total
against the source before publishing.
"""
from __future__ import annotations

import struct
from array import array
from decimal import Decimal

CENTS_PER_DOLLAR = 100


def to_float32(value: float) -> float:
    """Round a Python float (64-bit) to the nearest float32, as a float32 column does."""
    return struct.unpack("f", struct.pack("f", value))[0]


def cents_to_dollars(cents: int) -> Decimal:
    """Exact dollar amount for display, e.g. 12345 -> Decimal('123.45')."""
    return Decimal(cents) / CENTS_PER_DOLLAR


# --- Original pipeline -------------------------------------------------------

def naive_store(amounts_cents: list[int]) -> array:
    """Original write path: dollars in a float32 column ('f' = 4-byte float)."""
    column = array("f")
    for cents in amounts_cents:
        column.append(cents / CENTS_PER_DOLLAR)
    return column


def naive_daily_total(column: array) -> float:
    """Original daily job: running total kept in float32, like the column type.

    Each addition is rounded to float32, so once the total is large every
    small amount added to it is rounded to the total's coarse step.
    """
    total = 0.0
    for amount in column:
        total = to_float32(total + amount)
    return total


def row_level_errors(amounts_cents: list[int], column: array) -> int:
    """Count rows whose stored float32 no longer rounds back to the original cents."""
    wrong = 0
    for cents, stored in zip(amounts_cents, column):
        if round(stored * CENTS_PER_DOLLAR) != cents:
            wrong += 1
    return wrong


# --- Fixed pipeline ----------------------------------------------------------

def store_cents(amounts_cents: list[int]) -> array:
    """Fixed write path: integer cents in an 8-byte signed integer column ('q')."""
    return array("q", amounts_cents)


def daily_total_cents(column: array) -> int:
    """Exact daily total: integer addition never rounds."""
    total = 0
    for cents in column:
        total += cents
    return total


class ReconciliationError(Exception):
    """The warehouse total does not match the source system's total."""


def reconcile(warehouse_total_cents: int, source_total_cents: int) -> None:
    """Refuse to publish a daily total that differs from the source by even one cent.

    Exact integer totals make a zero-tolerance check possible; with floats the
    team would need a tolerance, and a tolerance hides real data loss too.
    """
    difference = warehouse_total_cents - source_total_cents
    if difference != 0:
        raise ReconciliationError(
            f"warehouse total differs from source by {cents_to_dollars(difference)} dollars"
        )


def publish_daily_revenue(amounts_cents: list[int], source_total_cents: int) -> Decimal:
    """Store, total and reconcile one day's orders; return revenue in dollars."""
    column = store_cents(amounts_cents)
    total_cents = daily_total_cents(column)
    reconcile(total_cents, source_total_cents)
    return cents_to_dollars(total_cents)
