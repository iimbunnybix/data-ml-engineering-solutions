import unittest
from datetime import date, timedelta

from solution import (age_in_years, average_year_age, is_adult, naive_age,
                      offer_recipients)

MAILING_DATE = date(2026, 12, 18)


def birthdays_near_18th(days_after_cutoff: int) -> dict[str, date]:
    """One customer born on each of the days just after the 18th-birthday cutoff."""
    cutoff = date(2008, 12, 18)
    customers = {}
    for offset in range(1, days_after_cutoff + 1):
        birth_date = cutoff + timedelta(days=offset)
        customers[f"born-{birth_date.isoformat()}"] = birth_date
    return customers


class ReproduceProblem(unittest.TestCase):
    def test_customer_four_days_before_18th_birthday_counts_as_18(self):
        self.assertEqual(naive_age(date(2008, 12, 22), MAILING_DATE), 18)

    def test_four_minors_receive_the_adults_only_offer(self):
        customers = birthdays_near_18th(10)
        recipients = offer_recipients(customers, MAILING_DATE, naive_age)
        self.assertEqual(len(recipients), 4)

    def test_error_grows_with_age(self):
        # Born 16 days after the 65th-birthday cutoff, still 64.
        self.assertEqual(naive_age(date(1961, 12, 18) + timedelta(days=16), MAILING_DATE), 65)

    def test_dividing_by_365_25_makes_people_too_young_on_their_birthday(self):
        self.assertEqual(average_year_age(date(2000, 3, 1), date(2018, 3, 1)), 17)


class FixCalendarAge(unittest.TestCase):
    def test_customer_before_18th_birthday_is_17(self):
        self.assertEqual(age_in_years(date(2008, 12, 22), MAILING_DATE), 17)

    def test_customer_turns_18_exactly_on_the_birthday(self):
        self.assertEqual(age_in_years(date(2008, 12, 18), MAILING_DATE), 18)
        self.assertEqual(age_in_years(date(2008, 12, 19), MAILING_DATE), 17)

    def test_no_minor_receives_the_adults_only_offer(self):
        recipients = offer_recipients(birthdays_near_18th(10), MAILING_DATE, age_in_years)
        self.assertEqual(recipients, [])

    def test_birthday_after_leap_day_is_exact(self):
        self.assertEqual(age_in_years(date(2000, 3, 1), date(2018, 3, 1)), 18)

    def test_leap_day_baby_ages_on_first_of_march_in_common_years(self):
        leap_baby = date(2008, 2, 29)
        self.assertFalse(is_adult(leap_baby, date(2026, 2, 28)))
        self.assertTrue(is_adult(leap_baby, date(2026, 3, 1)))

    def test_leap_day_baby_ages_on_leap_day_in_leap_years(self):
        self.assertEqual(age_in_years(date(2004, 2, 29), date(2024, 2, 29)), 20)
        self.assertEqual(age_in_years(date(2004, 2, 29), date(2024, 2, 28)), 19)

    def test_matches_calendar_for_every_day_of_a_year(self):
        birth_date = date(1990, 7, 15)
        for offset in range(366):
            on_date = date(2026, 1, 1) + timedelta(days=offset)
            expected = 36 if on_date >= date(2026, 7, 15) else 35
            self.assertEqual(age_in_years(birth_date, on_date), expected)

    def test_reference_date_before_birth_is_rejected(self):
        with self.assertRaises(ValueError):
            age_in_years(date(2020, 1, 1), date(2019, 12, 31))


if __name__ == "__main__":
    unittest.main()
