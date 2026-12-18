"""Age in whole years computed from the calendar, not from days divided by 365.

A marketing pipeline computed each customer's age as days_alive // 365 and used
it to pick who may receive credit-card offers (adults only) and to fill the age
band of a pricing model. Every leap year adds a day that the formula does not
expect, so people were counted a year older several days before their
birthday: 4 days early at 18 and about 16 days early at 65. Dividing by 365.25
moves the error to other dates instead of removing it. This version compares
the month and day of the birthday with the reference date, which is exact.
"""
from __future__ import annotations

from datetime import date

DAYS_PER_YEAR = 365
AVERAGE_DAYS_PER_YEAR = 365.25
ADULT_AGE = 18


def naive_age(birth_date: date, on_date: date) -> int:
    """Original formula: whole days alive divided by 365."""
    return (on_date - birth_date).days // DAYS_PER_YEAR


def average_year_age(birth_date: date, on_date: date) -> int:
    """A common "fix" that is still wrong: divide by the average year length."""
    return int((on_date - birth_date).days / AVERAGE_DAYS_PER_YEAR)


def age_in_years(birth_date: date, on_date: date) -> int:
    """Exact age: full calendar years between the dates.

    One year is subtracted if this year's birthday has not happened yet.
    Comparing (month, day) tuples means someone born on 29 February has their
    birthday on 1 March in non-leap years (28 Feb sorts before 29 Feb).
    """
    if on_date < birth_date:
        raise ValueError("on_date is before birth_date")
    years = on_date.year - birth_date.year
    birthday_not_reached = (on_date.month, on_date.day) < (birth_date.month, birth_date.day)
    if birthday_not_reached:
        years -= 1
    return years


def is_adult(birth_date: date, on_date: date) -> bool:
    """True from the 18th birthday on."""
    return age_in_years(birth_date, on_date) >= ADULT_AGE


def offer_recipients(birth_dates: dict[str, date], on_date: date, age_function) -> list[str]:
    """Customer ids old enough for an adults-only offer according to `age_function`."""
    recipients = []
    for customer_id, birth_date in birth_dates.items():
        if age_function(birth_date, on_date) >= ADULT_AGE:
            recipients.append(customer_id)
    return recipients
