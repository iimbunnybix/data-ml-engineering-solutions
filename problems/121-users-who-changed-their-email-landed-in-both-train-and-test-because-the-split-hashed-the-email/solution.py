"""Train/test split that keeps every user on one side, even after an email change.

The churn pipeline assigned each event row to train or test by hashing the
row's email address. Email is mutable: a user who changed it had old rows hashed
one way and new rows hashed another, so many of them appeared in both train and
test, and last month's training users drifted into this month's test set. The
model was graded on people it had already seen. This module hashes the immutable
user_id instead and records each user's side in a registry so it never moves,
even if the test fraction is changed later.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

TRAIN = "train"
TEST = "test"

# Hash buckets are 0..99, so a bucket below TEST_PERCENT means "test".
BUCKET_COUNT = 100
TEST_PERCENT = 20


@dataclass(frozen=True)
class Event:
    """One row of the training data: who did something, and their email at the time."""

    user_id: int
    email: str


def stable_bucket(key: str) -> int:
    """Map a key to a bucket 0..99 that is the same in every process and run.

    Python's built-in hash() is salted per process, so a cryptographic hash is
    used to make the split reproducible between pipeline runs.
    """
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % BUCKET_COUNT


def side_for_bucket(bucket: int, test_percent: int) -> str:
    """Return TEST for the lowest test_percent buckets, TRAIN otherwise."""
    if bucket < test_percent:
        return TEST
    return TRAIN


def naive_split(events: list[Event], test_percent: int = TEST_PERCENT) -> dict[str, list[Event]]:
    """Original split: each row is placed by hashing its (mutable) email."""
    sides: dict[str, list[Event]] = {TRAIN: [], TEST: []}
    for event in events:
        bucket = stable_bucket(event.email.lower())
        sides[side_for_bucket(bucket, test_percent)].append(event)
    return sides


class SplitRegistry:
    """Remembers which side each user was put on, so a user never changes side.

    In production this mapping lives in a table next to the training data. A
    user seen for the first time is placed by hashing their user_id; after
    that the stored answer wins, even if TEST_PERCENT is changed.
    """

    def __init__(self, test_percent: int = TEST_PERCENT) -> None:
        self.test_percent = test_percent
        self.side_of_user: dict[int, str] = {}

    def side_for(self, user_id: int) -> str:
        """Return the user's side, assigning it on first sight."""
        if user_id not in self.side_of_user:
            bucket = stable_bucket(f"user:{user_id}")
            self.side_of_user[user_id] = side_for_bucket(bucket, self.test_percent)
        return self.side_of_user[user_id]

    def split(self, events: list[Event]) -> dict[str, list[Event]]:
        """Place every row on its user's side."""
        sides: dict[str, list[Event]] = {TRAIN: [], TEST: []}
        for event in events:
            sides[self.side_for(event.user_id)].append(event)
        return sides


def users_in(rows: list[Event]) -> set[int]:
    """The distinct user ids present in some rows."""
    return {row.user_id for row in rows}


def users_on_both_sides(sides: dict[str, list[Event]]) -> set[int]:
    """Users with rows in train AND test: the model is graded on people it trained on."""
    return users_in(sides[TRAIN]) & users_in(sides[TEST])


def users_moved_train_to_test(
    earlier: dict[str, list[Event]], later: dict[str, list[Event]]
) -> set[int]:
    """Users trained on in an earlier run who are now in the later run's test set.

    A model trained earlier (the champion) has seen them, so comparing it with
    a new model on the later test set flatters the champion.
    """
    return users_in(earlier[TRAIN]) & users_in(later[TEST])
