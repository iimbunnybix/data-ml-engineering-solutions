# 148 · Channel share report added up to 101% and was rejected by finance, because each share was rounded on its own

## Problem
A subscription company's growth team sends a monthly "traffic by channel"
report to finance and the board pack: each marketing channel's share of
website sessions, shown in a table and as a pie chart. In one month the
table's shares added up to **101%**. Finance's controls reject any breakdown
that does not sum to its total, so the report was sent back, and the charting
component in the board-pack template refused the data because its slices did
not add up to 100. A week earlier the customer survey summary had the
opposite problem: three equally popular answers were shown as 33% each, for
**99%**.

The month in the tests has 1,000,000 sessions across six channels: organic
search 306,120, paid search 255,870, social 186,240, email 125,910, referral
83,150 and direct 42,710. Rounded to whole percent they show as 31, 26, 19,
13, 8 and 4, total **101**. Switching to two decimals did not help: the total
became **99.99**. The survey (412 votes for each of three answers) gives 99%
with whole percent and **99.9%** with one decimal.

## Root cause
Each share was rounded independently with `round(100 * count / total,
decimals)`. Every rounding moves a share by up to half a unit, and those
errors do not cancel: here organic, paid, social and email were each about
0.6 points above a whole number, so all four rounded up and the total gained
a point. With equal thirds every share loses a third of a unit and the total
comes up short. More decimals only make the error smaller; they never
guarantee it is zero. An all-zero month (e.g. a new channel list) crashed
with `ZeroDivisionError`.

## Solution
- `percentages` uses **largest-remainder (Hamilton) rounding**: it works in
  the smallest displayed unit (100 for whole percent, 10,000 for two
  decimals), rounds every share down, then gives the units still missing to
  the categories whose remainder was largest, one unit each.
- The channel report becomes 31, 25, 19, 13, 8, 4 = **100**: social (0.624),
  organic (0.612) and email (0.591) get the three leftover points, and paid
  search (0.587) shows 25. With two decimals referral shows **8.32** instead
  of 8.31 and the total is exactly 100.00.
- Ties are broken deterministically: equal remainders go to the larger
  count, then to the alphabetically first name, so the output never depends
  on dict order. The survey shows 33.4 / 33.3 / 33.3 with "no" first.
- Shares are computed with `Fraction` and returned as `Decimal` with exactly
  `decimals` places, so no float error creeps into the sum.
- An all-zero total returns 0 for every category instead of crashing; the
  sum is then 0, which is the honest answer for "no data". Negative counts
  and negative `decimals` raise `ValueError`.

## Trade-offs
- A share can be rounded the "wrong" way: paid search is 25.587% but shows
  25 while email at 12.591% shows 13. No share is ever more than one unit
  from its exact value, but readers comparing two rows may notice.
- Hamilton rounding can show the Alabama paradox: adding a category or
  changing the total can take a unit away from an unchanged category. For
  reports that is usually fine; for seat allocation it is not.
- The rounded numbers are for display only. Downstream calculations should
  use the exact counts, not the shares.
- Tie-breaking by count and name is arbitrary but stable; teams may prefer a
  fixed business order (e.g. "other" always last to receive a unit).

## Run
```bash
python -m unittest -v test_solution.py
```
