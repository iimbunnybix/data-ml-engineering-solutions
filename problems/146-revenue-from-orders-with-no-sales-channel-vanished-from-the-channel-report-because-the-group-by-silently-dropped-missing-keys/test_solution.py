import unittest
from decimal import Decimal

from solution import (MISSING_CHANNEL, Order, ReconciliationError, build_channel_report,
                      missing_share, naive_revenue_by_channel, reconcile, revenue_by_channel)


def week_after_release():
    """Web and store orders keep their channel; app orders lost it (None, NaN or "")."""
    orders = []
    for number in range(500):
        orders.append(Order(f"web-{number}", "web", Decimal("40.00")))
    for number in range(200):
        orders.append(Order(f"store-{number}", "store", Decimal("55.50")))
    lost_channel_values = [None, float("nan"), ""]
    for number in range(300):
        channel = lost_channel_values[number % 3]
        orders.append(Order(f"app-{number}", channel, Decimal("32.25")))
    return orders


class ReproduceProblem(unittest.TestCase):
    def test_orders_without_channel_vanish_from_the_report(self):
        report = naive_revenue_by_channel(week_after_release())
        self.assertEqual(set(report), {"web", "store"})

    def test_report_total_is_short_by_the_app_revenue(self):
        orders = week_after_release()
        reported = sum(naive_revenue_by_channel(orders).values())
        self.assertEqual(reported, Decimal("31100.00"))
        self.assertEqual(sum(order.revenue for order in orders) - reported, Decimal("9675.00"))

    def test_naive_report_fails_reconciliation(self):
        orders = week_after_release()
        with self.assertRaises(ReconciliationError):
            reconcile(orders, naive_revenue_by_channel(orders))


class FixMissingBucketAndReconcile(unittest.TestCase):
    def test_missing_channels_land_in_one_explicit_bucket(self):
        report = build_channel_report(week_after_release())
        self.assertEqual(report[MISSING_CHANNEL], Decimal("9675.00"))

    def test_report_total_matches_source_total(self):
        report = build_channel_report(week_after_release())
        self.assertEqual(sum(report.values()), Decimal("40775.00"))

    def test_missing_share_is_reported(self):
        report = build_channel_report(week_after_release())
        self.assertEqual(round(missing_share(report), 4), Decimal("0.2373"))

    def test_whitespace_only_channel_counts_as_missing(self):
        report = revenue_by_channel([Order("o1", "   ", Decimal("5"))])
        self.assertEqual(report, {MISSING_CHANNEL: Decimal("5")})

    def test_padded_channel_name_joins_its_channel(self):
        orders = [Order("o1", "web", Decimal("1")), Order("o2", " web ", Decimal("2"))]
        self.assertEqual(revenue_by_channel(orders), {"web": Decimal("3")})

    def test_reconcile_catches_duplicated_rows(self):
        orders = [Order("o1", "web", Decimal("10"))]
        with self.assertRaises(ReconciliationError):
            reconcile(orders, {"web": Decimal("20")})

    def test_empty_input_gives_empty_report(self):
        self.assertEqual(build_channel_report([]), {})
        self.assertEqual(missing_share({}), Decimal("0"))


if __name__ == "__main__":
    unittest.main()
