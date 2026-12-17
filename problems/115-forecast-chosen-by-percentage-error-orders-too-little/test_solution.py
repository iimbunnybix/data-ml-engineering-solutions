import random
import unittest

from solution import (NoAcceptableModel, bias, choose_model, mean_percentage_error,
                      naive_choose_model, weighted_error)

SEED = 115
DAYS = 365
AVERAGE_SALES = 100
# Typical day-to-day spread; sales are never below MINIMUM_SALES.
SALES_SPREAD = 45
MINIMUM_SALES = 10
LOW_FORECAST = 75


def one_year_of_sales() -> list[float]:
    rng = random.Random(SEED)
    sales = []
    for _ in range(DAYS):
        sales.append(float(max(MINIMUM_SALES, round(rng.gauss(AVERAGE_SALES, SALES_SPREAD)))))
    return sales


def two_models() -> dict[str, list[float]]:
    """One model forecasts the true average, the other always a quarter less."""
    return {"average": [float(AVERAGE_SALES)] * DAYS, "low": [float(LOW_FORECAST)] * DAYS}


class ReproduceProblem(unittest.TestCase):
    def test_percentage_error_chooses_the_model_that_is_too_low(self):
        self.assertEqual(naive_choose_model(one_year_of_sales(), two_models()), "low")

    def test_numbers_from_the_readme(self):
        actual = one_year_of_sales()
        models = two_models()
        self.assertAlmostEqual(mean_percentage_error(actual, models["low"]), 0.649, places=3)
        self.assertAlmostEqual(mean_percentage_error(actual, models["average"]), 0.813, places=3)
        self.assertAlmostEqual(bias(actual, models["low"]), -0.227, places=3)
        self.assertAlmostEqual(weighted_error(actual, models["low"]), 0.420, places=3)
        self.assertAlmostEqual(weighted_error(actual, models["average"]), 0.385, places=3)

    def test_same_ratio_is_punished_much_more_when_too_high(self):
        half = mean_percentage_error([100.0], [50.0])
        double = mean_percentage_error([100.0], [200.0])
        self.assertEqual((half, double), (0.5, 1.0))


class FixChoice(unittest.TestCase):
    def test_model_with_the_right_average_is_chosen(self):
        self.assertEqual(choose_model(one_year_of_sales(), two_models()), "average")

    def test_low_model_is_refused_even_without_a_competitor(self):
        with self.assertRaises(NoAcceptableModel):
            choose_model(one_year_of_sales(), {"low": two_models()["low"]})

    def test_model_that_is_too_high_is_refused(self):
        with self.assertRaises(NoAcceptableModel):
            choose_model([100.0, 100.0], {"high": [130.0, 130.0]})

    def test_among_unbiased_models_the_more_exact_one_wins(self):
        actual = [50.0, 150.0]
        forecasts = {"flat": [100.0, 100.0], "follows sales": [60.0, 140.0]}
        self.assertEqual(choose_model(actual, forecasts), "follows sales")


class FixMeasures(unittest.TestCase):
    def test_errors_on_a_day_without_sales_are_counted(self):
        actual = [0.0, 100.0]
        forecast = [50.0, 100.0]
        self.assertEqual(mean_percentage_error(actual, forecast), 0.0)
        self.assertEqual(weighted_error(actual, forecast), 0.5)

    def test_no_sales_at_all_is_a_clear_error(self):
        for measure in (mean_percentage_error, weighted_error, bias):
            with self.subTest(measure=measure.__name__):
                with self.assertRaisesRegex(ValueError, "without any sales"):
                    measure([0.0], [5.0])

    def test_different_lengths_are_refused(self):
        with self.assertRaisesRegex(ValueError, "2 actual values but 1 forecasts"):
            weighted_error([1.0, 2.0], [1.0])


if __name__ == "__main__":
    unittest.main()
