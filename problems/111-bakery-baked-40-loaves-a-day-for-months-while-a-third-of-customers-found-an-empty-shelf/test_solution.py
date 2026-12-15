import random
import unittest

from solution import (OPEN_MINUTES_PER_DAY, NoDemandEvidence, SalesDay, demand_from_time_in_stock,
                      naive_daily_demand, simulate_day, simulate_ordering)

TRUE_DAILY_DEMAND = 60.0  # demand grew after the last manual review ...
FIRST_ORDER = 40          # ... but the order was still set for the old level
SIMULATED_DAYS = 180
SEED = 7


def run(forecast):
    return simulate_ordering(forecast, SIMULATED_DAYS, TRUE_DAILY_DEMAND, FIRST_ORDER, SEED)


class ReproduceProblem(unittest.TestCase):
    def test_order_never_grows_although_demand_is_50_percent_higher(self):
        self.assertLessEqual(run(naive_daily_demand).final_order, FIRST_ORDER)

    def test_about_a_third_of_the_demand_is_lost(self):
        result = run(naive_daily_demand)
        lost_share = result.lost_sales / (result.lost_sales + result.units_sold)
        self.assertAlmostEqual(lost_share, 1 / 3, delta=0.02)

    def test_sold_out_half_day_is_read_as_half_the_demand(self):
        history = [SalesDay(units_sold=20, minutes_in_stock=OPEN_MINUTES_PER_DAY / 2)]
        self.assertEqual(naive_daily_demand(history), 20)


class FixTimeInStock(unittest.TestCase):
    def test_order_grows_to_real_demand(self):
        final_order = run(demand_from_time_in_stock).final_order
        self.assertAlmostEqual(final_order, TRUE_DAILY_DEMAND, delta=5)

    def test_fewer_customers_leave_empty_handed(self):
        fixed = run(demand_from_time_in_stock)
        naive = run(naive_daily_demand)
        self.assertLess(fixed.lost_sales, naive.lost_sales / 2)

    def test_sold_out_half_day_is_scaled_to_a_full_day(self):
        history = [SalesDay(units_sold=20, minutes_in_stock=OPEN_MINUTES_PER_DAY / 2)]
        self.assertEqual(demand_from_time_in_stock(history), 40)

    def test_both_methods_agree_when_the_product_never_sold_out(self):
        history = [SalesDay(38, OPEN_MINUTES_PER_DAY), SalesDay(42, OPEN_MINUTES_PER_DAY)]
        self.assertAlmostEqual(demand_from_time_in_stock(history), naive_daily_demand(history))

    def test_day_with_no_stock_at_all_does_not_lower_the_estimate(self):
        history = [SalesDay(40, OPEN_MINUTES_PER_DAY), SalesDay(0, 0.0)]
        self.assertEqual(naive_daily_demand(history), 20)
        self.assertEqual(demand_from_time_in_stock(history), 40)

    def test_full_day_without_sales_still_counts_as_low_demand(self):
        history = [SalesDay(40, OPEN_MINUTES_PER_DAY), SalesDay(0, OPEN_MINUTES_PER_DAY)]
        self.assertEqual(demand_from_time_in_stock(history), 20)

    def test_history_without_any_stock_raises_instead_of_forecasting_zero(self):
        with self.assertRaises(NoDemandEvidence):
            demand_from_time_in_stock([SalesDay(0, 0.0)])

    def test_estimate_is_accurate_when_almost_every_day_sells_out(self):
        rng = random.Random(SEED)
        history = []
        for _ in range(500):
            day, _lost = simulate_day(stock=40, daily_demand=TRUE_DAILY_DEMAND, rng=rng)
            history.append(day)
        self.assertLess(naive_daily_demand(history), FIRST_ORDER + 0.1)
        self.assertAlmostEqual(demand_from_time_in_stock(history), TRUE_DAILY_DEMAND, delta=1)


if __name__ == "__main__":
    unittest.main()
