import random
import unittest

from solution import (BIN_COUNT, assign_bin, bin_counts, largest_bin_share,
                      naive_equal_width_edges, quantile, quantile_edges)

CUSTOMER_COUNT = 10_000
WHOLESALE_SPEND = 200_000.0
SEED = 7


def monthly_spend_with_one_wholesaler() -> list[float]:
    """Typical retail spend around 500, plus one wholesale account."""
    generator = random.Random(SEED)
    spends = [round(generator.lognormvariate(6.0, 0.6), 2) for _ in range(CUSTOMER_COUNT - 1)]
    spends.append(WHOLESALE_SPEND)
    return spends


class ReproduceProblem(unittest.TestCase):
    def test_nearly_every_customer_lands_in_the_first_bin(self):
        spends = monthly_spend_with_one_wholesaler()
        edges = naive_equal_width_edges(spends)
        self.assertGreater(largest_bin_share(spends, edges), 0.99)

    def test_most_bins_are_empty(self):
        spends = monthly_spend_with_one_wholesaler()
        counts = bin_counts(spends, naive_equal_width_edges(spends))
        self.assertGreaterEqual(counts.count(0), BIN_COUNT - 3)

    def test_without_the_outlier_equal_width_was_usable(self):
        spends = monthly_spend_with_one_wholesaler()[:-1]
        self.assertLess(largest_bin_share(spends, naive_equal_width_edges(spends)), 0.5)


class FixQuantileBins(unittest.TestCase):
    def test_each_bin_holds_about_a_tenth_of_customers(self):
        spends = monthly_spend_with_one_wholesaler()
        counts = bin_counts(spends, quantile_edges(spends))
        self.assertEqual(len(counts), BIN_COUNT)
        for count in counts:
            self.assertAlmostEqual(count / CUSTOMER_COUNT, 0.1, delta=0.01)

    def test_outlier_does_not_move_the_edges_much(self):
        spends = monthly_spend_with_one_wholesaler()
        with_outlier = quantile_edges(spends)
        without_outlier = quantile_edges(spends[:-1])
        for edge_with, edge_without in zip(with_outlier, without_outlier):
            self.assertAlmostEqual(edge_with, edge_without, delta=1.0)

    def test_repeated_values_do_not_create_empty_bins(self):
        spends = [0.0] * 600 + [float(amount) for amount in range(1, 401)]
        edges = quantile_edges(spends)
        self.assertNotIn(0, bin_counts(spends, edges))

    def test_values_outside_training_range_go_to_end_bins(self):
        edges = quantile_edges([float(amount) for amount in range(100)])
        self.assertEqual(assign_bin(-5.0, edges), 0)
        self.assertEqual(assign_bin(10_000.0, edges), len(edges))

    def test_value_equal_to_an_edge_goes_to_the_upper_bin(self):
        edges = [10.0, 20.0]
        self.assertEqual(assign_bin(10.0, edges), 1)

    def test_quantile_interpolates_between_values(self):
        self.assertEqual(quantile([0.0, 10.0], 0.25), 2.5)

    def test_empty_column_is_rejected(self):
        with self.assertRaises(ValueError):
            quantile_edges([])


if __name__ == "__main__":
    unittest.main()
