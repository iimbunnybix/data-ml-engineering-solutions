# 121 · Users who changed their email landed in both train and test because the split hashed the email

## Problem
A subscription app retrains its churn model every month on the full event history. To keep
the split reproducible, the pipeline put each event row in the test set when a hash of the
row's email address fell in the lowest 20% of buckets. Offline AUC looked better every month,
and the new model kept "beating" the old one in the monthly comparison, but live churn
predictions did not improve.

In the tests' simulation (10,000 users, a seeded 8% of them — 786 users — change their email
before the February retrain):
- **268 users** have rows in both February train and February test (12.6% of the 2,128 test
  users). The model is graded partly on people it trained on.
- **135 users** that January's model was trained on are in February's test set, so the
  champion-vs-challenger comparison flatters January's model.
- January alone (no email changes yet) has no overlap at all, which is why the split had
  looked correct when it was built.

## Root cause
The split key was a **mutable** attribute. A user's old rows carry the old email and hash to
one side; rows after the change carry the new email and hash independently, landing on the
other side about a third of the time. Nothing about the user changed, but their side did.

## Solution
- **Hash an immutable key.** `SplitRegistry` places a user by hashing `user:<user_id>` with
  SHA-256 (Python's `hash()` is salted per process, so it is not reproducible across runs),
  and puts every row of that user on the same side. February overlap drops to 0 and no
  January training user enters February's test set.
- **Persist assignments.** The registry stores each user's side the first time it is seen
  and always returns the stored answer. Raising the test share from 20% to 30% then affects
  only new users; with pure hashing that change would move 1,006 January training users into
  test.

## Trade-offs
- The registry is extra state that must be stored, backed up and shared by every job that
  splits data; losing it silently reshuffles users. Pure `user_id` hashing without a registry
  is acceptable if the bucket rule never changes.
- Splitting by user means the test set measures performance on **unseen users**. If the
  product question is "how well do we predict for existing users next month", use a
  time-based split instead (train on months before T, test on month T).
- Accounts that are merged or split (two user_ids for one person) still leak; deduplicate
  identities before splitting.

## Run
```bash
python -m unittest -v test_solution.py
```
