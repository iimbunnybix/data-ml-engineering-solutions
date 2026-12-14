"""Building a top-k review queue when some model scores are NaN.

Every night a fraud model scores the day's payments and analysts review the
200 highest scores. A handful of payments had a missing feature and the
model returned NaN for them. Every comparison with NaN is False, so Python's
sort no longer sees a consistent order: the list comes back only partly
sorted and most of the truly riskiest payments fall out of the top 200, with
no error. The fix takes NaN scores out before sorting, ranks only real
numbers, and returns the unscorable payments separately so they can be
reviewed and alerted on instead of silently scrambling the queue.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

REVIEW_CAPACITY = 200
MAX_UNSCORED_SHARE = 0.01      # above 1% NaN, the model or its inputs are broken


@dataclass(frozen=True)
class ScoredPayment:
    """One payment and the fraud probability the model gave it."""
    payment_id: int
    score: float


@dataclass(frozen=True)
class ReviewQueue:
    """Payments to review, highest risk first, plus the ones the model could not score."""
    top_risk: list[ScoredPayment]
    unscored: list[ScoredPayment]


class TooManyUnscoredPayments(Exception):
    """Raised when so many scores are NaN that the ranking itself is not trustworthy."""


def _score_of(payment: ScoredPayment) -> float:
    """Sort key: the payment's score."""
    return payment.score


def naive_review_queue(payments: list[ScoredPayment],
                       capacity: int = REVIEW_CAPACITY) -> list[ScoredPayment]:
    """Original queue: sort by score, take the top. Broken by NaN scores."""
    ranked = sorted(payments, key=_score_of, reverse=True)
    return ranked[:capacity]


def split_unscored(payments: list[ScoredPayment]) -> tuple[list[ScoredPayment], list[ScoredPayment]]:
    """Separate payments with a real score from those whose score is NaN."""
    scored = []
    unscored = []
    for payment in payments:
        if math.isnan(payment.score):
            unscored.append(payment)
        else:
            scored.append(payment)
    return scored, unscored


def build_review_queue(payments: list[ScoredPayment],
                       capacity: int = REVIEW_CAPACITY,
                       max_unscored_share: float = MAX_UNSCORED_SHARE) -> ReviewQueue:
    """Fixed queue: rank only real scores and hand back NaN ones separately.

    Sorting is only correct when every pair of keys can be compared, so NaN
    must never reach `sorted`. A large NaN share usually means a broken
    upstream feed; failing loudly is better than reviewing a random sample.
    """
    scored, unscored = split_unscored(payments)
    if payments and len(unscored) / len(payments) > max_unscored_share:
        raise TooManyUnscoredPayments(
            f"{len(unscored)} of {len(payments)} payments have a NaN score")
    # Ties are broken by payment id so the queue is identical on every rerun.
    ranked = sorted(scored, key=lambda payment: (-payment.score, payment.payment_id))
    return ReviewQueue(top_risk=ranked[:capacity], unscored=unscored)


def true_top_ids(payments: list[ScoredPayment], capacity: int = REVIEW_CAPACITY) -> set[int]:
    """Ids of the highest real scores, found without sorting (used to check queues)."""
    scored, _ = split_unscored(payments)
    remaining = list(scored)
    top_ids = set()
    for _ in range(min(capacity, len(remaining))):
        best = remaining[0]
        for payment in remaining:
            if payment.score > best.score:
                best = payment
        top_ids.add(best.payment_id)
        remaining.remove(best)
    return top_ids


def simulate_scores(count: int, nan_every: int, seed: int) -> list[ScoredPayment]:
    """Random fraud scores, with every `nan_every`-th payment unscorable."""
    rng = random.Random(seed)
    payments = []
    for payment_id in range(count):
        if payment_id % nan_every == 0:
            score = math.nan
        else:
            score = rng.random()
        payments.append(ScoredPayment(payment_id, score))
    return payments
