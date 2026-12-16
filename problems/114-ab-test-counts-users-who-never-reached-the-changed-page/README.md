# 114 · A better checkout page was thrown away because the A/B test showed "no effect" among users who never opened checkout

## Problem
A shop tested a box with the exact delivery date on its checkout page. Each visitor was
put in group A or B when they arrived at the site. After two weeks the result was "no
significant difference", and the box was removed. Yet customer interviews were full of
praise for it, and the next three checkout tests ended the same way.

Only one visitor in ten reaches checkout. All others saw exactly the same shop in both
groups, and some of them ordered through the mobile app anyway.

The tests simulate this 200 times with 4,000 visitors per group. The box really raises
orders from 20% to 30% among those who see it. The original analysis notices that in
only **41 of 200** experiments.

## Root cause
The analysis counted **everybody who was assigned**, not those who could be affected.

With 10% reaching the page, an improvement of 10 points shrinks to 1 point over the whole
group. The other 90% add no information about the box, but their orders still go up and
down by chance. The small signal disappears in that noise.

## Solution
- The event "reached checkout" is logged in **both groups**, before the page is drawn.
- `analyse_exposed` compares only visitors with that event. With the same experiments, it
  finds the improvement in **183 of 200**.
- `check_equal_reach` first checks that both groups reached the page equally often. If not,
  the groups are no longer comparable, and it raises `UnequalReach` instead of giving an
  answer. This also catches the common mistake of logging the event only in the new version.

If the box does nothing, the fixed analysis reports a difference in 12 of 200 experiments.
That is close to the 5% of false alarms which the significance level allows.

## Trade-offs
- The result is now "+10 points **among checkout visitors**". For the effect on the whole
  shop, multiply by the share who reach checkout: about +1 point here.
- The filter must be something the change cannot influence. "Reached checkout" is fine for
  a box on that page, but not for a test of the "go to checkout" button.
- Orders made before the visitor reached checkout cannot be caused by the box. Real data
  has time stamps, so count only orders after the event. The example leaves that out.
- Fewer visitors are counted, so check that the remaining number is still large enough.
- It is even better to assign the group only when the visitor opens checkout. Then nobody
  has to be filtered out later.

## Run
```bash
python -m unittest -v test_solution.py
```
