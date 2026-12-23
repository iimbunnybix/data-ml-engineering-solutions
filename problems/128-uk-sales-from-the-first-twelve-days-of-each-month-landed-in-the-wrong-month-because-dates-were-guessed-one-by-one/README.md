# 128 · UK sales from the first twelve days of each month landed in the wrong month because dates were guessed one by one

## Problem
A clothing chain with stores in the US and the UK loads each store's daily sales export
into the warehouse. After the UK stores joined, the UK monthly sales chart turned jagged:
every month looked weak, a few random months looked strong, and stock replenishment, which
is planned from monthly sales, sent UK stores too little in some months and too much in
others. Finance found the gap when UK card settlements for April did not match the April
sales total in the warehouse.

## Root cause
Both countries write dates as `NN/NN/YYYY`, but US stores mean month/day and UK stores
mean day/month. The loader parsed **each value on its own**: month/day first, and
day/month only if that failed.

- `25/04/2024` fails as month/day (there is no month 25), so the fallback gives
  25 April. Correct.
- `03/04/2024` (3 April in the UK) is a valid month/day date, so it became **4 March**.

So every UK sale from the 1st to the 12th of a month moved to another month, silently,
while sales from the 13th onwards were right, which made the error look like noise. In the
tests a UK April file is split into March 100, November 200 and April 700.

## Solution
- **Decide the order once per file.** One store's export uses one format, so
  `detect_file_order` keeps only the order that fits **every** value. A single `25/04`
  proves day-first for the whole file, including its `03/04`.
- **Refuse to guess.** If every value fits both orders (only days 1-12 in the file), or
  no single order fits all of them (a mixed file), loading fails with
  `AmbiguousDateOrder`.
- **Configure known stores.** A per-store `known_order` resolves files that are
  ambiguous by themselves, such as a file with only early-month dates.

With the fix the same April file books all 1,000 in April.

## Trade-offs
- Early in a month every file is ambiguous, so in practice each store's order should be
  configured, with detection as a cross-check that alerts when a file contradicts it.
- The real fix is upstream: ask stores to export ISO 8601 (`2024-04-03`), which has one
  reading. Format detection is a guard for the sources you cannot change.
- Tools that guess per value (spreadsheet imports, some date-parsing libraries) have the
  same failure; set the format explicitly instead of letting them infer it.

## Run
```bash
python -m unittest -v test_solution.py
```
