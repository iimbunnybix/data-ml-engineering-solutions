import random
import statistics
import unittest

from solution import NaiveRunningStats, RunningStats, click_spread_ms, looks_like_bot

# 2026-01-01T00:00:00Z in epoch milliseconds.
SESSION_START_MS = 1_767_225_600_000


def human_clicks(seed: int, count: int = 50, over_ms: float = 2000.0) -> list[float]:
    """Clicks spread over a couple of seconds, like a person browsing."""
    rng = random.Random(seed)
    return [SESSION_START_MS + rng.uniform(0, over_ms) for _ in range(count)]


def bot_burst(count: int = 20) -> list[float]:
    """A script firing all its requests within about 20 milliseconds."""
    return [SESSION_START_MS + index for index in range(count)]


def relative_error(actual: float, exact: float) -> float:
    return abs(actual - exact) / exact


def aggregate(stats_class, clicks: list[float]):
    stats = stats_class()
    for click in clicks:
        stats.add(click)
    return stats


class ReproduceProblem(unittest.TestCase):
    def test_raw_sum_of_squares_formula_goes_negative(self):
        stats = aggregate(NaiveRunningStats, human_clicks(seed=7))
        raw = stats.total_of_squares / stats.count - (stats.total / stats.count) ** 2
        self.assertLess(raw, 0)

    def test_human_session_is_flagged_as_a_bot(self):
        stats = aggregate(NaiveRunningStats, human_clicks(seed=7))
        self.assertEqual(click_spread_ms(stats), 0.0)
        self.assertTrue(looks_like_bot(stats))


class FixWelfordVariance(unittest.TestCase):
    def test_spread_matches_exact_calculation(self):
        clicks = human_clicks(seed=7)
        stats = aggregate(RunningStats, clicks)
        self.assertLess(relative_error(stats.variance(), statistics.pvariance(clicks)), 1e-6)

    def test_human_sessions_are_not_flagged(self):
        for seed in range(20):
            self.assertFalse(looks_like_bot(aggregate(RunningStats, human_clicks(seed))))

    def test_bot_burst_is_still_flagged(self):
        stats = aggregate(RunningStats, bot_burst())
        self.assertAlmostEqual(click_spread_ms(stats), statistics.pstdev(bot_burst()), places=6)
        self.assertTrue(looks_like_bot(stats))

    def test_single_click_has_zero_spread(self):
        self.assertEqual(aggregate(RunningStats, [SESSION_START_MS]).variance(), 0.0)

    def test_identical_timestamps_have_zero_spread(self):
        self.assertEqual(aggregate(RunningStats, [SESSION_START_MS] * 5).variance(), 0.0)


class FixMergeAcrossPartitions(unittest.TestCase):
    def test_merged_partitions_equal_one_pass(self):
        clicks = human_clicks(seed=3, count=60)
        left = aggregate(RunningStats, clicks[:25])
        right = aggregate(RunningStats, clicks[25:])
        merged = left.merge(right)
        self.assertEqual(merged.count, 60)
        self.assertLess(relative_error(merged.variance(), statistics.pvariance(clicks)), 1e-6)

    def test_merging_with_an_empty_partition_changes_nothing(self):
        stats = aggregate(RunningStats, human_clicks(seed=4))
        merged = RunningStats().merge(stats).merge(RunningStats())
        self.assertEqual((merged.count, merged.mean), (stats.count, stats.mean))
        self.assertAlmostEqual(merged.variance(), stats.variance())


if __name__ == "__main__":
    unittest.main()
