"""Compute running variance without catastrophic cancellation (Welford).

A streaming bot filter keeps, per session, a running count, sum and sum of
squares of click timestamps (epoch milliseconds) and computes the spread as
sqrt(E[x^2] - E[x]^2). Timestamps are about 1.8e12, so their squares are about
3e24, where one float64 step is hundreds of millions. Subtracting two such huge,
almost equal numbers leaves rounding noise: the "variance" came out negative,
was clamped to 0, and every human session looked like a bot firing all its
clicks in the same millisecond.

The fix uses Welford's algorithm: keep the running mean and the sum of squared
distances from it (M2). It never squares the large raw values, so the result is
accurate. ``merge`` combines partial results from different partitions exactly
(Chan et al.), which a streaming job needs.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# A session whose clicks are spread less than this is treated as scripted.
BOT_SPREAD_THRESHOLD_MS = 50.0


@dataclass
class NaiveRunningStats:
    """Original aggregate: count, sum and sum of squares."""
    count: int = 0
    total: float = 0.0
    total_of_squares: float = 0.0

    def add(self, value: float) -> None:
        self.count += 1
        self.total += value
        self.total_of_squares += value * value

    def variance(self) -> float:
        """E[x^2] - E[x]^2, clamped at 0 because it 'sometimes went negative'."""
        mean = self.total / self.count
        return max(0.0, self.total_of_squares / self.count - mean * mean)


@dataclass
class RunningStats:
    """Welford aggregate: count, mean, and M2 = sum of squared deviations."""
    count: int = 0
    mean: float = 0.0
    sum_squared_deviations: float = 0.0

    def add(self, value: float) -> None:
        """Update mean and M2 using only the (small) distance to the mean."""
        self.count += 1
        delta_before = value - self.mean
        self.mean += delta_before / self.count
        delta_after = value - self.mean
        # delta_before * delta_after is this value's contribution to M2.
        self.sum_squared_deviations += delta_before * delta_after

    def variance(self) -> float:
        """Population variance; 0 for fewer than two values."""
        if self.count < 2:
            return 0.0
        return self.sum_squared_deviations / self.count

    def merge(self, other: RunningStats) -> RunningStats:
        """Combine two partial aggregates as if all values had been added to one."""
        if self.count == 0:
            return RunningStats(other.count, other.mean, other.sum_squared_deviations)
        if other.count == 0:
            return RunningStats(self.count, self.mean, self.sum_squared_deviations)
        combined_count = self.count + other.count
        mean_gap = other.mean - self.mean
        combined_mean = self.mean + mean_gap * other.count / combined_count
        # The gap term adds the spread *between* the two groups' means.
        combined_m2 = (self.sum_squared_deviations + other.sum_squared_deviations
                       + mean_gap * mean_gap * self.count * other.count / combined_count)
        return RunningStats(combined_count, combined_mean, combined_m2)


def click_spread_ms(stats: NaiveRunningStats | RunningStats) -> float:
    """Standard deviation of a session's click timestamps."""
    return math.sqrt(stats.variance())


def looks_like_bot(stats: NaiveRunningStats | RunningStats) -> bool:
    """Scripted clients fire all their requests within a few milliseconds."""
    return click_spread_ms(stats) < BOT_SPREAD_THRESHOLD_MS
