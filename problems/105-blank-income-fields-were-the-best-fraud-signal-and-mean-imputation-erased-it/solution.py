"""Keep "the field was left blank" as a feature instead of erasing it with mean imputation.

A loan-fraud model was fed stated income with blanks filled by the mean income
of the scoring batch. Fraudsters skip the income field far more often than
real applicants, so *whether* income is missing was the strongest fraud
signal, and mean imputation turned every blank into a perfectly average,
low-risk applicant. This module keeps that pipeline and fixes it: impute with
the mean learned from training data only, and add an `income_missing` 0/1
feature so the model can learn how risky a blank is.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

# Simulated applicants. Fraudsters leave income blank far more often.
FRAUD_RATE = 0.05
LEGIT_MISSING_RATE = 0.05
FRAUD_MISSING_RATE = 0.60
LEGIT_INCOME_MEAN, FRAUD_INCOME_MEAN, INCOME_STDDEV = 62_000.0, 55_000.0, 18_000.0
LEGIT_AGE_MEAN_DAYS, FRAUD_AGE_MEAN_DAYS = 900.0, 400.0
INCOME_SCALE = 10_000.0      # income is fed to the model in units of $10k
AGE_SCALE_DAYS = 365.0       # account age is fed in years

# Plain batch gradient descent; fixed settings keep training deterministic.
LEARNING_RATE = 0.5
TRAINING_EPOCHS = 300
# The review team can look at 5% of applications a day.
REVIEW_CAPACITY = 0.05


@dataclass(frozen=True)
class Application:
    """One loan application. income is None when the applicant left it blank."""

    income: float | None
    account_age_days: float
    is_fraud: bool


@dataclass(frozen=True)
class Imputer:
    """Statistics learned once from training data and reused for every batch."""

    income_mean: float
    add_missing_indicator: bool


def fit_imputer(training: list[Application], add_missing_indicator: bool) -> Imputer:
    """Learn the fill value from training rows only, so scoring never depends on the batch."""
    known = [app.income for app in training if app.income is not None]
    if not known:
        raise ValueError("no training row has an income; cannot learn a fill value")
    return Imputer(sum(known) / len(known), add_missing_indicator)


def naive_imputer_for_batch(batch: list[Application]) -> Imputer:
    """Original pipeline: fill blanks with the mean of whatever batch is being scored."""
    return fit_imputer(batch, add_missing_indicator=False)


def features(app: Application, imputer: Imputer) -> list[float]:
    """Model inputs: bias, scaled income, scaled account age and, if enabled, the blank flag."""
    is_missing = app.income is None
    income = imputer.income_mean if is_missing else app.income
    row = [1.0, income / INCOME_SCALE, app.account_age_days / AGE_SCALE_DAYS]
    if imputer.add_missing_indicator:
        # The blank itself carries information; keep it instead of hiding it.
        row.append(1.0 if is_missing else 0.0)
    return row


def sigmoid(value: float) -> float:
    """Logistic function, written to avoid overflow for large negative values."""
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def train_logistic(rows: list[list[float]], labels: list[int]) -> list[float]:
    """Fit logistic-regression weights with full-batch gradient descent."""
    weights = [0.0] * len(rows[0])
    for _ in range(TRAINING_EPOCHS):
        gradient = [0.0] * len(weights)
        for row, label in zip(rows, labels):
            error = sigmoid(dot(weights, row)) - label
            for index, value in enumerate(row):
                gradient[index] += error * value
        for index in range(len(weights)):
            weights[index] -= LEARNING_RATE * gradient[index] / len(rows)
    return weights


def dot(weights: list[float], row: list[float]) -> float:
    """Weighted sum of one feature row."""
    total = 0.0
    for weight, value in zip(weights, row):
        total += weight * value
    return total


def train_model(training: list[Application], imputer: Imputer) -> list[float]:
    """Turn applications into feature rows with the given imputer and fit the model."""
    rows = [features(app, imputer) for app in training]
    labels = [1 if app.is_fraud else 0 for app in training]
    return train_logistic(rows, labels)


def fraud_scores(weights: list[float], batch: list[Application], imputer: Imputer) -> list[float]:
    """Fraud probability for every application in the batch."""
    return [sigmoid(dot(weights, features(app, imputer))) for app in batch]


def recall_at_capacity(scores: list[float], batch: list[Application],
                       capacity: float = REVIEW_CAPACITY) -> float:
    """Share of all fraud that lands in the top `capacity` fraction sent to reviewers."""
    review_count = int(len(batch) * capacity)
    # Sort by score, highest first; index breaks ties so the order is stable.
    ranked = sorted(range(len(batch)), key=lambda index: (-scores[index], index))
    caught = sum(1 for index in ranked[:review_count] if batch[index].is_fraud)
    total_fraud = sum(1 for app in batch if app.is_fraud)
    return caught / total_fraud if total_fraud else 0.0


def make_applications(rng: random.Random, count: int) -> list[Application]:
    """Deterministic applicants; fraud is rare, younger accounts, and often blank income."""
    apps = []
    for _ in range(count):
        is_fraud = rng.random() < FRAUD_RATE
        missing_rate = FRAUD_MISSING_RATE if is_fraud else LEGIT_MISSING_RATE
        income_mean = FRAUD_INCOME_MEAN if is_fraud else LEGIT_INCOME_MEAN
        age_mean = FRAUD_AGE_MEAN_DAYS if is_fraud else LEGIT_AGE_MEAN_DAYS
        income = None if rng.random() < missing_rate else max(0.0, rng.gauss(income_mean, INCOME_STDDEV))
        apps.append(Application(income, rng.expovariate(1.0 / age_mean), is_fraud))
    return apps
