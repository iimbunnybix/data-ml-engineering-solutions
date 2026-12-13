import unittest
from datetime import date

from solution import (BASE_UNITS, CHRISTMAS_EVE_UNITS, calendar_season_key, forecast_year,
                      naive_season_key, peak_day, total_absolute_error)

NON_LEAP_HISTORY = [2021, 2022, 2023]
HISTORY_WITH_LEAP_YEAR = [2022, 2023, 2024]
CHRISTMAS_EVE_2024 = date(2024, 12, 24)


class ReproduceProblem(unittest.TestCase):
    def test_leap_year_forecast_puts_the_christmas_peak_on_the_23rd(self):
        forecasts = forecast_year(2024, NON_LEAP_HISTORY, naive_season_key)
        self.assertEqual(peak_day(forecasts), date(2024, 12, 23))

    def test_christmas_eve_is_forecast_as_a_closed_day(self):
        forecasts = forecast_year(2024, NON_LEAP_HISTORY, naive_season_key)
        self.assertEqual(forecasts[CHRISTMAS_EVE_2024], 0.0)

    def test_leap_year_forecast_is_off_by_1700_units(self):
        forecasts = forecast_year(2024, NON_LEAP_HISTORY, naive_season_key)
        self.assertEqual(total_absolute_error(forecasts), 1700.0)

    def test_leap_year_in_history_blurs_the_next_years_peak(self):
        forecasts = forecast_year(2025, HISTORY_WITH_LEAP_YEAR, naive_season_key)
        self.assertAlmostEqual(forecasts[date(2025, 12, 24)], 433.333, places=3)

    def test_same_date_has_a_different_day_of_year_in_a_leap_year(self):
        self.assertNotEqual(naive_season_key(date(2023, 12, 24)), naive_season_key(CHRISTMAS_EVE_2024))


class FixCalendarDateKey(unittest.TestCase):
    def test_christmas_eve_peak_is_forecast_on_the_24th(self):
        forecasts = forecast_year(2024, NON_LEAP_HISTORY, calendar_season_key)
        self.assertEqual(peak_day(forecasts), CHRISTMAS_EVE_2024)
        self.assertEqual(forecasts[CHRISTMAS_EVE_2024], CHRISTMAS_EVE_UNITS)

    def test_leap_year_forecast_has_no_error(self):
        forecasts = forecast_year(2024, NON_LEAP_HISTORY, calendar_season_key)
        self.assertEqual(total_absolute_error(forecasts), 0.0)

    def test_history_containing_a_leap_year_still_lines_up(self):
        forecasts = forecast_year(2025, HISTORY_WITH_LEAP_YEAR, calendar_season_key)
        self.assertEqual(total_absolute_error(forecasts), 0.0)

    def test_leap_day_uses_february_28_history(self):
        self.assertEqual(calendar_season_key(date(2024, 2, 29)), (2, 28))

    def test_leap_day_gets_a_forecast(self):
        forecasts = forecast_year(2024, NON_LEAP_HISTORY, calendar_season_key)
        self.assertEqual(forecasts[date(2024, 2, 29)], BASE_UNITS)

    def test_non_leap_years_give_the_same_result_with_either_key(self):
        naive = forecast_year(2025, NON_LEAP_HISTORY, naive_season_key)
        fixed = forecast_year(2025, NON_LEAP_HISTORY, calendar_season_key)
        self.assertEqual(naive, fixed)


if __name__ == "__main__":
    unittest.main()
