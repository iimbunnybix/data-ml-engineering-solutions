# 126 · New pet products were recommended as garden furniture because unknown categories used index -1

## Problem
A home-goods marketplace recommends "similar products" with a model that represents each
product partly by an embedding of its category. The embedding table is trained weekly; between
trainings, products arrive in categories the model has never seen.

The marketplace launched a "pets" category. For the next week, dog beds and cat trees were
shown in the "You may also like" box under patio sets and garden benches, and patio-set pages
recommended litter boxes. Click-through on recommendations for both categories dropped, and
nothing failed: no error, no alert, no missing value in any log.

## Root cause
The lookup returned `-1` when a category was not in the training vocabulary, and the code then
read `table[-1]`. In Python, NumPy and PyTorch a negative index is valid: `-1` means **the last
row**. The vocabulary was sorted, and "garden" was the last category, so every unknown category
silently got exactly the garden vector. In the tests the "pets" vector has a cosine similarity
of 1.0 with "garden".

The "not found" value was also a valid index, so no check downstream could tell the
difference.

## Solution
- **Row 0 is reserved for unknown categories** (`UNKNOWN_TOKEN`). `build_embeddings` puts it
  first and the trained categories after it, so "not found" is a real, dedicated row instead of
  someone else's.
- The unknown vector is **all zeros**, so its cosine similarity with every real category is 0;
  new products are not pulled towards any one category.
- `unknown_lookups` **counts lookups per unknown category**, so monitoring can show "pets: 12,000
  unknown lookups" and trigger retraining.
- `checked_row` **refuses negative and out-of-range indices**, so a future `-1` raises
  `IndexError` instead of reading the last row.

## Trade-offs
- A zero vector is a neutral fallback, not a good representation. Better: during training,
  send rare categories (or a random small share of all rows) to the unknown row so it learns
  an "average new product" vector, or initialise a new category from its parent category
  ("pets" under "home") until the next training.
- Every new category shares one row until retraining, so new categories look alike to the
  model. Hashing unknown names into a few buckets separates them a little, at the cost of
  collisions (see problem 032).
- Reserving row 0 changes every index by one, so the table and the vocabulary must be saved and
  versioned together; loading an old vocabulary with a new table shifts every category.
- The same `-1` trap appears wherever "not found" is returned as `-1`, such as `str.find` and
  hand-written lookup helpers; always check for "not found" before using the value as an index.

## Run
```bash
python -m unittest -v test_solution.py
```
