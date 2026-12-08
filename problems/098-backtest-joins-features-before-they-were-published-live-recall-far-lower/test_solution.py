import unittest
from datetime import datetime, timedelta

from solution import (FeatureRow, Transaction, available_feature_value,
                      build_feature_rows, evaluate, naive_feature_value)

START = datetime(2026, 11, 1)
MERCHANTS = 20
DAYS = 30
HOURS_BETWEEN_PAYMENTS = 2
# Each merchant is compromised 3 days in every 10, on a staggered schedule.
CYCLE_DAYS = 10
COMPROMISED_DAYS = 3


def is_compromised(merchant_index: int, day: int) -> bool:
    return (merchant_index * 7 + day) % CYCLE_DAYS < COMPROMISED_DAYS


def build_transactions() -> list[Transaction]:
    """One payment every 2 hours per merchant; half are fraud while compromised."""
    transactions = []
    for merchant_index in range(MERCHANTS):
        merchant = f"m{merchant_index:02d}"
        for day in range(DAYS):
            for hour in range(0, 24, HOURS_BETWEEN_PAYMENTS):
                fraud = is_compromised(merchant_index, day) and hour % 4 == 0
                timestamp = START + timedelta(days=day, hours=hour)
                transactions.append(Transaction(merchant, timestamp, fraud))
    return transactions


def row(day: int, published_hours_after_midnight: int | None, reports: int) -> FeatureRow:
    """A feature row for merchant m00 on START + day."""
    feature_date = START + timedelta(days=day)
    published = None
    if published_hours_after_midnight is not None:
        published = feature_date + timedelta(hours=published_hours_after_midnight)
    return FeatureRow("m00", feature_date, published, reports)


class ReproduceProblem(unittest.TestCase):
    def test_naive_join_reads_a_row_not_yet_published(self):
        rows = [row(0, 30, 0), row(1, 30, 5)]
        afternoon_of_day_1 = START + timedelta(days=1, hours=14)
        self.assertEqual(naive_feature_value(rows, "m00", afternoon_of_day_1), 5)

    def test_naive_backtest_reports_perfect_recall(self):
        transactions = build_transactions()
        metrics = evaluate(transactions, build_feature_rows(transactions), False)
        self.assertEqual(metrics.recall, 1.0)

    def test_naive_backtest_overstates_live_recall(self):
        transactions = build_transactions()
        rows = build_feature_rows(transactions)
        offline = evaluate(transactions, rows, use_published_time=False)
        live = evaluate(transactions, rows, use_published_time=True)
        self.assertGreater(offline.recall - live.recall, 0.4)
        self.assertGreater(offline.precision, live.precision)


class FixJoinOnPublishedTime(unittest.TestCase):
    def test_afternoon_payment_sees_previous_day_only(self):
        rows = [row(0, 30, 0), row(1, 30, 5)]
        afternoon_of_day_1 = START + timedelta(days=1, hours=14)
        self.assertEqual(available_feature_value(rows, "m00", afternoon_of_day_1), 0)

    def test_payment_before_six_sees_the_day_before_yesterday(self):
        rows = [row(0, 30, 7), row(1, 30, 5)]
        early_day_2 = START + timedelta(days=2, hours=4)
        self.assertEqual(available_feature_value(rows, "m00", early_day_2), 7)

    def test_row_is_readable_exactly_at_its_publish_time(self):
        rows = [row(0, 30, 7)]
        self.assertEqual(available_feature_value(rows, "m00", START + timedelta(hours=30)), 7)

    def test_late_publication_is_reproduced(self):
        rows = [row(0, 30, 2), row(1, 70, 9)]  # day 1's job landed 16 h late
        day_2_noon = START + timedelta(days=2, hours=12)
        self.assertEqual(available_feature_value(rows, "m00", day_2_noon), 2)

    def test_never_published_row_is_ignored(self):
        rows = [row(0, 30, 2), row(1, None, 9)]
        self.assertEqual(available_feature_value(rows, "m00", START + timedelta(days=5)), 2)

    def test_no_published_row_yet_gives_none(self):
        self.assertIsNone(available_feature_value([row(0, 30, 2)], "m00", START))

    def test_backtest_numbers_match_the_simulated_live_run(self):
        transactions = build_transactions()
        metrics = evaluate(transactions, build_feature_rows(transactions), True)
        self.assertAlmostEqual(metrics.recall, 0.533, places=3)
        self.assertAlmostEqual(metrics.precision, 0.278, places=3)


if __name__ == "__main__":
    unittest.main()
