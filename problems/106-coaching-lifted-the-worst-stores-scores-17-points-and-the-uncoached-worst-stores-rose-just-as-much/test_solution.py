import random
import unittest

from solution import (StoreWeek, effect_standard_error, holdout_program_effect,
                      make_store_qualities, mean, naive_program_effect, observe_week,
                      observe_week_after, split_treated_and_holdout, store_weeks,
                      worst_stores)

SEED = 106
STORE_COUNT = 10_000
NO_EFFECT = 0.0
REAL_EFFECT = 3.0


def simulate(true_effect: float) -> tuple[list[StoreWeek], list[StoreWeek]]:
    """Pick the worst 10%, coach a random half, observe next week. Returns (treated, holdout)."""
    rng = random.Random(SEED)
    qualities = make_store_qualities(rng, STORE_COUNT)
    before = observe_week(rng, qualities)
    treated_ids, holdout_ids = split_treated_and_holdout(worst_stores(before),
                                                         random.Random(SEED + 1))
    after = observe_week_after(rng, qualities, set(treated_ids), true_effect)
    return store_weeks(treated_ids, before, after), store_weeks(holdout_ids, before, after)


def within_two_standard_errors(estimate: float, truth: float, standard_error: float) -> bool:
    return abs(estimate - truth) <= 2 * standard_error


class ReproduceProblem(unittest.TestCase):
    def test_coaching_that_does_nothing_is_reported_as_a_big_improvement(self):
        treated, _ = simulate(NO_EFFECT)
        self.assertGreater(naive_program_effect(treated), 15.0)

    def test_uncoached_worst_stores_improve_just_as_much(self):
        _, holdout = simulate(NO_EFFECT)
        self.assertGreater(naive_program_effect(holdout), 15.0)

    def test_naive_report_overstates_a_real_effect_several_times_over(self):
        treated, _ = simulate(REAL_EFFECT)
        self.assertGreater(naive_program_effect(treated), 5 * REAL_EFFECT)


class FixWithRandomHoldout(unittest.TestCase):
    def test_useless_program_is_measured_as_about_zero(self):
        treated, holdout = simulate(NO_EFFECT)
        effect = holdout_program_effect(treated, holdout)
        self.assertTrue(within_two_standard_errors(effect, NO_EFFECT,
                                                   effect_standard_error(treated, holdout)))

    def test_real_effect_is_recovered(self):
        treated, holdout = simulate(REAL_EFFECT)
        effect = holdout_program_effect(treated, holdout)
        self.assertTrue(within_two_standard_errors(effect, REAL_EFFECT,
                                                   effect_standard_error(treated, holdout)))

    def test_standard_error_is_about_one_point_for_a_thousand_stores(self):
        treated, holdout = simulate(NO_EFFECT)
        self.assertAlmostEqual(effect_standard_error(treated, holdout), 0.9, delta=0.2)

    def test_split_uses_every_selected_store_exactly_once(self):
        treated, holdout = split_treated_and_holdout(list(range(11)), random.Random(1))
        self.assertEqual(sorted(treated + holdout), list(range(11)))
        self.assertFalse(set(treated) & set(holdout))

    def test_split_is_reproducible_with_the_same_seed(self):
        stores = list(range(50))
        self.assertEqual(split_treated_and_holdout(stores, random.Random(9)),
                         split_treated_and_holdout(stores, random.Random(9)))

    def test_two_stores_give_one_in_each_group(self):
        treated, holdout = split_treated_and_holdout([4, 8], random.Random(1))
        self.assertEqual((len(treated), len(holdout)), (1, 1))

    def test_one_selected_store_cannot_be_split(self):
        with self.assertRaises(ValueError):
            split_treated_and_holdout([4], random.Random(1))


class WorstStoreSelection(unittest.TestCase):
    def test_lowest_scores_are_selected_with_ties_broken_by_id(self):
        scores = {1: 50.0, 2: 40.0, 3: 40.0, 4: 90.0}
        self.assertEqual(worst_stores(scores, share=0.5), [2, 3])

    def test_at_least_one_store_is_selected(self):
        self.assertEqual(worst_stores({7: 10.0, 8: 20.0}, share=0.1), [7])

    def test_invalid_share_is_rejected(self):
        with self.assertRaises(ValueError):
            worst_stores({1: 10.0}, share=0.0)

    def test_empty_group_cannot_be_averaged(self):
        with self.assertRaises(ValueError):
            mean([])


if __name__ == "__main__":
    unittest.main()
