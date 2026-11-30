import random
import unittest
from datetime import datetime, timedelta

from solution import Event, conversion_rate, funnel_counts, naive_funnel_counts

START = datetime(2026, 11, 2, 9, 0)


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def make_month(seed: int = 7) -> list[Event]:
    """A month of events for 1,000 browsing users and 300 repeat buyers.

    - browsing users view; ~30% add to cart; ~40% of those buy
    - repeat buyers purchase from "buy again" without viewing, and half of
      them view the product page a day later to check delivery
    """
    rng = random.Random(seed)
    events = []
    for number in range(1000):
        user = f"browser-{number}"
        start = rng.uniform(0, 600)
        events.append(Event(user, "view_product", at(start)))
        if rng.random() < 0.30:
            events.append(Event(user, "add_to_cart", at(start + 0.2)))
            if rng.random() < 0.40:
                events.append(Event(user, "purchase", at(start + 1)))
    for number in range(300):
        user = f"repeat-{number}"
        start = rng.uniform(0, 600)
        events.append(Event(user, "add_to_cart", at(start)))
        events.append(Event(user, "purchase", at(start + 0.1)))
        if number % 2 == 0:
            events.append(Event(user, "view_product", at(start + 24)))
    rng.shuffle(events)   # trackers deliver events out of order
    return events


def user_events(user, *steps_and_hours):
    return [Event(user, step, at(hours)) for step, hours in steps_and_hours]


class ReproduceProblem(unittest.TestCase):
    def test_naive_counts_purchase_that_happened_before_the_view(self):
        events = user_events("u1", ("purchase", 0), ("view_product", 24))
        self.assertEqual(naive_funnel_counts(events)["purchase"], 1)

    def test_naive_month_overstates_conversion(self):
        events = make_month()
        naive = conversion_rate(naive_funnel_counts(events))
        ordered = conversion_rate(funnel_counts(events))
        # Measured: 38.3% naive vs 12.3% in order.
        self.assertGreater(naive, 2 * ordered)


class FixOrderedFunnel(unittest.TestCase):
    def test_purchase_before_view_is_not_a_conversion(self):
        events = user_events("u1", ("purchase", 0), ("view_product", 24))
        self.assertEqual(funnel_counts(events),
                         {"view_product": 1, "add_to_cart": 0, "purchase": 0})

    def test_steps_in_order_count_all_the_way(self):
        events = user_events("u1", ("view_product", 0), ("add_to_cart", 1), ("purchase", 2))
        self.assertEqual(funnel_counts(events)["purchase"], 1)

    def test_skipping_the_cart_step_stops_the_funnel(self):
        events = user_events("u1", ("view_product", 0), ("purchase", 1))
        self.assertEqual(funnel_counts(events)["purchase"], 0)

    def test_purchase_outside_the_window_does_not_count(self):
        events = user_events("u1", ("view_product", 0), ("add_to_cart", 1), ("purchase", 24 * 8))
        counts = funnel_counts(events, window=timedelta(days=7))
        self.assertEqual(counts["add_to_cart"], 1)
        self.assertEqual(counts["purchase"], 0)

    def test_a_later_view_gives_a_fresh_window(self):
        events = user_events("u1", ("view_product", 0), ("view_product", 24 * 10),
                             ("add_to_cart", 24 * 10 + 1), ("purchase", 24 * 10 + 2))
        self.assertEqual(funnel_counts(events)["purchase"], 1)

    def test_shuffled_input_gives_the_same_result(self):
        events = make_month()
        reversed_events = list(reversed(events))
        self.assertEqual(funnel_counts(events), funnel_counts(reversed_events))

    def test_same_timestamp_view_and_cart_count_in_funnel_order(self):
        events = user_events("u1", ("add_to_cart", 0), ("view_product", 0), ("purchase", 1))
        self.assertEqual(funnel_counts(events)["purchase"], 1)

    def test_repeat_buyers_without_a_view_are_not_in_the_funnel(self):
        counts = funnel_counts(make_month())
        self.assertLessEqual(counts["purchase"], counts["add_to_cart"])
        self.assertLessEqual(counts["add_to_cart"], counts["view_product"])

    def test_no_events_gives_zero_conversion(self):
        self.assertEqual(conversion_rate(funnel_counts([])), 0.0)

    def test_non_positive_window_is_rejected(self):
        with self.assertRaises(ValueError):
            funnel_counts([], window=timedelta(0))


if __name__ == "__main__":
    unittest.main()
