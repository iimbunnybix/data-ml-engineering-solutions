import random
import unittest

from solution import (MIN_PROPENSITY, ClickCounts, estimate_propensities, ips_item_ctr,
                      merge_logs, naive_item_ctr, rank_items, record)

# The legacy ranking shows item-0 first and item-9 last.
LEGACY_ORDER = [f"item-{number}" for number in range(10)]
# Chance a user clicks an item once they have looked at it. The legacy order
# put the five best items at the bottom of the page.
TRUE_RELEVANCE = {
    "item-0": 0.20, "item-1": 0.18, "item-2": 0.16, "item-3": 0.14, "item-4": 0.12,
    "item-5": 0.26, "item-6": 0.33, "item-7": 0.40, "item-8": 0.47, "item-9": 0.54,
}
NORMAL_SESSIONS = 90_000
RANDOMIZED_SESSIONS = 10_000    # 10% of traffic sees a shuffled page


def examine_probability(position: int) -> float:
    """Users look at the result in position p with probability 1/p."""
    return 1.0 / position


def simulate(sessions: int, shuffle: bool, rng: random.Random) -> dict:
    """Show the page `sessions` times and log impressions and clicks."""
    log = {}
    for _ in range(sessions):
        page = list(LEGACY_ORDER)
        if shuffle:
            rng.shuffle(page)
        for position, item_id in enumerate(page, start=1):
            examined = rng.random() < examine_probability(position)
            clicked = examined and rng.random() < TRUE_RELEVANCE[item_id]
            record(log, item_id, position, clicked)
    return log


def true_ranking() -> list[str]:
    return rank_items(TRUE_RELEVANCE)


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = random.Random(42)
        cls.normal_log = simulate(NORMAL_SESSIONS, shuffle=False, rng=rng)
        cls.randomized_log = simulate(RANDOMIZED_SESSIONS, shuffle=True, rng=rng)
        cls.full_log = merge_logs(cls.normal_log, cls.randomized_log)


class ReproduceProblem(Fixture):
    def test_click_rate_ranking_keeps_the_legacy_top_two(self):
        ranking = rank_items(naive_item_ctr(self.full_log))
        self.assertEqual(ranking[:2], LEGACY_ORDER[:2])

    def test_best_item_is_ranked_below_a_much_worse_top_item(self):
        scores = naive_item_ctr(self.full_log)
        # item-9 is clicked 2.7x as often when seen, yet scores lower.
        self.assertLess(scores["item-9"], scores["item-0"])


class FixInversePropensityScoring(Fixture):
    def test_propensities_from_randomized_traffic_match_one_over_position(self):
        propensities = estimate_propensities(self.randomized_log)
        for position in (2, 5, 10):
            self.assertAlmostEqual(propensities[position], 1.0 / position, delta=0.03)

    def test_debiased_ranking_recovers_the_true_top_three(self):
        propensities = estimate_propensities(self.randomized_log)
        ranking = rank_items(ips_item_ctr(self.full_log, propensities))
        self.assertEqual(ranking[:3], true_ranking()[:3])

    def test_debiased_scores_are_close_to_true_relevance(self):
        propensities = estimate_propensities(self.randomized_log)
        scores = ips_item_ctr(self.full_log, propensities)
        for item_id, relevance in TRUE_RELEVANCE.items():
            self.assertAlmostEqual(scores[item_id], relevance, delta=0.06)


class FixEdgeCases(unittest.TestCase):
    def test_rarely_examined_position_is_clipped_to_minimum_propensity(self):
        log = {}
        log[("a", 1)] = ClickCounts(impressions=1_000, clicks=100)
        log[("a", 30)] = ClickCounts(impressions=1_000, clicks=1)
        propensities = estimate_propensities(log)
        self.assertEqual(propensities[30], MIN_PROPENSITY)

    def test_randomized_log_without_top_clicks_is_rejected(self):
        log = {("a", 1): ClickCounts(impressions=10, clicks=0)}
        with self.assertRaises(ValueError):
            estimate_propensities(log)

    def test_position_without_estimate_is_rejected(self):
        log = {("a", 12): ClickCounts(impressions=10, clicks=1)}
        with self.assertRaises(ValueError):
            ips_item_ctr(log, {1: 1.0})

    def test_item_always_at_top_keeps_its_plain_click_rate(self):
        log = {("a", 1): ClickCounts(impressions=200, clicks=30)}
        self.assertAlmostEqual(ips_item_ctr(log, {1: 1.0})["a"], 0.15)

    def test_tied_scores_are_ordered_by_item_id(self):
        self.assertEqual(rank_items({"b": 0.1, "a": 0.1}), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
