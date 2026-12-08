"""Build churn training rows one per customer, not one per daily snapshot.

A churn model was trained on the `customer_daily` snapshot table: every day a
customer was active produced one row, and every row got the customer's final
label ("churned this year" or not). Loyal customers appear 365 times, customers
who left early appear only a few times, so churners are badly under-weighted
and the model predicted a fraction of the churn that really happened.
The fix builds exactly one row per customer, as of one observation date, with
the label measured over the window that follows it.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

DAYS_IN_YEAR = 365


@dataclass(frozen=True)
class Customer:
    """A customer active on day 0; ``churn_day`` is None if they stayed."""

    customer_id: int
    plan: str
    churn_day: int | None


@dataclass(frozen=True)
class TrainingRow:
    """One labelled example: the feature (plan) and whether the customer left."""

    customer_id: int
    plan: str
    churned: bool


def active_days(customer: Customer, horizon_days: int = DAYS_IN_YEAR) -> int:
    """How many daily snapshot rows the customer has within the horizon."""
    if customer.churn_day is None or customer.churn_day >= horizon_days:
        return horizon_days
    return customer.churn_day


def churned_within(customer: Customer, horizon_days: int) -> bool:
    """True if the customer left before ``horizon_days`` after day 0."""
    return customer.churn_day is not None and customer.churn_day < horizon_days


def naive_training_rows(customers: list[Customer],
                        horizon_days: int = DAYS_IN_YEAR) -> list[TrainingRow]:
    """Original pipeline: one row per daily snapshot, all with the final label.

    A customer who stays all year contributes ``horizon_days`` rows; one who
    leaves on day 10 contributes 10. Each customer is weighted by how long
    they stayed, which is exactly the thing the model is trying to predict.
    """
    rows = []
    for customer in customers:
        label = churned_within(customer, horizon_days)
        for _day in range(active_days(customer, horizon_days)):
            rows.append(TrainingRow(customer.customer_id, customer.plan, label))
    return rows


def per_customer_training_rows(customers: list[Customer],
                               horizon_days: int = DAYS_IN_YEAR) -> list[TrainingRow]:
    """Fixed pipeline: one row per customer active on the observation date.

    Every customer counts once, so the share of positive rows equals the share
    of customers who actually churned within the horizon.
    """
    rows = []
    for customer in customers:
        label = churned_within(customer, horizon_days)
        rows.append(TrainingRow(customer.customer_id, customer.plan, label))
    return rows


def fit_churn_rate_by_plan(rows: list[TrainingRow]) -> dict[str, float]:
    """The simplest possible model: churn probability = positive share per plan."""
    total_by_plan: dict[str, int] = defaultdict(int)
    churned_by_plan: dict[str, int] = defaultdict(int)
    for row in rows:
        total_by_plan[row.plan] += 1
        if row.churned:
            churned_by_plan[row.plan] += 1
    rates = {}
    for plan, total in total_by_plan.items():
        rates[plan] = churned_by_plan[plan] / total
    return rates


def actual_churn_rate_by_plan(customers: list[Customer],
                              horizon_days: int = DAYS_IN_YEAR) -> dict[str, float]:
    """Ground truth: the share of each plan's customers who really left."""
    return fit_churn_rate_by_plan(per_customer_training_rows(customers, horizon_days))


def check_one_row_per_customer(rows: list[TrainingRow]) -> None:
    """Guard for the training job: fail if any customer appears twice.

    Duplicated customers are how the original bias crept in, so the pipeline
    refuses to train on them instead of silently re-weighting.
    """
    seen: set[int] = set()
    for row in rows:
        if row.customer_id in seen:
            raise ValueError(f"customer {row.customer_id} appears more than once")
        seen.add(row.customer_id)


def predicted_churners(model: dict[str, float], customers: list[Customer]) -> float:
    """Expected number of churners the model forecasts for these customers."""
    expected = 0.0
    for customer in customers:
        expected += model[customer.plan]
    return expected
