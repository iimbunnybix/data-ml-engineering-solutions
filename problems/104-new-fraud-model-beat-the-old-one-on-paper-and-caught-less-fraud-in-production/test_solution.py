import random
import unittest

from solution import (Model, auc, compare_results, evaluate, make_period,
                      naive_should_promote, should_promote)

CHAMPION = Model("champion-2025", noise=1.0)
WORSE_CHALLENGER = Model("challenger-worse", noise=1.4)
BETTER_CHALLENGER = Model("challenger-better", noise=0.6)

HARD_SEPARATION = 1.5   # the champion's original holdout: subtle fraud
EASY_SEPARATION = 2.5   # last month: cruder fraud, easier for every model
EXAMPLES_PER_SET = 2000


def old_holdout() -> list:
    return make_period(random.Random(1), "2025", EXAMPLES_PER_SET, HARD_SEPARATION)


def recent_holdout() -> list:
    return make_period(random.Random(2), "2026-11", EXAMPLES_PER_SET, EASY_SEPARATION)


class ReproduceProblem(unittest.TestCase):
    def test_worse_challenger_is_promoted_against_the_logged_number(self):
        champion_logged = evaluate(CHAMPION, old_holdout())
        challenger_recent = evaluate(WORSE_CHALLENGER, recent_holdout())
        self.assertTrue(naive_should_promote(champion_logged, challenger_recent))

    def test_on_the_same_data_the_challenger_is_actually_worse(self):
        recent = recent_holdout()
        self.assertLess(evaluate(WORSE_CHALLENGER, recent).auc, evaluate(CHAMPION, recent).auc)


class FixSameSetComparison(unittest.TestCase):
    def test_worse_challenger_is_not_promoted(self):
        self.assertFalse(should_promote(CHAMPION, WORSE_CHALLENGER, recent_holdout(),
                                        random.Random(7)))

    def test_better_challenger_is_promoted(self):
        self.assertTrue(should_promote(CHAMPION, BETTER_CHALLENGER, recent_holdout(),
                                       random.Random(7)))

    def test_identical_model_is_not_promoted(self):
        twin = Model("champion-2025", noise=1.0)
        self.assertFalse(should_promote(CHAMPION, twin, recent_holdout(), random.Random(7)))

    def test_results_from_different_sets_cannot_be_compared(self):
        with self.assertRaises(ValueError):
            compare_results(evaluate(CHAMPION, old_holdout()),
                            evaluate(WORSE_CHALLENGER, recent_holdout()))

    def test_results_from_the_same_set_in_any_order_compare(self):
        recent = recent_holdout()
        gain = compare_results(evaluate(CHAMPION, recent),
                               evaluate(BETTER_CHALLENGER, list(reversed(recent))))
        self.assertGreater(gain, 0)


class AucHelper(unittest.TestCase):
    def test_perfect_ranking_is_one(self):
        self.assertEqual(auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]), 1.0)

    def test_ties_count_as_half(self):
        self.assertEqual(auc([0, 1], [0.5, 0.5]), 0.5)

    def test_single_class_is_rejected(self):
        with self.assertRaises(ValueError):
            auc([1, 1], [0.1, 0.2])


if __name__ == "__main__":
    unittest.main()
