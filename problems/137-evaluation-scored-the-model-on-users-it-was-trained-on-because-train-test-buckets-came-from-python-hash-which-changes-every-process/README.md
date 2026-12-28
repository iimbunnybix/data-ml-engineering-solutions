# 137 · Evaluation scored the model on users it was trained on, because train/test buckets came from Python's hash(), which changes every process

## Problem
A subscription app retrains its churn model every night. The training job puts 80% of
users in the training set and keeps 20% as a holdout; a separate evaluation job (a
different process, sometimes on a different machine) recomputes the holdout and reports
AUC to a dashboard that gates model promotion. For weeks the holdout AUC was excellent and
every new model was promoted. A proper A/B test then showed the retention campaign
driven by the model barely beat random targeting.

## Root cause
Both jobs split users with `hash(user_id) % 100 < 20`. Since Python 3.3, `hash()` of
`str` and `bytes` is salted with a random seed chosen when the interpreter starts
(`PYTHONHASHSEED`), as a defence against hash-flooding attacks. Each process therefore
draws a *different* 20%. In the test, two processes with seeds 1 and 2 over 10,000 users
pick holdouts of 2,003 and 2,062 users, and **79.8%** of the evaluation job's holdout users
were in the training job's training set. The model was largely graded on data it had
memorised. Nothing failed: within any one process the split looked perfectly fine.

## Solution
- `stable_bucket()` hashes `"<salt>:<user_id>"` with SHA-256 and maps it to one of
  10,000 buckets. SHA-256 is fully specified, so every process, machine and Python
  version agrees; a test runs the split in two interpreters with different
  `PYTHONHASHSEED` values and gets identical holdouts, and another pins one bucket value.
- `is_holdout()` keeps buckets below 2,000 (20%; 2,028 of the 10,000 test users).
- The **salt** names the split. A new model family gets its own salt, so its holdout is
  independent of the old one (about 20% overlap in the test) instead of reusing it.
- `leaked_share()` is a cheap guard to run in the evaluation job: any value above 0 means
  the holdout and training sets disagree.

## Trade-offs
- `PYTHONHASHSEED=0` would also make `hash()` repeatable, but only if every job, notebook
  and worker sets it, and the value of `hash()` can still change between Python versions.
  A cryptographic or specified hash (SHA-256, MurmurHash with a fixed seed, `zlib.crc32`)
  removes the dependency.
- Hash-based splits are random, not stratified: with rare labels a 20% bucket can still be
  unlucky. Stratify within the stable buckets if that matters.
- A user-level split does not stop *time* leakage (training on later events than you
  evaluate on); combine it with a time-based cut-off.
- Changing the salt or bucket count reshuffles everyone, which silently resets any long
  running holdout; treat them as versioned config.

## Run
```bash
python -m unittest -v test_solution.py
```
