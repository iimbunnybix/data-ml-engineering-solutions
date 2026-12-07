"""Point-in-time "flagged transactions on this card in the last 24h" feature.

The training pipeline counted a card's fraud-labelled transactions in a 24h
window that ended AT the current transaction, inclusive, using final labels.
So every fraud row counted its own label, and also the labels of earlier
transactions that reviewers had not confirmed yet when the payment was scored.
Offline AUC was almost perfect; at serving time the current transaction has
no label and recent ones are still in review, so the feature collapsed. This
module counts only transactions strictly before the scored one whose label was
already known before it, and checks that the training computation matches a
replay of the serving path event by event.
"""
from __future__ import annotations

from dataclasses import dataclass

WINDOW_SECONDS = 24 * 60 * 60


@dataclass(frozen=True)
class Transaction:
    """A card payment, its final fraud label, and when that label became known."""

    txn_id: str
    card_id: str
    timestamp: int          # seconds; when the payment was scored
    is_fraud: bool          # final label after review
    label_known_at: int     # seconds; when the review decision was recorded


def transactions_by_card(transactions: list[Transaction]) -> dict[str, list[Transaction]]:
    """Group transactions per card, oldest first."""
    by_card: dict[str, list[Transaction]] = {}
    for txn in sorted(transactions, key=lambda txn: (txn.timestamp, txn.txn_id)):
        by_card.setdefault(txn.card_id, []).append(txn)
    return by_card


def flagged_count(card_history: list[Transaction], current: Transaction,
                  include_current: bool, only_known_labels: bool) -> int:
    """Count fraud-labelled transactions on the card in the 24h before ``current``.

    ``include_current`` reproduces the original inclusive window end;
    ``only_known_labels`` drops labels that were not yet known at scoring time.
    """
    window_start = current.timestamp - WINDOW_SECONDS
    count = 0
    for other in card_history:
        if not other.is_fraud or other.timestamp <= window_start:
            continue
        if other.timestamp > current.timestamp:
            continue
        if other.timestamp == current.timestamp and not include_current:
            # Exclusive upper bound: the scored payment, and anything at the
            # same instant, is not in the past yet.
            continue
        if only_known_labels and other.label_known_at >= current.timestamp:
            # The reviewer had not decided yet when we had to score.
            continue
        count += 1
    return count


def build_features(transactions: list[Transaction], include_current: bool,
                   only_known_labels: bool) -> dict[str, int]:
    """Compute the feature for every transaction with one windowing rule."""
    features: dict[str, int] = {}
    for card_history in transactions_by_card(transactions).values():
        for txn in card_history:
            features[txn.txn_id] = flagged_count(
                card_history, txn, include_current, only_known_labels)
    return features


def naive_training_features(transactions: list[Transaction]) -> dict[str, int]:
    """Original pipeline: window (t - 24h, t] including t itself, final labels."""
    return build_features(transactions, include_current=True, only_known_labels=False)


def point_in_time_features(transactions: list[Transaction]) -> dict[str, int]:
    """Fixed pipeline: window (t - 24h, t) exclusive, labels known before t."""
    return build_features(transactions, include_current=False, only_known_labels=True)


class OnlineFlaggedCounter:
    """The serving path: an online store that only learns a label when the
    review decision event arrives."""

    def __init__(self) -> None:
        self.flagged_times: dict[str, list[int]] = {}

    def record_label(self, txn: Transaction) -> None:
        """Store a fraud decision; legitimate decisions do not change the count."""
        if txn.is_fraud:
            self.flagged_times.setdefault(txn.card_id, []).append(txn.timestamp)

    def count(self, card_id: str, now: int) -> int:
        """Flagged payments on this card in the 24h before ``now``."""
        count = 0
        for flagged_at in self.flagged_times.get(card_id, []):
            if now - WINDOW_SECONDS < flagged_at < now:
                count += 1
        return count


# At the same instant, score first and apply labels after, so a label that
# arrives exactly at scoring time is not used (the training rule is "< t").
SCORE_EVENT = 0
LABEL_EVENT = 1


def serving_features(transactions: list[Transaction]) -> dict[str, int]:
    """Replay scoring and label events in time order through the online store."""
    events: list[tuple[int, int, str, Transaction]] = []
    for txn in transactions:
        events.append((txn.timestamp, SCORE_EVENT, txn.txn_id, txn))
        events.append((txn.label_known_at, LABEL_EVENT, txn.txn_id, txn))
    events.sort(key=lambda event: event[:3])

    store = OnlineFlaggedCounter()
    features: dict[str, int] = {}
    for _time, kind, _txn_id, txn in events:
        if kind == SCORE_EVENT:
            features[txn.txn_id] = store.count(txn.card_id, txn.timestamp)
        else:
            store.record_label(txn)
    return features


def parity_mismatches(training: dict[str, int], serving: dict[str, int]) -> list[str]:
    """Transaction ids whose training feature differs from the serving one."""
    mismatched = []
    for txn_id in sorted(serving):
        if training.get(txn_id) != serving[txn_id]:
            mismatched.append(txn_id)
    return mismatched


def auc(scores: dict[str, int], transactions: list[Transaction]) -> float:
    """ROC AUC: chance a random fraud scores above a random legit payment
    (ties count half). Computed by pairwise counting over score buckets."""
    fraud_by_score: dict[int, int] = {}
    legit_by_score: dict[int, int] = {}
    for txn in transactions:
        bucket = fraud_by_score if txn.is_fraud else legit_by_score
        bucket[scores[txn.txn_id]] = bucket.get(scores[txn.txn_id], 0) + 1
    fraud_total = sum(fraud_by_score.values())
    legit_total = sum(legit_by_score.values())
    if fraud_total == 0 or legit_total == 0:
        raise ValueError("AUC needs both fraud and legitimate transactions")

    wins = 0.0
    for fraud_score, fraud_count in fraud_by_score.items():
        for legit_score, legit_count in legit_by_score.items():
            if fraud_score > legit_score:
                wins += fraud_count * legit_count
            elif fraud_score == legit_score:
                wins += 0.5 * fraud_count * legit_count
    return wins / (fraud_total * legit_total)
