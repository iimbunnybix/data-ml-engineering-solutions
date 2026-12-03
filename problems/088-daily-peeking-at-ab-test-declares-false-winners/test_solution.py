import math
import random
import unittest

from solution import (DailyTotals, fixed_horizon_decision, naive_peeking_decision,
                      sequential_decision, z_statistic)

TEST_DAYS = 14
VISITORS_PER_ARM_PER_DAY = 1_000
BASE_RATE = 0.05
EXPERIMENTS = 1_000


def conversions_today(rng: random.Random, visitors: int, rate: float) -> int:
    """Binomial draw via its normal approximation (fast, fine at these sizes)."""
    mean = visitors * rate
    spread = math.sqrt(visitors * rate * (1 - rate))
    return min(visitors, max(0, round(rng.gauss(mean, spread))))


def run_experiment(seed: int, rate_b: float) -> list[DailyTotals]:
    """Cumulative totals for each day of one 14-day test."""
    rng = random.Random(seed)
    conversions_a = conversions_b = 0
    days = []
    for day in range(1, TEST_DAYS + 1):
        conversions_a += conversions_today(rng, VISITORS_PER_ARM_PER_DAY, BASE_RATE)
        conversions_b += conversions_today(rng, VISITORS_PER_ARM_PER_DAY, rate_b)
        visitors = day * VISITORS_PER_ARM_PER_DAY
        days.append(DailyTotals(visitors, conversions_a, visitors, conversions_b))
    return days


def share_significant(decide, rate_b: float) -> float:
    """Fraction of simulated experiments in which B was declared different."""
    wins = 0
    for seed in range(EXPERIMENTS):
        if decide(run_experiment(seed, rate_b)).significant:
            wins += 1
    return wins / EXPERIMENTS


def peek(days):
    return naive_peeking_decision(days)


def fixed(days):
    return fixed_horizon_decision(days, TEST_DAYS)


def sequential(days):
    return sequential_decision(days, TEST_DAYS)


class ReproduceProblem(unittest.TestCase):
    def test_daily_peeking_finds_a_winner_in_one_of_five_identical_tests(self):
        # A/A tests: B is exactly as good as A, so every "win" is false.
        self.assertEqual(share_significant(peek, BASE_RATE), 0.215)

    def test_a_single_noisy_day_can_end_the_test(self):
        early_stops = 0
        for seed in range(EXPERIMENTS):
            decision = peek(run_experiment(seed, BASE_RATE))
            if decision.significant and decision.stopped_on_day <= 3:
                early_stops += 1
        self.assertEqual(early_stops, 110)


class FixPlannedLooks(unittest.TestCase):
    def test_fixed_horizon_keeps_false_wins_near_five_percent(self):
        self.assertEqual(share_significant(fixed, BASE_RATE), 0.057)

    def test_spent_alpha_keeps_false_wins_below_five_percent(self):
        self.assertEqual(share_significant(sequential, BASE_RATE), 0.021)

    def test_real_twenty_percent_lift_is_still_detected(self):
        self.assertEqual(share_significant(fixed, 0.06), 0.951)
        self.assertEqual(share_significant(sequential, 0.06), 0.814)

    def test_sequential_test_can_stop_early_on_a_large_effect(self):
        decision = sequential(run_experiment(seed=1, rate_b=0.08))
        self.assertTrue(decision.significant)
        self.assertLess(decision.stopped_on_day, TEST_DAYS)

    def test_looking_more_often_than_planned_is_refused(self):
        with self.assertRaises(ValueError):
            sequential_decision(run_experiment(seed=1, rate_b=BASE_RATE), planned_looks=7)

    def test_fixed_horizon_refuses_to_decide_early(self):
        with self.assertRaises(ValueError):
            fixed_horizon_decision(run_experiment(seed=1, rate_b=BASE_RATE)[:5], TEST_DAYS)


class ZStatistic(unittest.TestCase):
    def test_no_conversions_gives_no_evidence(self):
        self.assertEqual(z_statistic(DailyTotals(100, 0, 100, 0)), 0.0)

    def test_empty_arm_gives_no_evidence(self):
        self.assertEqual(z_statistic(DailyTotals(0, 0, 100, 5)), 0.0)

    def test_better_b_gives_positive_z(self):
        self.assertGreater(z_statistic(DailyTotals(1_000, 50, 1_000, 80)), 2.0)


if __name__ == "__main__":
    unittest.main()
