"""Alert on feature drift that matters, not on drift that is merely detectable.

A feature monitor compared each day's values with the training sample using a
two-sample Kolmogorov-Smirnov test and alerted when the p-value was below
0.01. With hundreds of thousands of rows a day, even a harmless shift of a
few percent of a standard deviation gives a tiny p-value, so the monitor
alerted on most features every day. The team muted the channel and missed a
real break. The fix alerts on the size of the difference (the KS statistic,
the largest gap between the two cumulative distributions) and uses the
p-value only to ignore differences that small samples produce by chance.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

P_VALUE_ALPHA = 0.01        # the original rule: "significant" means p < 0.01
MIN_KS_STATISTIC = 0.10     # a 10-point gap between the two CDFs is worth a look
MIN_SAMPLE_SIZE = 100       # below this, distributions are too noisy to judge
SERIES_TERMS = 100          # terms of the Kolmogorov series; it converges fast


@dataclass(frozen=True)
class DriftResult:
    ks_statistic: float
    p_value: float
    alert: bool
    reason: str


def ks_statistic(reference: list[float], current: list[float]) -> float:
    """Largest vertical gap between the two empirical CDFs.

    Walks both sorted samples together; at each distinct value, compares the
    fraction of each sample that is <= that value.
    """
    left = sorted(reference)
    right = sorted(current)
    left_index = right_index = 0
    largest_gap = 0.0
    while left_index < len(left) and right_index < len(right):
        value = min(left[left_index], right[right_index])
        # Step past every copy of this value in both samples, so ties are
        # counted on both sides before comparing.
        while left_index < len(left) and left[left_index] == value:
            left_index += 1
        while right_index < len(right) and right[right_index] == value:
            right_index += 1
        gap = abs(left_index / len(left) - right_index / len(right))
        largest_gap = max(largest_gap, gap)
    return largest_gap


def ks_p_value(statistic: float, reference_size: int, current_size: int) -> float:
    """Asymptotic two-sided p-value for the two-sample KS test.

    Uses the Kolmogorov distribution with Stephens' small-sample correction
    (as in Numerical Recipes): good enough for monitoring decisions.
    """
    effective_size = reference_size * current_size / (reference_size + current_size)
    root = math.sqrt(effective_size)
    scaled = (root + 0.12 + 0.11 / root) * statistic
    if scaled < 0.2:
        return 1.0
    total = 0.0
    for term in range(1, SERIES_TERMS + 1):
        sign = 1 if term % 2 == 1 else -1
        total += sign * math.exp(-2.0 * term * term * scaled * scaled)
    return min(1.0, max(0.0, 2.0 * total))


def naive_check(reference: list[float], current: list[float]) -> DriftResult:
    """Original rule: alert whenever the difference is statistically significant."""
    statistic = ks_statistic(reference, current)
    p_value = ks_p_value(statistic, len(reference), len(current))
    alert = p_value < P_VALUE_ALPHA
    return DriftResult(statistic, p_value, alert, "p-value below alpha" if alert else "ok")


def check_drift(reference: list[float], current: list[float]) -> DriftResult:
    """Fixed rule: the gap must be large AND unlikely to be sampling noise."""
    if len(reference) < MIN_SAMPLE_SIZE or len(current) < MIN_SAMPLE_SIZE:
        return DriftResult(0.0, 1.0, False, "not enough data to judge")
    statistic = ks_statistic(reference, current)
    p_value = ks_p_value(statistic, len(reference), len(current))
    if statistic < MIN_KS_STATISTIC:
        return DriftResult(statistic, p_value, False, "shift too small to matter")
    if p_value >= P_VALUE_ALPHA:
        return DriftResult(statistic, p_value, False, "gap could be sampling noise")
    return DriftResult(statistic, p_value, True, "large, significant shift")


def normal_sample(rng: random.Random, size: int, mean: float, std_dev: float) -> list[float]:
    """Deterministic normal draws for the simulation."""
    values = []
    for _ in range(size):
        values.append(rng.gauss(mean, std_dev))
    return values
