# 116 · Four in ten A/B tests had a "winner", but the shop's numbers did not improve

## Problem
A product team measured 20 metrics in every A/B test: orders, clicks, time on page and so
on. A change was shipped if at least one metric improved "significantly". The team was proud
of its success rate, yet after a year of winners the yearly sales were flat.

The test file repeats this with 2,000 simulated experiments in which the change has **no
effect on anything**. The old rule ships **798** of them (40%).

## Root cause
"Significant at 5%" means: if there is no effect, there is still a 5% chance that the metric
looks changed, half of it upwards. That is acceptable for one question.

The team asked 20 questions and took any yes. The chance that at least one of 20 unaffected
metrics looks better is `1 - 0.975^20`, about 40%. The winner was the metric with the most
luck that week, and luck does not repeat after the launch.

## Solution
- **One main metric decides.** It is written down before the test starts, and `decide` ships
  only if that metric improved significantly. Of the 2,000 useless changes, 52 (2.6%) still
  pass.
- **The other metrics are corrected for their number.** `holm_significant` uses Holm's method:
  the strongest result must pass a limit of 5% divided by the number of metrics, the next one
  a slightly milder limit, and so on. A false alarm among the 19 other metrics now appears in
  103 of 2,000 tests (about 5%).
- These other metrics do not decide, but they are shown. A clear rise in refunds is worth a
  look even if orders went up.

## Trade-offs
- The stricter limit misses small real effects in the other metrics. To find them, run a
  larger test or make that metric the main one next time.
- With hundreds of metrics Holm becomes very strict. If a few false alarms are acceptable,
  the Benjamini-Hochberg method is milder.
- Changing the main metric after seeing the results brings the problem back. Store the choice
  with the experiment before it starts.
- Splitting one metric by country, device and age creates many questions too, and needs the
  same correction.
- This does not cover checking the results every day and stopping early (problem 088).

## Run
```bash
python -m unittest -v test_solution.py
```
