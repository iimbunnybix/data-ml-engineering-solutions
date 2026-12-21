# 123 · Customers who order late at night got their "time to order" reminder at noon

## Problem
A food delivery app sends each customer one reminder a day, shortly before the time they
usually order. A nightly job computes that time from past orders. The campaign worked for
lunch and dinner customers. Customers who order around midnight got their reminder in the
middle of the day, ignored it, and many switched notifications off.

In a seeded test with 1,000 evening and night customers (habits between 18:00 and 02:00, 12
orders each), the old job is more than three hours off for **296** of them.

## Root cause
The job took the plain average of "minutes since midnight". Clock times start again at 0 at
midnight, so 23:00 is 1,380 and 01:00 is 60. Their average is 720, which is 12:00 noon, the
time farthest away from both.

Only customers with orders on both sides of midnight are affected, so the error disappears in
overall statistics.

## Solution
- `usual_minute` treats the day as a circle. Each order time becomes a direction, the
  directions are averaged, and the result is turned back into a clock time. 23:00 and 01:00
  now give midnight.
- The same calculation shows how close together the times are (1 = all equal, 0 = spread
  evenly). Below 0.5 the function returns `None`, because "usual time" has no meaning for a
  customer who orders at 06:00 and at 18:00. Send no reminder, or use a general one.

In the seeded test **no** customer is more than three hours off after the fix.

## Trade-offs
- A customer with two habits, lunch and dinner, gets a time in between or `None`. Finding the
  busiest hour is a better choice for such data.
- The limit of 0.5 is a choice. Check it against your own customers.
- Order times must be in the customer's local time before they are averaged.
- One very different order still moves the result a little. In the tests, a single order at
  noon moves an average of 23:45 by about 5 minutes.
- The same problem exists for weekdays, months, compass directions and longitudes.

## Run
```bash
python -m unittest -v test_solution.py
```
