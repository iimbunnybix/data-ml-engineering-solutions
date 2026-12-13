# 107 · Christmas Eve stock was forecast for December 23 because day-of-year shifted in the leap year

## Problem
A grocery chain's replenishment system starts from a seasonal baseline: for
each store and product it averages past daily sales by **day of year**
(1–365) and looks each future date up by its day of year. Promotions and
trends are layered on top.

In December 2024 stores received their Christmas Eve delivery a day early.
On the 23rd back rooms overflowed with fresh produce, on the 24th, the
busiest day of the year, shelves were empty by noon, and on the 25th (closed)
the forecast had expected nothing anyway. Shrink from spoiled produce and lost
Christmas Eve sales hit the quarter's margin.

In the simulation (one product: 100 units a day, 600 on 24 Dec, 0 on 25 Dec
when stores are closed, 350 on 31 Dec; trained on 2021–2023), the 2024
forecast peaks on **23 December**, predicts **0 units for Christmas Eve**, and
is off by **1,700 units** in total. The same history forecasts 2025 perfectly.

## Root cause
**Day of year is not a calendar date.** 2024 is a leap year, so every date
from 1 March has a day-of-year one higher than in 2021–2023: 24 Dec 2024 is
day 359, which in the training years was 25 Dec. The profile lookup silently
matched each date with the *next* calendar day of earlier years, so every
fixed-date event (Christmas Eve, New Year's Eve, Valentine's Day is safe only
because it comes before 29 Feb) moved one day earlier. The bug also reaches
the following year: once 2024 is in the training window, its shifted days are
averaged with the others and the 2025 Christmas Eve peak is blurred to
**433** units instead of 600.

## Solution
`calendar_season_key` keys the seasonal profile on `(month, day)`. A date is
always compared with the same date in earlier years, whatever the year's
length. 29 February has history only once every four years, so it borrows
28 February's average instead of having no forecast.

With this key the 2024 forecast peaks on **24 December** with **600** units
and has **0** error, and training on 2022–2024 forecasts 2025 exactly. In
non-leap years both keys give identical forecasts, which is why the bug only
appeared once every four years.

## Trade-offs
- Calendar-date keys are right for fixed-date events, but many retail
  patterns follow the **weekday** (Saturdays) or **moving holidays** (Easter,
  Diwali, Thanksgiving). Real models combine a weekday feature, explicit
  holiday flags looked up from a holiday calendar (data-ml problem 099), and
  only then a calendar-date seasonality.
- Folding 29 Feb into 28 Feb gives 28 Feb twice the weight in leap years. An
  alternative is "day of a 365-day year" (subtract one after 28 Feb in leap
  years), which is equivalent here.
- Fourier terms on a continuous "fraction of the year" avoid the integer
  mismatch for smooth seasonality but still smear sharp one-day peaks.

## Run
```bash
python -m unittest -v test_solution.py
```
