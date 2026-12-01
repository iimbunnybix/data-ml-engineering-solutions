"""Compute AUC and precision@k so that tied scores cannot borrow the labels' order.

The offline evaluation sorted rows by score with a stable sort and then walked
the ranking. The eval file was itself sorted by label (positives first), so
whenever many rows shared one score, the stable sort kept the positives on top
and a model that output the same score for almost everything got an AUC near
1.0. This module treats ties as ties: AUC uses the Mann-Whitney statistic with
average ranks (a tied positive/negative pair counts as half a win), and
precision@k uses the expected precision when the k-th place cuts a tied block.
"""
from __future__ import annotations

import math

POSITIVE = 1
NEGATIVE = 0


# --- input checks ---------------------------------------------------------
def check_inputs(scores: list[float], labels: list[int]) -> None:
    """Scores and labels must line up, labels must be 0/1, scores must be finite."""
    if len(scores) != len(labels):
        raise ValueError(f"{len(scores)} scores but {len(labels)} labels")
    if not scores:
        raise ValueError("no rows to evaluate")
    for label in labels:
        # WHY: True == 1 would pass "label in (0, 1)", and so would 1.0.
        if type(label) is not int or label not in (POSITIVE, NEGATIVE):
            raise ValueError(f"labels must be the ints 0 or 1, got {label!r}")
    for score in scores:
        # WHY: NaN compares false with everything, which makes sorting order arbitrary.
        if not math.isfinite(score):
            raise ValueError(f"scores must be finite, got {score!r}")


def check_k(k: int, row_count: int) -> None:
    """k must be a whole number of rows between 1 and the number of rows."""
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= row_count:
        raise ValueError(f"k must be an int in [1, {row_count}], got {k!r}")


def count_classes(labels: list[int]) -> tuple[int, int]:
    """(positives, negatives); AUC is undefined unless both are present."""
    positives = sum(labels)
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        raise ValueError("AUC needs at least one positive and one negative")
    return positives, negatives


# --- original version ----------------------------------------------------
def naive_ranking(scores: list[float], labels: list[int]) -> list[int]:
    """Labels ordered by score, highest first. The stable sort keeps file order on ties."""
    rows = list(zip(scores, labels))
    rows.sort(key=lambda row: row[0], reverse=True)
    return [label for _, label in rows]


def naive_auc(scores: list[float], labels: list[int]) -> float:
    """The bug: counts (positive above negative) pairs in a tie-blind ranking."""
    check_inputs(scores, labels)
    positives, negatives = count_classes(labels)
    positives_seen = 0
    correctly_ordered_pairs = 0
    for label in naive_ranking(scores, labels):
        if label == POSITIVE:
            positives_seen += 1
        else:
            # Every positive already passed is "ranked above" this negative,
            # including positives that merely had the same score.
            correctly_ordered_pairs += positives_seen
    return correctly_ordered_pairs / (positives * negatives)


def naive_precision_at_k(scores: list[float], labels: list[int], k: int) -> float:
    """The bug: the first k rows of the tie-blind ranking."""
    check_inputs(scores, labels)
    check_k(k, len(scores))
    return sum(naive_ranking(scores, labels)[:k]) / k


# --- fixed version -------------------------------------------------------
def tied_blocks(scores: list[float], labels: list[int]) -> list[tuple[float, int, int]]:
    """(score, rows, positives) for each distinct score, highest score first.

    Grouping rows by score is what makes the metrics ignore row order: inside
    a block, nothing tells the rows apart.
    """
    rows_per_score: dict[float, int] = {}
    positives_per_score: dict[float, int] = {}
    for score, label in zip(scores, labels):
        rows_per_score[score] = rows_per_score.get(score, 0) + 1
        positives_per_score[score] = positives_per_score.get(score, 0) + label
    blocks = []
    for score in sorted(rows_per_score, reverse=True):
        blocks.append((score, rows_per_score[score], positives_per_score[score]))
    return blocks


def auc(scores: list[float], labels: list[int]) -> float:
    """Probability a random positive outscores a random negative; ties count 0.5.

    Walk blocks from the highest score down. Each positive in a block beats
    every negative in lower blocks and half-beats each negative in its own.
    """
    check_inputs(scores, labels)
    positives, negatives = count_classes(labels)
    total_negatives_below = negatives
    wins = 0.0
    for _, block_rows, block_positives in tied_blocks(scores, labels):
        block_negatives = block_rows - block_positives
        total_negatives_below -= block_negatives
        wins += block_positives * total_negatives_below
        wins += 0.5 * block_positives * block_negatives
    return wins / (positives * negatives)


def precision_at_k(scores: list[float], labels: list[int], k: int) -> float:
    """Expected precision of the top k when tied rows are ordered at random.

    Whole blocks that fit in k count fully. If the k-th place falls inside a
    block, only part of it is taken, and on average that part has the block's
    own positive rate.
    """
    check_inputs(scores, labels)
    check_k(k, len(scores))
    slots_left = k
    expected_positives = 0.0
    for _, block_rows, block_positives in tied_blocks(scores, labels):
        if slots_left == 0:
            break
        taken = min(block_rows, slots_left)
        expected_positives += block_positives * taken / block_rows
        slots_left -= taken
    return expected_positives / k
