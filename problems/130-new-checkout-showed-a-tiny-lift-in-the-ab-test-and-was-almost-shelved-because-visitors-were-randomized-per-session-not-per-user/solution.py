"""Randomize an A/B test per user, not per session, and analyse it per user.

An online shop tested a new checkout by assigning each *session* to a variant.
Returning customers saw the old checkout on Monday and the new one on Tuesday,
so both groups were full of the same mixed users: the measured lift shrank to a
fraction of the real one and sessions of one user were treated as independent
samples. This module assigns variants with a salted hash of the user id (stable
across sessions and devices), keeps logged-out traffic out of the experiment,
and compares conversion between the two groups of users.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

CONTROL = "control"
TREATMENT = "treatment"
# 10,000 buckets give a split precise to 0.01% and room for unequal splits later.
BUCKET_COUNT = 10_000
TREATMENT_SHARE = 0.5

# Simulation settings: a session converts 10% of the time with the old checkout;
# a customer who only ever sees the new checkout converts 12% of the time.
BASE_CONVERSION = 0.10
TRUE_LIFT = 0.02
MAX_SESSIONS_PER_USER = 8


@dataclass(frozen=True)
class Session:
    session_id: str
    user_id: str | None        # None for logged-out visitors


def bucket_of(key: str, experiment: str) -> int:
    """Stable bucket in [0, BUCKET_COUNT) for a key within one experiment.

    The experiment name is part of the hashed text, so a user in treatment for
    this test is not automatically in treatment for every other test.
    """
    digest = hashlib.sha256(f"{experiment}:{key}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % BUCKET_COUNT


def variant_for_bucket(bucket: int) -> str:
    """Lower buckets get treatment, the rest control."""
    return TREATMENT if bucket < TREATMENT_SHARE * BUCKET_COUNT else CONTROL


def naive_assign(session: Session, experiment: str) -> str:
    """Original: a fresh coin flip for every session id."""
    return variant_for_bucket(bucket_of(session.session_id, experiment))


def assign(session: Session, experiment: str) -> str | None:
    """Fixed: the user id decides, so every session of a user gets the same variant.

    Logged-out visitors return None: they see the old checkout and are left out
    of the analysis, because we cannot tell which of their sessions belong together.
    """
    if session.user_id is None:
        return None
    return variant_for_bucket(bucket_of(session.user_id, experiment))


def simulate_sessions(user_count: int, seed: int) -> list[Session]:
    """Logged-in users with 1 to MAX_SESSIONS_PER_USER sessions each."""
    generator = random.Random(seed)
    sessions = []
    for user_number in range(user_count):
        for session_number in range(generator.randint(1, MAX_SESSIONS_PER_USER)):
            sessions.append(Session(f"s-{user_number}-{session_number}", f"u-{user_number}"))
    return sessions


def treatment_share_per_user(sessions: list[Session], variants: list[str]) -> dict[str, float]:
    """Fraction of each user's sessions that showed the new checkout."""
    seen: dict[str, int] = {}
    treated: dict[str, int] = {}
    for session, variant in zip(sessions, variants):
        seen[session.user_id] = seen.get(session.user_id, 0) + 1
        if variant == TREATMENT:
            treated[session.user_id] = treated.get(session.user_id, 0) + 1
    return {user: treated.get(user, 0) / count for user, count in seen.items()}


def simulate_conversions(sessions: list[Session], variants: list[str], seed: int) -> list[bool]:
    """Whether each session converts.

    Customers learn the checkout over several visits, so the chance of buying
    depends on how much of the new checkout the *user* has seen, not only on
    the variant of this one session.
    """
    generator = random.Random(seed)
    share = treatment_share_per_user(sessions, variants)
    conversions = []
    for session in sessions:
        probability = BASE_CONVERSION + TRUE_LIFT * share[session.user_id]
        conversions.append(generator.random() < probability)
    return conversions


def measured_lift(variants: list[str | None], conversions: list[bool]) -> float:
    """Treatment conversion rate minus control conversion rate (sessions excluded if None)."""
    totals = {CONTROL: 0, TREATMENT: 0}
    converted = {CONTROL: 0, TREATMENT: 0}
    for variant, did_convert in zip(variants, conversions):
        if variant is None:
            continue
        totals[variant] += 1
        converted[variant] += int(did_convert)
    return converted[TREATMENT] / totals[TREATMENT] - converted[CONTROL] / totals[CONTROL]


def users_who_saw_both(sessions: list[Session], variants: list[str]) -> int:
    """Number of users exposed to both checkouts."""
    count = 0
    for share in treatment_share_per_user(sessions, variants).values():
        if 0 < share < 1:
            count += 1
    return count
