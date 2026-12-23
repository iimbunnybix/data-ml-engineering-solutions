import unittest
from datetime import date

from solution import (DAY_FIRST, MONTH_FIRST, AmbiguousDateOrder, detect_file_order,
                      naive_parse, parse_file_dates, sales_by_month)

# A UK store's April export: day/month/year.
UK_APRIL_DATES = ["03/04/2024", "11/04/2024", "18/04/2024", "25/04/2024"]
UK_APRIL_AMOUNTS = [100.0, 200.0, 300.0, 400.0]
US_DATES = ["04/03/2024", "04/18/2024"]


class ReproduceProblem(unittest.TestCase):
    def test_early_uk_date_is_read_as_the_wrong_month(self):
        self.assertEqual(naive_parse("03/04/2024"), date(2024, 3, 4))

    def test_late_uk_date_falls_back_correctly(self):
        self.assertEqual(naive_parse("25/04/2024"), date(2024, 4, 25))

    def test_april_sales_are_split_across_march_november_and_april(self):
        dates = [naive_parse(text) for text in UK_APRIL_DATES]
        totals = sales_by_month(dates, UK_APRIL_AMOUNTS)
        self.assertEqual(totals, {"2024-03": 100.0, "2024-11": 200.0, "2024-04": 700.0})


class FixDetectOrderPerFile(unittest.TestCase):
    def test_uk_file_is_detected_as_day_first(self):
        self.assertEqual(detect_file_order(UK_APRIL_DATES), DAY_FIRST)

    def test_us_file_is_detected_as_month_first(self):
        self.assertEqual(detect_file_order(US_DATES), MONTH_FIRST)

    def test_all_april_sales_land_in_april(self):
        totals = sales_by_month(parse_file_dates(UK_APRIL_DATES), UK_APRIL_AMOUNTS)
        self.assertEqual(totals, {"2024-04": 1000.0})

    def test_same_day_and_month_is_not_ambiguous_on_its_own(self):
        self.assertEqual(parse_file_dates(["05/05/2024", "20/05/2024"]),
                         [date(2024, 5, 5), date(2024, 5, 20)])


class FixRefusesToGuess(unittest.TestCase):
    def test_file_where_every_date_fits_both_orders_is_refused(self):
        with self.assertRaisesRegex(AmbiguousDateOrder, "both"):
            parse_file_dates(["03/04/2024", "11/04/2024"])

    def test_file_mixing_both_orders_is_refused(self):
        with self.assertRaisesRegex(AmbiguousDateOrder, "neither"):
            parse_file_dates(["25/04/2024", "04/18/2024"])

    def test_configured_store_order_resolves_an_ambiguous_file(self):
        self.assertEqual(parse_file_dates(["03/04/2024"], known_order=DAY_FIRST), [date(2024, 4, 3)])

    def test_malformed_date_raises(self):
        with self.assertRaises(ValueError):
            parse_file_dates(["2024-04-03"], known_order=DAY_FIRST)


if __name__ == "__main__":
    unittest.main()
