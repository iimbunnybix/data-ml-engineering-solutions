"""Seasonal forecast keyed on day-of-year shifted every date after 28 February in leap years.

A grocery chain's baseline forecast averaged past demand by day-of-year
(1..365) and looked tomorrow up by its day-of-year. In a leap year every date
from 1 March onward has a day-of-year one higher than in the training years,
so 24 December 2024 (day 359) was matched with 25 December of earlier years:
the Christmas Eve peak was forecast for the 23rd and stores ran out on the
24th. The fix keys the seasonal profile on (month, day), mapping 29 February
to 28 February, so a calendar date always meets the same calendar date.
"""
from __future__ import annotations

from datetime import date, timedelta

BASE_UNITS = 100
CHRISTMAS_EVE_UNITS = 600
CHRISTMAS_DAY_UNITS = 0
NEW_YEARS_EVE_UNITS = 350
LEAP_DAY = (2, 29)
FALLBACK_FOR_LEAP_DAY = (2, 28)


def true_demand(day: date) -> int:
    """Units sold at one store: flat, with the holiday pattern the forecast must learn."""
    if (day.month, day.day) == (12, 24):
        return CHRISTMAS_EVE_UNITS
    if (day.month, day.day) == (12, 25):
        return CHRISTMAS_DAY_UNITS   # stores are closed
    if (day.month, day.day) == (12, 31):
        return NEW_YEARS_EVE_UNITS
    return BASE_UNITS


def days_of_year(year: int) -> list[date]:
    """Every calendar day of `year`."""
    days = []
    current = date(year, 1, 1)
    while current.year == year:
        days.append(current)
        current += timedelta(days=1)
    return days


def naive_season_key(day: date) -> int:
    """Original key: position in the year, which moves by one after Feb 28 in leap years."""
    return day.timetuple().tm_yday


def calendar_season_key(day: date) -> tuple[int, int]:
    """Fixed key: the calendar date itself, with the leap day sharing Feb 28's history."""
    key = (day.month, day.day)
    # Feb 29 has no history in most years; Feb 28 is the closest comparable day.
    if key == LEAP_DAY:
        return FALLBACK_FOR_LEAP_DAY
    return key


def fit_profile(history_years: list[int], season_key) -> dict:
    """Average demand per season key over the history years."""
    totals: dict = {}
    counts: dict = {}
    for year in history_years:
        for day in days_of_year(year):
            key = season_key(day)
            totals[key] = totals.get(key, 0) + true_demand(day)
            counts[key] = counts.get(key, 0) + 1
    profile = {}
    for key in totals:
        profile[key] = totals[key] / counts[key]
    return profile


def forecast(day: date, profile: dict, season_key) -> float:
    """Look a day up in the fitted profile; unseen keys fall back to the base level."""
    return profile.get(season_key(day), float(BASE_UNITS))


def forecast_year(year: int, history_years: list[int], season_key) -> dict[date, float]:
    """Forecast every day of `year` from the history using the given key."""
    profile = fit_profile(history_years, season_key)
    forecasts = {}
    for day in days_of_year(year):
        forecasts[day] = forecast(day, profile, season_key)
    return forecasts


def total_absolute_error(forecasts: dict[date, float]) -> float:
    """Sum of |forecast - actual| units over the forecast days."""
    error = 0.0
    for day, predicted in forecasts.items():
        error += abs(predicted - true_demand(day))
    return error


def peak_day(forecasts: dict[date, float]) -> date:
    """The day the forecast expects the most demand (earliest one on ties)."""
    best_day = None
    for day in sorted(forecasts):
        if best_day is None or forecasts[day] > forecasts[best_day]:
            best_day = day
    return best_day
