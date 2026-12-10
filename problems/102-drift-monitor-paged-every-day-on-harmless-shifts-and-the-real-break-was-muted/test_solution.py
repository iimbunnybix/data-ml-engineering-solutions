import random
import unittest

from solution import (MIN_KS_STATISTIC, check_drift, ks_p_value, ks_statistic,
                      naive_check, normal_sample)

DAILY_ROWS = 20_000
BASKET_MEAN = 50.0
BASKET_STD = 10.0
HARMLESS_SHIFT = 0.5   # 5% of a standard deviation, e.g. a small price rise
DAYS = 5


def reference_sample() -> list[float]:
    return normal_sample(random.Random(1), DAILY_ROWS, BASKET_MEAN, BASKET_STD)


def harmless_days() -> list[list[float]]:
    """Five days whose basket values moved up by a harmless 0.5."""
    rng = random.Random(2)
    days = []
    for _ in range(DAYS):
        days.append(normal_sample(rng, DAILY_ROWS, BASKET_MEAN + HARMLESS_SHIFT, BASKET_STD))
    return days


def broken_day() -> list[float]:
    """A unit bug: 30% of rows arrive in cents instead of dollars."""
    rng = random.Random(3)
    values = normal_sample(rng, DAILY_ROWS, BASKET_MEAN, BASKET_STD)
    for index in range(0, DAILY_ROWS, 10):
        for offset in range(3):
            values[index + offset] *= 100
    return values


class ReproduceProblem(unittest.TestCase):
    def test_harmless_shift_alerts_every_single_day(self):
        reference = reference_sample()
        alerts = [naive_check(reference, day).alert for day in harmless_days()]
        self.assertEqual(alerts, [True] * DAYS)

    def test_harmless_shift_is_tiny_but_highly_significant(self):
        result = naive_check(reference_sample(), harmless_days()[0])
        self.assertLess(result.ks_statistic, 0.05)
        self.assertLess(result.p_value, 1e-3)


class FixCheckDrift(unittest.TestCase):
    def test_harmless_shift_never_alerts(self):
        reference = reference_sample()
        alerts = [check_drift(reference, day).alert for day in harmless_days()]
        self.assertEqual(alerts, [False] * DAYS)
        self.assertEqual(check_drift(reference, harmless_days()[0]).reason,
                         "shift too small to matter")

    def test_real_unit_bug_alerts(self):
        result = check_drift(reference_sample(), broken_day())
        self.assertTrue(result.alert)
        self.assertGreater(result.ks_statistic, MIN_KS_STATISTIC)

    def test_large_gap_in_tiny_samples_is_treated_as_noise(self):
        # Two samples from the SAME distribution, 120 rows each: the gap is
        # above 0.10 by chance, but the p-value shows it is not convincing.
        rng = random.Random(1)
        reference = normal_sample(rng, 120, BASKET_MEAN, BASKET_STD)
        current = normal_sample(rng, 120, BASKET_MEAN, BASKET_STD)
        result = check_drift(reference, current)
        self.assertGreaterEqual(result.ks_statistic, MIN_KS_STATISTIC)
        self.assertFalse(result.alert)
        self.assertEqual(result.reason, "gap could be sampling noise")

    def test_too_few_rows_are_not_judged(self):
        result = check_drift(reference_sample(), [1000.0] * 50)
        self.assertFalse(result.alert)
        self.assertEqual(result.reason, "not enough data to judge")


class KsStatistic(unittest.TestCase):
    def test_identical_samples_have_no_gap(self):
        self.assertEqual(ks_statistic([1.0, 2.0, 3.0], [3.0, 2.0, 1.0]), 0.0)

    def test_disjoint_samples_have_full_gap(self):
        self.assertEqual(ks_statistic([1.0, 2.0], [5.0, 6.0]), 1.0)

    def test_ties_are_counted_on_both_sides(self):
        # Stepping one element at a time would report a 0.25 gap at value 1.
        self.assertEqual(ks_statistic([1.0, 1.0, 2.0, 2.0], [1.0, 1.0, 2.0, 2.0]), 0.0)

    def test_p_value_matches_the_known_five_percent_critical_value(self):
        # For large samples the 5% critical value of sqrt(n_eff) * D is 1.358.
        sample_size = 2 * 10**8
        statistic = 1.358 / (10**8) ** 0.5
        self.assertAlmostEqual(ks_p_value(statistic, sample_size, sample_size), 0.05, places=3)

    def test_zero_gap_has_p_value_one(self):
        self.assertEqual(ks_p_value(0.0, 1000, 1000), 1.0)


if __name__ == "__main__":
    unittest.main()
