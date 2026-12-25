import unittest

from solution import (SpendState, flagged_payment_numbers, is_suspicious, naive_typical_spend,
                      typical_spend, update)

WEEKLY_SHOP = 100.0


def customer_after(amounts: list[float]) -> SpendState:
    state = SpendState()
    for amount in amounts:
        update(state, amount)
    return state


class ReproduceProblem(unittest.TestCase):
    def test_raw_average_after_one_payment_is_a_tenth_of_it(self):
        self.assertAlmostEqual(naive_typical_spend(customer_after([WEEKLY_SHOP])), 10.0)

    def test_raw_average_after_five_equal_payments_is_still_under_half(self):
        self.assertAlmostEqual(naive_typical_spend(customer_after([WEEKLY_SHOP] * 5)), 40.951)

    def test_first_four_identical_payments_are_flagged(self):
        self.assertEqual(flagged_payment_numbers([WEEKLY_SHOP] * 10, use_fix=False), [1, 2, 3, 4])


class FixBiasCorrectedAverage(unittest.TestCase):
    def test_equal_payments_give_exactly_that_amount(self):
        for count in (1, 2, 5, 50):
            with self.subTest(count=count):
                self.assertAlmostEqual(typical_spend(customer_after([WEEKLY_SHOP] * count)),
                                       WEEKLY_SHOP)

    def test_no_history_is_unknown_not_zero(self):
        self.assertIsNone(typical_spend(SpendState()))

    def test_steady_new_customer_is_never_flagged(self):
        self.assertEqual(flagged_payment_numbers([WEEKLY_SHOP] * 10, use_fix=True), [])

    def test_large_jump_after_some_history_is_still_flagged(self):
        amounts = [WEEKLY_SHOP] * 3 + [1000.0]
        self.assertEqual(flagged_payment_numbers(amounts, use_fix=True), [4])

    def test_newer_payments_weigh_more(self):
        # Weights 0.1 and 0.09 for the newest and older payment, normalised.
        expected = (0.1 * 200.0 + 0.09 * 100.0) / 0.19
        self.assertAlmostEqual(typical_spend(customer_after([100.0, 200.0])), expected)

    def test_correction_fades_for_long_histories(self):
        state = customer_after([WEEKLY_SHOP] * 200)
        self.assertAlmostEqual(typical_spend(state), naive_typical_spend(state), places=6)

    def test_first_payment_is_not_flagged_by_this_rule(self):
        self.assertFalse(is_suspicious(SpendState(), 5000.0))


if __name__ == "__main__":
    unittest.main()
