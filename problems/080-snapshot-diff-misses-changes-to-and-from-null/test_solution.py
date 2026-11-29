import unittest

from solution import (diff_snapshots, is_distinct_from, naive_diff_snapshots,
                      naive_row_changed, row_changed, sql_not_equal, sql_or)


def customer(email: object = "a@example.com", phone: object = None,
             city: object = "Pune") -> dict:
    return {"email": email, "phone": phone, "city": city}


def yesterday_and_today():
    """Snapshot pair with one change of each kind."""
    yesterday = {
        1: customer(phone=None),               # phone will be added
        2: customer(phone="+91-0000000002"),   # phone will be cleared
        3: customer(city="Pune"),              # city will change normally
        4: customer(),                         # unchanged, phone stays NULL
        5: customer(),                         # will be deleted
    }
    today = {
        1: customer(phone="+91-0000000001"),
        2: customer(phone=None),
        3: customer(city="Mumbai"),
        4: customer(),
        6: customer(email="new@example.com"),  # new customer
    }
    return yesterday, today


class ReproduceProblem(unittest.TestCase):
    def test_null_comparison_is_unknown_not_true(self):
        self.assertIsNone(sql_not_equal(None, "+91-0000000001"))

    def test_phone_added_is_not_detected(self):
        self.assertFalse(naive_row_changed(customer(phone=None), customer(phone="+91-1")))

    def test_phone_cleared_is_not_detected(self):
        self.assertFalse(naive_row_changed(customer(phone="+91-1"), customer(phone=None)))

    def test_naive_diff_reports_only_the_non_null_change(self):
        yesterday, today = yesterday_and_today()
        self.assertEqual(naive_diff_snapshots(yesterday, today).updated, [3])

    def test_change_in_a_non_null_column_is_still_detected(self):
        old = customer(phone=None, city="Pune")
        new = customer(phone=None, city="Mumbai")
        # Still detected: TRUE OR UNKNOWN is TRUE.
        self.assertTrue(naive_row_changed(old, new))


class FixIsDistinctFrom(unittest.TestCase):
    def test_diff_reports_every_changed_row(self):
        yesterday, today = yesterday_and_today()
        self.assertEqual(diff_snapshots(yesterday, today).updated, [1, 2, 3])

    def test_null_to_null_is_not_a_change(self):
        self.assertFalse(row_changed(customer(phone=None), customer(phone=None)))

    def test_inserts_and_deletes_are_reported(self):
        yesterday, today = yesterday_and_today()
        result = diff_snapshots(yesterday, today)
        self.assertEqual(result.inserted, [6])
        self.assertEqual(result.deleted, [5])

    def test_is_distinct_from_truth_table(self):
        self.assertFalse(is_distinct_from(None, None))
        self.assertTrue(is_distinct_from(None, "x"))
        self.assertTrue(is_distinct_from("x", None))
        self.assertFalse(is_distinct_from("x", "x"))
        self.assertTrue(is_distinct_from("x", "y"))

    def test_empty_string_differs_from_null(self):
        self.assertTrue(row_changed(customer(phone=None), customer(phone="")))

    def test_sql_or_follows_three_valued_logic(self):
        self.assertTrue(sql_or(None, True))
        self.assertIsNone(sql_or(None, False))
        self.assertFalse(sql_or(False, False))


if __name__ == "__main__":
    unittest.main()
