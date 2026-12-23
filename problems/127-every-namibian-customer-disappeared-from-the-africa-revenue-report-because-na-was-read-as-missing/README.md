# 127 · Every Namibian customer disappeared from the Africa revenue report because "NA" was read as missing

## Problem
A retailer expanding into southern Africa tracked revenue per region from a nightly
customer extract (CSV, with an ISO 3166 two-letter `country` column). The Namibia launch
looked like a failure: the Africa dashboard showed South Africa, Kenya and Botswana, but
zero Namibian revenue, while the "unknown country" bucket grew every week. The regional
team nearly cut the Namibia marketing budget before someone opened the raw file and saw
thousands of rows with `country = NA`.

## Root cause
The shared CSV loader replaced a fixed set of "missing value" tokens with `None` in
**every column**: `""`, `"NA"`, `"N/A"`, `"NULL"`, `"NaN"` and so on. That is the same
default that common tools use (pandas `read_csv`, for example, treats `"NA"` as missing
unless told otherwise). But `NA` is also the ISO code for **Namibia**. Every Namibian
customer was loaded with `country=None` and grouped under "unknown". Nothing failed,
because "missing country" was a legitimate state the report already handled.

In the tests, 1,250 of 2,450 of the Africa spend lands in "unknown".

## Solution
- **Missing tokens are a per-column setting.** Code columns (`customer_id`, `country`)
  treat only an empty cell as missing; numeric columns such as `lifetime_spend` keep the
  usual tokens, where `NA` really does mean "not available".
- **Present country values are validated** against the known code list, so a typo, or a
  different missing spelling such as `N/A`, fails the load with the line number instead
  of being quietly reclassified.

With the fix, Africa's total is the full 2,450 and only rows with an empty country go
to "unknown".

## Trade-offs
- Each new code-like column needs its own setting; a schema file listing every column's
  missing tokens and type keeps that in one place.
- Strict validation can fail a whole nightly load for one bad row. Quarantining bad rows
  to a side table while loading the rest is an alternative, as long as the quarantine
  count is monitored.
- The same trap exists for other real values that look like nulls: the surname "Null",
  the Norwegian code `NO` in YAML 1.1 (parsed as false), or the string "None".

## Run
```bash
python -m unittest -v test_solution.py
```
