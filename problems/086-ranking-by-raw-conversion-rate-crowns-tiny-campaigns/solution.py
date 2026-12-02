"""Rank campaigns by a confidence bound on conversion rate, not the raw rate.

A marketing dashboard ranked ad campaigns by raw conversion rate
(conversions / clicks). A campaign with 3 clicks and 1 conversion shows 33%,
far above a proven campaign at 5% over 20,000 clicks, so the "top campaigns"
list was filled with tiny campaigns whose rates were mostly luck, and budget
moved to them. This module ranks by the lower end of the Wilson score
interval: the rate we are fairly confident the campaign at least achieves.
Small samples get wide intervals and a low bound, so they only rank high
once the data supports it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Campaigns with fewer clicks than this are shown as "not enough data" rather
# than ranked. With conversion rates of a few percent, even the Wilson bound of
# 1 conversion in 2 clicks (~9%) beats every proven campaign, so a floor on
# sample size is still needed for the very smallest campaigns.
MIN_CLICKS_TO_RANK = 100

# z for a two-sided 95% interval. Higher z = more caution about small samples.
Z_95 = 1.959964


@dataclass(frozen=True)
class CampaignStats:
    """Observed clicks and conversions for one campaign."""

    name: str
    clicks: int
    conversions: int

    def __post_init__(self) -> None:
        if self.clicks < 0 or self.conversions < 0:
            raise ValueError(f"{self.name}: counts must be non-negative")
        if self.conversions > self.clicks:
            raise ValueError(f"{self.name}: more conversions than clicks")


# --- Original dashboard: sort by raw rate -----------------------------------

def raw_rate(stats: CampaignStats) -> float:
    """Conversions per click. Campaigns with no clicks get 0."""
    if stats.clicks == 0:
        return 0.0
    return stats.conversions / stats.clicks


def naive_top_campaigns(campaigns: list[CampaignStats], count: int) -> list[CampaignStats]:
    """Highest raw conversion rate first."""
    return sorted(campaigns, key=raw_rate, reverse=True)[:count]


# --- Fixed dashboard: sort by Wilson lower bound ----------------------------

def wilson_lower_bound(conversions: int, clicks: int, z: float = Z_95) -> float:
    """Lower end of the Wilson score interval for a binomial proportion.

    Unlike "rate minus z * standard error", Wilson stays inside [0, 1] and
    behaves well for 0 or 100% observed rates and for small samples.
    With no clicks there is no evidence at all, so the bound is 0.
    """
    if clicks == 0:
        return 0.0
    observed = conversions / clicks
    z_squared = z * z
    centre = observed + z_squared / (2 * clicks)
    margin = z * math.sqrt(observed * (1 - observed) / clicks + z_squared / (4 * clicks * clicks))
    denominator = 1 + z_squared / clicks
    # Clamp tiny negative results caused by floating-point rounding.
    return max(0.0, (centre - margin) / denominator)


def confidence_score(stats: CampaignStats) -> float:
    """The ranking key: rate we are ~97.5% sure the campaign at least has."""
    return wilson_lower_bound(stats.conversions, stats.clicks)


def has_enough_data(stats: CampaignStats, min_clicks: int = MIN_CLICKS_TO_RANK) -> bool:
    """True when the campaign has enough clicks to be ranked at all."""
    return stats.clicks >= min_clicks


def ranking_key(stats: CampaignStats) -> tuple[float, str]:
    """Sort key: highest Wilson lower bound first, name breaks ties."""
    return (-confidence_score(stats), stats.name)


def top_campaigns(campaigns: list[CampaignStats], count: int,
                  min_clicks: int = MIN_CLICKS_TO_RANK) -> list[CampaignStats]:
    """Campaigns with enough data, best Wilson lower bound first."""
    eligible = [stats for stats in campaigns if has_enough_data(stats, min_clicks)]
    return sorted(eligible, key=ranking_key)[:count]


def needs_more_data(campaigns: list[CampaignStats],
                    min_clicks: int = MIN_CLICKS_TO_RANK) -> list[CampaignStats]:
    """Campaigns too small to rank, so the dashboard can list them separately."""
    small = [stats for stats in campaigns if not has_enough_data(stats, min_clicks)]
    return sorted(small, key=lambda stats: stats.name)
