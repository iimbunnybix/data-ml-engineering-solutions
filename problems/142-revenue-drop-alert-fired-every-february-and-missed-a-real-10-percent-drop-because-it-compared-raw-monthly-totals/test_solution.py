import random
import unittest
from datetime import date, timedelta

from solution import (MonthTotal, average_daily_revenue, daily_rate_change, monthly_totals,
                      months_that_alert, naive_change, relative_change)

SEED = 142
START = date(2025, 1, 1)
END = date(2026, 12, 31)
WEEKDAY_REVENUE_CENTS = 1_000_000_00 // 100  # $10,000 a day Monday to Friday
WEEKEND_REVENUE_CENTS = 1_400_000_00 // 100  # $14,000 a day at weekends
NOISE = 0.02
INCIDENT_MONTH = (2026, 10)  # a broken payment method cuts daily revenue by 10%
INCIDENT_FACTOR = 0.90


def simulated_daily_revenue(with_incident: bool) -> dict[date, int]:
    """Two years of steady daily revenue with weekend peaks and 2% noise."""
    rng = random.Random(SEED)
    revenue = {}
    day = START
    while day <= END:
        base = WEEKEND_REVENUE_CENTS if day.weekday() >= 5 else WEEKDAY_REVENUE_CENTS
        cents = base * (1 + rng.uniform(-NOISE, NOISE))
        if with_incident and (day.year, day.month) == INCIDENT_MONTH:
            cents *= INCIDENT_FACTOR
        revenue[day] = round(cents)
        day += timedelta(days=1)
    return revenue


def flat_month(year: int, month: int, days: int, per_day: int = 100) -> MonthTotal:
    return MonthTotal(year, month, per_day * days, days)


class ReproduceProblem(unittest.TestCase):
    def test_february_looks_like_a_ten_percent_drop_with_no_change(self):
        change = naive_change(flat_month(2026, 1, 31), flat_month(2026, 2, 28))
        self.assertAlmostEqual(change, -3 / 31)

    def test_raw_totals_page_every_february_and_nothing_else(self):
        totals = monthly_totals(simulated_daily_revenue(with_incident=False))
        self.assertEqual(months_that_alert(totals, use_daily_rate=False), [(2025, 2), (2026, 2)])

    def test_raw_totals_miss_the_real_drop_in_a_31_day_month(self):
        totals = monthly_totals(simulated_daily_revenue(with_incident=True))
        self.assertNotIn(INCIDENT_MONTH, months_that_alert(totals, use_daily_rate=False))

    def test_month_to_date_total_always_looks_like_a_collapse(self):
        change = naive_change(flat_month(2026, 3, 31), flat_month(2026, 4, 10))
        self.assertLess(change, -0.6)


class FixCompareDailyRates(unittest.TestCase):
    def test_february_with_the_same_daily_revenue_shows_no_change(self):
        self.assertEqual(daily_rate_change(flat_month(2026, 1, 31), flat_month(2026, 2, 28)), 0)

    def test_steady_business_never_pages(self):
        totals = monthly_totals(simulated_daily_revenue(with_incident=False))
        self.assertEqual(months_that_alert(totals, use_daily_rate=True), [])

    def test_real_ten_percent_drop_pages(self):
        totals = monthly_totals(simulated_daily_revenue(with_incident=True))
        self.assertEqual(months_that_alert(totals, use_daily_rate=True), [INCIDENT_MONTH])

    def test_month_to_date_compares_fairly(self):
        self.assertEqual(daily_rate_change(flat_month(2026, 3, 31), flat_month(2026, 4, 10)), 0)

    def test_leap_year_february_has_29_days(self):
        self.assertEqual(MonthTotal(2028, 2, 0, 29).calendar_days, 29)
        self.assertTrue(MonthTotal(2028, 2, 0, 29).is_complete)

    def test_month_missing_days_is_marked_incomplete(self):
        daily = {date(2026, 4, 1): 100, date(2026, 4, 2): 100}
        self.assertFalse(monthly_totals(daily)[0].is_complete)

    def test_month_without_data_is_rejected(self):
        with self.assertRaises(ValueError):
            average_daily_revenue(MonthTotal(2026, 4, 0, 0))

    def test_change_against_zero_revenue_is_rejected(self):
        with self.assertRaises(ValueError):
            relative_change(0, 100)


if __name__ == "__main__":
    unittest.main()
