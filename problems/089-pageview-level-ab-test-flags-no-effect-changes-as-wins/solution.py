"""Click-through A/B tests analysed per pageview declare wins that do not exist.

Users are randomised into control or variant, but the original analysis ran a
two-proportion z-test on pageviews, as if every pageview were an independent
coin flip. Pageviews of one user are not independent: a heavy user who likes
clicking contributes hundreds of similar pageviews to one arm. The z-test's
standard error is far too small, so A/A tests (no change at all) come out
"significant" much more often than the promised 5%.

The fix analyses at the unit of randomisation: each user contributes one
(clicks, pageviews) pair, and the standard error of the click-through ratio
comes from the delta method over users. A seeded A/A simulation compares
the false-positive rate of both analyses.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

Z_CRITICAL_TWO_SIDED_5_PERCENT = 1.959964
PAGEVIEW_PARETO_SHAPE = 1.5      # heavy tail: a few users have very many pageviews
MIN_PAGEVIEWS_SCALE = 5          # every user sees at least 5 pages
MAX_PAGEVIEWS_PER_USER = 2_000   # cap obvious bots, as the real pipeline does
CLICK_PROPENSITY_ALPHA = 1.0     # Beta(1, 19): users differ, average CTR 5%
CLICK_PROPENSITY_BETA = 19.0


@dataclass(frozen=True)
class UserActivity:
    """Everything one user did during the test: the unit that was randomised."""

    user_id: int
    pageviews: int
    clicks: int


def simulate_users(user_count: int, seed: int) -> list[UserActivity]:
    """Users with heavy-tailed pageview counts and their own click propensity."""
    rng = random.Random(seed)
    users = []
    for user_id in range(user_count):
        heavy_tail = rng.paretovariate(PAGEVIEW_PARETO_SHAPE)
        pageviews = min(int(MIN_PAGEVIEWS_SCALE * heavy_tail), MAX_PAGEVIEWS_PER_USER)
        # Each user has a personal click rate; this is what makes their
        # pageviews correlated with each other.
        propensity = rng.betavariate(CLICK_PROPENSITY_ALPHA, CLICK_PROPENSITY_BETA)
        clicks = 0
        for _ in range(pageviews):
            if rng.random() < propensity:
                clicks += 1
        users.append(UserActivity(user_id, pageviews, clicks))
    return users


def split_users(users: list[UserActivity], rng: random.Random) -> tuple[list[UserActivity], list[UserActivity]]:
    """Randomise users (not pageviews) into control and variant, 50/50."""
    control, variant = [], []
    for user in users:
        if rng.random() < 0.5:
            control.append(user)
        else:
            variant.append(user)
    return control, variant


def click_through_rate(users: list[UserActivity]) -> float:
    """Total clicks over total pageviews for one arm."""
    total_views = sum(user.pageviews for user in users)
    total_clicks = sum(user.clicks for user in users)
    if total_views == 0:
        raise ValueError("arm has no pageviews")
    return total_clicks / total_views


# --- Original analysis: every pageview treated as independent -------------------

def pageview_variance(users: list[UserActivity]) -> float:
    """Binomial variance of the CTR, pretending pageviews are independent."""
    rate = click_through_rate(users)
    total_views = sum(user.pageviews for user in users)
    return rate * (1 - rate) / total_views


def naive_z_score(control: list[UserActivity], variant: list[UserActivity]) -> float:
    """Two-proportion z-test on pageviews (the original dashboard)."""
    difference = click_through_rate(variant) - click_through_rate(control)
    return difference / math.sqrt(pageview_variance(control) + pageview_variance(variant))


# --- Fixed analysis: one observation per user -----------------------------------

def delta_method_variance(users: list[UserActivity]) -> float:
    """Variance of sum(clicks) / sum(pageviews) with users as the sample.

    The ratio of two per-user means; the delta method linearises it as
    mean of (clicks - rate * pageviews) / mean pageviews, whose variance
    reflects how much whole users differ, heavy users included.
    """
    user_count = len(users)
    if user_count < 2:
        raise ValueError("need at least two users per arm")
    rate = click_through_rate(users)
    mean_views = sum(user.pageviews for user in users) / user_count
    sum_squares = 0.0
    for user in users:
        residual = user.clicks - rate * user.pageviews
        sum_squares += residual * residual
    residual_variance = sum_squares / (user_count - 1)
    return residual_variance / (user_count * mean_views * mean_views)


def user_level_z_score(control: list[UserActivity], variant: list[UserActivity]) -> float:
    """z-test on the CTR difference with a user-level (delta method) error."""
    difference = click_through_rate(variant) - click_through_rate(control)
    return difference / math.sqrt(delta_method_variance(control) + delta_method_variance(variant))


def is_significant(z_score: float) -> bool:
    """Two-sided test at the 5% level."""
    return abs(z_score) > Z_CRITICAL_TWO_SIDED_5_PERCENT


def aa_false_positive_rates(users: list[UserActivity], experiment_count: int,
                            seed: int) -> tuple[float, float]:
    """Re-randomise the same users many times; nothing differs between arms.

    Returns (naive rate, user-level rate) of experiments called significant.
    A correct test should be close to 5%.
    """
    rng = random.Random(seed)
    naive_hits = 0
    user_level_hits = 0
    for _ in range(experiment_count):
        control, variant = split_users(users, rng)
        if is_significant(naive_z_score(control, variant)):
            naive_hits += 1
        if is_significant(user_level_z_score(control, variant)):
            user_level_hits += 1
    return naive_hits / experiment_count, user_level_hits / experiment_count
