"""One outlier squeezed almost every customer into a single spend bucket.

The feature pipeline cut "monthly spend" into 10 equal-width bins between
the column's min and max. A single wholesale account spending 400x the
typical customer stretched the range so far that 99% of customers landed
in bin 0, and the bucketed feature carried almost no information.

The fix computes bin edges from quantiles of the training data, so each
bin holds roughly the same number of customers whatever the outliers do.
Duplicate edges (from many identical values) are merged, and values
outside the training range fall into the first or last bin.
"""
from __future__ import annotations

import bisect

BIN_COUNT = 10


def naive_equal_width_edges(values: list[float], bin_count: int = BIN_COUNT) -> list[float]:
    """Original: inner edges evenly spaced between min and max."""
    lowest = min(values)
    highest = max(values)
    width = (highest - lowest) / bin_count
    edges = []
    for index in range(1, bin_count):
        edges.append(lowest + index * width)
    return edges


def quantile(sorted_values: list[float], fraction: float) -> float:
    """Linear-interpolated quantile (same rule as numpy's default)."""
    position = fraction * (len(sorted_values) - 1)
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(sorted_values) - 1)
    weight = position - lower_index
    lower = sorted_values[lower_index]
    upper = sorted_values[upper_index]
    return lower + (upper - lower) * weight


def quantile_edges(values: list[float], bin_count: int = BIN_COUNT) -> list[float]:
    """Fixed: inner edges at the 1/n, 2/n, ... quantiles, duplicates removed."""
    if not values:
        raise ValueError("cannot fit bins on an empty column")
    sorted_values = sorted(values)
    edges: list[float] = []
    for index in range(1, bin_count):
        edge = quantile(sorted_values, index / bin_count)
        # WHY: an edge equal to the minimum would leave bin 0 empty, because
        # values equal to an edge go to the upper bin.
        if edge <= sorted_values[0]:
            continue
        # WHY: many equal values (e.g. lots of 0 spend) give repeated edges;
        # repeated edges would create empty bins, so keep each edge once.
        if not edges or edge > edges[-1]:
            edges.append(edge)
    return edges


def assign_bin(value: float, inner_edges: list[float]) -> int:
    """Bin index for ``value``; below/above the fitted range clamps to the end bins."""
    # WHY: bisect_right puts a value equal to an edge into the upper bin,
    # matching "lower edge inclusive" and needing no special cases.
    return bisect.bisect_right(inner_edges, value)


def bin_counts(values: list[float], inner_edges: list[float]) -> list[int]:
    """How many values fall into each bin."""
    counts = [0] * (len(inner_edges) + 1)
    for value in values:
        counts[assign_bin(value, inner_edges)] += 1
    return counts


def largest_bin_share(values: list[float], inner_edges: list[float]) -> float:
    """Fraction of all values sitting in the fullest bin (1.0 = useless feature)."""
    counts = bin_counts(values, inner_edges)
    return max(counts) / len(values)
