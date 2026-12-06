"""Checkout conversion on the sampled dashboard was ten times too low.

To save cost, the ingestion job kept a random 10% of *events* from each table
(page views and orders) and the analytics team computed funnel conversion on
that sample. A conversion needs the same user's page view AND order to both
survive, and each survives independently with 10% chance, so only about 1% of
real conversions remained. This module samples by *user* instead: a stable
hash of the user id decides once whether all of that user's events are kept,
in every table, so per-user metrics and cross-table joins stay unbiased.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

SAMPLE_RATE = 0.10
# Number of hash buckets; 10,000 lets the rate be set in steps of 0.01%.
BUCKET_COUNT = 10_000
# Changing the salt picks a different, independent set of users.
DEFAULT_SALT = "analytics-sample-v1"


@dataclass(frozen=True)
class Event:
    """One row from an event table (a page view or an order)."""

    user_id: str
    kind: str


def naive_sample_events(events: list[Event], rate: float, rng: random.Random) -> list[Event]:
    """Original ingestion: keep each event independently with probability `rate`."""
    kept = []
    for event in events:
        if rng.random() < rate:
            kept.append(event)
    return kept


def user_bucket(user_id: str, salt: str = DEFAULT_SALT) -> int:
    """Map a user id to a stable bucket in [0, BUCKET_COUNT).

    SHA-256 spreads ids evenly even when they are sequential or strided, and
    gives the same answer in every job and on every day.
    """
    digest = hashlib.sha256(f"{salt}:{user_id}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % BUCKET_COUNT


def is_user_sampled(user_id: str, rate: float, salt: str = DEFAULT_SALT) -> bool:
    """True if this user's events belong to the sample."""
    if not 0.0 <= rate <= 1.0:
        raise ValueError(f"sample rate must be between 0 and 1, got {rate}")
    return user_bucket(user_id, salt) < round(rate * BUCKET_COUNT)


def sample_by_user(events: list[Event], rate: float, salt: str = DEFAULT_SALT) -> list[Event]:
    """Keep every event of the sampled users and none of the others."""
    kept = []
    for event in events:
        if is_user_sampled(event.user_id, rate, salt):
            kept.append(event)
    return kept


def users_with(events: list[Event], kind: str) -> set[str]:
    """The distinct users that have at least one event of this kind."""
    users = set()
    for event in events:
        if event.kind == kind:
            users.add(event.user_id)
    return users


def funnel_conversion(events: list[Event], start_kind: str, end_kind: str) -> float:
    """Share of users who did `start_kind` and also did `end_kind`."""
    started = users_with(events, start_kind)
    if not started:
        return 0.0
    finished = started & users_with(events, end_kind)
    return len(finished) / len(started)


def estimated_user_count(sampled_events: list[Event], kind: str, rate: float) -> float:
    """Scale a sampled distinct-user count back up to the full population.

    This is only valid for user-level samples, where each user is either fully
    in or fully out, so the sampled count is rate times the real count.
    """
    if rate <= 0.0:
        raise ValueError("cannot scale up a 0% sample")
    return len(users_with(sampled_events, kind)) / rate
