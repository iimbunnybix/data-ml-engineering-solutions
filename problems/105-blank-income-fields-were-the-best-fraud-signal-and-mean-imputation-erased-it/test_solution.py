import random
import unittest

from solution import (Application, fit_imputer, features, fraud_scores,
                      make_applications, naive_imputer_for_batch, recall_at_capacity,
                      train_model)

TRAINING_SEED = 105
SCORING_SEED = 1050
TRAINING_COUNT = 6_000
SCORING_COUNT = 4_000


def training_applications() -> list[Application]:
    return make_applications(random.Random(TRAINING_SEED), TRAINING_COUNT)


def scoring_applications() -> list[Application]:
    return make_applications(random.Random(SCORING_SEED), SCORING_COUNT)


class Models:
    """Train each model once; training takes about a second."""

    training = training_applications()
    scoring = scoring_applications()
    naive_training_imputer = fit_imputer(training, add_missing_indicator=False)
    naive_weights = train_model(training, naive_training_imputer)
    fixed_imputer = fit_imputer(training, add_missing_indicator=True)
    fixed_weights = train_model(training, fixed_imputer)


def blank_applicant() -> Application:
    return Application(income=None, account_age_days=200.0, is_fraud=False)


def naive_score_in_batch(applicant: Application, others: list[Application]) -> float:
    batch = [applicant] + others
    return fraud_scores(Models.naive_weights, batch, naive_imputer_for_batch(batch))[0]


class ReproduceProblem(unittest.TestCase):
    def test_mean_imputation_catches_less_than_one_fraud_in_ten(self):
        batch = Models.scoring
        scores = fraud_scores(Models.naive_weights, batch, naive_imputer_for_batch(batch))
        self.assertLess(recall_at_capacity(scores, batch), 0.10)

    def test_blank_income_looks_like_an_average_applicant(self):
        imputer = naive_imputer_for_batch(Models.scoring)
        row = features(blank_applicant(), imputer)
        self.assertAlmostEqual(row[1] * 10_000, imputer.income_mean)
        self.assertEqual(len(row), 3)  # nothing tells the model the field was blank

    def test_same_applicant_scores_differently_in_different_batches(self):
        rich = [Application(200_000.0, 900.0, False)] * 20
        poor = [Application(10_000.0, 900.0, False)] * 20
        self.assertNotAlmostEqual(naive_score_in_batch(blank_applicant(), rich),
                                  naive_score_in_batch(blank_applicant(), poor))


class FixWithMissingIndicator(unittest.TestCase):
    def test_recall_recovers_above_half(self):
        batch = Models.scoring
        scores = fraud_scores(Models.fixed_weights, batch, Models.fixed_imputer)
        self.assertGreater(recall_at_capacity(scores, batch), 0.50)

    def test_model_learns_that_a_blank_income_is_risky(self):
        indicator_weight = Models.fixed_weights[3]
        self.assertGreater(indicator_weight, 1.0)

    def test_blank_scores_higher_than_the_same_applicant_with_average_income(self):
        imputer = Models.fixed_imputer
        filled = Application(imputer.income_mean, 200.0, False)
        blank_score, filled_score = fraud_scores(Models.fixed_weights,
                                                 [blank_applicant(), filled], imputer)
        self.assertGreater(blank_score, filled_score)

    def test_score_does_not_depend_on_the_rest_of_the_batch(self):
        rich = [Application(200_000.0, 900.0, False)] * 20
        poor = [Application(10_000.0, 900.0, False)] * 20
        imputer = Models.fixed_imputer
        in_rich = fraud_scores(Models.fixed_weights, [blank_applicant()] + rich, imputer)[0]
        in_poor = fraud_scores(Models.fixed_weights, [blank_applicant()] + poor, imputer)[0]
        self.assertEqual(in_rich, in_poor)

    def test_fill_value_comes_from_training_rows_with_income(self):
        training = [Application(40_000.0, 10.0, False), Application(None, 10.0, True),
                    Application(60_000.0, 10.0, False)]
        self.assertEqual(fit_imputer(training, True).income_mean, 50_000.0)

    def test_training_set_with_no_incomes_is_rejected(self):
        with self.assertRaises(ValueError):
            fit_imputer([Application(None, 10.0, True)], True)

    def test_batch_without_fraud_has_zero_recall(self):
        batch = [Application(50_000.0, 100.0, False)] * 10
        self.assertEqual(recall_at_capacity([0.5] * 10, batch), 0.0)


if __name__ == "__main__":
    unittest.main()
