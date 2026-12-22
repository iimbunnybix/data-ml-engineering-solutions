import unittest

from solution import (
    MIN_BASELINE_UNITS,
    WeeklySales,
    build_movers_report,
    naive_top_movers,
    percent_change,
)

TOP_THREE = 3


def winter_week() -> list[WeeklySales]:
    return [
        WeeklySales("heater", 4000, 9000),     # +125%
        WeeklySales("blanket", 2000, 3000),    # +50%
        WeeklySales("fan", 3000, 1500),        # -50%
        WeeklySales("keychain", 1, 9),         # +800% on one unit
        WeeklySales("sticker", 2, 10),         # +400% on two units
        WeeklySales("new-mug", 0, 40),         # launched this week
        WeeklySales("scarf", 120, 300),        # +150%, the real spike
        WeeklySales("retired-lamp", 0, 0),     # no sales either week
    ]


def risers_of(sales: list[WeeklySales]) -> list[str]:
    return [mover.product for mover in build_movers_report(sales, TOP_THREE).risers]


class ReproduceProblem(unittest.TestCase):
    def test_top_three_are_a_new_product_and_two_tiny_sellers(self):
        self.assertEqual(naive_top_movers(winter_week(), TOP_THREE),
                         ["new-mug", "retired-lamp", "keychain"])

    def test_real_spike_is_not_in_the_top_three(self):
        self.assertNotIn("scarf", naive_top_movers(winter_week(), TOP_THREE))


class FixRanking(unittest.TestCase):
    def test_top_three_are_the_real_risers(self):
        self.assertEqual(risers_of(winter_week()), ["scarf", "heater", "blanket"])

    def test_percent_change_is_reported(self):
        top = build_movers_report(winter_week(), TOP_THREE).risers[0]
        self.assertEqual(top.percent_change, 150.0)

    def test_falling_products_are_not_risers(self):
        self.assertNotIn("fan", risers_of(winter_week()))

    def test_equal_percent_ties_go_to_the_larger_gain(self):
        sales = [WeeklySales("small", 100, 200), WeeklySales("big", 1000, 2000)]
        self.assertEqual(risers_of(sales), ["big", "small"])

    def test_baseline_at_the_threshold_is_ranked(self):
        sales = [WeeklySales("edge", MIN_BASELINE_UNITS, MIN_BASELINE_UNITS * 2)]
        self.assertEqual(risers_of(sales), ["edge"])


class FixSeparateLists(unittest.TestCase):
    def test_new_products_are_listed_separately(self):
        report = build_movers_report(winter_week(), TOP_THREE)
        self.assertEqual([row.product for row in report.new_products], ["new-mug"])

    def test_tiny_baselines_are_listed_as_too_small(self):
        report = build_movers_report(winter_week(), TOP_THREE)
        self.assertEqual([row.product for row in report.too_small_to_rank],
                         ["keychain", "sticker"])

    def test_product_with_no_sales_appears_nowhere(self):
        report = build_movers_report(winter_week(), TOP_THREE)
        all_listed = ([mover.product for mover in report.risers]
                      + [row.product for row in report.new_products]
                      + [row.product for row in report.too_small_to_rank])
        self.assertNotIn("retired-lamp", all_listed)

    def test_empty_week_gives_an_empty_report(self):
        report = build_movers_report([], TOP_THREE)
        self.assertEqual((report.risers, report.new_products, report.too_small_to_rank),
                         ([], [], []))


class FixRejectsBadInput(unittest.TestCase):
    def test_zero_baseline_has_no_percent_change(self):
        with self.assertRaises(ValueError):
            percent_change(0, 10)

    def test_negative_units_are_rejected(self):
        with self.assertRaises(ValueError):
            build_movers_report([WeeklySales("refunds", -5, 10)], TOP_THREE)


if __name__ == "__main__":
    unittest.main()
