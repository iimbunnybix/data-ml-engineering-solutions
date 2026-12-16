"""Analyse an A/B test on the users who could see the change.

A shop tested a new delivery-date box on its checkout page. Every visitor was
put in a group on arrival, but only one in ten reached checkout. The analysis
counted everybody, so the 90% who could not notice any difference hid a real
improvement in their random noise. The fix records when a user reaches the
changed page, in both groups alike, and compares only those users.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

CONTROL = "control"
TREATMENT = "treatment"
# |z| above this value is "significant" at the usual 5% level.
SIGNIFICANT_Z = 1.96
# A stricter limit for the sanity check: it must not raise an alarm by chance.
REACH_ALARM_Z = 3.29


@dataclass(frozen=True)
class Visitor:
    group: str
    reached_checkout: bool  # logged in both groups, before the page is drawn
    ordered: bool


@dataclass(frozen=True)
class Rate:
    successes: int
    total: int

    def value(self) -> float:
        return self.successes / self.total


@dataclass(frozen=True)
class Result:
    control: Rate
    treatment: Rate
    z_score: float

    def is_significant(self) -> bool:
        return abs(self.z_score) > SIGNIFICANT_Z


class UnequalReach(Exception):
    """The groups reached the page at different rates, so they are not comparable."""


def compare(control: Rate, treatment: Rate) -> float:
    """Two-proportion z-score: the difference, measured in units of its random noise."""
    pooled = (control.successes + treatment.successes) / (control.total + treatment.total)
    noise = math.sqrt(pooled * (1 - pooled) * (1 / control.total + 1 / treatment.total))
    if noise == 0:
        return 0.0  # everybody or nobody ordered: there is no difference to measure
    return (treatment.value() - control.value()) / noise


def order_rate(visitors: list[Visitor], group: str) -> Rate:
    """Share of one group's visitors who ordered."""
    members = [visitor for visitor in visitors if visitor.group == group]
    orders = [visitor for visitor in members if visitor.ordered]
    if not members:
        raise ValueError(f"no visitors in group {group!r}")
    return Rate(len(orders), len(members))


def analyse(visitors: list[Visitor]) -> Result:
    """Compare the order rates of the two groups."""
    control = order_rate(visitors, CONTROL)
    treatment = order_rate(visitors, TREATMENT)
    return Result(control, treatment, compare(control, treatment))


def naive_analysis(visitors: list[Visitor]) -> Result:
    """Original: every assigned visitor counts, even if they never saw the page."""
    return analyse(visitors)


def check_equal_reach(visitors: list[Visitor]) -> None:
    """Make sure the change did not influence WHO reached the page.

    If it did, we would compare two different kinds of users, and filtering
    would create a false result instead of a clearer one.
    """
    rates = []
    for group in (CONTROL, TREATMENT):
        members = [visitor for visitor in visitors if visitor.group == group]
        reached = [visitor for visitor in members if visitor.reached_checkout]
        if not members:
            raise ValueError(f"no visitors in group {group!r}")
        rates.append(Rate(len(reached), len(members)))
    if abs(compare(rates[0], rates[1])) > REACH_ALARM_Z:
        raise UnequalReach(f"reached checkout: {rates[0].value():.1%} of control, "
                           f"{rates[1].value():.1%} of treatment")


def analyse_exposed(visitors: list[Visitor]) -> Result:
    """Fixed: keep only visitors who reached the changed page, in both groups."""
    check_equal_reach(visitors)
    exposed = [visitor for visitor in visitors if visitor.reached_checkout]
    return analyse(exposed)
