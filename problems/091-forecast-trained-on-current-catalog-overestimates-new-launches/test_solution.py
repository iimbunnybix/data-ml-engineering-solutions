import random
import unittest
from datetime import date, timedelta

from solution import (CatalogEntry, JoinLossReport, LossyJoinError, WeeklySale,
                      build_training_set, check_join_loss, current_catalog,
                      launch_demand_estimate, naive_build_training_set, week_starts)

FIRST_WEEK = date(2024, 11, 4)        # a Monday, two years of history
TODAY = date(2026, 11, 2)
PRODUCTS_LAUNCHED_PER_WEEK = 3
LAUNCH_WINDOW_WEEKS = 80              # products launched in the first 80 weeks
DELIST_BELOW_UNITS = 40               # weak launches are pulled after their review
DELIST_AFTER_WEEKS = 10


def weekly_units(base_demand: float, rng: random.Random) -> int:
    """Noisy weekly sales around a product's underlying demand."""
    return max(0, round(base_demand * rng.uniform(0.7, 1.3)))


def make_world(seed: int = 91) -> tuple[list[CatalogEntry], list[WeeklySale]]:
    """Catalog history and sales; products with weak launches get delisted."""
    rng = random.Random(seed)
    all_weeks = week_starts(FIRST_WEEK, TODAY - timedelta(days=7))
    history: list[CatalogEntry] = []
    sales: list[WeeklySale] = []
    for launch_index in range(LAUNCH_WINDOW_WEEKS):
        launch = all_weeks[launch_index]
        for slot in range(PRODUCTS_LAUNCHED_PER_WEEK):
            product_id = f"sku-{launch_index:03d}-{slot}"
            base_demand = rng.lognormvariate(3.8, 0.6)
            delisted = base_demand < DELIST_BELOW_UNITS
            listed_to = launch + timedelta(weeks=DELIST_AFTER_WEEKS) if delisted else None
            entry = CatalogEntry(product_id, "kitchen", launch, listed_to)
            history.append(entry)
            for week in all_weeks:
                if week >= launch and (listed_to is None or week < listed_to):
                    sales.append(WeeklySale(product_id, week, weekly_units(base_demand, rng)))
    return history, sales


class ReproduceProblem(unittest.TestCase):
    def setUp(self):
        self.history, self.sales = make_world()

    def test_delisted_products_vanish_from_training_data(self):
        rows = naive_build_training_set(self.sales, self.history, TODAY)
        products_in_training = {row.product_id for row in rows}
        self.assertEqual((len(self.history), len(products_in_training)), (240, 137))

    def test_naive_launch_estimate_is_far_above_the_true_average(self):
        naive_rows = naive_build_training_set(self.sales, self.history, TODAY)
        fixed_rows, _ = build_training_set(self.sales, self.history)
        self.assertEqual(round(launch_demand_estimate(naive_rows), 1), 71.9)
        self.assertEqual(round(launch_demand_estimate(fixed_rows), 1), 52.8)

    def test_nothing_signals_that_rows_were_lost(self):
        rows = naive_build_training_set(self.sales, self.history, TODAY)
        self.assertGreater(len(rows), 0)
        self.assertLess(len(rows), len(self.sales))


class FixAsOfCatalogJoin(unittest.TestCase):
    def setUp(self):
        self.history, self.sales = make_world()

    def test_every_sale_is_kept_including_discontinued_products(self):
        rows, report = build_training_set(self.sales, self.history)
        self.assertEqual(len(rows), len(self.sales))
        self.assertEqual(report.dropped_rows, 0)
        self.assertEqual({row.product_id for row in rows},
                         {entry.product_id for entry in self.history})

    def test_clean_join_passes_the_loss_check(self):
        _, report = build_training_set(self.sales, self.history)
        check_join_loss(report)

    def test_joining_to_current_catalog_only_fails_the_loss_check(self):
        current_only = current_catalog(self.history, TODAY)
        _, report = build_training_set(self.sales, current_only)
        with self.assertRaises(LossyJoinError):
            check_join_loss(report)

    def test_weeks_since_launch_is_counted_from_listing_date(self):
        entry = CatalogEntry("sku-x", "garden", date(2026, 1, 5), None)
        sale = WeeklySale("sku-x", date(2026, 1, 26), 9)
        rows, _ = build_training_set([sale], [entry])
        self.assertEqual(rows[0].weeks_since_launch, 3)


class EdgeCases(unittest.TestCase):
    def test_sale_before_listing_date_is_reported_as_lost(self):
        entry = CatalogEntry("sku-x", "garden", date(2026, 1, 5), None)
        early_sale = WeeklySale("sku-x", date(2025, 12, 29), 5)
        rows, report = build_training_set([early_sale], [entry])
        self.assertEqual(rows, [])
        self.assertEqual((report.dropped_rows, report.dropped_units), (1, 5))

    def test_sale_in_the_delisting_week_is_lost_because_listed_to_is_exclusive(self):
        entry = CatalogEntry("sku-x", "garden", date(2026, 1, 5), date(2026, 2, 2))
        rows, _ = build_training_set([WeeklySale("sku-x", date(2026, 2, 2), 4)], [entry])
        self.assertEqual(rows, [])

    def test_unknown_product_is_reported_as_lost(self):
        _, report = build_training_set([WeeklySale("typo", date(2026, 1, 5), 7)], [])
        self.assertEqual(report.dropped_unit_share(), 1.0)

    def test_empty_sales_have_no_loss_and_zero_estimate(self):
        rows, report = build_training_set([], [])
        self.assertEqual(report.dropped_unit_share(), 0.0)
        self.assertEqual(launch_demand_estimate(rows), 0.0)

    def test_small_loss_under_the_limit_is_allowed(self):
        check_join_loss(JoinLossReport(sales_rows=1000, dropped_rows=1,
                                       sales_units=10_000, dropped_units=50))


if __name__ == "__main__":
    unittest.main()
