"""Demand-forecast training set that only contains products that survived.

The training job joined two years of weekly sales to the *current* product
catalog with an inner join. Products that sold badly were delisted, so they
are no longer in the current catalog and all their sales silently vanished.
The model learned launch demand from survivors only and overestimated how
much a new product sells in its first weeks.

The fix joins sales to the catalog *history* (every product ever listed,
with the dates it was on sale), keeps discontinued products, and reports how
many sales rows and units the join dropped so a lossy join cannot pass
silently.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

LAUNCH_WEEKS = 8                 # "launch demand" = average weekly units in the first 8 weeks
MAX_DROPPED_UNIT_SHARE = 0.01    # fail the build if the join loses more than 1% of units


@dataclass(frozen=True)
class CatalogEntry:
    """One product as recorded in the catalog history table."""

    product_id: str
    category: str
    listed_from: date
    listed_to: date | None       # None = still on sale today


@dataclass(frozen=True)
class WeeklySale:
    """Units of one product sold in the week starting on ``week_start``."""

    product_id: str
    week_start: date
    units: int


@dataclass(frozen=True)
class TrainingRow:
    """A sale enriched with catalog attributes, ready for feature building."""

    product_id: str
    category: str
    weeks_since_launch: int
    units: int


@dataclass(frozen=True)
class JoinLossReport:
    """How much of the sales table the join failed to match."""

    sales_rows: int
    dropped_rows: int
    sales_units: int
    dropped_units: int

    def dropped_unit_share(self) -> float:
        """Share of all sold units that did not make it into training."""
        if self.sales_units == 0:
            return 0.0
        return self.dropped_units / self.sales_units


class LossyJoinError(Exception):
    """The catalog join dropped too much of the sales history."""


def current_catalog(history: list[CatalogEntry], today: date) -> list[CatalogEntry]:
    """What the catalog service returns today: only products still on sale."""
    current = []
    for entry in history:
        if entry.listed_to is None or entry.listed_to > today:
            current.append(entry)
    return current


def to_training_row(sale: WeeklySale, entry: CatalogEntry) -> TrainingRow:
    """Attach catalog attributes to one sale."""
    weeks_since_launch = (sale.week_start - entry.listed_from).days // 7
    return TrainingRow(sale.product_id, entry.category, weeks_since_launch, sale.units)


def naive_build_training_set(sales: list[WeeklySale], history: list[CatalogEntry],
                             today: date) -> list[TrainingRow]:
    """Original job: inner join to today's catalog; delisted products disappear."""
    catalog_by_id = {entry.product_id: entry for entry in current_catalog(history, today)}
    rows = []
    for sale in sales:
        entry = catalog_by_id.get(sale.product_id)
        if entry is not None:
            rows.append(to_training_row(sale, entry))
    return rows


def was_listed(entry: CatalogEntry, day: date) -> bool:
    """True if the product was on sale on ``day`` (listed_to is exclusive)."""
    if day < entry.listed_from:
        return False
    return entry.listed_to is None or day < entry.listed_to


def build_training_set(sales: list[WeeklySale], history: list[CatalogEntry]
                       ) -> tuple[list[TrainingRow], JoinLossReport]:
    """Fixed job: as-of join to the full catalog history, plus a loss report.

    Discontinued products stay in, because their weak launches are exactly
    what the model must learn from. A sale is matched only if the product was
    listed in that week, so a typo'd or pre-launch sale is counted as lost
    instead of being attached to the wrong period.
    """
    history_by_id = {entry.product_id: entry for entry in history}
    rows: list[TrainingRow] = []
    dropped_rows = 0
    dropped_units = 0
    for sale in sales:
        entry = history_by_id.get(sale.product_id)
        if entry is None or not was_listed(entry, sale.week_start):
            dropped_rows += 1
            dropped_units += sale.units
            continue
        rows.append(to_training_row(sale, entry))
    total_units = sum(sale.units for sale in sales)
    report = JoinLossReport(len(sales), dropped_rows, total_units, dropped_units)
    return rows, report


def check_join_loss(report: JoinLossReport,
                    max_share: float = MAX_DROPPED_UNIT_SHARE) -> None:
    """Raise if the join lost more than ``max_share`` of the sold units."""
    if report.dropped_unit_share() > max_share:
        raise LossyJoinError(
            f"join dropped {report.dropped_rows} of {report.sales_rows} rows "
            f"({report.dropped_unit_share():.1%} of units)")


def launch_demand_estimate(rows: list[TrainingRow]) -> float:
    """Average weekly units per product over its first LAUNCH_WEEKS weeks.

    This stands in for the forecast model's prior for a brand-new product.
    """
    units_per_product: dict[str, int] = {}
    weeks_per_product: dict[str, int] = {}
    for row in rows:
        if row.weeks_since_launch >= LAUNCH_WEEKS:
            continue
        units_per_product[row.product_id] = units_per_product.get(row.product_id, 0) + row.units
        weeks_per_product[row.product_id] = weeks_per_product.get(row.product_id, 0) + 1
    if not units_per_product:
        return 0.0
    per_product_averages = []
    for product_id, units in units_per_product.items():
        per_product_averages.append(units / weeks_per_product[product_id])
    return sum(per_product_averages) / len(per_product_averages)


def week_starts(first_week: date, last_week: date) -> list[date]:
    """Every Monday-aligned week start from first_week to last_week inclusive."""
    weeks = []
    current = first_week
    while current <= last_week:
        weeks.append(current)
        current += timedelta(days=7)
    return weeks
