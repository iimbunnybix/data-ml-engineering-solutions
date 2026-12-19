import random
import unittest

from solution import (NO_ALERTS, TARGET_PRECISION, MerchantRateModel, Payment, choose_threshold,
                      in_sample_scores, lowest_threshold_meeting, merchant_fraud_rates,
                      naive_threshold, out_of_fold_scores, precision_at, production_precision,
                      simulate_payments)

MERCHANTS = 5_000


class Scenario:
    """Training payments and a later production period from the same merchants."""

    _cache = None

    @classmethod
    def get(cls) -> "Scenario":
        if cls._cache is None:
            cls._cache = cls()
        return cls._cache

    def __init__(self) -> None:
        rng = random.Random(120)
        rates = merchant_fraud_rates(MERCHANTS, rng)
        self.training = simulate_payments(rates, rng)
        self.production = simulate_payments(rates, rng)


class ReproduceProblem(unittest.TestCase):
    def test_in_sample_tuning_promises_over_90_percent_precision(self):
        scenario = Scenario.get()
        threshold = naive_threshold(scenario.training)
        self.assertAlmostEqual(threshold, 0.75)
        self.assertGreater(precision_at(in_sample_scores(scenario.training), threshold), 0.94)

    def test_production_precision_at_that_threshold_is_about_a_third(self):
        scenario = Scenario.get()
        threshold = naive_threshold(scenario.training)
        precision = production_precision(scenario.training, scenario.production, threshold)
        self.assertLess(precision, 0.33)

    def test_single_payment_merchants_are_memorised(self):
        training = [Payment(1, True), Payment(2, False), Payment(2, False)]
        self.assertEqual(MerchantRateModel(training).score(Payment(1, True)), 1.0)


class FixOutOfFoldTuning(unittest.TestCase):
    def test_out_of_fold_scores_cover_every_training_row_once(self):
        scenario = Scenario.get()
        self.assertEqual(len(out_of_fold_scores(scenario.training)), len(scenario.training))

    def test_unreachable_target_is_reported_instead_of_promised(self):
        choice = choose_threshold(Scenario.get().training)
        self.assertFalse(choice.target_met)
        self.assertLess(choice.expected_precision, TARGET_PRECISION)

    def test_expected_precision_is_close_to_what_production_gets(self):
        scenario = Scenario.get()
        choice = choose_threshold(scenario.training)
        actual = production_precision(scenario.training, scenario.production, choice.threshold)
        self.assertLess(abs(choice.expected_precision - actual), 0.15)

    def test_reachable_target_is_met_with_the_lowest_qualifying_threshold(self):
        choice = choose_threshold(Scenario.get().training, target=0.30)
        self.assertTrue(choice.target_met)
        self.assertGreaterEqual(choice.expected_precision, 0.30)

    def test_unseen_merchant_gets_the_overall_fraud_rate(self):
        model = MerchantRateModel([Payment(1, True), Payment(1, False),
                                   Payment(2, False), Payment(2, False)])
        self.assertEqual(model.score(Payment(99, False)), 0.25)

    def test_no_threshold_qualifies_means_no_alerts(self):
        scored = [(0.5, False), (0.9, False)]
        self.assertEqual(lowest_threshold_meeting(scored, 0.5), NO_ALERTS)


if __name__ == "__main__":
    unittest.main()
