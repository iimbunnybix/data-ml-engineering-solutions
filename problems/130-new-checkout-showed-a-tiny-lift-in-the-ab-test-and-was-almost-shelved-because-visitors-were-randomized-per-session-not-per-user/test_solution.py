import unittest

from solution import (CONTROL, TREATMENT, TRUE_LIFT, Session, assign, bucket_of,
                      measured_lift, naive_assign, simulate_conversions, simulate_sessions,
                      users_who_saw_both)

EXPERIMENT = "checkout-v2"
USER_COUNT = 100_000
SESSION_SEED = 130
CONVERSION_SEED = 7


def run_experiment(assigner) -> tuple[list[Session], list, float]:
    """Simulate the test with one assignment function; returns sessions, variants, lift."""
    sessions = simulate_sessions(USER_COUNT, SESSION_SEED)
    variants = [assigner(session, EXPERIMENT) for session in sessions]
    conversions = simulate_conversions(sessions, variants, CONVERSION_SEED)
    return sessions, variants, measured_lift(variants, conversions)


class ReproduceProblem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions, cls.variants, cls.lift = run_experiment(naive_assign)

    def test_measured_lift_is_a_small_fraction_of_the_true_lift(self):
        self.assertAlmostEqual(self.lift, 0.0033, places=4)
        self.assertLess(self.lift, TRUE_LIFT / 4)

    def test_three_quarters_of_users_saw_both_checkouts(self):
        self.assertEqual(users_who_saw_both(self.sessions, self.variants), 75_397)

    def test_one_user_can_get_both_variants(self):
        variants = {naive_assign(Session(f"s-{number}", "u-1"), EXPERIMENT) for number in range(10)}
        self.assertEqual(variants, {CONTROL, TREATMENT})


class FixAssignsPerUser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions, cls.variants, cls.lift = run_experiment(assign)

    def test_measured_lift_matches_the_true_lift(self):
        self.assertAlmostEqual(self.lift, TRUE_LIFT, delta=0.002)

    def test_no_user_sees_both_checkouts(self):
        self.assertEqual(users_who_saw_both(self.sessions, self.variants), 0)

    def test_all_sessions_of_a_user_get_the_same_variant(self):
        variants = {assign(Session(f"s-{number}", "u-1"), EXPERIMENT) for number in range(10)}
        self.assertEqual(len(variants), 1)

    def test_split_is_roughly_fifty_fifty_across_users(self):
        treated = 0
        for number in range(USER_COUNT):
            if assign(Session("any", f"u-{number}"), EXPERIMENT) == TREATMENT:
                treated += 1
        self.assertAlmostEqual(treated / USER_COUNT, 0.5, delta=0.01)

    def test_logged_out_visitors_are_left_out(self):
        self.assertIsNone(assign(Session("s-anon", None), EXPERIMENT))

    def test_excluded_sessions_do_not_count_in_the_lift(self):
        variants = [TREATMENT, CONTROL, None]
        conversions = [True, False, True]
        self.assertEqual(measured_lift(variants, conversions), 1.0)

    def test_different_experiments_use_different_buckets(self):
        self.assertNotEqual(bucket_of("u-1", "checkout-v2"), bucket_of("u-1", "search-v3"))


if __name__ == "__main__":
    unittest.main()
