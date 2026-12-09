import random
import unittest

from solution import (daily_revenue, naive_row_checks, profile_column,
                      profile_gate)

ORDERS_PER_DAY = 5_000
COLUMNS = ["amount", "payment_method"]
PAYMENT_METHODS = ["upi", "card", "netbanking", "wallet"]


def make_day(seed: int, amount_bug: bool = False) -> list[dict]:
    """One day of orders; with amount_bug every amount is written as 0.0."""
    rng = random.Random(seed)
    rows = []
    for _ in range(ORDERS_PER_DAY):
        amount = 0.0 if amount_bug else round(rng.uniform(50, 5_000), 2)
        rows.append({"amount": amount,
                     "payment_method": rng.choice(PAYMENT_METHODS)})
    return rows


BASELINE = [make_day(seed) for seed in range(7)]


class ReproduceProblem(unittest.TestCase):
    def test_all_zero_amounts_pass_the_row_level_gate(self):
        broken = make_day(99, amount_bug=True)
        self.assertEqual(naive_row_checks(broken, expected_min_rows=4_000), [])

    def test_dashboard_shows_zero_revenue(self):
        self.assertEqual(daily_revenue(make_day(99, amount_bug=True)), 0.0)


class FixColumnProfileGate(unittest.TestCase):
    def test_collapsed_amount_column_is_rejected(self):
        problems = profile_gate(make_day(99, amount_bug=True), BASELINE, COLUMNS)
        self.assertEqual(len(problems), 2)
        self.assertTrue(all(problem.startswith("amount:") for problem in problems))

    def test_normal_day_passes(self):
        self.assertEqual(profile_gate(make_day(99), BASELINE, COLUMNS), [])

    def test_low_cardinality_column_is_not_a_false_alarm(self):
        # payment_method only ever has 4 values; that is its normal shape.
        self.assertEqual(profile_column(make_day(99), "payment_method").distinct_count, 4)
        self.assertEqual(profile_gate(make_day(5), BASELINE, ["payment_method"]), [])

    def test_one_method_taking_over_is_reported(self):
        day = make_day(99)
        for row in day[: ORDERS_PER_DAY * 3 // 4]:
            row["payment_method"] = "upi"
        problems = profile_gate(day, BASELINE, ["payment_method"])
        self.assertEqual(len(problems), 1)
        self.assertIn("most common value", problems[0])

    def test_gate_refuses_without_enough_history(self):
        problems = profile_gate(make_day(99), BASELINE[:2], COLUMNS)
        self.assertIn("baseline days", problems[0])

    def test_empty_partition_is_rejected(self):
        self.assertNotEqual(profile_gate([], BASELINE, COLUMNS), [])


if __name__ == "__main__":
    unittest.main()
