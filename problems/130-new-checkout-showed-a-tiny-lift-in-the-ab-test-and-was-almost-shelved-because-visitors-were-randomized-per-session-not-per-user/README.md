# 130 · New checkout showed a tiny lift in the A/B test and was almost shelved because visitors were randomized per session, not per user

## Problem
An online shop rebuilt its checkout and ran an A/B test before rolling it out. The test
ran for two weeks on logged-in customers and reported a conversion lift of about a third
of a percentage point, too small to justify the migration work, and the project was
about to be shelved. A product manager then noticed that she had seen the new checkout
on her laptop in the morning and the old one on her phone in the evening.

A later test, randomized properly, showed the new checkout really lifted conversion by
about two percentage points: worth millions a year at the shop's volume, and nearly
thrown away because of how visitors were split.

## Root cause
The assignment service flipped a coin for every **session id**. Most customers come back
several times before buying, so in the simulation (100,000 users with 1 to 8 sessions
each) 75,397 users saw **both** checkouts.

- **Contamination.** Users learn a checkout over several visits. A "treatment" session
  usually belongs to a user who also saw the old checkout, and a "control" session to a
  user who also saw the new one, so the two groups look alike. The true lift is 2.0
  percentage points (10% vs 12% for a user who only sees one checkout); the per-session
  test measured 0.33.
- **False independence.** Sessions of one user are correlated, but the analysis treated
  every session as an independent sample, so its confidence intervals were too narrow
  even for the shrunken number.

## Solution
- **Assign by user.** `assign` hashes `experiment name + user id` with SHA-256 into one
  of 10,000 buckets. The same user always lands in the same bucket, on every session and
  device, without storing anything. Salting with the experiment name stops one user from
  being in treatment for every experiment at once.
- **Keep logged-out traffic out.** A visitor without a user id cannot be tracked across
  sessions, so `assign` returns `None`: they see the default checkout and are excluded
  from the analysis.
- **Analyse per user.** The unit of analysis is the unit of randomization. With per-user
  assignment no user sees both checkouts, the split is about 50/50 across users, and the
  measured lift in the same simulation is 2.02 percentage points.

## Trade-offs
- Excluding logged-out visitors means the result describes logged-in customers only. To
  include anonymous traffic, assign by a long-lived device cookie and accept that one
  person on two devices can still see both variants.
- Per-user analysis has fewer independent units than sessions, so the test needs more
  traffic or more time to reach the same power. That is the honest sample size; the
  per-session one was overstated.
- If you must analyse a per-session metric, use methods that respect clustering by user
  (the delta method or a user-level bootstrap) rather than a plain two-proportion test.
- Changing the split share or the bucket count mid-test moves users between variants.
  Fix them before the test starts and use a new experiment name for a new test.

## Run
```bash
python -m unittest -v test_solution.py
```
