import unittest
from datetime import date, timedelta

from solution import (NotEnoughHistory, daily_series, days_between, forecast, naive_daily_series,
                      naive_forecast)

START = date(2026, 11, 2)            # a Monday
END = date(2026, 11, 29)             # four full weeks
TARGET_MONDAY = date(2026, 11, 30)
OUTAGE_MONDAY = date(2026, 11, 16)
MONDAY_SALES = 400.0
OTHER_DAY_SALES = 250.0


def sales_export(missing_days: set[date] = frozenset()) -> list[tuple[date, float]]:
    """Two rows per day (morning and afternoon tills); outage days have no rows."""
    rows = []
    for day in days_between(START, END):
        if day in missing_days:
            continue
        daily_total = MONDAY_SALES if day.weekday() == 0 else OTHER_DAY_SALES
        rows.append((day, daily_total / 2))
        rows.append((day, daily_total / 2))
    return rows


def completed_loads(except_days: set[date] = frozenset()) -> set[date]:
    return {day for day in days_between(START, END) if day not in except_days}


class ReproduceProblem(unittest.TestCase):
    def test_outage_day_becomes_zero_sales(self):
        series = naive_daily_series(sales_export({OUTAGE_MONDAY}), START, END)
        self.assertEqual(series[OUTAGE_MONDAY], 0.0)

    def test_monday_forecast_is_25_percent_low(self):
        series = naive_daily_series(sales_export({OUTAGE_MONDAY}), START, END)
        self.assertEqual(naive_forecast(series, TARGET_MONDAY), 300.0)

    def test_without_the_outage_the_forecast_is_right(self):
        series = naive_daily_series(sales_export(), START, END)
        self.assertEqual(naive_forecast(series, TARGET_MONDAY), MONDAY_SALES)


class FixMissingIsNotZero(unittest.TestCase):
    def test_outage_day_is_unknown_not_zero(self):
        outage = {OUTAGE_MONDAY}
        series = daily_series(sales_export(outage), completed_loads(outage), START, END)
        self.assertIsNone(series[OUTAGE_MONDAY])

    def test_forecast_ignores_the_unknown_day(self):
        outage = {OUTAGE_MONDAY}
        series = daily_series(sales_export(outage), completed_loads(outage), START, END)
        self.assertEqual(forecast(series, TARGET_MONDAY), MONDAY_SALES)

    def test_half_loaded_day_is_unknown_even_with_some_rows(self):
        rows = sales_export()
        rows.remove((OUTAGE_MONDAY, MONDAY_SALES / 2))      # the load died halfway
        series = daily_series(rows, completed_loads({OUTAGE_MONDAY}), START, END)
        self.assertIsNone(series[OUTAGE_MONDAY])
        self.assertEqual(forecast(series, TARGET_MONDAY), MONDAY_SALES)

    def test_real_closed_day_still_counts_as_zero(self):
        # The shop was closed: the load finished and simply had no sales.
        closed = {OUTAGE_MONDAY}
        series = daily_series(sales_export(closed), completed_loads(), START, END)
        self.assertEqual(series[OUTAGE_MONDAY], 0.0)
        self.assertEqual(forecast(series, TARGET_MONDAY), 300.0)

    def test_too_many_unknown_weeks_refuses_to_forecast(self):
        mondays = {START, START + timedelta(days=7), OUTAGE_MONDAY}
        series = daily_series(sales_export(mondays), completed_loads(mondays), START, END)
        with self.assertRaises(NotEnoughHistory):
            forecast(series, TARGET_MONDAY)

    def test_rows_outside_the_range_are_ignored(self):
        rows = sales_export() + [(END + timedelta(days=1), 999.0)]
        series = daily_series(rows, completed_loads(), START, END)
        self.assertNotIn(END + timedelta(days=1), series)


if __name__ == "__main__":
    unittest.main()
