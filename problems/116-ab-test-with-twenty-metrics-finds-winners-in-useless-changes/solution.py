"""Judge an A/B test with many metrics without celebrating random luck.

A product team measured 20 metrics in every A/B test and shipped a change if
any of them improved "significantly". Each metric alone has a 5 percent chance
of looking significant by luck, so with 20 metrics about four in ten useless
changes had a "winner". This version decides on one main metric that is chosen before the test
and corrects the other metrics for their number (Holm's method).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

SIGNIFICANCE_LEVEL = 0.05


@dataclass(frozen=True)
class MetricResult:
    """Measured change of one metric and how uncertain that measurement is."""
    name: str
    lift: float
    standard_error: float

    def p_value(self) -> float:
        """Chance of a change at least this big, up or down, if there is no real effect."""
        z_score = abs(self.lift) / self.standard_error
        return math.erfc(z_score / math.sqrt(2))


@dataclass(frozen=True)
class Decision:
    ship: bool
    # Other metrics that changed for real, up or down. They inform, they do not decide.
    other_changes: list[str]


def simulate_results(true_lifts: dict[str, float], standard_error: float,
                     rng: random.Random) -> list[MetricResult]:
    """Results of one A/B test: every measured lift is the true lift plus random noise."""
    results = []
    for name, true_lift in true_lifts.items():
        results.append(MetricResult(name, rng.gauss(true_lift, standard_error), standard_error))
    return results


def naive_should_ship(results: list[MetricResult]) -> bool:
    """Original rule: ship if any metric improved and looks significant on its own."""
    for result in results:
        if result.lift > 0 and result.p_value() < SIGNIFICANCE_LEVEL:
            return True
    return False


def holm_significant(results: list[MetricResult]) -> list[str]:
    """Names of the metrics that changed, corrected for how many were tested.

    Holm's method: sort by p-value. The smallest must be below 5% divided by
    the number of metrics, the next below 5% divided by one less, and so on.
    The chance of even one false alarm in the list then stays at 5% or less.
    """
    ordered = sorted(results, key=MetricResult.p_value)
    significant = []
    for position, result in enumerate(ordered):
        remaining_metrics = len(ordered) - position
        if result.p_value() >= SIGNIFICANCE_LEVEL / remaining_metrics:
            # Once one metric fails, all weaker ones fail too.
            break
        significant.append(result.name)
    return significant


def decide(results: list[MetricResult], main_metric: str) -> Decision:
    """Fixed rule: only the main metric, named before the test, decides about shipping."""
    main_result = None
    other_results = []
    for result in results:
        if result.name == main_metric:
            main_result = result
        else:
            other_results.append(result)
    if main_result is None:
        raise ValueError(f"main metric {main_metric!r} was not measured")
    ship = main_result.lift > 0 and main_result.p_value() < SIGNIFICANCE_LEVEL
    return Decision(ship, holm_significant(other_results))
