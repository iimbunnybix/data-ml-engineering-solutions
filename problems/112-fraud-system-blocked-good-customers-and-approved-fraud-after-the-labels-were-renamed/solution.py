"""Read a class probability by the class's name, not by its column number.

A fraud service used column 1 of the model's probability table as the fraud
score. That was right while the labels were "0" and "1". The labels were then
renamed to "legit" and "fraud"; the library sorts class names, so "fraud"
moved to column 0 and the service began to block its best customers. Here the
column is looked up by name, and a short check with known cases must pass
before a new model is used.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

BLOCK_THRESHOLD = 0.5
# The old code's assumption: the "positive" class is always the second column.
ASSUMED_FRAUD_COLUMN = 1


@dataclass(frozen=True)
class Payment:
    risk_signal: str  # e.g. "new_device"; one categorical feature keeps the model simple
    label: str


@dataclass
class FrequencyClassifier:
    """Tiny model with the same output layout as common machine learning libraries.

    predict_proba returns one column per class, in the order of `classes`,
    which is the SORTED list of label names found in the training data.
    """
    classes: list[str] = field(default_factory=list)
    counts_by_signal: dict[str, Counter[str]] = field(default_factory=dict)

    def fit(self, payments: list[Payment]) -> None:
        self.classes = sorted({payment.label for payment in payments})
        self.counts_by_signal = {}
        for payment in payments:
            counts = self.counts_by_signal.setdefault(payment.risk_signal, Counter())
            counts[payment.label] += 1

    def predict_proba(self, risk_signal: str) -> list[float]:
        """Share of each class among training payments with this signal."""
        counts = self.counts_by_signal.get(risk_signal, Counter())
        probabilities = []
        for class_name in self.classes:
            # Adding 1 to each count avoids dividing by zero for an unknown signal.
            share = (counts[class_name] + 1) / (counts.total() + len(self.classes))
            probabilities.append(share)
        return probabilities


class ModelRejected(Exception):
    """The model must not be used; keep serving the previous one."""


def naive_fraud_score(model: FrequencyClassifier, risk_signal: str) -> float:
    """Original service: assumes that fraud is the second column."""
    return model.predict_proba(risk_signal)[ASSUMED_FRAUD_COLUMN]


@dataclass(frozen=True)
class FraudScorer:
    """A model together with the column that holds its fraud probability."""
    model: FrequencyClassifier
    fraud_column: int

    def score(self, risk_signal: str) -> float:
        return self.model.predict_proba(risk_signal)[self.fraud_column]


@dataclass(frozen=True)
class KnownCases:
    """Signals whose correct ranking is certain; used to test every new model."""
    clearly_fraud: str
    clearly_legit: str


def find_class_column(model: FrequencyClassifier, class_name: str) -> int:
    """Column of the named class; refuse the model if it does not know the name."""
    if class_name not in model.classes:
        raise ModelRejected(f"model has no class {class_name!r}, only {model.classes}")
    return model.classes.index(class_name)


def load_scorer(model: FrequencyClassifier, fraud_label: str, known_cases: KnownCases) -> FraudScorer:
    """Prepare a model for serving: find the fraud column, then test the direction.

    The name alone is not enough: if someone swaps the meaning of the labels in
    the training data, the column exists but the scores point the wrong way.
    """
    scorer = FraudScorer(model, find_class_column(model, fraud_label))
    fraud_score = scorer.score(known_cases.clearly_fraud)
    legit_score = scorer.score(known_cases.clearly_legit)
    if fraud_score <= legit_score:
        raise ModelRejected(
            f"known fraud scores {fraud_score:.2f}, known legit scores {legit_score:.2f}")
    return scorer


def should_block(fraud_score: float) -> bool:
    """The service's decision rule."""
    return fraud_score >= BLOCK_THRESHOLD
