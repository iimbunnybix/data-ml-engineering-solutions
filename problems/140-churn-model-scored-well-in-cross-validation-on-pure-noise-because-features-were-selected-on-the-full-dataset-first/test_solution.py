import random
import unittest

from solution import (SelectThenClassify, correlation, fold_indexes, honest_cross_validation,
                      leaky_cross_validation, select_top_features)

CUSTOMERS = 100
NOISE_FEATURES = 1_000
SEED = 11


def noise_dataset(seed: int = SEED) -> tuple[list[list[float]], list[int]]:
    """Random features and a random churn label: nothing here is predictable."""
    rng = random.Random(seed)
    rows = [[rng.gauss(0, 1) for _ in range(NOISE_FEATURES)] for _ in range(CUSTOMERS)]
    labels = [rng.randint(0, 1) for _ in range(CUSTOMERS)]
    return rows, labels


def signal_dataset(seed: int = SEED) -> tuple[list[list[float]], list[int]]:
    """Like noise_dataset, but feature 0 really carries the label."""
    rng = random.Random(seed)
    rows, labels = [], []
    for _ in range(CUSTOMERS):
        label = rng.randint(0, 1)
        row = [rng.gauss(0, 1) for _ in range(20)]
        row[0] += 3.0 * label
        rows.append(row)
        labels.append(label)
    return rows, labels


class ReproduceProblem(unittest.TestCase):
    def test_leaky_cross_validation_finds_signal_in_pure_noise(self):
        rows, labels = noise_dataset()
        self.assertGreater(leaky_cross_validation(rows, labels), 0.75)


class FixSelectInsideFolds(unittest.TestCase):
    def test_honest_cross_validation_on_noise_is_near_chance(self):
        rows, labels = noise_dataset()
        self.assertLess(abs(honest_cross_validation(rows, labels) - 0.5), 0.15)

    def test_honest_cross_validation_still_finds_real_signal(self):
        rows, labels = signal_dataset()
        self.assertGreater(honest_cross_validation(rows, labels, top=1), 0.85)

    def test_pipeline_selects_the_informative_feature(self):
        rows, labels = signal_dataset()
        self.assertEqual(SelectThenClassify.fit(rows, labels, top=1).columns, [0])

    def test_pipeline_uses_columns_chosen_at_fit_time(self):
        rows, labels = signal_dataset()
        pipeline = SelectThenClassify.fit(rows[:50], labels[:50], top=1)
        self.assertGreater(pipeline.score(rows[50:], labels[50:]), 0.85)


class Helpers(unittest.TestCase):
    def test_constant_feature_has_zero_correlation(self):
        self.assertEqual(correlation([1.0, 1.0, 1.0], [0, 1, 0]), 0.0)

    def test_perfectly_aligned_feature_has_correlation_one(self):
        self.assertAlmostEqual(correlation([0.0, 1.0, 0.0, 1.0], [0, 1, 0, 1]), 1.0)

    def test_top_features_are_ranked_by_absolute_correlation(self):
        rows = [[0.0, 5.0, 1.0], [1.0, 5.0, 0.0], [0.0, 5.0, 1.0], [1.0, 5.0, 0.0]]
        self.assertEqual(select_top_features(rows, [0, 1, 0, 1], top=2), [0, 2])

    def test_folds_cover_every_row_exactly_once(self):
        positions = sorted(p for fold in fold_indexes(23, 5) for p in fold)
        self.assertEqual(positions, list(range(23)))

    def test_too_many_folds_is_rejected(self):
        with self.assertRaises(ValueError):
            fold_indexes(3, 5)


if __name__ == "__main__":
    unittest.main()
