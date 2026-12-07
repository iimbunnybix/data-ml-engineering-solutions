import random
import unittest

from solution import (WINDOW_SECONDS, OnlineFlaggedCounter, Transaction, auc,
                      build_features, naive_training_features, parity_mismatches,
                      point_in_time_features, serving_features)

HOUR = 60 * 60
DAYS = 30
CARDS = 2_000
COMPROMISED_SHARE = 0.05
LEGIT_PER_CARD = (4, 12)
FRAUD_BURST_SIZE = (2, 6)
FRAUD_GAP_SECONDS = (10 * 60, 4 * HOUR)      # stolen cards are used in quick bursts
REVIEW_DELAY_SECONDS = (30 * 60, 12 * HOUR)  # analysts confirm fraud hours later
SEED = 11


def make_transactions(seed: int = SEED) -> list[Transaction]:
    """Ordinary spending on every card, plus a fraud burst on a few cards."""
    rng = random.Random(seed)
    transactions = []
    for card_number in range(CARDS):
        card_id = f"card{card_number:04d}"
        times = [rng.randrange(DAYS * 24 * HOUR) for _ in range(rng.randint(*LEGIT_PER_CARD))]
        labels = [False] * len(times)
        if rng.random() < COMPROMISED_SHARE:
            fraud_time = rng.randrange(DAYS * 24 * HOUR)
            for _ in range(rng.randint(*FRAUD_BURST_SIZE)):
                times.append(fraud_time)
                labels.append(True)
                fraud_time += rng.randint(*FRAUD_GAP_SECONDS)
        for index, (timestamp, is_fraud) in enumerate(zip(times, labels)):
            delay = rng.randint(*REVIEW_DELAY_SECONDS)
            transactions.append(Transaction(f"{card_id}-{index}", card_id, timestamp,
                                            is_fraud, timestamp + delay))
    return transactions


def recall_at_one_or_more(features: dict[str, int], transactions: list[Transaction]) -> float:
    """Share of fraud caught by the rule "feature >= 1"."""
    fraud = [txn for txn in transactions if txn.is_fraud]
    caught = [txn for txn in fraud if features[txn.txn_id] >= 1]
    return len(caught) / len(fraud)


def txn(txn_id: str, timestamp: int, is_fraud: bool, label_known_at: int,
        card_id: str = "card") -> Transaction:
    return Transaction(txn_id, card_id, timestamp, is_fraud, label_known_at)


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transactions = make_transactions()
        cls.naive = naive_training_features(cls.transactions)
        cls.fixed = point_in_time_features(cls.transactions)
        cls.serving = serving_features(cls.transactions)


class ReproduceProblem(Fixture):
    def test_naive_feature_gives_near_perfect_offline_auc(self):
        self.assertGreater(auc(self.naive, self.transactions), 0.99)

    def test_every_fraud_row_counts_its_own_label(self):
        self.assertEqual(recall_at_one_or_more(self.naive, self.transactions), 1.0)

    def test_same_feature_at_serving_time_is_much_weaker(self):
        self.assertLess(auc(self.serving, self.transactions), 0.8)

    def test_naive_training_features_disagree_with_serving(self):
        mismatched = parity_mismatches(self.naive, self.serving)
        self.assertGreater(len(mismatched), 0)

    def test_excluding_only_the_current_row_still_leaks_unreviewed_labels(self):
        half_fixed = build_features(self.transactions, include_current=False,
                                    only_known_labels=False)
        self.assertGreater(auc(half_fixed, self.transactions),
                           auc(self.serving, self.transactions) + 0.03)


class FixPointInTimeFeature(Fixture):
    def test_fixed_training_features_match_serving_exactly(self):
        self.assertEqual(parity_mismatches(self.fixed, self.serving), [])

    def test_offline_auc_now_predicts_serving_auc(self):
        self.assertEqual(auc(self.fixed, self.transactions),
                         auc(self.serving, self.transactions))

    def test_feature_still_carries_honest_signal(self):
        self.assertGreater(auc(self.fixed, self.transactions), 0.55)


class FixEdgeCases(unittest.TestCase):
    def test_current_transaction_is_not_counted(self):
        history = [txn("a", 10 * HOUR, True, 11 * HOUR)]
        self.assertEqual(point_in_time_features(history)["a"], 0)

    def test_label_known_before_scoring_is_counted(self):
        history = [txn("a", 0, True, HOUR), txn("b", 2 * HOUR, False, 3 * HOUR)]
        self.assertEqual(point_in_time_features(history)["b"], 1)

    def test_label_still_in_review_is_not_counted(self):
        history = [txn("a", 0, True, 5 * HOUR), txn("b", 2 * HOUR, False, 3 * HOUR)]
        self.assertEqual(point_in_time_features(history)["b"], 0)

    def test_label_arriving_at_the_scoring_instant_is_not_counted(self):
        history = [txn("a", 0, True, 2 * HOUR), txn("b", 2 * HOUR, False, 3 * HOUR)]
        self.assertEqual(point_in_time_features(history)["b"], 0)
        self.assertEqual(serving_features(history)["b"], 0)

    def test_flag_exactly_24_hours_old_has_left_the_window(self):
        history = [txn("a", 0, True, HOUR), txn("b", WINDOW_SECONDS, False, WINDOW_SECONDS)]
        self.assertEqual(point_in_time_features(history)["b"], 0)
        self.assertEqual(serving_features(history)["b"], 0)

    def test_transaction_at_the_same_instant_is_not_in_the_past(self):
        history = [txn("a", HOUR, True, 0), txn("b", HOUR, False, 2 * HOUR)]
        self.assertEqual(point_in_time_features(history)["b"], 0)

    def test_other_cards_flags_are_not_counted(self):
        history = [txn("a", 0, True, HOUR, card_id="stolen"),
                   txn("b", 2 * HOUR, False, 3 * HOUR, card_id="clean")]
        self.assertEqual(point_in_time_features(history)["b"], 0)

    def test_online_store_ignores_legitimate_decisions(self):
        store = OnlineFlaggedCounter()
        store.record_label(txn("a", 0, False, HOUR))
        self.assertEqual(store.count("card", 2 * HOUR), 0)

    def test_auc_without_fraud_is_rejected(self):
        history = [txn("a", 0, False, HOUR)]
        with self.assertRaises(ValueError):
            auc({"a": 0}, history)


if __name__ == "__main__":
    unittest.main()
