# 106 · Coaching lifted the worst stores' scores 17 points and the uncoached worst stores rose just as much

## Problem
A retail chain with 10,000 stores collects a weekly customer-satisfaction
score per store. Operations ran a coaching program: every week, take the 10%
of stores with the lowest score, send a coach, and report the next week's
change. The first report showed the coached stores up **16.7 points** (on a
0-100 scale) and the program was about to be rolled out to every region at
considerable cost.

An analyst re-ran the numbers with a random half of the selected stores left
uncoached. In the simulation (seed 106, true coaching effect **zero**) the
1,000 selected stores averaged 45.0 against a chain average of about 70. The
500 coached stores rose 16.7 points; the 500 uncoached stores rose **17.6
points**. When coaching really adds 3 points, the naive report says 19.7.

## Root cause
A weekly score is the store's stable quality plus week-to-week noise (staff
absence, a broken freezer, a few angry reviews). Picking the lowest scores
selects stores that are somewhat worse *and* had an unlucky week. Next week
the luck is average again, so their scores rise towards their true level with
or without any intervention: **regression to the mean**. A before/after
comparison on a group chosen *because* its "before" was extreme measures that
rebound, not the program.

## Solution
- `naive_program_effect` keeps the original before/after report.
- `split_treated_and_holdout` randomly splits the selected stores into a
  coached group and a holdout that waits one cycle. Both were chosen by the
  same "worst score" rule, so both rebound by the same expected amount.
- `holdout_program_effect` reports coached change minus holdout change, which
  cancels the rebound. With zero true effect it reports **-0.9 points**; with
  a true effect of +3 it reports **+2.1**.
- `effect_standard_error` reports the uncertainty (**0.87 points** here), so
  the result is presented as effect ± 2 SE (both runs above contain the true
  value) instead of a single precise-looking number.

## Trade-offs
- Holding stores back delays help for half of them by one cycle. That is the
  price of knowing whether the program works; a stepped rollout (every store
  is coached eventually, in random order) keeps it fair.
- The estimate is noisy for small groups. With 1,000 selected stores the
  standard error is under a point; a 30-store pilot would not detect a
  3-point effect. Size the holdout before starting.
- Alternatives when a holdout is impossible: select on one week and measure
  on a *different* baseline (e.g. the average of several earlier weeks), or
  model regression to the mean explicitly with the score's test-retest
  reliability. Both rely on assumptions the randomised holdout does not need.
- Managers must not swap stores between groups; any non-random choice
  reintroduces selection bias. Log the assignment and its seed.

## Run
```bash
python -m unittest -v test_solution.py
```
