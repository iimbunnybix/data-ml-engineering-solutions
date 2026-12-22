"""Give unknown categories their own embedding row instead of index -1.

A recommender maps each product category to a row of an embedding table. The
lookup used -1 as the "not found" index for categories added after training.
In Python (and NumPy, PyTorch) index -1 is not an error: it means the LAST row.
So every product in the new "pets" category silently got the embedding of
"garden", the last category in the vocabulary, and was recommended next to
garden furniture. This module reserves row 0 for unknown categories, counts
how often it is used, and reads rows through a check that refuses negative or
out-of-range indices.
"""
from __future__ import annotations

from dataclasses import dataclass, field

Vector = list[float]

NOT_FOUND = -1
UNKNOWN_INDEX = 0
UNKNOWN_TOKEN = "<unknown>"


def naive_category_index(vocabulary: list[str], category: str) -> int:
    """Original lookup: -1 when the category was not seen in training."""
    if category in vocabulary:
        return vocabulary.index(category)
    return NOT_FOUND


def naive_embedding(table: list[Vector], vocabulary: list[str], category: str) -> Vector:
    """Original code: table[-1] quietly returns the last category's vector."""
    return table[naive_category_index(vocabulary, category)]


def checked_row(table: list[Vector], index: int) -> Vector:
    """Read one row, refusing the negative indices Python would otherwise accept."""
    if index < 0 or index >= len(table):
        raise IndexError(f"embedding index {index} outside 0..{len(table) - 1}")
    return table[index]


@dataclass
class CategoryEmbeddings:
    """Vocabulary with row 0 reserved for every category not seen in training."""

    vocabulary: list[str]
    table: list[Vector]
    unknown_lookups: dict[str, int] = field(default_factory=dict)

    def index_of(self, category: str) -> int:
        """Row of a category; unknown ones share row 0 and are counted for monitoring."""
        if category in self.vocabulary:
            return self.vocabulary.index(category)
        self.unknown_lookups[category] = self.unknown_lookups.get(category, 0) + 1
        return UNKNOWN_INDEX

    def embedding(self, category: str) -> Vector:
        return checked_row(self.table, self.index_of(category))


def build_embeddings(trained: dict[str, Vector]) -> CategoryEmbeddings:
    """Put the unknown row first, then the trained categories in a fixed order.

    The unknown vector is all zeros, so its cosine similarity to every real
    category is 0 and it is never "close" to one by accident. Training with a
    real unknown row (dropping rare categories into it) is better; see README.
    """
    if not trained:
        raise ValueError("need at least one trained category")
    dimensions = len(next(iter(trained.values())))
    vocabulary = [UNKNOWN_TOKEN]
    table: list[Vector] = [[0.0] * dimensions]
    for category in sorted(trained):
        if len(trained[category]) != dimensions:
            raise ValueError(f"vector for {category} has the wrong length")
        vocabulary.append(category)
        table.append(trained[category])
    return CategoryEmbeddings(vocabulary, table)


def cosine_similarity(first: Vector, second: Vector) -> float:
    """Cosine of the angle between two vectors; 0.0 if either is all zeros."""
    dot = sum(left * right for left, right in zip(first, second))
    first_length = sum(value * value for value in first) ** 0.5
    second_length = sum(value * value for value in second) ** 0.5
    if first_length == 0 or second_length == 0:
        return 0.0
    return dot / (first_length * second_length)
