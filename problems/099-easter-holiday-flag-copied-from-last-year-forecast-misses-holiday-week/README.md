# 099 · Stores sold out of Easter stock on 3-6 April 2026, then sat on surplus two weeks later

## Problem
A grocery chain forecasts daily demand per store and orders stock from the
forecast. One input feature is `is_holiday`, which lifts demand (in the
simulation, holiday days sell 1.8x the normal 1,000 units). The holiday list
was a table of month-day pairs that someone typed in from the 2025 calendar,
including Good Friday to Easter Monday (18-21 April), and it was reused for
2026 unchanged.

In 2026 Easter weekend was 3-6 April. The model flagged 18-21 April instead,
so over March-April it under-ordered 3,200 units on the real holiday
weekend (stock-outs, lost sales) and over-ordered 3,200 units two weeks
later (markdowns and waste on perishable goods). Every backtest on 2025
data looked perfect, because the list was right for exactly that year.

## Root cause
**A moving holiday was stored as a fixed date.** Easter follows the lunar
calendar: it is the first Sunday after the ecclesiastical full moon on or
after 21 March, so it falls anywhere from 22 March to 25 April. Good Friday,
Easter Monday (and in other regions Diwali, Eid, Chinese New Year) move with
it. A month-day table can only be right for the year it was copied from.

## Solution
- `easter_sunday(year)` implements the anonymous Gregorian (Meeus/Jones/
  Butcher) algorithm. Tests check it against known dates (2024-03-31,
  2025-04-20, 2026-04-05, 2027-03-28, the latest case 2038-04-25 and the
  earliest case 2285-03-22) and that every year 1900-2199 gives a Sunday
  between 22 March and 25 April.
- `easter_weekend(year)` derives Good Friday (-2 days) to Easter Monday
  (+1 day) from it.
- `holiday_dates(year)` builds the calendar per year: fixed holidays as
  month-day pairs, moving ones computed. With it the simulated 2026 stock
  error is 0.

## Trade-offs
- Many holidays (Diwali, Eid, Chinese New Year, regional bank holidays,
  one-off events like a royal funeral) have no simple formula or are set by
  authorities each year. Production systems load a maintained calendar
  (for example the `holidays` package or a vetted internal table) per year
  and country, and alert when next year's calendar is missing.
- Orthodox Easter uses the Julian computation and usually falls on a
  different date; one function does not cover every market.
- A plain holiday flag ignores the days before a holiday, when shopping
  actually peaks. Features like "days until Easter" capture that better,
  and also need per-year dates.
- Backtests should cover more than one year; a single-year backtest cannot
  catch a calendar that is only right in that year.

## Run
```bash
python -m unittest -v test_solution.py
```
