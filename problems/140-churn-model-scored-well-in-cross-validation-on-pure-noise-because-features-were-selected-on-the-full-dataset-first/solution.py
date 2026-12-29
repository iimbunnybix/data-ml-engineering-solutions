"""Select features inside each cross-validation fold so selection cannot see test labels.

The churn team picked the features most correlated with the churn label using
the whole dataset, then ran cross-validation on those features. The test folds
had already influenced which features were chosen, so even pure-noise features
looked predictive and the model reported far better accuracy than chance.

The fix wraps selection and training in one pipeline that is fitted on the
training fold only; the held-out fold is used for nothing but scoring.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

Row = list[float]
DEFAULT_FOLDS = 5
DEFAULT_TOP_FEATURES = 10


def correlation(values: list[float], labels: list[int]) -> float:
    """Pearson correlation between one feature column and the 0/1 label."""
    count = len(values)
    mean_value = sum(values) / count
    mean_label = sum(labels) / count
    covariance = 0.0
    value_spread = 0.0
    label_spread = 0.0
    for value, label in zip(values, labels):
        covariance += (value - mean_value) * (label - mean_label)
        value_spread += (value - mean_value) ** 2
        label_spread += (label - mean_label) ** 2
    if value_spread == 0 or label_spread == 0:
        return 0.0
    return covariance / math.sqrt(value_spread * label_spread)


def select_top_features(rows: list[Row], labels: list[int], top: int) -> list[int]:
    """Indexes of the `top` columns with the largest absolute label correlation."""
    strengths = []
    for column in range(len(rows[0])):
        column_values = [row[column] for row in rows]
        strengths.append((abs(correlation(column_values, labels)), column))
    strengths.sort(reverse=True)
    chosen = [column for _, column in strengths[:top]]
    return sorted(chosen)


def project(rows: list[Row], columns: list[int]) -> list[Row]:
    """Keep only the chosen columns of every row."""
    return [[row[column] for column in columns] for row in rows]


@dataclass
class NearestCentroid:
    """Predicts the class whose mean feature vector is closest (squared distance)."""
    centroids: dict[int, Row]

    @classmethod
    def fit(cls, rows: list[Row], labels: list[int]) -> "NearestCentroid":
        """Average the rows of each class."""
        sums: dict[int, Row] = {}
        counts: dict[int, int] = {}
        for row, label in zip(rows, labels):
            if label not in sums:
                sums[label] = [0.0] * len(row)
                counts[label] = 0
            for column, value in enumerate(row):
                sums[label][column] += value
            counts[label] += 1
        centroids = {label: [total / counts[label] for total in sums[label]] for label in sums}
        return cls(centroids)

    def predict(self, row: Row) -> int:
        """Label of the nearest centroid; ties go to the smaller label for determinism."""
        best_label, best_distance = -1, math.inf
        for label in sorted(self.centroids):
            distance = sum((value - centre) ** 2
                           for value, centre in zip(row, self.centroids[label]))
            if distance < best_distance:
                best_label, best_distance = label, distance
        return best_label


def fold_indexes(row_count: int, folds: int) -> list[list[int]]:
    """Split row positions 0..n-1 into `folds` interleaved, near-equal groups."""
    if not 2 <= folds <= row_count:
        raise ValueError(f"folds must be between 2 and {row_count}, got {folds}")
    return [list(range(start, row_count, folds)) for start in range(folds)]


def accuracy(model: NearestCentroid, rows: list[Row], labels: list[int]) -> float:
    """Share of rows the model labels correctly."""
    correct = 0
    for row, label in zip(rows, labels):
        if model.predict(row) == label:
            correct += 1
    return correct / len(rows)


def split(rows: list[Row], labels: list[int], test_positions: list[int]
          ) -> tuple[list[Row], list[int], list[Row], list[int]]:
    """(train rows, train labels, test rows, test labels) for one fold."""
    held_out = set(test_positions)
    train_rows, train_labels, test_rows, test_labels = [], [], [], []
    for position, (row, label) in enumerate(zip(rows, labels)):
        if position in held_out:
            test_rows.append(row)
            test_labels.append(label)
        else:
            train_rows.append(row)
            train_labels.append(label)
    return train_rows, train_labels, test_rows, test_labels


# --- the original version ---------------------------------------------------
def leaky_cross_validation(rows: list[Row], labels: list[int], top: int = DEFAULT_TOP_FEATURES,
                           folds: int = DEFAULT_FOLDS) -> float:
    """Original: select features on ALL rows (test folds included), then cross-validate."""
    columns = select_top_features(rows, labels, top)
    selected = project(rows, columns)
    scores = []
    for test_positions in fold_indexes(len(rows), folds):
        train_rows, train_labels, test_rows, test_labels = split(selected, labels, test_positions)
        scores.append(accuracy(NearestCentroid.fit(train_rows, train_labels), test_rows, test_labels))
    return sum(scores) / len(scores)


# --- the fix ----------------------------------------------------------------
@dataclass
class SelectThenClassify:
    """Pipeline: feature selection and the classifier are fitted together, on one dataset."""
    columns: list[int]
    model: NearestCentroid

    @classmethod
    def fit(cls, rows: list[Row], labels: list[int], top: int) -> "SelectThenClassify":
        """Choose columns and train using only the rows given (the training fold)."""
        columns = select_top_features(rows, labels, top)
        return cls(columns, NearestCentroid.fit(project(rows, columns), labels))

    def score(self, rows: list[Row], labels: list[int]) -> float:
        """Accuracy on unseen rows, using the columns chosen at fit time."""
        return accuracy(self.model, project(rows, self.columns), labels)


def honest_cross_validation(rows: list[Row], labels: list[int], top: int = DEFAULT_TOP_FEATURES,
                            folds: int = DEFAULT_FOLDS) -> float:
    """Fixed: the whole pipeline is refitted inside every fold, blind to the test fold."""
    scores = []
    for test_positions in fold_indexes(len(rows), folds):
        train_rows, train_labels, test_rows, test_labels = split(rows, labels, test_positions)
        pipeline = SelectThenClassify.fit(train_rows, train_labels, top)
        scores.append(pipeline.score(test_rows, test_labels))
    return sum(scores) / len(scores)
