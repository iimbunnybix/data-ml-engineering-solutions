"""Nearest-neighbour lookalike search on features with very different units.

Marketing finds "customers like our best customers" with k-nearest neighbours
over four features: yearly spend in dollars, orders per month, days since the
last order and average review rating. The original code took plain Euclidean
distance on the raw numbers, so spend (thousands of dollars) swamped every
other feature (single digits) and the "lookalikes" were simply customers with
similar spend. The fix standardises every feature with the mean and standard
deviation of the customer base, fitted once and reused at query time, so each
feature contributes on the same scale.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

FEATURES = ("yearly_spend", "orders_per_month", "days_since_last_order", "avg_rating")
NEIGHBOURS = 20


@dataclass(frozen=True)
class Customer:
    """One customer's features plus the behaviour segment we hope to match."""
    customer_id: int
    features: tuple[float, ...]
    segment: str


def euclidean_distance(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    """Straight-line distance between two feature vectors."""
    total = 0.0
    for index in range(len(left)):
        difference = left[index] - right[index]
        total += difference * difference
    return math.sqrt(total)


def _nearest(query: tuple[float, ...], candidates: list[tuple[int, tuple[float, ...]]],
             count: int) -> list[int]:
    """Ids of the `count` candidates closest to `query` (ties broken by id)."""
    scored = []
    for customer_id, vector in candidates:
        scored.append((euclidean_distance(query, vector), customer_id))
    scored.sort()
    return [customer_id for _, customer_id in scored[:count]]


def naive_lookalikes(seed: Customer, customers: list[Customer],
                     count: int = NEIGHBOURS) -> list[int]:
    """Original search: distance on raw values, so dollars dominate."""
    candidates = []
    for customer in customers:
        if customer.customer_id != seed.customer_id:
            candidates.append((customer.customer_id, customer.features))
    return _nearest(seed.features, candidates, count)


@dataclass(frozen=True)
class Standardiser:
    """Per-feature mean and standard deviation learned from the customer base."""
    means: tuple[float, ...]
    stdevs: tuple[float, ...]

    def transform(self, features: tuple[float, ...]) -> tuple[float, ...]:
        """Express each feature as 'standard deviations from the average customer'."""
        scaled = []
        for index, value in enumerate(features):
            scaled.append((value - self.means[index]) / self.stdevs[index])
        return tuple(scaled)


def fit_standardiser(customers: list[Customer]) -> Standardiser:
    """Learn mean and standard deviation of every feature.

    A feature that is identical for everyone gets a deviation of 1.0 instead
    of 0.0: it cannot separate customers anyway, and dividing by zero would
    crash the whole audience build.
    """
    if not customers:
        raise ValueError("need at least one customer to fit the scaler")
    feature_count = len(customers[0].features)
    means = []
    stdevs = []
    for index in range(feature_count):
        values = [customer.features[index] for customer in customers]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        means.append(mean)
        stdevs.append(math.sqrt(variance) if variance > 0 else 1.0)
    return Standardiser(tuple(means), tuple(stdevs))


def scaled_lookalikes(seed: Customer, customers: list[Customer], scaler: Standardiser,
                      count: int = NEIGHBOURS) -> list[int]:
    """Fixed search: same distance, but on standardised features."""
    candidates = []
    for customer in customers:
        if customer.customer_id != seed.customer_id:
            candidates.append((customer.customer_id, scaler.transform(customer.features)))
    return _nearest(scaler.transform(seed.features), candidates, count)


def segment_match_rate(seed: Customer, neighbour_ids: list[int],
                       customers: list[Customer]) -> float:
    """Share of returned lookalikes that really behave like the seed customer."""
    segment_by_id = {customer.customer_id: customer.segment for customer in customers}
    matches = 0
    for customer_id in neighbour_ids:
        if segment_by_id[customer_id] == seed.segment:
            matches += 1
    return matches / len(neighbour_ids)


def simulate_customers(count: int, seed: int) -> list[Customer]:
    """Two behaviour segments whose spend ranges overlap completely.

    Loyal customers order often, recently and rate well; lapsing customers
    do the opposite. Spend alone says nothing about which is which.
    """
    rng = random.Random(seed)
    customers = []
    for customer_id in range(count):
        spend = rng.uniform(500, 50_000)
        if customer_id % 2 == 0:
            segment = "loyal"
            behaviour = (rng.gauss(8, 2), rng.gauss(10, 5), rng.gauss(4.6, 0.2))
        else:
            segment = "lapsing"
            behaviour = (rng.gauss(1, 0.5), rng.gauss(150, 40), rng.gauss(3.4, 0.4))
        customers.append(Customer(customer_id, (spend, *behaviour), segment))
    return customers
