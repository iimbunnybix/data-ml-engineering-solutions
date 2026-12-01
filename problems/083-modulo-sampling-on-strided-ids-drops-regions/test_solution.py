import unittest

from solution import (BUCKET_COUNT, User, in_sample, make_user_id, naive_sample_users,
                      region_shares, sample_bucket, sample_users)

# Region index is the shard number baked into every id; counts are users per region.
REGIONS = [("US", 0, 40_000), ("EU", 1, 30_000), ("APAC", 2, 20_000), ("LATAM", 3, 10_000)]
SHARE_TOLERANCE = 0.02   # absolute; a 10k-user sample has a share std of about 0.005


def make_population() -> list[User]:
    """100,000 users whose ids come from per-region sequences with stride 4."""
    users = []
    for region, region_index, count in REGIONS:
        for sequence in range(count):
            users.append(User(make_user_id(sequence, region_index), region))
    return users


POPULATION = make_population()


def ids(users: list[User]) -> set[int]:
    return {user.user_id for user in users}


class ReproduceProblem(unittest.TestCase):
    def test_modulo_sample_has_no_eu_or_latam_users(self):
        shares = region_shares(naive_sample_users(POPULATION))
        self.assertNotIn("EU", shares)
        self.assertNotIn("LATAM", shares)

    def test_modulo_sample_doubles_apac_share(self):
        shares = region_shares(naive_sample_users(POPULATION))
        # Measured: APAC is 20% of users but 33.3% of the sample (US 66.7%).
        self.assertAlmostEqual(shares["APAC"], 1 / 3, places=3)
        self.assertAlmostEqual(region_shares(POPULATION)["APAC"], 0.20)

    def test_modulo_sample_is_not_even_ten_percent(self):
        # Measured: 12,000 users (12%), all from the two even-numbered regions.
        self.assertEqual(len(naive_sample_users(POPULATION)), 12_000)


class FixSaltedHashSample(unittest.TestCase):
    def test_every_region_share_matches_the_population(self):
        expected = region_shares(POPULATION)
        actual = region_shares(sample_users(POPULATION, 0.10))
        for region, share in expected.items():
            self.assertAlmostEqual(actual[region], share, delta=SHARE_TOLERANCE, msg=region)

    def test_sample_size_is_close_to_the_requested_rate(self):
        size = len(sample_users(POPULATION, 0.10))
        self.assertAlmostEqual(size / len(POPULATION), 0.10, delta=0.005)

    def test_same_user_gets_the_same_bucket_on_every_run(self):
        # A fixed value proves the bucket does not depend on PYTHONHASHSEED.
        self.assertEqual(sample_bucket(12345), sample_bucket(12345))
        self.assertEqual(sample_bucket(12345, "salt-a"), sample_bucket(12345, "salt-a"))
        self.assertEqual(sample_bucket(0, "pinned"), 5_413)

    def test_raising_the_rate_only_adds_users(self):
        small = ids(sample_users(POPULATION, 0.10))
        large = ids(sample_users(POPULATION, 0.20))
        self.assertTrue(small <= large)

    def test_different_salts_give_independent_samples(self):
        first = ids(sample_users(POPULATION, 0.10, salt="analytics-user-sample-v1"))
        second = ids(sample_users(POPULATION, 0.10, salt="holdout-2026"))
        # Independent 10% samples overlap on about 10% of each other.
        overlap = len(first & second) / len(first)
        self.assertAlmostEqual(overlap, 0.10, delta=0.02)

    def test_rate_zero_selects_nobody_and_rate_one_selects_everybody(self):
        self.assertEqual(sample_users(POPULATION[:1_000], 0), [])
        self.assertEqual(len(sample_users(POPULATION[:1_000], 1)), 1_000)

    def test_buckets_are_in_range(self):
        for user in POPULATION[:1_000]:
            self.assertTrue(0 <= sample_bucket(user.user_id) < BUCKET_COUNT)

    def test_invalid_rates_are_rejected(self):
        for bad_rate in (-0.1, 1.5, float("nan")):
            with self.assertRaises(ValueError):
                in_sample(1, bad_rate)
        with self.assertRaises(TypeError):
            in_sample(1, "0.1")

    def test_invalid_user_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            sample_bucket(-4)
        with self.assertRaises(TypeError):
            sample_bucket(True)
        with self.assertRaises(TypeError):
            sample_bucket("42")

    def test_empty_salt_is_rejected(self):
        with self.assertRaises(ValueError):
            sample_bucket(1, "")

    def test_empty_population_has_no_shares(self):
        self.assertEqual(region_shares([]), {})


if __name__ == "__main__":
    unittest.main()
