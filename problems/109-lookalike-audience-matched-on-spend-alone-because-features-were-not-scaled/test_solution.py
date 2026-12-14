import unittest

from solution import (
    Customer,
    fit_standardiser,
    naive_lookalikes,
    scaled_lookalikes,
    segment_match_rate,
    simulate_customers,
)

CUSTOMER_COUNT = 2000
SEED = 7
SEED_CUSTOMERS = 50


def customer_base() -> list[Customer]:
    return simulate_customers(CUSTOMER_COUNT, SEED)


def loyal_seeds(customers: list[Customer]) -> list[Customer]:
    loyal = [customer for customer in customers if customer.segment == "loyal"]
    return loyal[:SEED_CUSTOMERS]


def average_match_rate(customers: list[Customer], search) -> float:
    seeds = loyal_seeds(customers)
    total = 0.0
    for seed in seeds:
        total += segment_match_rate(seed, search(seed), customers)
    return total / len(seeds)


class ReproduceProblem(unittest.TestCase):
    def test_raw_distance_returns_lapsing_customers_almost_half_the_time(self):
        customers = customer_base()
        rate = average_match_rate(customers, lambda seed: naive_lookalikes(seed, customers))
        self.assertLess(rate, 0.6)

    def test_raw_distance_ignores_a_huge_difference_in_order_frequency(self):
        loyal = Customer(1, (10_000.0, 10.0, 5.0, 4.8), "loyal")
        lapsing_same_spend = Customer(2, (10_050.0, 0.5, 200.0, 3.0), "lapsing")
        loyal_other_spend = Customer(3, (10_500.0, 9.0, 7.0, 4.7), "loyal")
        nearest = naive_lookalikes(loyal, [loyal, lapsing_same_spend, loyal_other_spend], count=1)
        self.assertEqual(nearest, [2])


class FixStandardisedFeatures(unittest.TestCase):
    def test_scaled_distance_returns_only_customers_from_the_same_segment(self):
        customers = customer_base()
        scaler = fit_standardiser(customers)
        rate = average_match_rate(
            customers, lambda seed: scaled_lookalikes(seed, customers, scaler))
        self.assertEqual(rate, 1.0)

    def test_scaled_features_have_zero_mean_and_unit_deviation(self):
        customers = customer_base()
        scaler = fit_standardiser(customers)
        scaled = [scaler.transform(customer.features) for customer in customers]
        for index in range(len(scaled[0])):
            column = [row[index] for row in scaled]
            mean = sum(column) / len(column)
            variance = sum((value - mean) ** 2 for value in column) / len(column)
            self.assertAlmostEqual(mean, 0.0, places=9)
            self.assertAlmostEqual(variance, 1.0, places=9)

    def test_constant_feature_does_not_crash_and_is_ignored(self):
        customers = [
            Customer(1, (100.0, 5.0), "a"),
            Customer(2, (300.0, 5.0), "b"),
        ]
        scaler = fit_standardiser(customers)
        self.assertEqual(scaler.transform((200.0, 5.0)), (0.0, 0.0))

    def test_seed_customer_is_never_its_own_lookalike(self):
        customers = customer_base()
        scaler = fit_standardiser(customers)
        seed = customers[0]
        self.assertNotIn(seed.customer_id, scaled_lookalikes(seed, customers, scaler))

    def test_fitting_on_no_customers_is_rejected(self):
        with self.assertRaises(ValueError):
            fit_standardiser([])


if __name__ == "__main__":
    unittest.main()
