# 101 · Clickstream row counts fell 92% after a log shipper upgrade, and the loader reported success

## Problem
A product analytics pipeline loads hourly clickstream files from object
storage into the warehouse. Each file is gzip-compressed JSON lines written
by a log shipper on the web hosts. After the platform team upgraded the
shipper, the "events per hour" dashboard dropped by about 92% for the hosts
on the new version. Every load job was green: no errors, no rejected rows,
row counts recorded faithfully. Funnel and retention reports built on the
day's data were wrong, and two days of experiment results had to be rerun.

In the simulation (12 flushes per hour, 500 events each) the loader stores
**500 of 6,000 events**: it keeps 8.3% and drops 91.7%.

## Root cause
The new shipper version flushes its buffer every five minutes, and each
flush appends a complete **gzip member** to the hourly file. The gzip format
allows this: a file can be several members back to back, and `gunzip` or
Python's `gzip` module decompress them all.

The loader instead used a single `zlib.decompressobj(16 + MAX_WBITS)`. That
object stops at the end of the first member and puts everything after it in
`decompressor.unused_data`. The code never looked there, so the other 11
members were dropped without an exception. The same code also accepted a
truncated file and returned the rows it could decode, so a half-uploaded
file would have been "loaded" too.

## Solution
`load` in `solution.py`:

1. **Decompresses member by member**: after each member, it starts a new
   decompressor on `unused_data` until no bytes remain, and reports how many
   members it read.
2. **Checks that each member finished** (`decompressor.eof`, which is only set
   after the CRC and length trailer are verified). A file cut off mid-member
   raises `CorruptFile` instead of returning partial rows.
3. **Rejects bytes that are not a gzip member** after the last one, empty
   files, and corrupted data, so the job fails and can be retried or
   quarantined.

The tests build a 12-member file and check that all 6,000 events load in
order and that the result matches Python's own `gzip.decompress`.

## Trade-offs
- In pure Python, `gzip.decompress` or `gzip.open` already handle multiple
  members; the bug appears when code uses `zlib` directly (often for
  streaming) or a library or engine that only reads one member. Check every
  reader in the pipeline, including other languages and tools.
- A row-count reconciliation against the producer (the shipper's own
  "events sent" metric) would have caught this and any other silent loss;
  it costs an extra metric but is worth having.
- Some writers pad files with zero bytes after the last member. This loader
  treats that as corrupt; if your producers do it, strip trailing zeros
  explicitly rather than ignoring all trailing data.
- Many small members compress slightly worse than one large one. That is
  the shipper's trade-off for durability, not something the reader should
  undo.

## Run
```bash
python -m unittest -v test_solution.py
```
