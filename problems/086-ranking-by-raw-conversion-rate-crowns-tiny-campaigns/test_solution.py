import random
import unittest

from solution import (CampaignStats, MIN_CLICKS_TO_RANK, naive_top_campaigns, needs_more_data,
                      raw_rate, top_campaigns, wilson_lower_bound)

TOP_N = 10


def make_campaigns(count: int = 300, seed: int = 11) -> tuple[list[CampaignStats], dict[str, float]]:
    """Half tiny, half large campaigns with true rates of 1-8%.

    Returns the observed stats and the hidden true rate of each campaign.
    """
    rng = random.Random(seed)
    campaigns = []
    true_rates = {}
    for index in range(count):
        true_rate = rng.uniform(0.01, 0.08)
        clicks = rng.choice([rng.randint(1, 30), rng.randint(1_000, 30_000)])
        conversions = 0
        for _ in range(clicks):
            if rng.random() < true_rate:
                conversions += 1
        stats = CampaignStats(f"c{index:03d}", clicks, conversions)
        campaigns.append(stats)
        true_rates[stats.name] = true_rate
    return campaigns, true_rates


def mean_true_rate(chosen: list[CampaignStats], true_rates: dict[str, float]) -> float:
    return sum(true_rates[stats.name] for stats in chosen) / len(chosen)


class ReproduceProblem(unittest.TestCase):
    def test_tiny_campaign_outranks_proven_campaign(self):
        tiny = CampaignStats("tiny", clicks=3, conversions=1)
        proven = CampaignStats("proven", clicks=20_000, conversions=1_000)
        self.assertEqual(naive_top_campaigns([proven, tiny], 1), [tiny])

    def test_naive_top_ten_is_all_tiny_campaigns(self):
        campaigns, _ = make_campaigns()
        top = naive_top_campaigns(campaigns, TOP_N)
        self.assertTrue(all(stats.clicks <= 30 for stats in top))

    def test_naive_top_ten_shows_21_percent_but_is_really_about_average(self):
        campaigns, true_rates = make_campaigns()
        top = naive_top_campaigns(campaigns, TOP_N)
        shown = sum(raw_rate(stats) for stats in top) / TOP_N
        self.assertAlmostEqual(shown, 0.210, places=3)
        self.assertAlmostEqual(mean_true_rate(top, true_rates), 0.057, places=3)


class FixWilsonLowerBoundRanking(unittest.TestCase):
    def test_proven_campaign_outranks_tiny_campaign(self):
        tiny = CampaignStats("tiny", clicks=150, conversions=12)
        proven = CampaignStats("proven", clicks=20_000, conversions=1_700)
        # 8.0% on 150 clicks vs 8.5% on 20,000: same ballpark, far less evidence.
        self.assertEqual(top_campaigns([tiny, proven], 1), [proven])

    def test_fixed_top_ten_has_higher_true_rate(self):
        campaigns, true_rates = make_campaigns()
        top = top_campaigns(campaigns, TOP_N)
        self.assertAlmostEqual(mean_true_rate(top, true_rates), 0.077, places=3)

    def test_campaigns_below_click_floor_are_listed_separately(self):
        campaigns, _ = make_campaigns()
        small = needs_more_data(campaigns)
        self.assertEqual(len(small), 146)
        self.assertTrue(all(stats.clicks < MIN_CLICKS_TO_RANK for stats in small))

    def test_ties_are_broken_by_name(self):
        first = CampaignStats("b", 1_000, 50)
        second = CampaignStats("a", 1_000, 50)
        self.assertEqual(top_campaigns([first, second], 2), [second, first])


class WilsonBound(unittest.TestCase):
    def test_bound_is_below_observed_rate(self):
        self.assertLess(wilson_lower_bound(1_000, 20_000), 0.05)

    def test_bound_tightens_with_more_data(self):
        self.assertLess(wilson_lower_bound(5, 100), wilson_lower_bound(500, 10_000))

    def test_zero_conversions_gives_zero(self):
        self.assertAlmostEqual(wilson_lower_bound(0, 1_000), 0.0, places=12)

    def test_all_converted_stays_below_one(self):
        self.assertLess(wilson_lower_bound(10, 10), 1.0)

    def test_no_clicks_gives_zero(self):
        self.assertEqual(wilson_lower_bound(0, 0), 0.0)

    def test_more_conversions_than_clicks_is_rejected(self):
        with self.assertRaises(ValueError):
            CampaignStats("bad", clicks=2, conversions=3)


if __name__ == "__main__":
    unittest.main()
