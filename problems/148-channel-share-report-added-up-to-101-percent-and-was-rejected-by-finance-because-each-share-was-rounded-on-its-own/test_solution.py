import unittest
from decimal import Decimal

from solution import naive_percentages, percentages

# Sessions by marketing channel for one month: 1,000,000 in total.
SESSIONS_BY_CHANNEL = {
    "organic search": 306_120,
    "paid search": 255_870,
    "social": 186_240,
    "email": 125_910,
    "referral": 83_150,
    "direct": 42_710,
}

# A survey question where every answer got the same number of votes.
THREE_WAY_TIE = {"yes": 412, "no": 412, "not sure": 412}


class ReproduceProblem(unittest.TestCase):
    def test_channel_shares_add_up_to_101_percent(self):
        self.assertEqual(sum(naive_percentages(SESSIONS_BY_CHANNEL).values()), 101)

    def test_channel_shares_with_two_decimals_add_up_to_99_99_percent(self):
        total = sum(naive_percentages(SESSIONS_BY_CHANNEL, decimals=2).values())
        self.assertAlmostEqual(total, 99.99)

    def test_three_way_tie_adds_up_to_99_percent(self):
        self.assertEqual(sum(naive_percentages(THREE_WAY_TIE).values()), 99)

    def test_three_way_tie_with_one_decimal_adds_up_to_99_point_9(self):
        total = sum(naive_percentages(THREE_WAY_TIE, decimals=1).values())
        self.assertAlmostEqual(total, 99.9)

    def test_all_zero_counts_crash(self):
        with self.assertRaises(ZeroDivisionError):
            naive_percentages({"web": 0, "app": 0})


class FixLargestRemainderRounding(unittest.TestCase):
    def test_channel_shares_add_up_to_exactly_100(self):
        self.assertEqual(sum(percentages(SESSIONS_BY_CHANNEL).values()), 100)

    def test_leftover_points_go_to_the_largest_remainders(self):
        self.assertEqual(percentages(SESSIONS_BY_CHANNEL), {
            "organic search": 31, "paid search": 25, "social": 19,
            "email": 13, "referral": 8, "direct": 4})

    def test_channel_shares_with_two_decimals_sum_to_exactly_100(self):
        shares = percentages(SESSIONS_BY_CHANNEL, decimals=2)
        self.assertEqual(sum(shares.values()), Decimal("100.00"))
        self.assertEqual(shares["referral"], Decimal("8.32"))

    def test_three_way_tie_with_two_decimals_sums_to_exactly_100(self):
        shares = percentages(THREE_WAY_TIE, decimals=2)
        self.assertEqual(sum(shares.values()), Decimal("100.00"))

    def test_tie_goes_to_the_alphabetically_first_name(self):
        self.assertEqual(percentages(THREE_WAY_TIE, decimals=1), {
            "no": Decimal("33.4"), "not sure": Decimal("33.3"), "yes": Decimal("33.3")})

    def test_equal_remainders_favour_the_larger_count(self):
        # a = 12.5% and b = 37.5% both miss half a point; b has more sessions.
        shares = percentages({"a": 1, "b": 3, "c": 4})
        self.assertEqual(shares, {"a": 12, "b": 38, "c": 50})

    def test_result_does_not_depend_on_input_order(self):
        reordered = dict(reversed(list(THREE_WAY_TIE.items())))
        self.assertEqual(percentages(reordered, 1), percentages(THREE_WAY_TIE, 1))

    def test_no_share_moves_more_than_one_unit_from_its_exact_value(self):
        shares = percentages(SESSIONS_BY_CHANNEL, decimals=1)
        for name, count in SESSIONS_BY_CHANNEL.items():
            exact = Decimal(count) / Decimal(10_000)
            self.assertLess(abs(shares[name] - exact), Decimal("0.1"))

    def test_all_zero_counts_give_zero_shares(self):
        self.assertEqual(percentages({"web": 0, "app": 0}, decimals=2),
                         {"web": Decimal("0.00"), "app": Decimal("0.00")})

    def test_single_category_gets_everything(self):
        self.assertEqual(percentages({"web": 7}), {"web": 100})

    def test_negative_count_is_rejected(self):
        with self.assertRaises(ValueError):
            percentages({"web": 5, "app": -1})

    def test_negative_decimals_are_rejected(self):
        with self.assertRaises(ValueError):
            percentages({"web": 5}, decimals=-1)


if __name__ == "__main__":
    unittest.main()
