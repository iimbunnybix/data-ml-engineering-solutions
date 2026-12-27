"""Compute precision@k over k slots, so returning fewer results is not rewarded.

The search team's offline evaluation computed precision@10 as "relevant results
divided by results returned", and skipped queries that returned nothing to
avoid dividing by zero. A new high-confidence retrieval variant returned only
0-3 results per query; those few were usually relevant, so its "precision@10"
nearly doubled and it was shipped, while shoppers got far fewer relevant
products and many empty result pages.

The fix uses the standard definition: precision@k = relevant results in the
top k / k. Empty slots count as not relevant, and a query with no results
scores 0 instead of disappearing from the average. Recall@k and the
zero-result rate are reported next to it, because one number hides trade-offs.
"""
from __future__ import annotations

from dataclasses import dataclass

DEFAULT_K = 10


@dataclass(frozen=True)
class QueryResult:
    """What a search variant returned for one query, and what was relevant."""
    query: str
    returned_doc_ids: list[str]
    relevant_doc_ids: frozenset[str]


def relevant_in_top_k(result: QueryResult, k: int) -> int:
    """How many of the first k returned documents are relevant."""
    hits = 0
    for doc_id in result.returned_doc_ids[:k]:
        if doc_id in result.relevant_doc_ids:
            hits += 1
    return hits


def naive_precision_at_k(results: list[QueryResult], k: int = DEFAULT_K) -> float:
    """Original metric: divide by results returned; skip queries with no results."""
    per_query = []
    for result in results:
        returned = len(result.returned_doc_ids[:k])
        if returned == 0:
            continue
        per_query.append(relevant_in_top_k(result, k) / returned)
    return sum(per_query) / len(per_query)


def precision_at_k(results: list[QueryResult], k: int = DEFAULT_K) -> float:
    """Mean over ALL queries of (relevant in top k) / k."""
    if k < 1:
        raise ValueError("k must be at least 1")
    if not results:
        raise ValueError("cannot evaluate an empty query set")
    total = 0.0
    for result in results:
        total += relevant_in_top_k(result, k) / k
    return total / len(results)


def recall_at_k(results: list[QueryResult], k: int = DEFAULT_K) -> float:
    """Mean share of each query's relevant documents found in the top k.

    Queries with no relevant documents are skipped: there is nothing to recall.
    """
    per_query = []
    for result in results:
        if result.relevant_doc_ids:
            per_query.append(relevant_in_top_k(result, k) / len(result.relevant_doc_ids))
    if not per_query:
        raise ValueError("no query has any relevant document")
    return sum(per_query) / len(per_query)


def zero_result_rate(results: list[QueryResult]) -> float:
    """Share of queries that showed the user an empty page."""
    empty = 0
    for result in results:
        if not result.returned_doc_ids:
            empty += 1
    return empty / len(results)


@dataclass(frozen=True)
class Scorecard:
    precision_at_k: float
    recall_at_k: float
    zero_result_rate: float


def evaluate(results: list[QueryResult], k: int = DEFAULT_K) -> Scorecard:
    """The numbers a ship decision should look at together."""
    return Scorecard(precision_at_k(results, k), recall_at_k(results, k), zero_result_rate(results))
