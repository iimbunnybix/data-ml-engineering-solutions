# 131 · Monday forecast came in 25 percent low because a day the sales pipeline was down was loaded as zero sales

## Problem
A grocery chain orders fresh stock from a simple, well-liked forecast: each day's sales
are predicted as the average of the same weekday over the last four weeks. One Monday
the nightly sales export from the tills failed and was only noticed days later. The
following Monday the forecast for every store was a quarter too low, the automatic
orders followed it, and shelves of bread and produce were empty by mid-afternoon.

In the tests every Monday sells 400 units; with one Monday lost to the outage, the
next Monday's forecast is **300**, 25% low.

## Root cause
The job that builds the daily series created a row for every date and **filled days
without sales rows with 0**. That cannot tell "the shop sold nothing" from "we have no
data for that day". The outage Monday therefore entered the four-week average as a real
day with zero sales. Partial loads are worse still: a load that died halfway looks like
a slow day, not like missing data.

## Solution
- **Only a completed load makes a day known** (`daily_series`): the series uses the
  load log (the days whose export finished) and marks every other day `None`, even if
  some rows arrived.
- **Average only known values** (`forecast`): missing weeks are skipped, so the outage
  Monday is ignored and the forecast stays 400.
- **Refuse rather than guess**: with fewer than 2 known values out of 4 the forecast
  raises `NotEnoughHistory`, so someone fixes the data instead of ordering from noise.
- A genuinely closed day (load finished, no sales) still counts as 0, as it should.

## Trade-offs
- The fix depends on a reliable "load completed" marker per day; without one, a
  row-count sanity check (e.g. less than half the usual rows) is a weaker substitute.
- Skipping weeks makes the average rely on fewer points; backfilling the missed export
  as soon as possible is still the real fix, and the forecast should be recomputed.
- Seasonal models that need a continuous series may prefer imputing missing days
  (e.g. from the same weekday) over dropping them; whatever the choice, it must be
  explicit, never a silent 0.

## Run
```bash
python -m unittest -v test_solution.py
```
