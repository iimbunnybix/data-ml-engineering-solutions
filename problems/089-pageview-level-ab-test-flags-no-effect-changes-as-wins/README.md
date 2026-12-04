# 089 · Almost half of our A/A tests showed a "significant" click-through change

## Problem
A content site measures every UI experiment by click-through rate (clicks
per article pageview). Users are randomised into control or variant by user
id. The experimentation dashboard then ran a two-proportion z-test on
**pageviews**: total clicks and total pageviews per arm, as if every
pageview were an independent coin flip.

Product teams shipped a steady stream of "significant" CTR wins that never
showed up in quarterly engagement. The data team ran A/A tests (both arms
identical) through the same dashboard to check it.

In the simulation (5,000 users, 72,184 pageviews, median 7 pageviews per
user but up to 1,440 for the heaviest, the top 1% of users producing 20.8%
of all pageviews; seed 8; 1,000 A/A re-randomisations), the pageview-level
test calls **46.6%** of A/A tests significant at the 5% level. The
user-level test calls **5.7%**.

## Root cause
The unit of randomisation is the user, but the unit of analysis was the
pageview. Pageviews of one user are strongly correlated: each user has a
personal tendency to click, and a heavy user puts hundreds of pageviews with
that same tendency into one arm. Which arm the few heavy, click-happy users
land in moves the arm's CTR far more than independent pageviews ever could.

The binomial standard error `sqrt(p(1-p)/pageviews)` assumes independence,
so it is much too small. On one split of the simulated users the true
(user-level) variance of an arm's CTR is **3.5x** the binomial one, i.e. the
real standard error is almost twice what the dashboard used. The
z-statistics are inflated accordingly and noise looks like a lift.

An extreme but real pattern: 999 ordinary users per arm, plus one user in the
variant with 1,000 pageviews and 300 clicks. The pageview test gives
z = 17.7; at the user level it is z = 1.19, not significant. One person is
not evidence that a design works.

## Solution
`solution.py` keeps `naive_z_score` and adds `user_level_z_score`:

- **One observation per user.** Each user contributes a
  `(clicks, pageviews)` pair, the thing that was actually randomised.
- **Delta method for the ratio metric.** CTR is `sum(clicks) / sum(pageviews)`,
  a ratio of two per-user means. Its variance is estimated from the per-user
  residuals `clicks - CTR * pageviews`, divided by `n * mean_pageviews²`.
  This reflects how much whole users differ, heavy users included, and needs
  one pass over users (no resampling).
- **A/A check built in.** `aa_false_positive_rates` re-randomises the same
  users many times and reports how often each analysis cries wolf. Running it
  on your own traffic is the quickest way to validate an experiment pipeline.

When every user has exactly one pageview, both variances agree (a test checks
this), so the fix only changes results where the old test was wrong.

## Trade-offs
- The delta method is a large-sample approximation. With very heavy tails
  and few users the user-level rate can still drift from 5% (5.7% here); a
  user-level (cluster) bootstrap is an alternative that makes fewer
  assumptions but costs thousands of resamples per metric.
- Capping or winsorising per-user pageviews (bots, kiosks) reduces variance
  and improves power, but changes the metric; decide the cap before the test.
- Correct standard errors are wider, so tests need more users to detect the
  same lift. That power was never real; the old test only looked powerful.
- Any metric whose denominator is not the randomisation unit (revenue per
  session, latency per request) has the same problem and needs the same fix.

## Run
```bash
python -m unittest -v test_solution.py
```
