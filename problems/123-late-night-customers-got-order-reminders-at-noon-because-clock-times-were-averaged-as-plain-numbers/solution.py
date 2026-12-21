"""The average of 23:00 and 01:00 came out as 12:00 noon.

A food app sends each customer a reminder at their usual ordering time, which
it computed as the plain average of past order times in minutes since
midnight. Clock times wrap around at midnight, so people who order late at
night got a reminder around midday. This version places each time on a
24-hour circle, averages the directions, and says "no usual time" when the
orders are spread all over the day.
"""
from __future__ import annotations

import math

MINUTES_PER_DAY = 24 * 60
# Concentration is 1.0 when all orders are at the same time and near 0.0 when
# they are spread evenly. Below this limit an average time means nothing.
MIN_CONCENTRATION = 0.5


def naive_usual_minute(order_minutes: list[int]) -> float:
    """Original: plain average of minutes since midnight."""
    return sum(order_minutes) / len(order_minutes)


def average_direction(order_minutes: list[int]) -> tuple[float, float]:
    """Average the times as points on a circle; return (x, y) of the middle point."""
    x_total = 0.0
    y_total = 0.0
    for minute in order_minutes:
        # One full day is one full turn, so 23:59 and 00:00 are neighbours.
        angle = 2 * math.pi * minute / MINUTES_PER_DAY
        x_total += math.cos(angle)
        y_total += math.sin(angle)
    return x_total / len(order_minutes), y_total / len(order_minutes)


def usual_minute(order_minutes: list[int]) -> float | None:
    """Return the usual order time in minutes since midnight, or None.

    None means there is no order yet, or the orders have no common time.
    """
    if not order_minutes:
        return None
    x_average, y_average = average_direction(order_minutes)
    # The further the middle point is from the centre, the closer together
    # the times are. Opposite times (06:00 and 18:00) cancel out to 0.
    concentration = math.hypot(x_average, y_average)
    if concentration < MIN_CONCENTRATION:
        return None
    angle = math.atan2(y_average, x_average)
    # atan2 returns negative angles for times after 12:00; % makes them positive.
    return (angle / (2 * math.pi) * MINUTES_PER_DAY) % MINUTES_PER_DAY


def minutes_apart(first_minute: float, second_minute: float) -> float:
    """Shortest distance between two clock times, going around midnight if needed."""
    difference = abs(first_minute - second_minute) % MINUTES_PER_DAY
    return min(difference, MINUTES_PER_DAY - difference)
