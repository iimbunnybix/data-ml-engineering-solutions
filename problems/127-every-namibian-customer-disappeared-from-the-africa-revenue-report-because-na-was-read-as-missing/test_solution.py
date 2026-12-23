import unittest

from solution import BadRowError, load_customers, naive_load, revenue_by_region

CUSTOMERS_CSV = """customer_id,country,lifetime_spend
c1,ZA,1200
c2,NA,800
c3,NA,450
c4,GB,300
c5,,NA
c6,KE,N/A
"""


class ReproduceProblem(unittest.TestCase):
    def test_namibia_code_is_read_as_missing(self):
        rows = naive_load(CUSTOMERS_CSV)
        self.assertIsNone(rows[1]["country"])

    def test_namibian_revenue_lands_in_unknown(self):
        totals = revenue_by_region(naive_load(CUSTOMERS_CSV))
        self.assertEqual(totals["Africa"], 1200.0)
        self.assertEqual(totals["unknown"], 1250.0)


class FixPerColumnMissingTokens(unittest.TestCase):
    def test_namibia_code_is_kept(self):
        rows = load_customers(CUSTOMERS_CSV)
        self.assertEqual([row["country"] for row in rows[1:3]], ["NA", "NA"])

    def test_namibian_revenue_counts_for_africa(self):
        totals = revenue_by_region(load_customers(CUSTOMERS_CSV))
        self.assertEqual(totals["Africa"], 2450.0)

    def test_empty_country_is_still_missing(self):
        rows = load_customers(CUSTOMERS_CSV)
        self.assertIsNone(rows[4]["country"])

    def test_numeric_column_still_treats_na_tokens_as_missing(self):
        rows = load_customers(CUSTOMERS_CSV)
        self.assertIsNone(rows[4]["lifetime_spend"])
        self.assertIsNone(rows[5]["lifetime_spend"])

    def test_customer_without_country_goes_to_unknown(self):
        totals = revenue_by_region(load_customers(CUSTOMERS_CSV))
        self.assertEqual(totals["unknown"], 0.0)

    def test_surrounding_spaces_are_ignored(self):
        rows = load_customers("customer_id,country,lifetime_spend\nc1, NA ,10\n")
        self.assertEqual(rows[0]["country"], "NA")


class FixValidatesCountryCodes(unittest.TestCase):
    def test_typo_in_country_code_is_rejected(self):
        with self.assertRaisesRegex(BadRowError, "line 2"):
            load_customers("customer_id,country,lifetime_spend\nc1,XX,10\n")

    def test_other_missing_spellings_are_not_silently_accepted_as_countries(self):
        with self.assertRaises(BadRowError):
            load_customers("customer_id,country,lifetime_spend\nc1,N/A,10\n")


if __name__ == "__main__":
    unittest.main()
