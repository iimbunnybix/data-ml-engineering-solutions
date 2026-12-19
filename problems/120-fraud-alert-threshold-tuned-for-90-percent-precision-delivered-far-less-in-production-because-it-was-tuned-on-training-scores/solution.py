"""Choose an alert threshold on scores the model has not memorised.

A fraud model scores each payment by its merchant's historical fraud rate. The
team picked the alert threshold that gave 90% precision on the training data,
scored by the same model that had just been fit on it. For merchants with a
single fraudulent training payment the model "knows" the answer (score 1.0),
so in-sample precision looks excellent and the threshold is set far too
optimistically. This module keeps that procedure and fixes it by choosing the
threshold on out-of-fold scores: each training row is scored by a model fit
on the other folds, which is how the model will see new payments. When the
target precision cannot be reached, it says so instead of inventing a cut-off.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

TARGET_PRECISION = 0.90
FOLD_COUNT = 5
RISKY_MERCHANT_SHARE = 0.05
RISKY_FRAUD_RATE = 0.40
NORMAL_FRAUD_RATE = 0.01
# Most merchants are small; a few are big. Payments per merchant are drawn from this.
PAYMENTS_PER_MERCHANT_CHOICES = (1, 1, 1, 2, 2, 3, 5, 8, 20, 60)
# Scores are rates in [0, 1], so a cut-off above 1 raises no alerts at all.
NO_ALERTS = 1.01


@dataclass(frozen=True)
class Payment:
    merchant_id: int
    is_fraud: bool


class MerchantRateModel:
    """Scores a payment with its merchant's fraud rate in the training data."""

    def __init__(self, training: list[Payment]) -> None:
        self.counts: dict[int, list[int]] = {}
        fraud_total = 0
        for payment in training:
            totals = self.counts.setdefault(payment.merchant_id, [0, 0])
            totals[0] += 1
            totals[1] += int(payment.is_fraud)
            fraud_total += int(payment.is_fraud)
        # Merchants never seen in training get the overall fraud rate.
        self.prior = fraud_total / len(training) if training else 0.0

    def score(self, payment: Payment) -> float:
        totals = self.counts.get(payment.merchant_id)
        if totals is None:
            return self.prior
        return totals[1] / totals[0]


def precision_at(scored: list[tuple[float, bool]], threshold: float) -> float:
    """Share of alerts (score >= threshold) that are really fraud; 0.0 if no alerts."""
    alerts = 0
    frauds = 0
    for score, is_fraud in scored:
        if score >= threshold:
            alerts += 1
            frauds += int(is_fraud)
    return frauds / alerts if alerts else 0.0


def lowest_threshold_meeting(scored: list[tuple[float, bool]], target: float) -> float:
    """Lowest score cut-off whose alerts still reach `target` precision.

    Lower thresholds catch more fraud, so we want the lowest one that is
    still precise enough. Returns NO_ALERTS if none qualifies.
    """
    candidates = sorted({score for score, _ in scored})
    for threshold in candidates:
        if precision_at(scored, threshold) >= target:
            return threshold
    return NO_ALERTS


def in_sample_scores(training: list[Payment]) -> list[tuple[float, bool]]:
    """Original procedure: score the rows the model was just fit on."""
    model = MerchantRateModel(training)
    return [(model.score(payment), payment.is_fraud) for payment in training]


def out_of_fold_scores(training: list[Payment], fold_count: int = FOLD_COUNT) -> list[tuple[float, bool]]:
    """Score every row with a model that did not see it during fitting."""
    scored = []
    for fold in range(fold_count):
        held_out = [p for index, p in enumerate(training) if index % fold_count == fold]
        fit_on = [p for index, p in enumerate(training) if index % fold_count != fold]
        model = MerchantRateModel(fit_on)
        for payment in held_out:
            scored.append((model.score(payment), payment.is_fraud))
    return scored


@dataclass(frozen=True)
class ThresholdChoice:
    threshold: float
    expected_precision: float   # what the alerts should achieve on new payments
    target_met: bool


def naive_threshold(training: list[Payment]) -> float:
    """Original: tune on in-sample scores, where memorised merchants look certain."""
    return lowest_threshold_meeting(in_sample_scores(training), TARGET_PRECISION)


def most_precise_threshold(scored: list[tuple[float, bool]]) -> float:
    """The cut-off with the highest precision (lowest one on ties)."""
    best_threshold = NO_ALERTS
    best_precision = -1.0
    for threshold in sorted({score for score, _ in scored}):
        precision = precision_at(scored, threshold)
        if precision > best_precision:
            best_threshold, best_precision = threshold, precision
    return best_threshold


def choose_threshold(training: list[Payment], target: float = TARGET_PRECISION) -> ThresholdChoice:
    """Fixed: tune on out-of-fold scores and say honestly whether the target is reachable.

    If no threshold reaches the target, return the most precise one with
    target_met=False, so the team sees the real number before promising it.
    """
    scored = out_of_fold_scores(training)
    threshold = lowest_threshold_meeting(scored, target)
    if threshold != NO_ALERTS:
        return ThresholdChoice(threshold, precision_at(scored, threshold), True)
    best = most_precise_threshold(scored)
    return ThresholdChoice(best, precision_at(scored, best), False)


def merchant_fraud_rates(merchant_count: int, rng: random.Random) -> dict[int, float]:
    """True (hidden) fraud rate of each merchant: a few risky, most normal."""
    rates = {}
    for merchant_id in range(merchant_count):
        risky = rng.random() < RISKY_MERCHANT_SHARE
        rates[merchant_id] = RISKY_FRAUD_RATE if risky else NORMAL_FRAUD_RATE
    return rates


def simulate_payments(rates: dict[int, float], rng: random.Random) -> list[Payment]:
    """One period of payments; each merchant gets a random, mostly small volume."""
    payments = []
    for merchant_id, fraud_rate in rates.items():
        for _ in range(rng.choice(PAYMENTS_PER_MERCHANT_CHOICES)):
            payments.append(Payment(merchant_id, rng.random() < fraud_rate))
    rng.shuffle(payments)
    return payments


def production_precision(training: list[Payment], production: list[Payment], threshold: float) -> float:
    """Precision the alerts actually get on new payments, model fit on all training data."""
    model = MerchantRateModel(training)
    scored = [(model.score(payment), payment.is_fraud) for payment in production]
    return precision_at(scored, threshold)
