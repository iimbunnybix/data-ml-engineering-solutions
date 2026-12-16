import random
import unittest
from typing import Callable

from solution import (
    CONTROL,
    TREATMENT,
    Rate,
    Result,
    UnequalReach,
    Visitor,
    analyse_exposed,
    compare,
    naive_analysis,
)

VISITORS_PER_GROUP = 4_000
REACH_CHECKOUT_RATE = 0.10
USUAL_ORDER_RATE = 0.20      # visitors who never open this page can still order in the app
IMPROVED_ORDER_RATE = 0.30   # only for those who see the new box
EXPERIMENTS = 200
SEED = 114


def run_experiment(rng: random.Random, new_rate: float) -> list[Visitor]:
    """Simulate one A/B test in which the change works only on the checkout page."""
    visitors = []
    for group in (CONTROL, TREATMENT):
        for _ in range(VISITORS_PER_GROUP):
            reached = rng.random() < REACH_CHECKOUT_RATE
            sees_new_box = reached and group == TREATMENT
            rate = new_rate if sees_new_box else USUAL_ORDER_RATE
            visitors.append(Visitor(group, reached, rng.random() < rate))
    return visitors


def count_significant(analysis: Callable[[list[Visitor]], Result], new_rate: float) -> int:
    """Repeat the experiment many times and count how often a difference is reported."""
    rng = random.Random(SEED)
    count = 0
    for _ in range(EXPERIMENTS):
        if analysis(run_experiment(rng, new_rate)).is_significant():
            count += 1
    return count


def group_of(group: str, reached: int, not_reached: int) -> list[Visitor]:
    """A group with exact counts. Nobody orders."""
    return ([Visitor(group, True, False)] * reached
            + [Visitor(group, False, False)] * not_reached)


class ReproduceProblem(unittest.TestCase):
    def test_counting_everybody_misses_most_real_improvements(self):
        found = count_significant(naive_analysis, IMPROVED_ORDER_RATE)
        self.assertEqual(found, 41)


class FixAnalyseExposed(unittest.TestCase):
    def test_same_experiments_now_show_the_improvement(self):
        found = count_significant(analyse_exposed, IMPROVED_ORDER_RATE)
        self.assertEqual(found, 183)

    def test_false_alarms_stay_near_five_percent_without_a_real_change(self):
        found = count_significant(analyse_exposed, USUAL_ORDER_RATE)
        self.assertLessEqual(found / EXPERIMENTS, 0.08)

    def test_visitors_who_never_reached_the_page_do_not_influence_the_result(self):
        visitors = run_experiment(random.Random(SEED), IMPROVED_ORDER_RATE)
        extra = [Visitor(CONTROL, False, True), Visitor(TREATMENT, False, False)]
        self.assertEqual(analyse_exposed(visitors), analyse_exposed(visitors + extra))


class FixCheckEqualReach(unittest.TestCase):
    def test_event_logged_only_for_the_new_version_is_detected(self):
        visitors = group_of(CONTROL, 0, 1_000) + group_of(TREATMENT, 100, 900)
        with self.assertRaises(UnequalReach):
            analyse_exposed(visitors)

    def test_small_random_difference_is_accepted(self):
        visitors = group_of(CONTROL, 100, 900) + group_of(TREATMENT, 105, 895)
        self.assertFalse(analyse_exposed(visitors).is_significant())

    def test_empty_group_gives_a_clear_error(self):
        with self.assertRaisesRegex(ValueError, "treatment"):
            analyse_exposed(group_of(CONTROL, 10, 10))


class FixCompare(unittest.TestCase):
    def test_known_example(self):
        # Pooled rate 0.25, noise sqrt(0.25 * 0.75 * 2 / 400) = 0.0306, difference 0.1.
        self.assertAlmostEqual(compare(Rate(80, 400), Rate(120, 400)), 3.266, places=3)

    def test_no_orders_at_all_gives_zero(self):
        self.assertEqual(compare(Rate(0, 10), Rate(0, 10)), 0.0)


if __name__ == "__main__":
    unittest.main()
