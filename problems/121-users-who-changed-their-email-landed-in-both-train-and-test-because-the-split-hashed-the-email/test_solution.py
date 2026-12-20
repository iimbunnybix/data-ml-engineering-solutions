import random
import unittest

from solution import (
    TEST,
    TRAIN,
    Event,
    SplitRegistry,
    naive_split,
    stable_bucket,
    users_moved_train_to_test,
    users_on_both_sides,
)

USER_COUNT = 10_000
EMAIL_CHANGE_RATE = 0.08
SEED = 7


def build_history() -> tuple[list[Event], list[Event], int]:
    """Two monthly snapshots of event rows.

    January: one row per user with their original email.
    February: January's rows plus one new row per user; a seeded 8% of users
    changed their email, so their new row carries the new address.
    Returns (january_rows, february_rows, number_of_email_changers).
    """
    rng = random.Random(SEED)
    january = [Event(user_id, f"user{user_id}@example.com") for user_id in range(USER_COUNT)]
    february = list(january)
    changers = 0
    for user_id in range(USER_COUNT):
        email = f"user{user_id}@example.com"
        if rng.random() < EMAIL_CHANGE_RATE:
            email = f"user{user_id}.new@example.org"
            changers += 1
        february.append(Event(user_id, email))
    return january, february, changers


JANUARY, FEBRUARY, CHANGER_COUNT = build_history()


class ReproduceProblem(unittest.TestCase):
    def test_users_who_changed_email_appear_in_both_train_and_test(self):
        overlap = users_on_both_sides(naive_split(FEBRUARY))
        self.assertEqual(len(overlap), 268)

    def test_only_email_changers_can_leak(self):
        overlap = users_on_both_sides(naive_split(JANUARY))
        self.assertEqual(overlap, set())

    def test_last_months_training_users_move_into_this_months_test_set(self):
        moved = users_moved_train_to_test(naive_split(JANUARY), naive_split(FEBRUARY))
        self.assertEqual(len(moved), 135)

    def test_simulation_has_the_expected_number_of_email_changers(self):
        self.assertEqual(CHANGER_COUNT, 786)


class FixSplitByStableUserId(unittest.TestCase):
    def test_no_user_is_on_both_sides(self):
        registry = SplitRegistry()
        self.assertEqual(users_on_both_sides(registry.split(FEBRUARY)), set())

    def test_no_training_user_moves_into_test_between_runs(self):
        registry = SplitRegistry()
        january_sides = registry.split(JANUARY)
        february_sides = registry.split(FEBRUARY)
        self.assertEqual(users_moved_train_to_test(january_sides, february_sides), set())

    def test_test_share_is_close_to_twenty_percent(self):
        registry = SplitRegistry()
        registry.split(JANUARY)
        test_users = [side for side in registry.side_of_user.values() if side == TEST]
        self.assertAlmostEqual(len(test_users) / USER_COUNT, 0.20, delta=0.01)


class FixRegistryKeepsAssignments(unittest.TestCase):
    def test_raising_test_percent_does_not_move_existing_users(self):
        registry = SplitRegistry(test_percent=20)
        registry.split(JANUARY)
        before = dict(registry.side_of_user)
        registry.test_percent = 30
        registry.split(FEBRUARY)
        self.assertEqual(registry.side_of_user, before)

    def test_pure_hashing_with_new_percent_would_move_users(self):
        # Without the registry, raising the share re-buckets training users into test.
        moved = users_moved_train_to_test(
            naive_split(JANUARY, test_percent=20), naive_split(JANUARY, test_percent=30)
        )
        self.assertGreater(len(moved), 0)

    def test_new_user_after_change_uses_new_percent(self):
        registry = SplitRegistry(test_percent=0)
        self.assertEqual(registry.side_for(1), TRAIN)
        registry.test_percent = 100
        self.assertEqual(registry.side_for(1), TRAIN)
        self.assertEqual(registry.side_for(2), TEST)


class EdgeCases(unittest.TestCase):
    def test_bucket_is_deterministic(self):
        self.assertEqual(stable_bucket("user:42"), stable_bucket("user:42"))

    def test_bucket_is_in_range(self):
        for user_id in range(1000):
            self.assertTrue(0 <= stable_bucket(f"user:{user_id}") < 100)

    def test_empty_input_gives_empty_sides(self):
        self.assertEqual(SplitRegistry().split([]), {TRAIN: [], TEST: []})

    def test_email_case_change_alone_does_not_move_naive_rows(self):
        rows = [Event(1, "Ann@Example.com"), Event(1, "ann@example.com")]
        self.assertEqual(users_on_both_sides(naive_split(rows)), set())


if __name__ == "__main__":
    unittest.main()
