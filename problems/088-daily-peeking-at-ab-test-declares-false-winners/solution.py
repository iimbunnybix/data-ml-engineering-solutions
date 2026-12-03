"""Stop A/B tests early without inflating false positives.

The experimentation dashboard showed a p-value that updated every day, and
teams stopped a test (and shipped the variant) the first day it dipped below
0.05. Each daily look is another chance for noise to cross the line, so over
a 14-day test the real false-positive rate was several times the promised
5%: many "winning" variants were no better than control.

The fix plans the number of looks up front and spends the 5% error budget
across them (Bonferroni: each look uses alpha / looks), so the chance of ANY
false win over the whole test stays at or below 5%. A fixed-horizon test
that looks only once, at the end, is kept as the simplest correct option.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

ALPHA = 0.05


@dataclass(frozen=True)
class DailyTotals:
    """Cumulative visitors and conversions per arm at the end of one day."""

    visitors_a: int
    conversions_a: int
    visitors_b: int
    conversions_b: int


@dataclass(frozen=True)
class Decision:
    """Outcome of a test: which day it stopped and whether B was declared different."""

    stopped_on_day: int
    significant: bool


def z_statistic(totals: DailyTotals) -> float:
    """Pooled two-proportion z statistic for B versus A."""
    if totals.visitors_a == 0 or totals.visitors_b == 0:
        return 0.0
    rate_a = totals.conversions_a / totals.visitors_a
    rate_b = totals.conversions_b / totals.visitors_b
    pooled = ((totals.conversions_a + totals.conversions_b)
              / (totals.visitors_a + totals.visitors_b))
    # With zero (or all) conversions there is no variance and no evidence.
    if pooled in (0.0, 1.0):
        return 0.0
    standard_error = math.sqrt(pooled * (1 - pooled)
                               * (1 / totals.visitors_a + 1 / totals.visitors_b))
    return (rate_b - rate_a) / standard_error


def two_sided_threshold(alpha: float) -> float:
    """|z| above this value is significant at the given two-sided alpha."""
    return NormalDist().inv_cdf(1 - alpha / 2)


def naive_peeking_decision(days: list[DailyTotals]) -> Decision:
    """Original practice: stop on the first day with p < 0.05."""
    threshold = two_sided_threshold(ALPHA)
    for day_number, totals in enumerate(days, start=1):
        if abs(z_statistic(totals)) > threshold:
            return Decision(day_number, True)
    return Decision(len(days), False)


def fixed_horizon_decision(days: list[DailyTotals], planned_days: int) -> Decision:
    """Look once, after the planned sample is in."""
    if len(days) < planned_days:
        raise ValueError("test has not reached its planned length yet")
    final = days[planned_days - 1]
    return Decision(planned_days, abs(z_statistic(final)) > two_sided_threshold(ALPHA))


def sequential_decision(days: list[DailyTotals], planned_looks: int) -> Decision:
    """Daily looks with the alpha budget split evenly across planned looks.

    By the union bound, P(any look is a false positive) <= looks * alpha/looks
    = alpha, whatever the correlation between looks.
    """
    if planned_looks < 1:
        raise ValueError("planned_looks must be at least 1")
    if len(days) > planned_looks:
        # Extra looks would spend error budget that was never allocated.
        raise ValueError("more looks than planned; the error guarantee would not hold")
    threshold = two_sided_threshold(ALPHA / planned_looks)
    for day_number, totals in enumerate(days, start=1):
        if abs(z_statistic(totals)) > threshold:
            return Decision(day_number, True)
    return Decision(len(days), False)
