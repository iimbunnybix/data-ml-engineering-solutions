"""Measure an intervention on "the worst performers" against a random holdout, not before/after.

Operations picked the 10% of stores with the lowest weekly satisfaction score,
coached them, and reported a big jump the next week. But a weekly score is
true quality plus noise, and the bottom 10% were mostly stores that had an
unlucky week. Next week their noise is average again, so their scores rise
with or without coaching: regression to the mean. This module keeps the
before/after report and fixes it by randomly holding out half of the selected
stores and crediting the program only with the difference between the groups.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

# Simulated chain: stable store quality plus week-to-week noise.
QUALITY_MEAN = 70.0
QUALITY_STDDEV = 8.0
WEEKLY_NOISE_STDDEV = 12.0
SELECTION_SHARE = 0.10   # coach the worst 10% of stores
HOLDOUT_SHARE = 0.5      # half of the selected stores wait one cycle


@dataclass(frozen=True)
class StoreWeek:
    """One store's satisfaction score in the week used to pick stores, and the week after."""

    store_id: int
    score_before: float
    score_after: float


def worst_stores(scores: dict[int, float], share: float = SELECTION_SHARE) -> list[int]:
    """Store ids with the lowest scores; ties broken by id so selection is stable."""
    if not 0 < share <= 1:
        raise ValueError(f"share must be in (0, 1], got {share}")
    count = max(1, int(len(scores) * share))
    ordered = sorted(scores, key=lambda store_id: (scores[store_id], store_id))
    return ordered[:count]


def mean(values: list[float]) -> float:
    """Arithmetic mean that refuses empty input instead of dividing by zero."""
    if not values:
        raise ValueError("cannot average an empty group")
    return sum(values) / len(values)


def average_change(weeks: list[StoreWeek]) -> float:
    """Mean of (after - before) over a group of stores."""
    return mean([week.score_after - week.score_before for week in weeks])


def naive_program_effect(treated: list[StoreWeek]) -> float:
    """Original report: how much the coached stores improved, with nothing to compare against."""
    return average_change(treated)


def split_treated_and_holdout(store_ids: list[int], rng: random.Random,
                              holdout_share: float = HOLDOUT_SHARE) -> tuple[list[int], list[int]]:
    """Randomly assign selected stores to coaching now or a holdout group.

    Both groups were chosen by the same "worst score" rule, so both regress to
    the mean by the same expected amount. Randomising is what makes them
    comparable; letting managers pick would bring back selection bias.
    """
    if len(store_ids) < 2:
        raise ValueError("need at least two selected stores to form both groups")
    shuffled = list(store_ids)
    rng.shuffle(shuffled)
    holdout_count = max(1, min(len(shuffled) - 1, round(len(shuffled) * holdout_share)))
    return sorted(shuffled[holdout_count:]), sorted(shuffled[:holdout_count])


def holdout_program_effect(treated: list[StoreWeek], holdout: list[StoreWeek]) -> float:
    """Fixed report: improvement of coached stores minus improvement of held-out stores."""
    # Subtracting the holdout's change removes regression to the mean, which
    # both groups share, and leaves only what coaching added.
    return average_change(treated) - average_change(holdout)


def variance(values: list[float]) -> float:
    """Sample variance (n - 1 in the denominator)."""
    if len(values) < 2:
        raise ValueError("need at least two values for a variance")
    centre = mean(values)
    return sum((value - centre) ** 2 for value in values) / (len(values) - 1)


def effect_standard_error(treated: list[StoreWeek], holdout: list[StoreWeek]) -> float:
    """Standard error of the holdout effect, so the report can say how sure it is.

    A holdout estimate is noisy; reporting effect +/- 2 standard errors stops
    a lucky draw from being presented as a precise number.
    """
    treated_changes = [week.score_after - week.score_before for week in treated]
    holdout_changes = [week.score_after - week.score_before for week in holdout]
    return (variance(treated_changes) / len(treated_changes)
            + variance(holdout_changes) / len(holdout_changes)) ** 0.5


def make_store_qualities(rng: random.Random, store_count: int) -> dict[int, float]:
    """Each store's true, stable satisfaction level."""
    return {store_id: rng.gauss(QUALITY_MEAN, QUALITY_STDDEV) for store_id in range(store_count)}


def observe_week(rng: random.Random, qualities: dict[int, float]) -> dict[int, float]:
    """One week's measured score per store: true quality plus independent noise."""
    return {store_id: quality + rng.gauss(0.0, WEEKLY_NOISE_STDDEV)
            for store_id, quality in qualities.items()}


def observe_week_after(rng: random.Random, qualities: dict[int, float], coached: set[int],
                       true_effect: float) -> dict[int, float]:
    """The week after selection: fresh noise for everyone, plus the real effect for coached stores."""
    after = observe_week(rng, qualities)
    for store_id in coached:
        after[store_id] += true_effect
    return after


def store_weeks(store_ids: list[int], before: dict[int, float],
                after: dict[int, float]) -> list[StoreWeek]:
    """Pair each store's before and after scores."""
    return [StoreWeek(store_id, before[store_id], after[store_id]) for store_id in store_ids]
