import random
import unittest

from solution import (SAMPLE_RATE, Event, estimated_user_count, funnel_conversion,
                      is_user_sampled, naive_sample_events, sample_by_user)

USER_COUNT = 50_000
TRUE_CONVERSION = 0.08          # 8% of visitors place an order
MAX_PAGE_VIEWS = 5


def make_events(seed: int = 11) -> list[Event]:
    """Every user views 1-5 product pages; 8% of them also place one order."""
    rng = random.Random(seed)
    events = []
    for number in range(USER_COUNT):
        user_id = f"user-{number:06d}"
        for _ in range(rng.randint(1, MAX_PAGE_VIEWS)):
            events.append(Event(user_id, "page_view"))
        if rng.random() < TRUE_CONVERSION:
            events.append(Event(user_id, "order"))
    return events


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = make_events()
        cls.true_conversion = funnel_conversion(cls.events, "page_view", "order")


class ReproduceProblem(Fixture):
    def test_full_data_conversion_is_about_eight_percent(self):
        self.assertAlmostEqual(self.true_conversion, TRUE_CONVERSION, delta=0.005)

    def test_event_sampling_shows_conversion_about_ten_times_too_low(self):
        sampled = naive_sample_events(self.events, SAMPLE_RATE, random.Random(5))
        sampled_conversion = funnel_conversion(sampled, "page_view", "order")
        self.assertLess(sampled_conversion, self.true_conversion / 5)

    def test_event_sampling_overcounts_users_relative_to_ten_percent(self):
        # A user with five page views has five chances to appear, so heavy
        # users are over-represented and the scaled-up user count is too high.
        sampled = naive_sample_events(self.events, SAMPLE_RATE, random.Random(5))
        estimate = estimated_user_count(sampled, "page_view", SAMPLE_RATE)
        self.assertGreater(estimate, USER_COUNT * 2)


class FixUserLevelSampling(Fixture):
    def test_user_sampling_keeps_conversion_close_to_the_truth(self):
        sampled = sample_by_user(self.events, SAMPLE_RATE)
        sampled_conversion = funnel_conversion(sampled, "page_view", "order")
        self.assertAlmostEqual(sampled_conversion, self.true_conversion, delta=0.01)

    def test_scaled_user_count_is_close_to_the_real_number(self):
        sampled = sample_by_user(self.events, SAMPLE_RATE)
        estimate = estimated_user_count(sampled, "page_view", SAMPLE_RATE)
        self.assertAlmostEqual(estimate, USER_COUNT, delta=USER_COUNT * 0.03)

    def test_a_sampled_user_keeps_every_one_of_their_events(self):
        sampled = sample_by_user(self.events, SAMPLE_RATE)
        sampled_users = {event.user_id for event in sampled}
        full_rows = [event for event in self.events if event.user_id in sampled_users]
        self.assertEqual(len(sampled), len(full_rows))

    def test_separately_sampled_tables_still_join(self):
        views = [event for event in self.events if event.kind == "page_view"]
        orders = [event for event in self.events if event.kind == "order"]
        # Each table is sampled by its own job; the same hash picks the same users.
        sampled = sample_by_user(views, SAMPLE_RATE) + sample_by_user(orders, SAMPLE_RATE)
        conversion = funnel_conversion(sampled, "page_view", "order")
        self.assertAlmostEqual(conversion, self.true_conversion, delta=0.01)

    def test_decision_is_stable_across_calls(self):
        first = [is_user_sampled(f"user-{n}", SAMPLE_RATE) for n in range(1_000)]
        second = [is_user_sampled(f"user-{n}", SAMPLE_RATE) for n in range(1_000)]
        self.assertEqual(first, second)

    def test_different_salt_picks_a_different_set_of_users(self):
        users = [f"user-{n}" for n in range(5_000)]
        first = {u for u in users if is_user_sampled(u, SAMPLE_RATE, salt="a")}
        second = {u for u in users if is_user_sampled(u, SAMPLE_RATE, salt="b")}
        self.assertNotEqual(first, second)


class FixEdgeCases(unittest.TestCase):
    def test_zero_rate_keeps_nothing(self):
        events = [Event("u1", "page_view"), Event("u2", "order")]
        self.assertEqual(sample_by_user(events, 0.0), [])

    def test_full_rate_keeps_everything(self):
        events = [Event(f"u{n}", "page_view") for n in range(100)]
        self.assertEqual(sample_by_user(events, 1.0), events)

    def test_rate_outside_zero_to_one_is_rejected(self):
        with self.assertRaises(ValueError):
            is_user_sampled("u1", 1.5)

    def test_conversion_of_empty_sample_is_zero(self):
        self.assertEqual(funnel_conversion([], "page_view", "order"), 0.0)

    def test_scaling_up_a_zero_percent_sample_is_rejected(self):
        with self.assertRaises(ValueError):
            estimated_user_count([], "page_view", 0.0)


if __name__ == "__main__":
    unittest.main()
