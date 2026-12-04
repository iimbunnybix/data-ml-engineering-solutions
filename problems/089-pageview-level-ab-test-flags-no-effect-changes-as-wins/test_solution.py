import random
import unittest

from solution import (UserActivity, aa_false_positive_rates, click_through_rate,
                      delta_method_variance, is_significant, naive_z_score,
                      pageview_variance, simulate_users, split_users,
                      user_level_z_score)

USER_COUNT = 5_000
POPULATION_SEED = 8
EXPERIMENTS = 1_000
EXPERIMENT_SEED = 1


def incident_population() -> list[UserActivity]:
    """The simulated site: 5,000 users with heavy-tailed browsing."""
    return simulate_users(USER_COUNT, POPULATION_SEED)


def users_with(pageviews: int, clicks_per_user: list[int], first_id: int = 0) -> list[UserActivity]:
    """Users who all saw the same number of pages, with the given clicks."""
    return [UserActivity(first_id + index, pageviews, clicks)
            for index, clicks in enumerate(clicks_per_user)]


class ReproduceProblem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.naive_rate, cls.user_rate = aa_false_positive_rates(
            incident_population(), EXPERIMENTS, EXPERIMENT_SEED)

    def test_pageview_level_test_flags_almost_half_of_aa_tests(self):
        self.assertAlmostEqual(self.naive_rate, 0.466, places=3)

    def test_pageview_level_rate_is_far_above_the_promised_five_percent(self):
        self.assertGreater(self.naive_rate, 0.05 * 5)

    def test_user_level_test_stays_near_five_percent(self):
        self.assertAlmostEqual(self.user_rate, 0.057, places=3)
        self.assertLess(self.user_rate, 0.08)


class FixUserLevelAnalysis(unittest.TestCase):
    def test_user_level_error_is_larger_when_heavy_users_dominate(self):
        control, variant = split_users(incident_population(), random.Random(3))
        self.assertGreater(delta_method_variance(control), 3 * pageview_variance(control))

    def test_one_pageview_per_user_gives_nearly_the_same_variance(self):
        # With no repeated pageviews there is no within-user correlation,
        # so both analyses should agree (up to n versus n - 1).
        users = users_with(1, [1] * 50 + [0] * 950)
        ratio = delta_method_variance(users) / pageview_variance(users)
        self.assertAlmostEqual(ratio, 1.0, places=2)

    def test_real_lift_spread_over_many_users_is_still_detected(self):
        control = users_with(10, [0] * 1_500 + [1] * 500)
        variant = users_with(10, [0] * 1_000 + [1] * 1_000, first_id=2_000)
        self.assertTrue(is_significant(user_level_z_score(control, variant)))

    def test_lift_from_one_heavy_user_is_not_significant_per_user(self):
        control = users_with(5, [0] * 999 + [1])
        variant = users_with(5, [0] * 999, first_id=1_000) + [UserActivity(9_999, 1_000, 300)]
        self.assertTrue(is_significant(naive_z_score(control, variant)))
        self.assertFalse(is_significant(user_level_z_score(control, variant)))

    def test_users_not_pageviews_are_randomised(self):
        users = incident_population()
        control, variant = split_users(users, random.Random(5))
        self.assertEqual(len(control) + len(variant), len(users))
        self.assertFalse({u.user_id for u in control} & {u.user_id for u in variant})


class EdgeCases(unittest.TestCase):
    def test_arm_without_pageviews_is_rejected(self):
        with self.assertRaises(ValueError):
            click_through_rate(users_with(0, [0, 0]))

    def test_arm_with_a_single_user_is_rejected(self):
        with self.assertRaises(ValueError):
            delta_method_variance(users_with(10, [2]))

    def test_simulation_is_deterministic_for_a_seed(self):
        self.assertEqual(simulate_users(100, 4), simulate_users(100, 4))


if __name__ == "__main__":
    unittest.main()
