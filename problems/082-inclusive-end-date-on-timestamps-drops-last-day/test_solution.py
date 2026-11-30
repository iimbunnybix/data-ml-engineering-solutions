import random
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal

from solution import (Order, day_range, naive_orders_between, orders_between, parse_timestamp,
                      total_revenue)

NOV_1 = date(2026, 11, 1)
NOV_30 = date(2026, 11, 30)


def order(order_id, created_at, amount="10.00"):
    return Order(order_id, created_at, Decimal(amount))


def make_november(seed: int = 3) -> list[Order]:
    """30 orders a day, 90 on Cyber Monday (Nov 30), plus a few in Oct and Dec.

    Half the rows use a space separator, half use 'T', like the two exporters.
    """
    rng = random.Random(seed)
    orders = []
    day = datetime(2026, 10, 31)
    while day < datetime(2026, 12, 2):
        per_day = 90 if day.date() == NOV_30 else 30
        for _ in range(per_day):
            moment = day + timedelta(seconds=rng.randrange(86400))
            separator = " " if rng.random() < 0.5 else "T"
            text = moment.isoformat(sep=separator)
            orders.append(order(len(orders) + 1, text, f"{rng.randint(5, 200)}.00"))
        day += timedelta(days=1)
    return orders


class ReproduceProblem(unittest.TestCase):
    def test_order_on_the_last_day_is_dropped(self):
        orders = [order(1, "2026-11-30T09:15:00")]
        self.assertEqual(naive_orders_between(orders, "2026-11-01", "2026-11-30"), [])

    def test_naive_month_is_missing_cyber_monday(self):
        orders = make_november()
        naive = naive_orders_between(orders, "2026-11-01", "2026-11-30")
        fixed = orders_between(orders, NOV_1, NOV_30)
        # Measured: 870 of 960 November orders found; all 90 missing are Nov 30.
        self.assertEqual(len(fixed) - len(naive), 90)
        self.assertLess(total_revenue(naive), total_revenue(fixed))


class FixHalfOpenRange(unittest.TestCase):
    def test_every_order_of_the_last_day_is_included(self):
        orders = [order(1, "2026-11-30T00:00:00"), order(2, "2026-11-30T23:59:59.999999")]
        self.assertEqual(len(orders_between(orders, NOV_1, NOV_30)), 2)

    def test_midnight_after_the_last_day_is_excluded(self):
        orders = [order(1, "2026-12-01T00:00:00")]
        self.assertEqual(orders_between(orders, NOV_1, NOV_30), [])

    def test_first_moment_of_the_first_day_is_included(self):
        orders = [order(1, "2026-11-01T00:00:00"), order(2, "2026-10-31T23:59:59")]
        self.assertEqual([o.order_id for o in orders_between(orders, NOV_1, NOV_30)], [1])

    def test_space_and_t_separators_give_the_same_result(self):
        orders = [order(1, "2026-11-30 10:00:00"), order(2, "2026-11-30T10:00:00")]
        self.assertEqual(len(orders_between(orders, NOV_30, NOV_30)), 2)

    def test_full_month_counts_every_november_order(self):
        selected = orders_between(make_november(), NOV_1, NOV_30)
        self.assertEqual(len(selected), 29 * 30 + 90)

    def test_single_day_range_covers_the_whole_day(self):
        start, end = day_range(NOV_30, NOV_30)
        self.assertEqual(end - start, timedelta(days=1))

    def test_reversed_range_is_rejected(self):
        with self.assertRaises(ValueError):
            day_range(NOV_30, NOV_1)

    def test_timestamp_with_offset_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_timestamp("2026-11-30T10:00:00+05:30")


if __name__ == "__main__":
    unittest.main()
