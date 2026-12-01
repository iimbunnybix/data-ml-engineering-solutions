import random
import unittest

from solution import auc, naive_auc, naive_precision_at_k, precision_at_k

ROW_COUNT = 10_000
POSITIVE_RATE = 0.05
FALLBACK_SCORE = 0.5      # what the model returned when its features were missing
SCORED_FRACTION = 0.03    # only 3% of rows had features and got a real score
REVIEW_QUEUE_SIZE = 500   # analysts review the top 500 cases, so precision@500 is reported


def make_eval_file(seed: int = 5) -> tuple[list[float], list[int]]:
    """An eval set where 97% of rows get the fallback score, sorted by label (positives first).

    The 3% of rows that do get a real score are only mildly informative.
    """
    rng = random.Random(seed)
    rows = []
    for _ in range(ROW_COUNT):
        label = 1 if rng.random() < POSITIVE_RATE else 0
        if rng.random() < SCORED_FRACTION:
            score = round(min(0.99, max(0.01, rng.gauss(0.45 + 0.1 * label, 0.15))), 4)
        else:
            score = FALLBACK_SCORE
        rows.append((label, score))
    # The export job wrote the file ordered by label, positives first.
    rows.sort(key=lambda row: row[0], reverse=True)
    return [score for _, score in rows], [label for label, _ in rows]


def shuffled(scores, labels, seed):
    rows = list(zip(scores, labels))
    random.Random(seed).shuffle(rows)
    return [score for score, _ in rows], [label for _, label in rows]


class ReproduceProblem(unittest.TestCase):
    def test_constant_model_gets_perfect_auc_on_label_sorted_file(self):
        labels = [1] * 50 + [0] * 950
        self.assertEqual(naive_auc([0.5] * 1_000, labels), 1.0)

    def test_constant_model_gets_zero_auc_on_reverse_sorted_file(self):
        labels = [0] * 950 + [1] * 50
        self.assertEqual(naive_auc([0.5] * 1_000, labels), 0.0)

    def test_mostly_constant_model_looks_excellent(self):
        scores, labels = make_eval_file()
        # Measured: naive AUC 0.976 on the label-sorted file.
        self.assertGreater(naive_auc(scores, labels), 0.95)

    def test_naive_precision_at_k_depends_on_row_order(self):
        scores, labels = make_eval_file()
        # Measured at k=500 (the review queue): 0.802 on the label-sorted file,
        # 0.044 once the same rows are shuffled.
        self.assertGreater(naive_precision_at_k(scores, labels, REVIEW_QUEUE_SIZE), 0.75)
        mixed_scores, mixed_labels = shuffled(scores, labels, seed=1)
        self.assertLess(naive_precision_at_k(mixed_scores, mixed_labels, REVIEW_QUEUE_SIZE), 0.2)


class FixTieAwareMetrics(unittest.TestCase):
    def test_constant_model_gets_half_auc_in_any_row_order(self):
        labels = [1] * 50 + [0] * 950
        self.assertEqual(auc([0.5] * 1_000, labels), 0.5)
        self.assertEqual(auc([0.5] * 1_000, list(reversed(labels))), 0.5)

    def test_perfect_model_gets_auc_one(self):
        self.assertEqual(auc([0.9, 0.8, 0.3, 0.1], [1, 1, 0, 0]), 1.0)

    def test_inverted_model_gets_auc_zero(self):
        self.assertEqual(auc([0.1, 0.2, 0.8, 0.9], [1, 1, 0, 0]), 0.0)

    def test_tied_pair_counts_as_half(self):
        # Pairs: (0.9 vs 0.5) win, (0.9 vs 0.1) win, (0.5 vs 0.5) half, (0.5 vs 0.1) win.
        self.assertEqual(auc([0.9, 0.5, 0.5, 0.1], [1, 1, 0, 0]), 3.5 / 4)

    def test_mostly_constant_model_is_close_to_chance(self):
        scores, labels = make_eval_file()
        # Measured: 0.507.
        self.assertAlmostEqual(auc(scores, labels), 0.5, delta=0.02)

    def test_metrics_do_not_change_when_rows_are_shuffled(self):
        scores, labels = make_eval_file()
        expected_auc = auc(scores, labels)
        expected_precision = precision_at_k(scores, labels, REVIEW_QUEUE_SIZE)
        for seed in range(3):
            mixed_scores, mixed_labels = shuffled(scores, labels, seed)
            self.assertAlmostEqual(auc(mixed_scores, mixed_labels), expected_auc, places=12)
            self.assertAlmostEqual(precision_at_k(mixed_scores, mixed_labels, REVIEW_QUEUE_SIZE),
                                   expected_precision, places=12)

    def test_auc_matches_brute_force_pair_count(self):
        rng = random.Random(9)
        scores = [rng.choice([0.1, 0.2, 0.3, 0.4]) for _ in range(200)]
        labels = [rng.randint(0, 1) for _ in range(200)]
        wins = 0.0
        pairs = 0
        for pos_score, pos_label in zip(scores, labels):
            for neg_score, neg_label in zip(scores, labels):
                if pos_label == 1 and neg_label == 0:
                    pairs += 1
                    wins += 1.0 if pos_score > neg_score else 0.5 if pos_score == neg_score else 0.0
        self.assertAlmostEqual(auc(scores, labels), wins / pairs, places=12)

    def test_precision_at_k_of_constant_model_is_the_base_rate(self):
        labels = [1] * 50 + [0] * 950
        self.assertAlmostEqual(precision_at_k([0.5] * 1_000, labels, 100), 0.05)

    def test_precision_at_k_takes_part_of_a_straddling_block(self):
        # Top block (0.9) has 1 positive; next block (0.5) has 4 rows, 2 positive.
        # k=3 takes the 0.9 row plus 2 of the 4 tied rows: expected 1 + 2 * 2/4 = 2.
        scores = [0.9, 0.5, 0.5, 0.5, 0.5]
        labels = [1, 1, 1, 0, 0]
        self.assertAlmostEqual(precision_at_k(scores, labels, 3), 2 / 3)

    def test_precision_at_k_of_perfect_model_is_one(self):
        self.assertEqual(precision_at_k([0.9, 0.8, 0.3, 0.1], [1, 1, 0, 0], 2), 1.0)

    def test_auc_needs_both_classes(self):
        with self.assertRaises(ValueError):
            auc([0.1, 0.2], [1, 1])

    def test_mismatched_lengths_are_rejected(self):
        with self.assertRaises(ValueError):
            auc([0.1, 0.2, 0.3], [1, 0])

    def test_nan_scores_are_rejected(self):
        with self.assertRaises(ValueError):
            auc([0.1, float("nan")], [1, 0])

    def test_non_binary_labels_are_rejected(self):
        for bad_labels in ([1, 2], [1, 0.0], [True, 0]):
            with self.assertRaises(ValueError):
                auc([0.1, 0.2], bad_labels)

    def test_k_outside_the_rows_is_rejected(self):
        for bad_k in (0, 3, 1.5):
            with self.assertRaises(ValueError):
                precision_at_k([0.1, 0.2], [1, 0], bad_k)

    def test_empty_input_is_rejected(self):
        with self.assertRaises(ValueError):
            auc([], [])


if __name__ == "__main__":
    unittest.main()
