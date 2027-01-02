"""Percentage shares that always add up to exactly 100.

The monthly traffic report rounded each channel's share of sessions on its own.
Rounding errors do not cancel out, so the shares added up to 101% (or 99% for
a three-way tie), finance rejected the report and the chart widget refused the
data.

The fix uses largest-remainder (Hamilton) rounding: every share is first
rounded down, then the units still missing to reach 100 go to the shares that
lost the most, with a deterministic tie-break. Exact fractions avoid float
error, and an all-zero total gives all-zero shares instead of a crash.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

WHOLE = 100  # shares are percentages


# --- the original, buggy version ---------------------------------------------
def naive_percentages(counts: dict[str, int], decimals: int = 0) -> dict[str, float]:
    """Original: round every share independently; the total drifts off 100."""
    total = sum(counts.values())
    return {name: round(WHOLE * count / total, decimals) for name, count in counts.items()}


# --- the fix -------------------------------------------------------------------
def check_inputs(counts: dict[str, int], decimals: int) -> None:
    """Shares only make sense for non-negative counts and decimals."""
    if decimals < 0:
        raise ValueError("decimals must be 0 or more")
    for name, count in counts.items():
        if count < 0:
            raise ValueError(f"negative count for {name!r}")


def exact_quotas(counts: dict[str, int], units: int) -> dict[str, Fraction]:
    """Each category's exact share of ``units``, as a fraction (no float error)."""
    total = sum(counts.values())
    return {name: Fraction(count * units, total) for name, count in counts.items()}


def tie_break_order(quotas: dict[str, Fraction], counts: dict[str, int]) -> list[str]:
    """Categories in the order they receive leftover units.

    Largest remainder first; equal remainders go to the larger count, then to
    the alphabetically first name, so the same input always gives the same
    output regardless of dict order.
    """
    def priority(name: str) -> tuple[Fraction, int, str]:
        remainder = quotas[name] - (quotas[name].numerator // quotas[name].denominator)
        return (-remainder, -counts[name], name)

    return sorted(quotas, key=priority)


def largest_remainder_units(counts: dict[str, int], units: int) -> dict[str, int]:
    """Split ``units`` whole units across categories, proportional to counts."""
    quotas = exact_quotas(counts, units)
    assigned = {name: quota.numerator // quota.denominator for name, quota in quotas.items()}
    # Rounding down loses less than one unit per category, so at most
    # len(counts) - 1 units are left to hand out, one each.
    leftover = units - sum(assigned.values())
    for name in tie_break_order(quotas, counts)[:leftover]:
        assigned[name] += 1
    return assigned


def percentages(counts: dict[str, int], decimals: int = 0) -> dict[str, Decimal]:
    """Shares in percent with ``decimals`` places that sum to exactly 100.

    With an all-zero total there is nothing to share: every category gets 0.
    """
    check_inputs(counts, decimals)
    if sum(counts.values()) == 0:
        return {name: Decimal(0).scaleb(-decimals) for name in counts}
    # Work in the smallest displayed unit, e.g. 10,000 hundredths of a percent.
    units = WHOLE * 10 ** decimals
    shares = largest_remainder_units(counts, units)
    return {name: Decimal(share).scaleb(-decimals) for name, share in shares.items()}
