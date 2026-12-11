"""Champion and challenger models compared on different evaluation sets.

The promotion job compared a challenger's AUC, measured on last month's
holdout, with the AUC the champion had logged a year earlier on its own
holdout. Last month happened to be an easier month (cruder fraud), so the
worse challenger scored higher and was promoted.

The fix scores both models on the same examples, refuses to compare results
whose evaluation sets differ (checked by a fingerprint of example ids), and
promotes only if a paired bootstrap shows the gain is larger than noise.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

POSITIVE_RATE = 0.1
BOOTSTRAP_ROUNDS = 200
CONFIDENCE = 0.95


@dataclass(frozen=True)
class Example:
    example_id: str
    label: int
    risk_signal: float   # what a perfect model would see


@dataclass(frozen=True)
class Model:
    """Toy model: the true signal plus noise. More noise = worse model."""

    name: str
    noise: float

    def score(self, example: Example) -> float:
        # Noise is fixed per (model, example) so re-scoring gives the same value.
        digest = hashlib.sha256(f"{self.name}:{example.example_id}".encode()).digest()
        return example.risk_signal + random.Random(digest).gauss(0.0, self.noise)


@dataclass(frozen=True)
class EvalResult:
    model_name: str
    auc: float
    eval_set_fingerprint: str


def make_period(rng: random.Random, prefix: str, count: int, separation: float) -> list[Example]:
    """Examples where fraud's risk signal is ``separation`` above normal."""
    examples = []
    for index in range(count):
        label = 1 if rng.random() < POSITIVE_RATE else 0
        mean = separation if label else 0.0
        examples.append(Example(f"{prefix}-{index}", label, rng.gauss(mean, 1.0)))
    return examples


def auc(labels: list[int], scores: list[float]) -> float:
    """Probability a random positive outranks a random negative (ties = 1/2)."""
    pairs = sorted(zip(scores, labels))
    positives = sum(labels)
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        raise ValueError("AUC needs both classes")
    negatives_below = 0.0
    total = 0.0
    index = 0
    while index < len(pairs):
        # Group equal scores so ties count as half a win.
        end = index
        while end < len(pairs) and pairs[end][0] == pairs[index][0]:
            end += 1
        group_labels = [label for _, label in pairs[index:end]]
        group_positives = sum(group_labels)
        group_negatives = len(group_labels) - group_positives
        total += group_positives * (negatives_below + group_negatives / 2)
        negatives_below += group_negatives
        index = end
    return total / (positives * negatives)


def fingerprint(examples: list[Example]) -> str:
    """Identify an evaluation set by its example ids, order-independent."""
    ids = "\n".join(sorted(example.example_id for example in examples))
    return hashlib.sha256(ids.encode()).hexdigest()[:16]


def evaluate(model: Model, examples: list[Example]) -> EvalResult:
    labels = [example.label for example in examples]
    scores = [model.score(example) for example in examples]
    return EvalResult(model.name, auc(labels, scores), fingerprint(examples))


def naive_should_promote(champion_logged: EvalResult, challenger_recent: EvalResult) -> bool:
    """Original: compare two numbers, whatever data produced them."""
    return challenger_recent.auc > champion_logged.auc


def paired_auc_gain_interval(champion: Model, challenger: Model, examples: list[Example],
                             rng: random.Random) -> tuple[float, float]:
    """Bootstrap interval for (challenger AUC - champion AUC) on the same rows.

    Resampling the same rows for both models cancels out how easy the data
    is, leaving only the difference between the models.
    """
    labels = [example.label for example in examples]
    champion_scores = [champion.score(example) for example in examples]
    challenger_scores = [challenger.score(example) for example in examples]
    gains = []
    for _ in range(BOOTSTRAP_ROUNDS):
        rows = [rng.randrange(len(examples)) for _ in examples]
        sample_labels = [labels[row] for row in rows]
        gains.append(auc(sample_labels, [challenger_scores[row] for row in rows])
                     - auc(sample_labels, [champion_scores[row] for row in rows]))
    gains.sort()
    tail = (1 - CONFIDENCE) / 2
    return gains[int(tail * BOOTSTRAP_ROUNDS)], gains[int((1 - tail) * BOOTSTRAP_ROUNDS) - 1]


def should_promote(champion: Model, challenger: Model, examples: list[Example],
                   rng: random.Random) -> bool:
    """Promote only if the challenger is better on the same data, beyond noise."""
    low, _ = paired_auc_gain_interval(champion, challenger, examples, rng)
    return low > 0.0


def compare_results(first: EvalResult, second: EvalResult) -> float:
    """AUC difference, but only for results computed on identical examples."""
    if first.eval_set_fingerprint != second.eval_set_fingerprint:
        raise ValueError("results come from different evaluation sets; not comparable")
    return second.auc - first.auc
