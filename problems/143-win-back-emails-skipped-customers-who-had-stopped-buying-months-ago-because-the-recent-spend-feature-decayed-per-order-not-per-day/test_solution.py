import unittest

from solution import (HALF_LIFE_DAYS, DecayedSpend, Order, naive_recent_spend, needs_win_back,
                      recent_spend)

CAMPAIGN_DAY = 365.0


def monthly_orders(first_day: float, count: int, amount: float = 120.0) -> list[Order]:
    """One order every 30 days."""
    return [Order(first_day + 30 * index, amount) for index in range(count)]


def lapsed_customer() -> list[Order]:
    """Ten monthly orders, the last one 125 days before the campaign."""
    return monthly_orders(first_day=-30.0, count=10)


def active_customer() -> list[Order]:
    """The same ten orders, the last one 5 days before the campaign."""
    return monthly_orders(first_day=90.0, count=10)


class ReproduceProblem(unittest.TestCase):
    def test_lapsed_and_active_customers_get_the_same_score(self):
        self.assertAlmostEqual(naive_recent_spend(lapsed_customer()),
                               naive_recent_spend(active_customer()))

    def test_naive_score_ignores_how_long_the_customer_has_been_silent(self):
        score = naive_recent_spend(lapsed_customer())
        self.assertGreater(score, 100)  # still "recently spending" after four silent months

    def test_lapsed_customer_gets_no_win_back_email(self):
        self.assertFalse(needs_win_back(lapsed_customer(), CAMPAIGN_DAY, use_fixed=False))


class FixTimeDecay(unittest.TestCase):
    def test_lapsed_customer_gets_the_win_back_email(self):
        self.assertTrue(needs_win_back(lapsed_customer(), CAMPAIGN_DAY))

    def test_active_customer_does_not(self):
        self.assertFalse(needs_win_back(active_customer(), CAMPAIGN_DAY))

    def test_active_customer_scores_far_higher_than_lapsed(self):
        active = recent_spend(active_customer(), CAMPAIGN_DAY)
        lapsed = recent_spend(lapsed_customer(), CAMPAIGN_DAY)
        self.assertGreater(active, 10 * lapsed)

    def test_score_halves_after_one_half_life_of_silence(self):
        orders = [Order(0.0, 200.0)]
        self.assertAlmostEqual(recent_spend(orders, HALF_LIFE_DAYS), 100.0)

    def test_order_on_the_as_of_day_counts_in_full(self):
        self.assertAlmostEqual(recent_spend([Order(10.0, 80.0)], 10.0), 80.0)

    def test_orders_after_the_as_of_day_are_ignored(self):
        orders = [Order(10.0, 80.0), Order(20.0, 500.0)]
        self.assertAlmostEqual(recent_spend(orders, 10.0), 80.0)

    def test_customer_without_orders_scores_zero(self):
        self.assertEqual(recent_spend([], CAMPAIGN_DAY), 0.0)


class FixStreamingMatchesBatch(unittest.TestCase):
    def test_streaming_value_equals_batch_value(self):
        stream = DecayedSpend()
        for order in active_customer():
            stream.add(order)
        self.assertAlmostEqual(stream.value_at(CAMPAIGN_DAY),
                               recent_spend(active_customer(), CAMPAIGN_DAY))

    def test_streaming_rejects_out_of_order_orders(self):
        stream = DecayedSpend()
        stream.add(Order(10.0, 50.0))
        with self.assertRaises(ValueError):
            stream.add(Order(5.0, 50.0))

    def test_empty_stream_reads_zero(self):
        self.assertEqual(DecayedSpend().value_at(CAMPAIGN_DAY), 0.0)


if __name__ == "__main__":
    unittest.main()
