"""Take a fair, stable 10% sample of users without trusting the id's digits.

The analytics job sampled users with ``WHERE user_id % 10 = 0``. User ids are
allocated per region shard as ``sequence * 4 + region``, so the last digit of
an id is tied to its region: ``id % 10 == 0`` needs an even id, which only
regions 0 and 2 produce. Regions 1 and 3 vanished from the sample and the
others were doubled. This module instead puts each user in a bucket from a
salted cryptographic hash of the id, which ignores how the ids were allocated.
"""
from __future__ import annotations

import hashlib
import math
from collections import Counter
from dataclasses import dataclass

REGION_COUNT = 4                 # ids are sequence * REGION_COUNT + region_index
NAIVE_SAMPLE_MODULUS = 10        # the original "user_id % 10 = 0"
BUCKET_COUNT = 10_000            # resolution of the sample rate: 0.01%
HASH_DIGEST_BYTES = 8            # 64 bits is plenty to spread 10,000 buckets evenly
DEFAULT_SAMPLE_SALT = "analytics-user-sample-v1"


@dataclass(frozen=True)
class User:
    """One row of the users table."""

    user_id: int
    region: str


def make_user_id(sequence: int, region_index: int) -> int:
    """How the id service allocates ids: each region shard has its own sequence."""
    return sequence * REGION_COUNT + region_index


# --- original version ----------------------------------------------------
def naive_in_sample(user_id: int) -> bool:
    """The bug: ``user_id % 10 = 0`` looks random but follows the id layout."""
    return user_id % NAIVE_SAMPLE_MODULUS == 0


# --- fixed version -------------------------------------------------------
def check_user_id(user_id: int) -> None:
    """Reject ids that would hash differently from the same user's real id."""
    # WHY: bool is a subclass of int, and True would silently hash as "True".
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        raise TypeError(f"user_id must be an int, got {type(user_id).__name__}")
    if user_id < 0:
        raise ValueError(f"user_id must be non-negative, got {user_id}")


def check_sample_rate(sample_rate: float) -> None:
    """A rate must be a real number between 0 and 1 inclusive."""
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, (int, float)):
        raise TypeError("sample_rate must be a number")
    # WHY: NaN fails every comparison, so "not 0 <= nan <= 1" catches it too.
    if math.isnan(sample_rate) or not 0 <= sample_rate <= 1:
        raise ValueError(f"sample_rate must be in [0, 1], got {sample_rate}")


def sample_bucket(user_id: int, salt: str = DEFAULT_SAMPLE_SALT) -> int:
    """Bucket 0..BUCKET_COUNT-1 for a user, the same on every run and machine.

    blake2b is used instead of Python's ``hash()``, which is randomised per
    process for strings and is the identity for small ints (the original bug).
    """
    check_user_id(user_id)
    if not isinstance(salt, str) or not salt:
        raise ValueError("salt must be a non-empty string")
    # WHY: the salt names this use of sampling. Other uses (A/B tests, holdouts)
    # pick their own salt so their buckets are independent of this sample.
    key = f"{salt}:{user_id}".encode("utf-8")
    digest = hashlib.blake2b(key, digest_size=HASH_DIGEST_BYTES).digest()
    return int.from_bytes(digest, "big") % BUCKET_COUNT


def in_sample(user_id: int, sample_rate: float, salt: str = DEFAULT_SAMPLE_SALT) -> bool:
    """True if the user belongs to the ``sample_rate`` sample for this salt.

    Membership is "bucket below a threshold", so raising the rate only adds
    users: everyone in the 10% sample is also in the 20% sample.
    """
    check_sample_rate(sample_rate)
    threshold = round(sample_rate * BUCKET_COUNT)
    return sample_bucket(user_id, salt) < threshold


def sample_users(users: list[User], sample_rate: float,
                 salt: str = DEFAULT_SAMPLE_SALT) -> list[User]:
    """Users selected by the salted-hash rule."""
    selected = []
    for user in users:
        if in_sample(user.user_id, sample_rate, salt):
            selected.append(user)
    return selected


def naive_sample_users(users: list[User]) -> list[User]:
    """Users selected by the original modulo rule."""
    selected = []
    for user in users:
        if naive_in_sample(user.user_id):
            selected.append(user)
    return selected


def region_shares(users: list[User]) -> dict[str, float]:
    """Fraction of users in each region, as the dashboard shows it."""
    if not users:
        return {}
    counts = Counter(user.region for user in users)
    shares = {}
    for region, count in counts.items():
        shares[region] = count / len(users)
    return shares
