import random
import unittest

from solution import (
    MINUTES_PER_DAY,
    minutes_apart,
    naive_usual_minute,
    usual_minute,
)

SEED = 11
CUSTOMER_COUNT = 1_000
ORDERS_PER_CUSTOMER = 12
SPREAD_MINUTES = 60
FAR_OFF_MINUTES = 180
# Habits between 18:00 and 02:00; values past 24:00 wrap to the next day.
EARLIEST_HABIT = 18 * 60
LATEST_HABIT = 26 * 60


def at(hour: int, minute: int = 0) -> int:
    """Clock time as minutes since midnight."""
    return hour * 60 + minute


def make_customers() -> list[tuple[int, list[int]]]:
    """Seeded evening and night customers: (true habit, order times)."""
    generator = random.Random(SEED)
    customers = []
    for _ in range(CUSTOMER_COUNT):
        habit = generator.randint(EARLIEST_HABIT, LATEST_HABIT)
        orders = []
        for _ in range(ORDERS_PER_CUSTOMER):
            orders.append(round(generator.gauss(habit, SPREAD_MINUTES)) % MINUTES_PER_DAY)
        customers.append((habit % MINUTES_PER_DAY, orders))
    return customers


def count_far_off(customers: list[tuple[int, list[int]]], estimate) -> int:
    """How many customers get an estimate more than three hours from their habit."""
    far_off = 0
    for habit, orders in customers:
        if minutes_apart(estimate(orders), habit) > FAR_OFF_MINUTES:
            far_off += 1
    return far_off


class ReproduceProblem(unittest.TestCase):
    def test_eleven_at_night_and_one_in_the_morning_average_to_noon(self):
        self.assertEqual(naive_usual_minute([at(23), at(1)]), at(12))

    def test_many_night_customers_get_a_time_hours_off(self):
        self.assertEqual(count_far_off(make_customers(), naive_usual_minute), 296)


class FixAveragesOnTheClock(unittest.TestCase):
    def assert_same_time(self, actual: float, expected: float):
        self.assertLess(minutes_apart(actual, expected), 0.001)

    def test_eleven_at_night_and_one_in_the_morning_average_to_midnight(self):
        self.assert_same_time(usual_minute([at(23), at(1)]), at(0))

    def test_daytime_orders_average_as_before(self):
        self.assert_same_time(usual_minute([at(12), at(13), at(14)]), at(13))

    def test_afternoon_result_is_not_negative(self):
        self.assert_same_time(usual_minute([at(18)]), at(18))
        self.assertGreaterEqual(usual_minute([at(18)]), 0)

    def test_no_customer_gets_a_time_hours_off(self):
        self.assertEqual(count_far_off(make_customers(), usual_minute), 0)


class FixAdmitsThereIsNoUsualTime(unittest.TestCase):
    def test_opposite_times_have_no_average(self):
        self.assertIsNone(usual_minute([at(6), at(18)]))

    def test_orders_all_over_the_day_have_no_average(self):
        self.assertIsNone(usual_minute([at(0), at(6), at(12), at(18)]))

    def test_customer_without_orders_has_no_usual_time(self):
        self.assertIsNone(usual_minute([]))

    def test_one_odd_order_does_not_hide_a_clear_habit(self):
        orders = [at(23), at(23, 30), at(0), at(0, 30), at(12)]
        self.assertLess(minutes_apart(usual_minute(orders), at(23, 45)), 10)


if __name__ == "__main__":
    unittest.main()
