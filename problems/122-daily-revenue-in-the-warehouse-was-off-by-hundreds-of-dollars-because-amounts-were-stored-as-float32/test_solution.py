import random
import unittest
from decimal import Decimal

from solution import (
    ReconciliationError,
    cents_to_dollars,
    daily_total_cents,
    naive_daily_total,
    naive_store,
    publish_daily_revenue,
    reconcile,
    row_level_errors,
    store_cents,
    to_float32,
)

ORDER_COUNT = 200_000
MIN_ORDER_CENTS = 100  # $1.00
MAX_ORDER_CENTS = 50_000  # $500.00
SEED = 122


def make_day_of_orders() -> list[int]:
    """One busy day of order amounts in cents, seeded so totals are reproducible."""
    rng = random.Random(SEED)
    return [rng.randint(MIN_ORDER_CENTS, MAX_ORDER_CENTS) for _ in range(ORDER_COUNT)]


ORDERS = make_day_of_orders()
SOURCE_TOTAL_CENTS = sum(ORDERS)

# Large B2B invoices: $131,072.37, $250,000.01 and $999,999.99.
LARGE_INVOICES = [13_107_237, 25_000_001, 99_999_999]


class ReproduceProblem(unittest.TestCase):
    def test_source_total_for_the_day(self):
        self.assertEqual(cents_to_dollars(SOURCE_TOTAL_CENTS), Decimal("50144935.65"))

    def test_float32_daily_total_is_off_by_hundreds_of_dollars(self):
        warehouse_total = naive_daily_total(naive_store(ORDERS))
        self.assertEqual(warehouse_total, 50145724.0)
        self.assertAlmostEqual(warehouse_total - SOURCE_TOTAL_CENTS / 100, 788.35, places=2)

    def test_large_invoices_lose_cents_when_stored(self):
        column = naive_store(LARGE_INVOICES)
        self.assertEqual(row_level_errors(LARGE_INVOICES, column), 3)
        self.assertEqual(column[2], 1_000_000.0)

    def test_small_amounts_survive_storage_so_row_checks_pass(self):
        # Every single row still rounds back to its cents; only the total is wrong.
        self.assertEqual(row_level_errors(ORDERS, naive_store(ORDERS)), 0)

    def test_naive_total_fails_reconciliation(self):
        naive_cents = round(naive_daily_total(naive_store(ORDERS)) * 100)
        with self.assertRaises(ReconciliationError):
            reconcile(naive_cents, SOURCE_TOTAL_CENTS)


class FixIntegerCents(unittest.TestCase):
    def test_daily_total_matches_source_exactly(self):
        self.assertEqual(daily_total_cents(store_cents(ORDERS)), SOURCE_TOTAL_CENTS)

    def test_large_invoices_are_stored_exactly(self):
        self.assertEqual(list(store_cents(LARGE_INVOICES)), LARGE_INVOICES)

    def test_publish_returns_exact_dollars(self):
        revenue = publish_daily_revenue(ORDERS, SOURCE_TOTAL_CENTS)
        self.assertEqual(revenue, Decimal("50144935.65"))

    def test_one_missing_cent_is_caught(self):
        with self.assertRaises(ReconciliationError):
            publish_daily_revenue(ORDERS, SOURCE_TOTAL_CENTS + 1)

    def test_lost_row_is_caught(self):
        with self.assertRaises(ReconciliationError):
            publish_daily_revenue(ORDERS[:-1], SOURCE_TOTAL_CENTS)


class EdgeCases(unittest.TestCase):
    def test_empty_day_totals_zero(self):
        self.assertEqual(publish_daily_revenue([], 0), Decimal("0"))

    def test_refunds_as_negative_cents_are_summed(self):
        self.assertEqual(publish_daily_revenue([1000, -250], 750), Decimal("7.50"))

    def test_float32_cannot_represent_ten_cents_exactly(self):
        self.assertNotEqual(to_float32(0.1), 0.1)

    def test_int64_column_holds_amounts_beyond_float32_precision(self):
        huge = [2**40 + 1]
        self.assertEqual(daily_total_cents(store_cents(huge)), 2**40 + 1)


if __name__ == "__main__":
    unittest.main()
