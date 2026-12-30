# 141 · Revenue by category showed everything as "Unknown" the morning after the product dimension was rebuilt, because surrogate keys were random UUIDs

## Problem
An online fashion retailer's warehouse has `fct_orders` (one row per order
line, stamped with a `product_key`) and `dim_product` (one row per product,
with its category). `dim_product` is small, so the nightly job simply
rebuilds it from the ERP export: truncate, then insert every product with a
new surrogate key from `uuid4()`. Orders are loaded during the day using
the keys in that day's `dim_product`.

Every morning the "revenue by category" dashboard showed almost all revenue
under **Unknown**. The data team had a workaround, a view that re-joined
facts to products on SKU, but the finance extract and two ML features still
used `product_key`, and a re-run of a failed dimension load in the middle
of the day orphaned the facts loaded that same morning.

The tests simulate a month: 500 products in 5 categories, 400 orders a day
for 30 days (12,000 fact rows, $1,236,486.75), with the dimension rebuilt
every night. After the last rebuild, **100%** of that revenue joins to no
product. With the fix, all of it lands in the five real categories.

## Root cause
A surrogate key exists so facts can point at a dimension row, and that only
works if the key for a given product never changes. `uuid4()` is random, so
every rebuild gave every product a new key, and every fact loaded before
the rebuild pointed at a key that no longer existed. The natural key
(source system plus SKU) was stable all along; the warehouse just did not
use it to make the surrogate key.

## Solution
- `product_key(source, sku)` returns `uuid5(PRODUCT_KEY_NAMESPACE, name)`.
  UUID version 5 is a SHA-1 hash of a namespace plus a name (RFC 4122), so
  the same product gets the same key in every rebuild, in every process and
  on every machine, without a lookup table. The namespace is a constant
  that must never change.
- `natural_key_name` encodes the parts as a JSON list, so `("erp", "1|2")`
  and `("erp|1", "2")` cannot produce the same name, and strips stray
  whitespace around the SKU so `"SKU-1 "` and `"SKU-1"` are one product.
  The source system is part of the key, so the same SKU in two systems
  stays two products.
- `build_dimension` still rebuilds from scratch; it simply produces the
  same keys. Catalog order does not matter.
- An order for a product that is not in the dimension still shows as
  Unknown, which is the correct signal for a real missing product.

## Trade-offs
- A deterministic key fixes the identity of a product, not its history. For
  a type-2 slowly changing dimension, hash the natural key **and** the
  version's `valid_from`, or keep a durable key table instead.
- If the natural key itself is unstable (the ERP renumbers SKUs), any
  derived key breaks too; then a persistent mapping table maintained by the
  load is needed (an insert-only "key registry").
- 128-bit UUID keys are larger than integer keys, which costs storage and
  join speed in some engines; a 64-bit hash is smaller but needs a
  collision check at load time.
- Rebuilding the dimension with stable keys still loses rows for products
  deleted from the ERP; keep them (flagged as inactive) if old facts must
  still show their category.

## Run
```bash
python -m unittest -v test_solution.py
```
