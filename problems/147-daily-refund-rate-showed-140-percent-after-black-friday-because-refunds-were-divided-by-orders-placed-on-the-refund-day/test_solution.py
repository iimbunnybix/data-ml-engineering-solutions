import unittest
from datetime import date, timedelta

from solution import (Order, Refund, cohort_refund_rates, final_cohorts,
                      naive_daily_refund_rate)

FIRST_DAY = date(2026, 11, 16)
SALE_DAY = date(2026, 11, 27)  # Black Friday
LAST_DAY = date(2026, 12, 6)
AFTER_ALL_WINDOWS = date(2026, 12, 21)


def add_day(orders, refunds, day, order_count, refunds_by_lag):
    """Add ``order_count`` orders on ``day``; refunds_by_lag maps lag in days -> count."""
    ids = [f"{day.isoformat()}-{number}" for number in range(order_count)]
    orders.extend(Order(order_id, day) for order_id in ids)
    next_id = 0
    for lag, count in refunds_by_lag.items():
        for order_id in ids[next_id:next_id + count]:
            refunds.append(Refund(order_id, day + timedelta(days=lag)))
        next_id += count


def black_friday_period():
    """400 orders/day with 5% refunded a week later; the sale day has 3,000 orders
    with 8% refunded (half after 5 days, half after 7); after it, 100 orders/day."""
    orders, refunds = [], []
    day = FIRST_DAY
    while day <= LAST_DAY:
        if day < SALE_DAY:
            add_day(orders, refunds, day, 400, {7: 20})
        elif day == SALE_DAY:
            add_day(orders, refunds, day, 3000, {5: 120, 7: 120})
        else:
            add_day(orders, refunds, day, 100, {7: 5})
        day += timedelta(days=1)
    return orders, refunds


def rate_on(cohorts, day):
    return next(cohort for cohort in cohorts if cohort.order_date == day)


class ReproduceProblem(unittest.TestCase):
    def setUp(self):
        self.rates = naive_daily_refund_rate(*black_friday_period())

    def test_rate_goes_over_100_percent_on_a_slow_day_after_the_sale(self):
        self.assertAlmostEqual(self.rates[date(2026, 12, 2)], 1.40)

    def test_another_post_sale_day_also_exceeds_100_percent(self):
        self.assertAlmostEqual(self.rates[date(2026, 12, 4)], 1.20)

    def test_sale_day_looks_almost_refund_free(self):
        self.assertAlmostEqual(self.rates[SALE_DAY], 20 / 3000)


class FixCohortRefundRate(unittest.TestCase):
    def setUp(self):
        self.cohorts = cohort_refund_rates(*black_friday_period(), as_of=AFTER_ALL_WINDOWS)

    def test_sale_day_cohort_shows_its_real_refund_rate(self):
        self.assertAlmostEqual(rate_on(self.cohorts, SALE_DAY).rate, 0.08)

    def test_slow_day_after_the_sale_shows_its_own_five_percent(self):
        self.assertAlmostEqual(rate_on(self.cohorts, date(2026, 12, 2)).rate, 0.05)

    def test_no_cohort_rate_exceeds_100_percent(self):
        self.assertTrue(all(cohort.rate <= 1.0 for cohort in self.cohorts))

    def test_all_cohorts_are_final_once_every_window_has_closed(self):
        self.assertEqual(len(final_cohorts(self.cohorts)), len(self.cohorts))

    def test_cohort_with_open_window_is_flagged_not_final(self):
        cohorts = cohort_refund_rates(*black_friday_period(), as_of=date(2026, 11, 30))
        sale = rate_on(cohorts, SALE_DAY)
        self.assertEqual((sale.refunded_orders, sale.is_final), (0, False))

    def test_only_cohorts_past_the_window_are_final(self):
        cohorts = cohort_refund_rates(*black_friday_period(), as_of=date(2026, 11, 30))
        self.assertEqual([c.order_date for c in final_cohorts(cohorts)], [FIRST_DAY])

    def test_refunds_after_as_of_are_not_counted_yet(self):
        cohorts = cohort_refund_rates(*black_friday_period(), as_of=date(2026, 12, 2))
        self.assertEqual(rate_on(cohorts, SALE_DAY).refunded_orders, 120)

    def test_two_partial_refunds_count_one_refunded_order(self):
        orders = [Order("o1", FIRST_DAY), Order("o2", FIRST_DAY)]
        refunds = [Refund("o1", FIRST_DAY + timedelta(days=1)),
                   Refund("o1", FIRST_DAY + timedelta(days=3))]
        cohort = cohort_refund_rates(orders, refunds, AFTER_ALL_WINDOWS)[0]
        self.assertEqual(cohort.rate, 0.5)

    def test_refund_after_the_window_does_not_change_a_final_rate(self):
        orders = [Order("o1", FIRST_DAY)]
        refunds = [Refund("o1", FIRST_DAY + timedelta(days=20))]
        self.assertEqual(cohort_refund_rates(orders, refunds, AFTER_ALL_WINDOWS)[0].rate, 0.0)

    def test_refund_for_unknown_order_is_rejected(self):
        with self.assertRaises(ValueError):
            cohort_refund_rates([], [Refund("ghost", FIRST_DAY)], AFTER_ALL_WINDOWS)

    def test_refund_dated_before_its_order_is_rejected(self):
        orders = [Order("o1", SALE_DAY)]
        with self.assertRaises(ValueError):
            cohort_refund_rates(orders, [Refund("o1", FIRST_DAY)], AFTER_ALL_WINDOWS)


if __name__ == "__main__":
    unittest.main()
