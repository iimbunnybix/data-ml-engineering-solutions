"""Load partner CSV feeds by column name, so an inserted column cannot shift values.

The demand-forecasting pipeline ingested a partner's daily order export with
``row[0], row[1], row[2], row[3]``, skipping the header line. The partner added
a ``discount`` column before ``amount``. Every value after it moved one place
to the right: the pipeline read discounts as order amounts, the numbers still
parsed, and revenue features silently collapsed.

The fix reads the header, maps each required field by (normalised) name,
fails loudly if a required column is missing or a header name is duplicated,
and reports extra columns so schema changes are seen the day they happen.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

REQUIRED_COLUMNS = ("order_id", "sku", "quantity", "amount")


class SchemaError(ValueError):
    """The feed's header does not match what the pipeline needs."""


@dataclass(frozen=True)
class Order:
    order_id: str
    sku: str
    quantity: int
    amount: float


@dataclass
class LoadResult:
    orders: list[Order]
    extra_columns: list[str] = field(default_factory=list)


def naive_load(csv_text: str) -> list[Order]:
    """Original loader: skips the header and trusts column positions."""
    reader = csv.reader(io.StringIO(csv_text))
    next(reader)
    orders = []
    for row in reader:
        orders.append(Order(row[0], row[1], int(row[2]), float(row[3])))
    return orders


def normalise_header(name: str) -> str:
    """'  Amount ' and 'amount' are the same column; partners are not consistent."""
    return name.strip().lower()


def column_positions(header: list[str]) -> dict[str, int]:
    """Map each normalised header name to its position, refusing duplicates."""
    positions: dict[str, int] = {}
    for position, raw_name in enumerate(header):
        name = normalise_header(raw_name)
        if name in positions:
            # Two "amount" columns: guessing which one is meant would be a silent bug.
            raise SchemaError(f"duplicate column {name!r} in header")
        positions[name] = position
    return positions


def check_required(positions: dict[str, int]) -> None:
    """Fail before reading any row if a column the pipeline needs is gone."""
    missing = [name for name in REQUIRED_COLUMNS if name not in positions]
    if missing:
        raise SchemaError(f"missing required columns: {missing}")


def parse_row(row: list[str], positions: dict[str, int], line_number: int) -> Order:
    """Build an Order from one data row using named positions."""
    if len(row) != len(positions):
        raise SchemaError(f"line {line_number}: {len(row)} fields, header has {len(positions)}")
    return Order(
        order_id=row[positions["order_id"]],
        sku=row[positions["sku"]],
        quantity=int(row[positions["quantity"]]),
        amount=float(row[positions["amount"]]),
    )


def load_by_name(csv_text: str) -> LoadResult:
    """Load orders by header name and report columns the pipeline does not use."""
    reader = csv.reader(io.StringIO(csv_text))
    header = next(reader, None)
    if header is None:
        raise SchemaError("feed is empty: no header line")
    positions = column_positions(header)
    check_required(positions)
    orders = []
    # Line 1 is the header, so data starts on line 2.
    for line_number, row in enumerate(reader, start=2):
        orders.append(parse_row(row, positions, line_number))
    extra = [name for name in positions if name not in REQUIRED_COLUMNS]
    return LoadResult(orders, extra)
