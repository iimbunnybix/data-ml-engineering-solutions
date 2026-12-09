"""Build holiday features per year instead of copying last year's dates.

A grocery demand forecast had an ``is_holiday`` feature built from a list of
month-day pairs copied out of the 2025 calendar. Fixed-date holidays such as
Christmas were fine, but Easter moves every year: in 2026 the copied list
flagged 18-21 April (2025's Easter weekend) while the real Easter weekend was
3-6 April. The forecast under-stocked the real holiday and over-stocked two
weeks later. This module computes Easter for each year with the anonymous
Gregorian algorithm and derives Good Friday and Easter Monday from it.
"""
from __future__ import annotations

from datetime import date, timedelta

# Days relative to Easter Sunday for the moving holidays we care about.
GOOD_FRIDAY_OFFSET_DAYS = -2
EASTER_MONDAY_OFFSET_DAYS = 1

# Holidays that fall on the same date every year: (month, day).
FIXED_HOLIDAYS = [(1, 1), (12, 25), (12, 26)]

# What the original pipeline used: every holiday as a month-day pair, read
# off the 2025 calendar (Good Friday 18 Apr, Easter 20 Apr, Monday 21 Apr).
COPIED_2025_HOLIDAYS = FIXED_HOLIDAYS + [(4, 18), (4, 19), (4, 20), (4, 21)]

# Demand model used in the simulation.
BASE_DAILY_UNITS = 1_000
HOLIDAY_UPLIFT = 1.8


def naive_holiday_dates(year: int) -> set[date]:
    """Original feature: the copied month-day list applied to any year."""
    holidays = set()
    for month, day in COPIED_2025_HOLIDAYS:
        holidays.add(date(year, month, day))
    return holidays


def easter_sunday(year: int) -> date:
    """Easter Sunday in the Gregorian calendar (anonymous Gregorian algorithm).

    Easter is the first Sunday after the ecclesiastical full moon on or after
    21 March, so it needs the lunar cycle (golden number) and century
    corrections. This is the standard Meeus/Jones/Butcher formulation.
    """
    golden_number = year % 19
    century = year // 100
    year_of_century = year % 100
    leap_centuries = century // 4
    century_remainder = century % 4
    moon_correction = (century + 8) // 25
    solar_correction = (century - moon_correction + 1) // 3
    epact = (19 * golden_number + century - leap_centuries
             - solar_correction + 15) % 30
    leap_years_in_century = year_of_century // 4
    year_remainder = year_of_century % 4
    weekday_shift = (32 + 2 * century_remainder + 2 * leap_years_in_century
                     - epact - year_remainder) % 7
    late_march_correction = (golden_number + 11 * epact + 22 * weekday_shift) // 451
    month_and_day = epact + weekday_shift - 7 * late_march_correction + 114
    month = month_and_day // 31
    day = month_and_day % 31 + 1
    return date(year, month, day)


def easter_weekend(year: int) -> set[date]:
    """Good Friday through Easter Monday for one year."""
    sunday = easter_sunday(year)
    first = sunday + timedelta(days=GOOD_FRIDAY_OFFSET_DAYS)
    last = sunday + timedelta(days=EASTER_MONDAY_OFFSET_DAYS)
    days = set()
    current = first
    while current <= last:
        days.add(current)
        current += timedelta(days=1)
    return days


def holiday_dates(year: int) -> set[date]:
    """Fixed holidays plus that year's computed Easter weekend."""
    holidays = set()
    for month, day in FIXED_HOLIDAYS:
        holidays.add(date(year, month, day))
    return holidays | easter_weekend(year)


def forecast_units(day: date, holidays: set[date]) -> int:
    """Forecast for one day: base demand, lifted on flagged holidays."""
    if day in holidays:
        return round(BASE_DAILY_UNITS * HOLIDAY_UPLIFT)
    return BASE_DAILY_UNITS


def stock_error(days: list[date], flagged: set[date],
                real_holidays: set[date]) -> tuple[int, int]:
    """(units short, units over) when stock follows the forecast.

    Actual demand follows the REAL holidays; stock follows the flagged ones.
    """
    short = 0
    over = 0
    for day in days:
        actual = forecast_units(day, real_holidays)
        stocked = forecast_units(day, flagged)
        if actual > stocked:
            short += actual - stocked
        else:
            over += stocked - actual
    return short, over
