# 113 · The board report said customers kept 30 times more money in their wallets than they really did

## Problem
A wallet company stores a snapshot of every account each night: account, day and
balance. The dashboard has a "customer money held" tile. For a single day the
number was right, and everybody trusted it.

For the board report somebody switched the same tile from day to month. In the
test data, 100 customers hold ₹5,000 each for the whole of November. The tile shows
**₹15,000,000 instead of ₹500,000**. The company nearly reported the wrong figure to
its bank partner, which asks for this number every month. October also looked better
than November, only because it has one more day.

## Root cause
The tile used `SUM(balance)`, as the sales tiles next to it do with their amounts.
Sales are a **flow**: the sales of Monday and Tuesday are different money, so adding
them is right. A balance is a **level**: on Tuesday it is mostly the same money as
on Monday. Adding the two counts it twice, and adding a month counts it 30 times.

Such numbers are called *semi-additive*. They can be added across accounts, but not
across time.

## Solution
Choose what the month should mean, and calculate that:
- `closing_balance` takes the **last known balance of each account** in the period
  and adds those. This is the figure for "how much do we hold?".
- `average_daily_balance` adds up the total of each day and divides by the number of
  **calendar days**. This is the figure for interest and bank fees.

Both use each account's latest snapshot on or before a day. If one nightly snapshot
is missing, the account does not disappear from the total for that day.

## Trade-offs
- The last known balance is carried forward without a limit. An account that is
  closed needs a final snapshot of 0, or it counts forever. Alert on accounts whose
  latest snapshot is old.
- The two figures differ whenever money moves, so write in the tile's title which one
  it shows.
- `average_daily_balance` reads all rows once per day, which is easy to follow but
  slow for big tables. In SQL, use a window function to pick the latest row.
- Other people can still write `SUM(balance)`. Most BI tools let you mark a measure as
  "last value over time"; do that in the shared model, not in each report.
- Stock levels, open tickets and subscriber counts are levels too and need the same
  treatment.

## Run
```bash
python -m unittest -v test_solution.py
```
