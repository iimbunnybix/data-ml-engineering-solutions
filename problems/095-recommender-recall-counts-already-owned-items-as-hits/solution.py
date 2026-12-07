"""Honest offline evaluation for a "you may like" recommender.

The offline check scored every user's top-10 against everything that user
ever bought, including the training-period purchases the model learned from.
The model ranks a user's own past purchases highest, so the "hits" were mostly
items the user already owned: recall@10 looked great, but the shipped model
filled the carousel with things people had already bought and CTR dropped.
This module splits purchases by time, removes each user's training-period
items from both the candidates and the relevance set, and reports recall next
to a popularity baseline so the number means something.
"""
from __future__ import annotations

from dataclasses import dataclass

TOP_K = 10


@dataclass(frozen=True)
class Purchase:
    """One purchase of one item by one user on one day."""

    user_id: str
    item_id: str
    day: int


# user_id -> set of item_ids that user bought
History = dict[str, set[str]]


def split_by_time(purchases: list[Purchase], cutoff_day: int) -> tuple[list[Purchase], list[Purchase]]:
    """Purchases before ``cutoff_day`` train the model; the rest test it.

    A time split mirrors production: the model only knows the past and is
    judged on what users do next.
    """
    train: list[Purchase] = []
    test: list[Purchase] = []
    for purchase in purchases:
        if purchase.day < cutoff_day:
            train.append(purchase)
        else:
            test.append(purchase)
    return train, test


def history_by_user(purchases: list[Purchase]) -> History:
    """Group purchases into the set of items each user bought."""
    history: History = {}
    for purchase in purchases:
        history.setdefault(purchase.user_id, set()).add(purchase.item_id)
    return history


def item_popularity(history: History) -> dict[str, int]:
    """Number of distinct users who bought each item."""
    popularity: dict[str, int] = {}
    for items in history.values():
        for item_id in items:
            popularity[item_id] = popularity.get(item_id, 0) + 1
    return popularity


def rank_by_score(scores: dict[str, float], popularity: dict[str, int],
                  excluded: set[str], k: int) -> list[str]:
    """Top-k items by score, skipping ``excluded``.

    Ties are broken by popularity and then item id so results are stable.
    """
    candidates = []
    for item_id, score in scores.items():
        if item_id not in excluded:
            candidates.append((-score, -popularity.get(item_id, 0), item_id))
    candidates.sort()
    return [item_id for _score, _popularity, item_id in candidates[:k]]


class CooccurrenceRecommender:
    """Item-to-item model: score items by how often they were bought together
    with the user's past purchases (a plain X^T X co-occurrence matrix)."""

    def __init__(self, train_history: History) -> None:
        self.popularity = item_popularity(train_history)
        self.cooccurrence: dict[str, dict[str, int]] = {}
        for items in train_history.values():
            for first in items:
                row = self.cooccurrence.setdefault(first, {})
                # The diagonal (first == second) is included, as in X^T X.
                # It is why a user's own purchases get the highest scores.
                for second in items:
                    row[second] = row.get(second, 0) + 1

    def scores(self, user_items: set[str]) -> dict[str, float]:
        """Score every catalogue item for a user with these past purchases."""
        totals: dict[str, float] = {}
        for item_id in self.popularity:
            totals[item_id] = 0.0
        for owned in user_items:
            for item_id, count in self.cooccurrence.get(owned, {}).items():
                totals[item_id] += count
        if not user_items:
            # Cold-start user: nothing to co-occur with, fall back to popularity.
            for item_id, count in self.popularity.items():
                totals[item_id] = float(count)
        return totals

    def naive_recommend(self, user_items: set[str], k: int = TOP_K) -> list[str]:
        """Original serving logic: top-k over the whole catalogue."""
        return rank_by_score(self.scores(user_items), self.popularity, set(), k)

    def recommend(self, user_items: set[str], k: int = TOP_K) -> list[str]:
        """Fixed serving logic: never recommend something the user already owns."""
        return rank_by_score(self.scores(user_items), self.popularity, user_items, k)


class PopularityRecommender:
    """Baseline: the most bought items the user does not own yet."""

    def __init__(self, train_history: History) -> None:
        self.popularity = item_popularity(train_history)

    def recommend(self, user_items: set[str], k: int = TOP_K) -> list[str]:
        """Top-k items by popularity, excluding the user's own purchases."""
        scores = {item_id: float(count) for item_id, count in self.popularity.items()}
        return rank_by_score(scores, self.popularity, user_items, k)


def recall_at_k(recommended: list[str], relevant: set[str]) -> float:
    """Share of the relevant items that appear in the recommendations."""
    hits = 0
    for item_id in recommended:
        if item_id in relevant:
            hits += 1
    return hits / len(relevant)


def naive_offline_recall(model: CooccurrenceRecommender, train_history: History,
                         full_history: History, k: int = TOP_K) -> float:
    """Original evaluation: relevant = everything the user ever bought,
    candidates = the whole catalogue. Training purchases count as hits."""
    total = 0.0
    for user_id, relevant in full_history.items():
        recommended = model.naive_recommend(train_history.get(user_id, set()), k)
        total += recall_at_k(recommended, relevant)
    return total / len(full_history)


def honest_offline_recall(model: CooccurrenceRecommender | PopularityRecommender,
                          train_history: History, test_history: History,
                          k: int = TOP_K) -> float:
    """Fixed evaluation on a time-based holdout.

    Relevant = items first bought in the test period (training items are
    removed), candidates exclude training items. Users with nothing new to
    find are skipped, because recall is undefined for them.
    """
    total = 0.0
    evaluated_users = 0
    for user_id, test_items in test_history.items():
        owned = train_history.get(user_id, set())
        relevant = test_items - owned
        if not relevant:
            continue
        total += recall_at_k(model.recommend(owned, k), relevant)
        evaluated_users += 1
    if evaluated_users == 0:
        raise ValueError("no user bought a new item in the test period")
    return total / evaluated_users


def owned_share(model: CooccurrenceRecommender, train_history: History, use_fix: bool,
                k: int = TOP_K) -> float:
    """Share of all recommendation slots filled with items the user already owns.

    This is what users saw in production: slots that cannot earn a click.
    """
    owned_slots = 0
    total_slots = 0
    for owned in train_history.values():
        if use_fix:
            recommended = model.recommend(owned, k)
        else:
            recommended = model.naive_recommend(owned, k)
        for item_id in recommended:
            total_slots += 1
            if item_id in owned:
                owned_slots += 1
    return owned_slots / total_slots
