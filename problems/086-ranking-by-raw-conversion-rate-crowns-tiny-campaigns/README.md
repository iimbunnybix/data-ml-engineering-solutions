# 086 · The "top campaigns" dashboard was full of campaigns with a handful of clicks, and budget moved to ads that converted no better than average

## Problem
A growth team's dashboard lists the ten best ad campaigns by conversion rate,
and each week budget is shifted toward the top of that list. Hundreds of
campaigns run at once: some are proven, with tens of thousands of clicks,
and many are new or niche, with a few dozen clicks or fewer.

The list was consistently dominated by tiny campaigns showing 15-50%
conversion rates. Budget moved to them, and the next week they converted at
ordinary rates while the proven winners had lost spend.

In the reproduction (300 campaigns, true rates 1-8%, about half with 1-30
clicks and half with 1,000-30,000), the original top ten **all have 30
clicks or fewer** (12.5 clicks on average). They **show an average
conversion rate of 21.0%, but their true rate is 5.7%**, barely above the
4.5% average of all campaigns. The fixed ranking's top ten have a true rate
of **7.7%**.

## Root cause
**Sorting by a raw ratio ignores how much evidence stands behind it.** A rate
from 3 clicks can only be 0%, 33%, 67% or 100%; with hundreds of small
campaigns, some will land on 1 of 3 or 1 of 2 by luck alone. The top of a
raw-rate ranking is therefore where the noisiest estimates collect, not the
best campaigns (the same reason the best and worst hospitals or schools by
raw rate are usually the smallest ones).

## Solution
`solution.py`:

- **Rank by the Wilson score lower bound.** `wilson_lower_bound` gives the
  rate the campaign at least achieves with 97.5% confidence (lower end of a
  95% interval). 1,700 conversions in 20,000 clicks (8.5%) has a bound of
  **8.1%**; 12 in 150 (8.0%) only **4.6%**, so the proven campaign ranks
  first. Wilson stays within [0, 1] and behaves at 0% and 100% observed
  rates, unlike "rate minus 1.96 standard errors".
- **A minimum sample floor.** At rates of a few percent even Wilson is not
  enough for the very smallest campaigns: 1 conversion in 2 clicks has a
  bound of **9.5%**, above every real campaign here. Campaigns below
  `MIN_CLICKS_TO_RANK` (100) are not ranked; `needs_more_data` lists them
  separately (146 campaigns in the reproduction) so they are visible, not hidden.
- Ties are broken by name so the dashboard is stable between refreshes.

## Trade-offs
- The bound is deliberately pessimistic: a genuinely great new campaign
  stays off the list until it has enough clicks. If exploring new campaigns
  matters, give them a separate exploration budget (or use a bandit such as
  Thompson sampling) rather than letting noise pick them.
- An empirical-Bayes alternative shrinks each rate toward the overall
  average with a Beta prior fitted to all campaigns; it ranks by an expected
  rate instead of a worst case, but the prior must be refitted and explained.
- The floor of 100 clicks and the 95% level are judgement calls; they should
  follow from how costly a wrong budget shift is.

## Run
```bash
python -m unittest -v test_solution.py
```
