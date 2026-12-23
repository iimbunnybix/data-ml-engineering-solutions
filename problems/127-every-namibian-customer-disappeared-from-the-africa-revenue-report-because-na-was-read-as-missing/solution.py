"""Namibian customers vanished from reports because the loader read "NA" as missing.

The customer extract is a CSV whose ``country`` column holds ISO 3166 two-letter
codes. The shared loader turned a fixed set of "missing value" tokens into
``None`` in every column, and that set contained "NA", which is also Namibia's
country code. Every Namibian customer got ``country=None`` and was reported
under "unknown".

The fix makes missing-value tokens a per-column setting: free-text and numeric
columns keep the usual tokens, while code columns treat only an empty cell as
missing and validate the code against the known list.
"""
from __future__ import annotations

import csv
import io

# The loader's global tokens, as many CSV libraries ship them by default.
DEFAULT_MISSING_TOKENS = frozenset({"", "NA", "N/A", "NULL", "null", "NaN", "None"})
# For code columns only an empty cell means "not provided".
EMPTY_ONLY = frozenset({""})
UNKNOWN_COUNTRY = "unknown"

# Enough of the ISO 3166-1 alpha-2 list for this example.
KNOWN_COUNTRY_CODES = frozenset({"NA", "ZA", "BW", "KE", "NG", "GB", "IN", "US"})
COUNTRY_TO_REGION = {
    "NA": "Africa", "ZA": "Africa", "BW": "Africa", "KE": "Africa", "NG": "Africa",
    "GB": "Europe", "IN": "Asia", "US": "Americas",
}

# Which missing tokens apply to which column.
CUSTOMER_COLUMN_MISSING_TOKENS = {
    "customer_id": EMPTY_ONLY,
    "country": EMPTY_ONLY,
    "lifetime_spend": DEFAULT_MISSING_TOKENS,
}


class BadRowError(ValueError):
    """A row has a value that is neither valid nor missing."""


def naive_load(csv_text: str) -> list[dict[str, str | None]]:
    """Original loader: the same missing tokens for every column."""
    rows = []
    for raw_row in csv.DictReader(io.StringIO(csv_text)):
        row: dict[str, str | None] = {}
        for column, value in raw_row.items():
            row[column] = None if value.strip() in DEFAULT_MISSING_TOKENS else value.strip()
        rows.append(row)
    return rows


def clean_value(column: str, value: str) -> str | None:
    """Apply this column's own missing tokens; unlisted columns use the defaults."""
    tokens = CUSTOMER_COLUMN_MISSING_TOKENS.get(column, DEFAULT_MISSING_TOKENS)
    stripped = value.strip()
    if stripped in tokens:
        return None
    return stripped


def validate_country(country: str | None, line_number: int) -> None:
    """A country that is present must be a real code, so typos fail loudly."""
    if country is not None and country not in KNOWN_COUNTRY_CODES:
        raise BadRowError(f"line {line_number}: unknown country code {country!r}")


def load_customers(csv_text: str) -> list[dict[str, str | None]]:
    """Fixed loader: per-column missing tokens plus country-code validation."""
    rows = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for raw_row in reader:
        row: dict[str, str | None] = {}
        for column, value in raw_row.items():
            row[column] = clean_value(column, value)
        validate_country(row.get("country"), reader.line_num)
        rows.append(row)
    return rows


def revenue_by_region(rows: list[dict[str, str | None]]) -> dict[str, float]:
    """Sum lifetime spend per region; rows without a usable country go to 'unknown'."""
    totals: dict[str, float] = {}
    for row in rows:
        country = row.get("country")
        region = COUNTRY_TO_REGION.get(country, UNKNOWN_COUNTRY) if country else UNKNOWN_COUNTRY
        spend_text = row.get("lifetime_spend")
        spend = float(spend_text) if spend_text is not None else 0.0
        totals[region] = totals.get(region, 0.0) + spend
    return totals
