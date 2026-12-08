"""Join training features as of when they were published, not their event time.

A daily merchant-risk feature ("confirmed fraud reports for day D") is
computed by a batch job that finishes at 06:00 on day D+1. The backtest joined
each transaction to the feature row whose *event date* was on or before the
transaction, so a 14:00 payment on day D saw the full day D's fraud count,
which did not exist yet at 14:00. Offline recall looked perfect; live recall
was far lower. This module joins on ``published_at`` instead, so the backtest
sees exactly what the live scorer could see.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

# The batch job for day D starts after midnight and lands at 06:00 on D+1.
PUBLICATION_DELAY = timedelta(days=1, hours=6)
# Flag a transaction when its merchant had at least this many fraud reports.
FLAG_THRESHOLD = 1


@dataclass(frozen=True)
class FeatureRow:
    """One day's feature value for a merchant and when it became readable."""

    merchant: str
    feature_date: datetime  # midnight at the start of the day it describes
    published_at: datetime | None  # None: the job never published this row
    fraud_reports: int


@dataclass(frozen=True)
class Transaction:
    merchant: str
    timestamp: datetime
    is_fraud: bool


@dataclass(frozen=True)
class Metrics:
    recall: float
    precision: float


def naive_feature_value(rows: list[FeatureRow], merchant: str,
                        at: datetime) -> int | None:
    """Original join: latest row whose feature_date is on or before ``at``.

    It ignores when the row was written, so a payment at 14:00 on day D
    gets day D's full count, finished only at 06:00 on D+1.
    """
    best: FeatureRow | None = None
    for row in rows:
        if row.merchant != merchant or row.feature_date > at:
            continue
        if best is None or row.feature_date > best.feature_date:
            best = row
    return None if best is None else best.fraud_reports


def available_feature_value(rows: list[FeatureRow], merchant: str,
                            at: datetime) -> int | None:
    """Fixed join: latest row (by feature_date) already published at ``at``.

    This is exactly what the live scorer could read at that moment, so
    late or missing publications are reproduced too.
    """
    best: FeatureRow | None = None
    for row in rows:
        if row.merchant != merchant or row.published_at is None:
            continue
        if row.published_at > at:
            continue
        if best is None or row.feature_date > best.feature_date:
            best = row
    return None if best is None else best.fraud_reports


def is_flagged(fraud_reports: int | None) -> bool:
    """The rule being backtested; no feature yet means no flag."""
    return fraud_reports is not None and fraud_reports >= FLAG_THRESHOLD


def safe_ratio(numerator: int, denominator: int) -> float:
    """numerator / denominator, or 0.0 when there is nothing to divide."""
    if denominator == 0:
        return 0.0
    return numerator / denominator


def evaluate(transactions: list[Transaction], rows: list[FeatureRow],
             use_published_time: bool) -> Metrics:
    """Recall and precision of the rule with the chosen feature join."""
    true_positives = 0
    flagged = 0
    frauds = 0
    for txn in transactions:
        if use_published_time:
            value = available_feature_value(rows, txn.merchant, txn.timestamp)
        else:
            value = naive_feature_value(rows, txn.merchant, txn.timestamp)
        flag = is_flagged(value)
        frauds += txn.is_fraud
        flagged += flag
        true_positives += flag and txn.is_fraud
    return Metrics(recall=safe_ratio(true_positives, frauds),
                   precision=safe_ratio(true_positives, flagged))


def build_feature_rows(transactions: list[Transaction],
                       delay: timedelta = PUBLICATION_DELAY) -> list[FeatureRow]:
    """What the daily batch job writes: fraud count per merchant per day."""
    counts: dict[tuple[str, datetime], int] = {}
    for txn in transactions:
        day = txn.timestamp.replace(hour=0, minute=0, second=0, microsecond=0)
        key = (txn.merchant, day)
        counts[key] = counts.get(key, 0) + int(txn.is_fraud)
    rows = []
    for (merchant, day), count in sorted(counts.items()):
        rows.append(FeatureRow(merchant, day, day + delay, count))
    return rows
