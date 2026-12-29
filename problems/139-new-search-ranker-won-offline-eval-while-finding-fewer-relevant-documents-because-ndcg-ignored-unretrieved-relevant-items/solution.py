"""Compute NDCG@k against all judged relevant documents, not just the retrieved ones.

The offline evaluation of a search ranker normalised each query's DCG by the
ideal DCG of the *retrieved* list re-sorted. Relevant documents the ranker never
returned were ignored, so a ranker that returned one relevant document at rank 1
and nothing else useful scored a perfect 1.0, beating a ranker that found every
relevant document.

The fix builds the ideal ranking from the full relevance judgments (qrels) of
the query, so missing relevant documents lower the score, and it reports
queries with no relevant judgments separately instead of scoring them.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

DEFAULT_K = 10
FIRST_RANK = 1

# Relevance judgments for one query: document id -> graded relevance (0 = not relevant).
Judgments = dict[str, int]


def discount(rank: int) -> float:
    """Standard log2 position discount: rank 1 -> 1.0, rank 2 -> 0.63, ..."""
    return 1.0 / math.log2(rank + 1)


def gain(relevance: int) -> float:
    """Exponential gain, so a 'perfect' (3) result counts far more than 'fair' (1)."""
    return 2 ** relevance - 1


def dcg(relevances: list[int], k: int) -> float:
    """Discounted cumulative gain of the first k relevance grades, in rank order."""
    total = 0.0
    for position, relevance in enumerate(relevances[:k]):
        total += gain(relevance) * discount(position + FIRST_RANK)
    return total


def grades_of(ranking: list[str], judgments: Judgments) -> list[int]:
    """Relevance grade of each returned document; unjudged documents count as 0."""
    grades = []
    for doc_id in ranking:
        grades.append(judgments.get(doc_id, 0))
    return grades


# --- the original version ---------------------------------------------------
def naive_ndcg_at_k(ranking: list[str], judgments: Judgments, k: int = DEFAULT_K) -> float:
    """Original metric: ideal = the retrieved documents re-sorted by grade.

    Bug: relevant documents that were never retrieved are not in the ideal
    list, so missing them costs nothing.
    """
    grades = grades_of(ranking[:k], judgments)
    ideal = sorted(grades, reverse=True)
    ideal_dcg = dcg(ideal, k)
    if ideal_dcg == 0:
        return 0.0
    return dcg(grades, k) / ideal_dcg


# --- the fix ----------------------------------------------------------------
def ideal_dcg_from_judgments(judgments: Judgments, k: int) -> float:
    """Best possible DCG@k using every relevant document judged for the query."""
    relevant_grades = []
    for relevance in judgments.values():
        if relevance > 0:
            relevant_grades.append(relevance)
    relevant_grades.sort(reverse=True)
    return dcg(relevant_grades, k)


def ndcg_at_k(ranking: list[str], judgments: Judgments, k: int = DEFAULT_K) -> float | None:
    """NDCG@k normalised by the full qrels; None when the query has no relevant documents.

    Returning None (instead of 0 or 1) lets the caller exclude such queries
    explicitly: no ranker can do well or badly on them.
    """
    ideal = ideal_dcg_from_judgments(judgments, k)
    if ideal == 0:
        return None
    return dcg(grades_of(ranking, judgments), k) / ideal


@dataclass
class EvaluationReport:
    """Mean NDCG over scorable queries, plus the queries that could not be scored."""
    mean_ndcg: float
    scored_queries: int
    queries_without_relevant_documents: list[str] = field(default_factory=list)


def evaluate(rankings: dict[str, list[str]], qrels: dict[str, Judgments],
             k: int = DEFAULT_K) -> EvaluationReport:
    """Mean NDCG@k over every judged query; a query the ranker skipped scores 0."""
    scores = []
    unscorable = []
    for query_id in sorted(qrels):
        # A missing ranking is an empty result list, not a query to drop.
        score = ndcg_at_k(rankings.get(query_id, []), qrels[query_id], k)
        if score is None:
            unscorable.append(query_id)
        else:
            scores.append(score)
    mean = sum(scores) / len(scores) if scores else 0.0
    return EvaluationReport(mean, len(scores), unscorable)


def naive_evaluate(rankings: dict[str, list[str]], qrels: dict[str, Judgments],
                   k: int = DEFAULT_K) -> float:
    """Original evaluation: mean of naive NDCG over the queries the ranker answered."""
    scores = []
    for query_id, ranking in rankings.items():
        scores.append(naive_ndcg_at_k(ranking, qrels.get(query_id, {}), k))
    return sum(scores) / len(scores) if scores else 0.0
