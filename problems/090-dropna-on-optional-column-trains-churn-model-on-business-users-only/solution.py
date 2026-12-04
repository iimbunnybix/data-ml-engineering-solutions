"""Training-data prep that drops every row with any missing value.

The churn model's prep step removed every row that had a missing value in any
column, like ``df.dropna()``. Two columns are filled only by some signup
flows: ``company_size`` (business signups only) and ``referral_code``
(referred users only). Dropping on them quietly removed almost every consumer,
so the model was trained on a segment with a very different churn rate.

The fix drops rows only for missing *required* columns (the label and the
core features), fills optional columns with a default plus an explicit
"was missing" flag, ignores columns the model does not use, reports how many
rows each required column removed, and fails if too many rows are dropped.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

MAX_DROP_SHARE = 0.05            # fail the prep if more than 5% of rows are dropped
MISSING_FLAG_SUFFIX = "_missing"

# Segment name -> (share of signups, yearly churn probability).
SIGNUP_SEGMENTS = {
    "consumer_web": (0.60, 0.22),
    "consumer_mobile": (0.25, 0.30),
    "business": (0.15, 0.06),
}
REFERRAL_SHARE = 0.30            # share of signups that came via a referral
MISSING_LABEL_SHARE = 0.01       # label not yet known (customer too new)


class DataPrepError(Exception):
    """Raised when preparing training data would lose too many rows."""


@dataclass(frozen=True)
class ColumnSpec:
    """Which columns the model needs, and how to fill the optional ones."""

    required: tuple[str, ...]
    optional_defaults: dict[str, object]


@dataclass
class PrepReport:
    """Prepared rows plus an account of every row that was dropped."""

    rows: list[dict] = field(default_factory=list)
    input_count: int = 0
    dropped_count: int = 0
    missing_by_column: dict[str, int] = field(default_factory=dict)

    def drop_share(self) -> float:
        """Share of input rows that did not make it into training."""
        if self.input_count == 0:
            return 0.0
        return self.dropped_count / self.input_count


def simulate_customers(count: int, seed: int) -> list[dict]:
    """Customers from three signup flows that fill different columns."""
    rng = random.Random(seed)
    customers = []
    for customer_id in range(count):
        segment = pick_segment(rng)
        churn_probability = SIGNUP_SEGMENTS[segment][1]
        row = {
            "customer_id": customer_id,
            "signup_flow": segment,
            "tenure_months": rng.randint(1, 36),
            "monthly_spend": round(rng.uniform(5, 200), 2),
            "company_size": rng.randint(5, 500) if segment == "business" else None,
            "referral_code": None,
            "churned": rng.random() < churn_probability,
        }
        if rng.random() < REFERRAL_SHARE:
            row["referral_code"] = f"REF{customer_id:05d}"
        if rng.random() < MISSING_LABEL_SHARE:
            row["churned"] = None
        customers.append(row)
    return customers


def pick_segment(rng: random.Random) -> str:
    """Draw a signup flow according to SIGNUP_SEGMENTS shares."""
    draw = rng.random()
    cumulative = 0.0
    for segment, (share, _) in SIGNUP_SEGMENTS.items():
        cumulative += share
        if draw < cumulative:
            return segment
    return segment  # floating-point rounding at the very top of the range


# --- Original prep -----------------------------------------------------------------

def naive_dropna(rows: list[dict]) -> list[dict]:
    """Keep only rows where every column has a value (the original prep)."""
    kept = []
    for row in rows:
        if all(value is not None for value in row.values()):
            kept.append(row)
    return kept


# --- Fixed prep --------------------------------------------------------------------

def missing_required(row: dict, spec: ColumnSpec) -> list[str]:
    """Required columns this row has no value for."""
    missing = []
    for column in spec.required:
        if row.get(column) is None:
            missing.append(column)
    return missing


def build_training_row(row: dict, spec: ColumnSpec) -> dict:
    """Required columns as-is, optional ones filled and flagged.

    The flag keeps the information "this field was empty" (which itself says
    which signup flow the user came from) instead of hiding it behind a
    default value. Columns not in the spec are left out entirely.
    """
    prepared = {column: row[column] for column in spec.required}
    for column, default in spec.optional_defaults.items():
        value = row.get(column)
        prepared[column + MISSING_FLAG_SUFFIX] = value is None
        prepared[column] = default if value is None else value
    return prepared


def prepare_training_rows(rows: list[dict], spec: ColumnSpec,
                          max_drop_share: float = MAX_DROP_SHARE) -> PrepReport:
    """Drop only rows missing required columns; fail if too many are lost."""
    report = PrepReport(input_count=len(rows))
    report.missing_by_column = {column: 0 for column in spec.required}
    for row in rows:
        missing = missing_required(row, spec)
        if missing:
            report.dropped_count += 1
            for column in missing:
                report.missing_by_column[column] += 1
            continue
        report.rows.append(build_training_row(row, spec))
    if report.drop_share() > max_drop_share:
        raise DataPrepError(
            f"dropped {report.dropped_count} of {report.input_count} rows "
            f"({report.drop_share():.1%} > {max_drop_share:.1%}); "
            f"missing by column: {report.missing_by_column}")
    return report


def churn_rate(rows: list[dict]) -> float:
    """Share of rows whose label says the customer churned."""
    if not rows:
        raise ValueError("no rows")
    return sum(1 for row in rows if row["churned"]) / len(rows)


def segment_shares(rows: list[dict], key: str = "signup_flow") -> dict[str, float]:
    """Share of rows per signup flow, to see who the model is trained on."""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return {segment: count / len(rows) for segment, count in counts.items()}
