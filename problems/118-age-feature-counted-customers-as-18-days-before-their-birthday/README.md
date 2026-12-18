# 118 · Age feature counted customers as 18 days before their birthday

## Problem
A bank's marketing pipeline builds a customer table every night. One column is `age`, used
in two places: the selection for pre-approved credit-card offers, which may only go to
adults, and the age band of a pricing model.

A parent complained that their child had received a credit-card offer addressed to them
by name. The child turned 18 three days **after** the letter was printed. Compliance
checked the selection and found it was not a one-off: every mailing included people a few
days short of 18.

In the tests, for a mailing on 18 December 2026, everyone born on the 4 days after
18 December 2008 is still 17 but is counted as 18. The error grows with age, because more
leap days have passed: 5 days early at 21, 10 days at 40 and 16 days at 65 (so pricing
bands switched early too).

## Root cause
The age was computed as `days_alive // 365`. A calendar year is not always 365 days: every
leap year has 366. After 18 years, 4 leap days have passed, so 18 × 365 days are reached
4 days before the 18th birthday.

A common "fix" is to divide by 365.25 instead. That only moves the error. Someone born on
1 March 2000 is 18 on 1 March 2018, but those 18 years contain 6,574 days, and
6,574 / 365.25 = 17.998, which rounds down to 17. Now people are too young on their
birthday.

Age is a calendar question ("has this year's birthday happened?"), not a duration.

## Solution
`age_in_years` uses the calendar directly:

```
years = on_date.year - birth_date.year
if (on_date.month, on_date.day) < (birth_date.month, birth_date.day):
    years -= 1
```

This is exact for every date. A test walks every day of 2026 for one birth date.

People born on 29 February have their birthday on 1 March in common years with this
comparison, because 28 February sorts before 29 February. Tests pin that rule down for both
leap and common years. A reference date before the birth date raises an error
instead of returning a negative age.

## Trade-offs
- The legal birthday of 29 February babies differs between countries (some use 28 February).
  If the rule matters, make it an explicit setting rather than a side effect of the code.
- Age depends on the reference date **and its time zone**: near midnight a customer can be
  18 in one country and 17 in another. Use the date in the customer's own time zone for legal
  checks.
- In SQL, prefer the database's calendar function (`AGE()` in PostgreSQL, or comparing
  month and day as here) over `DATEDIFF(day, ...) / 365`.
- For model features where a few days do not matter, the 365.25 version is fine. For any
  rule with a legal cut-off (age limits, contract periods, warranty years), only calendar
  arithmetic is correct.

## Run
```bash
python -m unittest -v test_solution.py
```
