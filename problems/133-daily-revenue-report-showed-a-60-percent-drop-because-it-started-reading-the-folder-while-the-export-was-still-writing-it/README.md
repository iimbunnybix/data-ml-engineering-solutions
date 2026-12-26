# 133 · Daily revenue report showed a 60 percent drop, because it started reading the folder while the export was still writing it

## Problem
An online shop's order system exports yesterday's orders to object storage every night,
one file per hour of the day (24 files) into a folder such as
`orders/date=2026-12-25/`. Writing all files takes about 40 minutes. The revenue report
that executives read at 7 a.m. was scheduled to start "as soon as the folder exists".
Several times a month the report showed revenue down by more than half; one morning the
CFO started an incident call about a "60% sales collapse" that never happened, and on
other days smaller shortfalls went unnoticed and were copied into the monthly forecast.

## Root cause
**The existence of the folder was used as the signal that the data was complete.** On
object storage the folder appears with the first file, while the other 23 are still being
written. The report read whatever files existed at that moment and summed them. In the
reproduction, reading after 12 of 24 hourly files gives 3,060,000 cents instead of
7,560,000, a 59.5% drop; reading right after the first file gives 200,000 cents and is
still accepted.

## Solution
- **The producer writes a completion marker last**: `_SUCCESS` contains a manifest listing
  every data file and its row count (`write_manifest`). Writing it last means its
  presence proves every other file was finished.
- **The consumer checks the partition against the manifest** (`check_against_manifest`)
  before reading anything: every listed file must exist with the stated row count
  (a truncated copy is caught), and files the manifest does not list are refused (a
  leftover from an earlier run would otherwise be counted).
- **Poll with a deadline** (`wait_and_compute_revenue`): if the partition is not ready,
  wait and try again; after two hours raise `PartitionTimeout` so someone is alerted. A
  late report is better than a wrong one that people act on.

## Trade-offs
- This needs the producer to write the manifest. If you cannot change the producer,
  weaker signals help: wait until the file list stops changing for N minutes, or check the
  row count against the source system, but both can still be fooled.
- Row counts catch truncation, not corrupted values; add checksums in the manifest when
  files are copied between systems.
- Table formats such as Delta Lake, Iceberg or Hudi make a whole batch of files visible
  in one atomic commit, which removes this class of problem for readers.
- Orchestrators offer the same pattern as "sensors" (e.g. wait for `_SUCCESS`); the
  important part is that the sensor watches the marker, not the folder.

## Run
```bash
python -m unittest -v test_solution.py
```
