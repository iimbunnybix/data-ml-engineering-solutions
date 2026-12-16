import unittest
from datetime import date, timedelta

from solution import (
    BalanceSnapshot,
    average_daily_balance,
    closing_balance,
    latest_balances,
    naive_month_total,
)

FIRST_DAY = date(2026, 11, 1)
LAST_DAY = date(2026, 11, 30)
DAYS_IN_MONTH = 30


def daily_snapshots(account_id: str, balance: int, first_day: date = FIRST_DAY,
                    last_day: date = LAST_DAY) -> list[BalanceSnapshot]:
    """One row per day with an unchanged balance."""
    rows = []
    day = first_day
    while day <= last_day:
        rows.append(BalanceSnapshot(account_id, day, balance))
        day += timedelta(days=1)
    return rows


def hundred_steady_accounts() -> list[BalanceSnapshot]:
    """100 accounts that each hold 5,000 rupees all month: 500,000 in total."""
    rows = []
    for number in range(100):
        rows.extend(daily_snapshots(f"account-{number}", 5_000))
    return rows


class ReproduceProblem(unittest.TestCase):
    def test_month_tile_shows_thirty_times_the_money(self):
        total = naive_month_total(hundred_steady_accounts(), FIRST_DAY, LAST_DAY)
        self.assertEqual(total, 15_000_000)

    def test_the_daily_view_is_correct_so_nobody_suspects_the_sum(self):
        total = naive_month_total(hundred_steady_accounts(), LAST_DAY, LAST_DAY)
        self.assertEqual(total, 500_000)

    def test_steady_money_seems_to_grow_in_a_longer_month(self):
        october = daily_snapshots("a", 5_000, date(2026, 10, 1), date(2026, 10, 31))
        november = daily_snapshots("a", 5_000)
        self.assertGreater(naive_month_total(october, date(2026, 10, 1), date(2026, 10, 31)),
                           naive_month_total(november, FIRST_DAY, LAST_DAY))


class FixClosingBalance(unittest.TestCase):
    def test_closing_balance_is_the_money_really_held(self):
        self.assertEqual(closing_balance(hundred_steady_accounts(), LAST_DAY), 500_000)

    def test_missing_last_snapshot_uses_the_previous_day(self):
        rows = daily_snapshots("a", 5_000, last_day=date(2026, 11, 29))
        self.assertEqual(closing_balance(rows, LAST_DAY), 5_000)

    def test_account_emptied_during_the_month_counts_as_zero(self):
        rows = daily_snapshots("a", 5_000, last_day=date(2026, 11, 10))
        rows.append(BalanceSnapshot("a", date(2026, 11, 11), 0))
        self.assertEqual(closing_balance(rows, LAST_DAY), 0)

    def test_snapshots_after_the_period_are_ignored(self):
        rows = [BalanceSnapshot("a", LAST_DAY, 100), BalanceSnapshot("a", date(2026, 12, 1), 999)]
        self.assertEqual(latest_balances(rows, LAST_DAY), {"a": 100})

    def test_row_order_does_not_matter(self):
        rows = [BalanceSnapshot("a", date(2026, 11, 2), 200),
                BalanceSnapshot("a", date(2026, 11, 1), 100)]
        self.assertEqual(closing_balance(rows, LAST_DAY), 200)

    def test_no_snapshots_means_zero(self):
        self.assertEqual(closing_balance([], LAST_DAY), 0)


class FixAverageDailyBalance(unittest.TestCase):
    def test_steady_balance_has_the_same_average(self):
        average = average_daily_balance(daily_snapshots("a", 5_000), FIRST_DAY, LAST_DAY)
        self.assertEqual(average, 5_000)

    def test_account_opened_halfway_counts_for_half_the_month(self):
        rows = daily_snapshots("a", 5_000, first_day=date(2026, 11, 16))
        self.assertEqual(average_daily_balance(rows, FIRST_DAY, LAST_DAY), 2_500)

    def test_one_missing_day_does_not_lower_the_average(self):
        rows = daily_snapshots("a", 5_000)
        del rows[DAYS_IN_MONTH // 2]
        self.assertEqual(average_daily_balance(rows, FIRST_DAY, LAST_DAY), 5_000)

    def test_backwards_period_is_rejected(self):
        with self.assertRaises(ValueError):
            average_daily_balance([], LAST_DAY, FIRST_DAY)


if __name__ == "__main__":
    unittest.main()
