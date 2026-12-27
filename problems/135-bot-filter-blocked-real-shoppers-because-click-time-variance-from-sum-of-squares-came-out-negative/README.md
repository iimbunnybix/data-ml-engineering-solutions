# 135 · Bot filter blocked real shoppers, because click-time variance computed from a sum of squares came out negative

## Problem
A ticketing site's streaming bot filter scores every browsing session. One of its
strongest features is the spread (standard deviation) of the session's click timestamps:
scripts fire all their requests within a few milliseconds, people spread their clicks
over seconds. Sessions with a spread under 50 ms are sent to a CAPTCHA wall. After the
feature job was rewritten as an incremental aggregate, the CAPTCHA rate jumped and the
support team was flooded with "your site thinks I'm a robot" complaints during a big
concert on-sale. In the reproduction, 14 of 20 simulated human sessions (50 clicks
spread over 2 seconds) are flagged as bots.

## Root cause
The new job kept `count`, `sum` and `sum of squares` per session and computed the
variance as `E[x²] − E[x]²`. Click timestamps are epoch milliseconds, about 1.8 × 10¹²,
so their squares are about 3 × 10²⁴. At that size the gap between neighbouring float64
values is 536,870,912 (`math.ulp(3.1e24)`), while the true variance of a two-second
session is about 288,000 ms². Subtracting two huge, almost equal numbers leaves only
rounding noise: in the test the formula gives −1,610,612,736. Someone had added
`max(0, …)` because the value "sometimes went negative", which turned the noise into a
spread of exactly 0, the signature of a perfect bot.

## Solution
`RunningStats` uses Welford's online algorithm. It keeps the running mean and `M2`, the
sum of squared distances from the mean, and updates them with the distance of each new
value to the mean, which is small (milliseconds), so the huge raw values are never
squared. The variance is `M2 / count`, which cannot go negative.
- Human sessions get their real spread (about 537 ms for the example session, matching
  `statistics.pstdev` to within one part in a million) and none of the 20 is flagged.
- A 20-request burst still has a spread of about 6 ms and is still flagged.
- `merge` combines two partial aggregates exactly (Chan et al.'s parallel formula),
  which a streaming or map-reduce job needs when a session's events are aggregated on
  different partitions; the tests check it against a single pass.

## Trade-offs
- Welford stores three numbers like the naive version, but each update needs a division,
  slightly slower than adding to two sums. That is rarely noticeable.
- Shifting values before squaring (subtract the session's first timestamp) also fixes
  this case and keeps simple sums, but needs the shift value stored and every merge to
  use the same shift.
- Precision is still limited by float64 for the mean itself (1.8 × 10¹² has a resolution
  of about 0.0002 ms), which is why the result matches to about 10⁻⁷ relative, not
  exactly. Storing timestamps relative to the session start avoids even that.
- The same cancellation hits SQL `VAR_POP` implementations that use sum of squares, and
  float32 feature pipelines much sooner; check how your engine computes variance before
  trusting it on large-magnitude columns.

## Run
```bash
python -m unittest -v test_solution.py
```
