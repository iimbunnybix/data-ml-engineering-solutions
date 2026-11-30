"""Compute a product funnel that respects step order and a conversion window.

The growth dashboard computed "view -> add to cart -> purchase" conversion by
counting users who had each event *anywhere* in the period. Users who bought
first and looked at the product page afterwards (to check delivery or leave a
review), and repeat buyers who never viewed at all, were counted as funnel
conversions, so the reported rate was far higher than reality. This module
walks each user's events in time order and only advances a user to the next
step when it happens after the previous step and within a time window.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

FUNNEL_STEPS = ("view_product", "add_to_cart", "purchase")
CONVERSION_WINDOW = timedelta(days=7)


@dataclass(frozen=True)
class Event:
    """One tracked user action."""

    user_id: str
    step: str
    at: datetime


# --- original version ----------------------------------------------------
def naive_funnel_counts(events: list[Event]) -> dict[str, int]:
    """The bug: a user counts for a step if they did it at any time.

    Nothing checks that the purchase came after the view, or that the user
    entered the funnel at all.
    """
    users_by_step: dict[str, set[str]] = {step: set() for step in FUNNEL_STEPS}
    for event in events:
        if event.step in users_by_step:
            users_by_step[event.step].add(event.user_id)
    return {step: len(users) for step, users in users_by_step.items()}


# --- fixed version -------------------------------------------------------
def events_by_user(events: list[Event]) -> dict[str, list[Event]]:
    """Group events per user, each list sorted by time.

    WHY: events arrive from several trackers out of order; the funnel only
    makes sense on a user's own timeline.
    """
    grouped: dict[str, list[Event]] = {}
    for event in events:
        grouped.setdefault(event.user_id, []).append(event)
    for user_events in grouped.values():
        # WHY: on equal timestamps, keep funnel order so a same-second
        # view and add_to_cart still count as view first.
        user_events.sort(key=lambda event: (event.at, step_index(event.step)))
    return grouped


def step_index(step: str) -> int:
    """Position of a step in the funnel; unknown steps sort last."""
    if step in FUNNEL_STEPS:
        return FUNNEL_STEPS.index(step)
    return len(FUNNEL_STEPS)


def deepest_step_reached(user_events: list[Event], window: timedelta) -> int:
    """How many funnel steps this user completed in order (0 to len(FUNNEL_STEPS)).

    The window starts at the user's *first* view. A user who views again later
    gets a fresh start, so we try every view and keep the best attempt.
    """
    best = 0
    for start, event in enumerate(user_events):
        if event.step != FUNNEL_STEPS[0]:
            continue
        reached = completed_from(user_events, start, window)
        best = max(best, reached)
        if best == len(FUNNEL_STEPS):
            break
    return best


def completed_from(user_events: list[Event], start: int, window: timedelta) -> int:
    """Steps completed in order, starting from the view at ``start``."""
    entered_at = user_events[start].at
    reached = 1
    for event in user_events[start + 1:]:
        if event.at - entered_at > window:
            break
        if reached < len(FUNNEL_STEPS) and event.step == FUNNEL_STEPS[reached]:
            reached += 1
    return reached


def funnel_counts(events: list[Event], window: timedelta = CONVERSION_WINDOW) -> dict[str, int]:
    """Users who reached each step in order, within ``window`` of entering."""
    if window <= timedelta(0):
        raise ValueError("window must be positive")
    counts = {step: 0 for step in FUNNEL_STEPS}
    for user_events in events_by_user(events).values():
        reached = deepest_step_reached(user_events, window)
        # WHY: reaching step N implies the user also passed every earlier step.
        for index in range(reached):
            counts[FUNNEL_STEPS[index]] += 1
    return counts


def conversion_rate(counts: dict[str, int]) -> float:
    """Purchases per user who entered the funnel; 0.0 when nobody entered."""
    entered = counts[FUNNEL_STEPS[0]]
    if entered == 0:
        return 0.0
    return counts[FUNNEL_STEPS[-1]] / entered
