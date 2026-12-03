"""Estimate precision from a stratified review sample with stratum weights.

Fraud analysts can only review a few hundred of the model's flags a day, so
the review queue takes the same number of cases from every score band. The
weekly report then divided "confirmed fraud" by "cases reviewed". That pools
the bands as if each were equally common, but the high-score band is a small
slice of all flags and much more precise, so the report overstated precision
by about half and the team kept a threshold that mostly blocked real
customers.

The fix weights each band's sample precision by the band's share of ALL
flags (the standard stratified estimator) and reports a confidence interval.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Two-sided 95% normal quantile.
Z_95 = 1.96


@dataclass(frozen=True)
class StratumSample:
    """Review results for one score band."""

    name: str
    population_size: int    # how many flags fell in this band
    reviewed: int           # how many of them analysts looked at
    confirmed: int          # how many of those were real fraud


@dataclass(frozen=True)
class PrecisionEstimate:
    value: float
    low: float
    high: float


def validate(strata: list[StratumSample]) -> None:
    """Refuse inputs from which no honest estimate can be made."""
    if not strata:
        raise ValueError("no strata")
    for stratum in strata:
        if stratum.population_size <= 0:
            raise ValueError(f"{stratum.name}: population_size must be positive")
        # A band with flags but no reviews has unknown precision; silently
        # skipping it would reweight the others.
        if stratum.reviewed <= 0:
            raise ValueError(f"{stratum.name}: no reviewed cases")
        if stratum.reviewed > stratum.population_size:
            raise ValueError(f"{stratum.name}: reviewed more cases than exist")
        if not 0 <= stratum.confirmed <= stratum.reviewed:
            raise ValueError(f"{stratum.name}: confirmed must be between 0 and reviewed")


def naive_precision(strata: list[StratumSample]) -> float:
    """Original report: pooled confirmed / pooled reviewed, ignoring band sizes."""
    confirmed = sum(stratum.confirmed for stratum in strata)
    reviewed = sum(stratum.reviewed for stratum in strata)
    return confirmed / reviewed


def _stratum_variance(stratum: StratumSample) -> float:
    """Variance of one band's sample proportion, with finite-population correction."""
    if stratum.reviewed < 2:
        return 0.0
    proportion = stratum.confirmed / stratum.reviewed
    # Sampling a large share of a band leaves little uncertainty about it.
    finite_population_correction = 1 - stratum.reviewed / stratum.population_size
    return (proportion * (1 - proportion) / (stratum.reviewed - 1)
            * finite_population_correction)


def stratified_precision(strata: list[StratumSample]) -> PrecisionEstimate:
    """Weighted precision: each band counts by its share of all flags."""
    validate(strata)
    total_flags = sum(stratum.population_size for stratum in strata)
    estimate = 0.0
    variance = 0.0
    for stratum in strata:
        weight = stratum.population_size / total_flags
        estimate += weight * stratum.confirmed / stratum.reviewed
        variance += weight * weight * _stratum_variance(stratum)
    margin = Z_95 * math.sqrt(variance)
    return PrecisionEstimate(estimate, max(0.0, estimate - margin), min(1.0, estimate + margin))
