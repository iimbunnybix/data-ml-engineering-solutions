"""Assign users to train/holdout buckets that stay the same in every process.

The churn pipeline split users with ``hash(user_id) % 100 < 80``. Python
randomises ``hash()`` of strings per process (PYTHONHASHSEED), so the training
job and the separate evaluation job, running in different processes, drew
different splits. About 80% of the "holdout" users the evaluation job scored
had been in the training set, and the offline metric looked far better than
the model really was.

The fix derives the bucket from SHA-256 of a salted user id: the same id gives
the same bucket in every process, on every machine and in every Python version.
"""
from __future__ import annotations

import hashlib

BUCKET_COUNT = 10_000
HOLDOUT_SHARE = 0.20
# Changing the salt reshuffles everyone, so each experiment or model family
# can have its own independent split without reusing another's holdout.
DEFAULT_SALT = "churn-model-v1"
# 8 bytes of the digest are far more than enough to spread over 10,000 buckets.
DIGEST_BYTES_USED = 8


def naive_is_holdout(user_id: str) -> bool:
    """Original split: depends on this process's random string-hash seed."""
    return hash(user_id) % 100 < HOLDOUT_SHARE * 100


def stable_bucket(user_id: str, salt: str = DEFAULT_SALT) -> int:
    """Bucket 0..BUCKET_COUNT-1, identical in every process and on every machine."""
    digest = hashlib.sha256(f"{salt}:{user_id}".encode("utf-8")).digest()
    number = int.from_bytes(digest[:DIGEST_BYTES_USED], "big")
    return number % BUCKET_COUNT


def is_holdout(user_id: str, salt: str = DEFAULT_SALT) -> bool:
    """True for the stable ~20% of users the model must never train on."""
    return stable_bucket(user_id, salt) < HOLDOUT_SHARE * BUCKET_COUNT


def split_users(user_ids: list[str], salt: str = DEFAULT_SALT) -> tuple[list[str], list[str]]:
    """Return (train, holdout) lists, keeping the input order inside each."""
    train = []
    holdout = []
    for user_id in user_ids:
        if is_holdout(user_id, salt):
            holdout.append(user_id)
        else:
            train.append(user_id)
    return train, holdout


def leaked_share(holdout: list[str], train: list[str]) -> float:
    """Share of holdout users that also appear in the training set."""
    if not holdout:
        return 0.0
    train_set = set(train)
    leaked = 0
    for user_id in holdout:
        if user_id in train_set:
            leaked += 1
    return leaked / len(holdout)
