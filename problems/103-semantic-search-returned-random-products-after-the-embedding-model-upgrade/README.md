# 103 · Semantic search returned random products after the embedding model upgrade

## Problem
A home-goods marketplace runs semantic search: product descriptions are
embedded offline by a nightly batch job into a vector index, and every
search query is embedded online by a query service, then matched by cosine
similarity. The ML team released a better embedding model and deployed it to
the query service on a Tuesday. Search click-through fell by more than half
within an hour; "sofa" returned garden hoses and phone cases. Offline
evaluation of the new model had looked great, and no service reported an
error. The nightly job that re-embeds the catalogue had not been changed, so
the index still held vectors from the old model.

In the simulation (50 products, 64-dimensional toy embeddings, one query per
product), the top result is correct for **100%** of queries when query and
index use the same model, and for **4%** when queries use the new model
against the old index: about what random choice among 50 products gives (2%).

## Root cause
An embedding is only meaningful relative to the model that produced it.
Two models (even two trainings of the same architecture) learn unrelated
coordinate systems, so the cosine similarity between a v2 query vector and a
v1 product vector carries no information. Nothing in the system recorded
which model built the index, so nothing could notice that the query encoder
and the index no longer matched. The vectors still had the right dimension,
so no shape check failed either.

## Solution
`solution.py`:
1. `VectorIndex` stores `model_version`, the model that built it.
2. `SearchService.search` raises `ModelMismatchError` if the query encoder's
   version differs from the index's, so a partial deployment fails loudly in
   the first request instead of silently returning noise.
3. `SearchService.upgrade` re-embeds the **whole** catalogue with the new
   model, checks the new index is complete, then switches the model and the
   index **together**. Queries keep using the old pair until the switch.

After the upgrade the tests show the new pair back at 100%.

## Trade-offs
- Re-embedding a large catalogue is expensive (GPU hours, and double storage
  while both indexes exist). It is still the only correct option; there is
  no reliable way to convert vectors between two models' spaces in general.
- In a real deployment the "switch together" is an index alias swap plus a
  query-service config that names the index version, so both read one value.
- Products added during the rebuild must be written to both indexes, or the
  new index must catch up from a change log before the switch.
- Some providers offer models trained to be backward compatible with an older
  version's space; treat that as a documented property to test, not an
  assumption.

## Run
```bash
python -m unittest -v test_solution.py
```
