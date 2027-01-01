"""Evaluate a ticket classifier per class instead of with one micro-averaged F1.

The support-ticket router was approved because its F1 score was about 0.94.
That score was micro-averaged: for single-label classification micro F1 equals
plain accuracy, so it is dominated by the huge "general" class and barely moves
when the small "billing" class is almost always wrong.

The fix reports precision, recall and F1 for every class, a macro F1 that gives
each class equal weight, and a release gate that fails when any class's recall
is below a minimum, naming the classes that failed.
"""
from __future__ import annotations

from dataclasses import dataclass

# Every class must route at least this share of its own tickets correctly.
MIN_RECALL_PER_CLASS = 0.80
# The old release rule: ship if the (micro) F1 is at least this.
OLD_F1_THRESHOLD = 0.90


@dataclass(frozen=True)
class ClassScores:
    label: str
    precision: float
    recall: float
    f1: float
    support: int  # how many tickets truly belong to this class


def safe_divide(numerator: int, denominator: int) -> float:
    """numerator / denominator, or 0.0 when there is nothing to divide by."""
    if denominator == 0:
        return 0.0
    return numerator / denominator


def harmonic_mean(precision: float, recall: float) -> float:
    """F1 of one precision/recall pair; 0.0 when both are zero."""
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def check_same_length(true_labels: list[str], predicted_labels: list[str]) -> None:
    """Labels and predictions must line up one-to-one."""
    if len(true_labels) != len(predicted_labels):
        raise ValueError("true and predicted label lists differ in length")
    if not true_labels:
        raise ValueError("cannot score an empty evaluation set")


# --- the original, misleading metric ------------------------------------------
def micro_f1(true_labels: list[str], predicted_labels: list[str]) -> float:
    """Original metric: pool every decision before computing F1.

    With one label per ticket, every mistake is one false positive (for the
    predicted class) and one false negative (for the true class), so pooled
    precision == pooled recall == accuracy.
    """
    check_same_length(true_labels, predicted_labels)
    true_positives = 0
    for truth, prediction in zip(true_labels, predicted_labels):
        if truth == prediction:
            true_positives += 1
    mistakes = len(true_labels) - true_positives
    precision = safe_divide(true_positives, true_positives + mistakes)
    recall = safe_divide(true_positives, true_positives + mistakes)
    return harmonic_mean(precision, recall)


def naive_release_gate(true_labels: list[str], predicted_labels: list[str]) -> bool:
    """Original rule: ship when micro F1 clears the threshold."""
    return micro_f1(true_labels, predicted_labels) >= OLD_F1_THRESHOLD


# --- the fix ---------------------------------------------------------------------
def all_labels(true_labels: list[str], predicted_labels: list[str]) -> list[str]:
    """Every class seen as truth or prediction, sorted for a stable report."""
    return sorted(set(true_labels) | set(predicted_labels))


def score_one_class(label: str, true_labels: list[str],
                    predicted_labels: list[str]) -> ClassScores:
    """Precision, recall and F1 treating ``label`` as the positive class."""
    true_positives = false_positives = false_negatives = 0
    for truth, prediction in zip(true_labels, predicted_labels):
        if prediction == label and truth == label:
            true_positives += 1
        elif prediction == label:
            false_positives += 1
        elif truth == label:
            false_negatives += 1
    precision = safe_divide(true_positives, true_positives + false_positives)
    recall = safe_divide(true_positives, true_positives + false_negatives)
    support = true_positives + false_negatives
    return ClassScores(label, precision, recall, harmonic_mean(precision, recall), support)


def per_class_scores(true_labels: list[str], predicted_labels: list[str]) -> list[ClassScores]:
    """One ClassScores row per class."""
    check_same_length(true_labels, predicted_labels)
    scores = []
    for label in all_labels(true_labels, predicted_labels):
        scores.append(score_one_class(label, true_labels, predicted_labels))
    return scores


def macro_f1(true_labels: list[str], predicted_labels: list[str]) -> float:
    """Unweighted mean of per-class F1, so a small class counts as much as a big one.

    Only classes that really occur in the truth are averaged; a class that is
    only ever predicted (never true) has no recall to measure.
    """
    real_classes = []
    for scores in per_class_scores(true_labels, predicted_labels):
        if scores.support > 0:
            real_classes.append(scores.f1)
    return sum(real_classes) / len(real_classes)


def classes_below_recall(true_labels: list[str], predicted_labels: list[str],
                         min_recall: float = MIN_RECALL_PER_CLASS) -> list[str]:
    """Classes whose recall is below ``min_recall`` (only classes that occur)."""
    failing = []
    for scores in per_class_scores(true_labels, predicted_labels):
        if scores.support > 0 and scores.recall < min_recall:
            failing.append(scores.label)
    return failing


def release_gate(true_labels: list[str], predicted_labels: list[str],
                 min_recall: float = MIN_RECALL_PER_CLASS) -> tuple[bool, list[str]]:
    """Ship only if every class meets the recall floor; also return the failures."""
    failing = classes_below_recall(true_labels, predicted_labels, min_recall)
    return (not failing, failing)
