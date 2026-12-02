import random
import unittest

from solution import (DailyReport, Item, Order, ReconciliationError, daily_report,
                      flatten_keep_empty, naive_daily_report, naive_flatten, reconcile)

DELIVERY_FEE_CENTS = 499
STOCK_OUT_SHARE = 0.03


def make_day_of_orders(count: int = 10_000, seed: int = 7) -> list[Order]:
    """Synthetic orders; about 3% had every item removed by stock-outs."""
    rng = random.Random(seed)
    orders = []
    for index in range(count):
        items = []
        if rng.random() >= STOCK_OUT_SHARE:
            for _ in range(rng.randint(1, 6)):
                items.append(Item(f"SKU{rng.randint(1, 500)}", rng.randint(1, 3),
                                  rng.randint(99, 1999)))
        orders.append(Order(f"O{index:05d}", DELIVERY_FEE_CENTS, items))
    return orders


def two_item_order(order_id: str = "A") -> Order:
    return Order(order_id, DELIVERY_FEE_CENTS, [Item("milk", 2, 150), Item("bread", 1, 300)])


def empty_order(order_id: str = "B") -> Order:
    return Order(order_id, DELIVERY_FEE_CENTS, [])


class ReproduceProblem(unittest.TestCase):
    def test_empty_order_produces_no_rows(self):
        self.assertEqual(naive_flatten([empty_order()]), [])

    def test_naive_report_loses_every_stock_out_order(self):
        report = naive_daily_report(make_day_of_orders())
        self.assertEqual(report.order_count, 9_699)
        self.assertEqual(report.delivery_fee_cents, 4_839_801)

    def test_naive_report_shows_zero_fully_cancelled_orders(self):
        self.assertEqual(naive_daily_report(make_day_of_orders()).empty_order_count, 0)


class FixOuterFlattenAndReconcile(unittest.TestCase):
    def test_empty_order_keeps_one_placeholder_row(self):
        lines = flatten_keep_empty([empty_order()])
        self.assertEqual(len(lines), 1)
        self.assertIsNone(lines[0].sku)
        self.assertEqual(lines[0].delivery_fee_cents, DELIVERY_FEE_CENTS)

    def test_fixed_report_counts_every_order_and_fee(self):
        report = daily_report(make_day_of_orders())
        self.assertEqual(report.order_count, 10_000)
        self.assertEqual(report.delivery_fee_cents, 4_990_000)
        self.assertEqual(report.empty_order_count, 301)

    def test_item_revenue_is_unchanged_by_placeholders(self):
        orders = make_day_of_orders()
        self.assertEqual(daily_report(orders).item_revenue_cents,
                         naive_daily_report(orders).item_revenue_cents)

    def test_delivery_fee_counted_once_for_multi_item_order(self):
        report = daily_report([two_item_order()])
        self.assertEqual(report, DailyReport(1, 600, DELIVERY_FEE_CENTS, 0))

    def test_mixed_orders_report(self):
        report = daily_report([two_item_order("A"), empty_order("B")])
        self.assertEqual(report, DailyReport(2, 600, 2 * DELIVERY_FEE_CENTS, 1))

    def test_no_orders_gives_zero_report(self):
        self.assertEqual(daily_report([]), DailyReport(0, 0, 0, 0))


class Reconciliation(unittest.TestCase):
    def test_reconcile_rejects_naive_flatten_output(self):
        orders = [two_item_order("A"), empty_order("B")]
        with self.assertRaises(ReconciliationError):
            reconcile(orders, naive_flatten(orders))

    def test_reconcile_accepts_outer_flatten_output(self):
        orders = [two_item_order("A"), empty_order("B")]
        reconcile(orders, flatten_keep_empty(orders))


if __name__ == "__main__":
    unittest.main()
