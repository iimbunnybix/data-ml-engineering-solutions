# 138 · Revenue features dropped overnight, because the loader read CSV columns by position and the partner inserted a discount column

## Problem
A marketplace forecasts demand per SKU from each seller-partner's daily order export
(a CSV dropped in object storage). One Monday, forecasts for one large partner fell to a
fraction of normal, the replenishment system cut purchase orders for its best-selling
items, and several went out of stock within the week. The ingestion job had run green
every night: no parse errors, normal row counts.

## Root cause
The loader skipped the header and built each order from `row[0]`, `row[1]`, `row[2]`,
`row[3]`. Over the weekend the partner added a `discount` column *before* `amount`.
Every value after it moved one position to the right, so the pipeline read the discount
as the order amount. Discounts are numbers too, so `float()` succeeded and nothing failed.
In the test, the same two orders give a revenue of 2,398.00 from the old file and 50.00
from the new one.

## Solution
`load_by_name()` treats the header as the contract:
- **Map fields by name.** Header names are normalised (trimmed, lower-cased) and each
  required field is read from its own position, so inserted or reordered columns do not
  move values.
- **Fail loudly on what cannot be guessed.** A missing required column (e.g. renamed to
  `gross_amount`), a duplicated header name or a row whose field count differs from the
  header raises `SchemaError` with the line number. A stopped pipeline is noticed the
  same day; silently wrong numbers were noticed after stock ran out.
- **Report additions.** Columns the pipeline does not use are returned in
  `extra_columns`, so a new field is visible (and can be alerted on) without breaking
  the load.

## Trade-offs
- Name-based loading does not survive a *renamed* column; it turns that silent bug into a
  failed job. If partners rename often, keep a reviewed alias table rather than fuzzy
  matching.
- It cannot catch a column whose *meaning* changed under the same name (amounts switching
  from gross to net, or rupees to paise). Add value checks: compare daily totals and
  distributions with recent days and stop on large jumps.
- Self-describing formats (Parquet, Avro with a schema registry) or a written data
  contract with the partner prevent this class of bug better than any CSV parser.
- `csv.DictReader` gives name-based access too, but silently keeps the last of two
  duplicate header names and fills short rows with `None`; the explicit checks here
  avoid both.

## Run
```bash
python -m unittest -v test_solution.py
```
