import random
import unittest

from solution import StratumSample, naive_precision, stratified_precision

# One week of flags: few very high scores, many borderline ones.
BANDS = {
    # name: (flags in the band, true precision of the band)
    "score>=0.9": (1_000, 0.95),
    "0.5<=score<0.9": (9_000, 0.40),
}
REVIEWS_PER_BAND = 200


def true_precision() -> float:
    """What precision really is across all 10,000 flags."""
    total = sum(size for size, _ in BANDS.values())
    return sum(size * precision for size, precision in BANDS.values()) / total


def simulate_week(seed: int) -> tuple[list[StratumSample], float]:
    """Label every flag at random, then review 200 from each band.

    Returns the review results and the week's actual precision over all flags.
    """
    rng = random.Random(seed)
    strata = []
    fraud_flags = 0
    for name, (size, precision) in BANDS.items():
        labels = [rng.random() < precision for _ in range(size)]
        fraud_flags += sum(labels)
        reviewed = rng.sample(labels, REVIEWS_PER_BAND)
        strata.append(StratumSample(name, size, REVIEWS_PER_BAND, sum(reviewed)))
    return strata, fraud_flags / sum(size for size, _ in BANDS.values())


def review_week(seed: int) -> list[StratumSample]:
    """Only the review results, as the weekly report sees them."""
    return simulate_week(seed)[0]


class ReproduceProblem(unittest.TestCase):
    def test_true_precision_is_45_5_percent(self):
        self.assertAlmostEqual(true_precision(), 0.455)

    def test_pooled_report_claims_about_two_thirds(self):
        self.assertEqual(round(naive_precision(review_week(seed=3)), 3), 0.68)

    def test_pooled_report_overstates_precision_every_week(self):
        for seed in range(20):
            self.assertGreater(naive_precision(review_week(seed)) - true_precision(), 0.15)


class FixStratifiedEstimate(unittest.TestCase):
    def test_weighted_estimate_is_close_to_the_truth(self):
        estimate = stratified_precision(review_week(seed=3))
        self.assertEqual(round(estimate.value, 3), 0.464)

    def test_confidence_interval_covers_the_truth_in_most_weeks(self):
        covered = 0
        for seed in range(100):
            strata, actual_precision = simulate_week(seed)
            estimate = stratified_precision(strata)
            if estimate.low <= actual_precision <= estimate.high:
                covered += 1
        self.assertGreaterEqual(covered, 90)

    def test_equal_sampling_rates_give_the_same_answer_as_pooling(self):
        # Proportional sampling needs no weights: both methods agree.
        strata = [StratumSample("a", 1_000, 10, 9), StratumSample("b", 9_000, 90, 36)]
        self.assertAlmostEqual(stratified_precision(strata).value, naive_precision(strata))

    def test_fully_reviewed_band_adds_no_uncertainty(self):
        estimate = stratified_precision([StratumSample("all", 50, 50, 20)])
        self.assertEqual((estimate.value, estimate.low, estimate.high), (0.4, 0.4, 0.4))

    def test_interval_stays_inside_zero_and_one(self):
        estimate = stratified_precision([StratumSample("all", 1_000, 5, 5)])
        self.assertEqual(estimate.high, 1.0)


class InvalidInput(unittest.TestCase):
    def test_band_with_flags_but_no_reviews_is_rejected(self):
        with self.assertRaises(ValueError):
            stratified_precision([StratumSample("a", 100, 10, 5), StratumSample("b", 900, 0, 0)])

    def test_more_reviews_than_flags_is_rejected(self):
        with self.assertRaises(ValueError):
            stratified_precision([StratumSample("a", 10, 20, 5)])

    def test_more_confirmed_than_reviewed_is_rejected(self):
        with self.assertRaises(ValueError):
            stratified_precision([StratumSample("a", 100, 10, 11)])

    def test_no_strata_is_rejected(self):
        with self.assertRaises(ValueError):
            stratified_precision([])


if __name__ == "__main__":
    unittest.main()
