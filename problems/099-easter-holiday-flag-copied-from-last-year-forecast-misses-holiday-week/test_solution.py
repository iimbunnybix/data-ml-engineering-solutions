import unittest
from datetime import date, timedelta

from solution import (easter_sunday, easter_weekend, holiday_dates,
                      naive_holiday_dates, stock_error)


def days_of(year: int, first_month: int, last_month: int) -> list[date]:
    """Every date from the 1st of first_month to the end of last_month."""
    current = date(year, first_month, 1)
    end = date(year, last_month + 1, 1)
    days = []
    while current < end:
        days.append(current)
        current += timedelta(days=1)
    return days


SPRING_2026 = days_of(2026, 3, 4)
REAL_2026 = holiday_dates(2026)


class ReproduceProblem(unittest.TestCase):
    def test_copied_calendar_flags_last_years_easter_in_2026(self):
        flagged = naive_holiday_dates(2026)
        self.assertIn(date(2026, 4, 20), flagged)
        self.assertNotIn(date(2026, 4, 5), flagged)

    def test_copied_calendar_leaves_real_easter_week_under_stocked(self):
        short, over = stock_error(SPRING_2026, naive_holiday_dates(2026), REAL_2026)
        self.assertEqual(short, 3_200)
        self.assertEqual(over, 3_200)

    def test_copied_calendar_is_only_right_in_the_year_it_was_copied_from(self):
        self.assertEqual(naive_holiday_dates(2025), holiday_dates(2025))


class FixComputeMovingHolidaysPerYear(unittest.TestCase):
    def test_easter_matches_known_dates(self):
        known = {
            2024: date(2024, 3, 31),
            2025: date(2025, 4, 20),
            2026: date(2026, 4, 5),
            2027: date(2027, 3, 28),
            2038: date(2038, 4, 25),   # latest possible date
            2285: date(2285, 3, 22),   # earliest possible date
        }
        for year, expected in known.items():
            self.assertEqual(easter_sunday(year), expected, year)

    def test_easter_is_always_a_sunday_between_22_march_and_25_april(self):
        for year in range(1900, 2200):
            sunday = easter_sunday(year)
            self.assertEqual(sunday.weekday(), 6, year)
            self.assertGreaterEqual(sunday, date(year, 3, 22))
            self.assertLessEqual(sunday, date(year, 4, 25))

    def test_easter_weekend_runs_good_friday_to_easter_monday(self):
        self.assertEqual(easter_weekend(2026),
                         {date(2026, 4, 3), date(2026, 4, 4),
                          date(2026, 4, 5), date(2026, 4, 6)})

    def test_fixed_holidays_are_kept(self):
        self.assertIn(date(2026, 12, 25), holiday_dates(2026))
        self.assertIn(date(2026, 1, 1), holiday_dates(2026))

    def test_per_year_calendar_has_no_stock_error(self):
        self.assertEqual(stock_error(SPRING_2026, holiday_dates(2026), REAL_2026), (0, 0))

    def test_easter_weekend_crossing_into_april_is_handled(self):
        # 2024: Good Friday 29 March, Easter Monday 1 April.
        weekend = easter_weekend(2024)
        self.assertIn(date(2024, 3, 29), weekend)
        self.assertIn(date(2024, 4, 1), weekend)


if __name__ == "__main__":
    unittest.main()
