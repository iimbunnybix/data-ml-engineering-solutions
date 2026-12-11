"""Query and document vectors from different embedding models.

A shop's semantic search embeds product descriptions offline into a vector
index and embeds each search query online. The team upgraded the query
service to a new embedding model; the index still held vectors from the old
model. Vectors from two models live in unrelated spaces, so cosine similarity
between them is noise, and search returned near-random products.

The fix stores the model version with the index and refuses to search with a
mismatched query encoder. Upgrades build a complete new index in the
background and then switch the (model, index) pair in one step, so queries
always use the encoder that built the index they search.
"""
from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass

EMBEDDING_DIMENSIONS = 64


class EmbeddingModel:
    """Toy embedding model: each word gets a fixed random vector per model.

    Real models differ the same way: version 2's space is not a rotation or
    rescale of version 1's, so vectors are only comparable within one model.
    """

    def __init__(self, version: str):
        self.version = version

    def _word_vector(self, word: str) -> list[float]:
        # Seed from (version, word) with a stable hash, not Python's salted hash().
        digest = hashlib.sha256(f"{self.version}:{word}".encode()).digest()
        rng = random.Random(digest)
        return [rng.gauss(0.0, 1.0) for _ in range(EMBEDDING_DIMENSIONS)]

    def embed(self, text: str) -> list[float]:
        """Normalised sum of word vectors."""
        total = [0.0] * EMBEDDING_DIMENSIONS
        for word in text.lower().split():
            for position, value in enumerate(self._word_vector(word)):
                total[position] += value
        return normalise(total)


def normalise(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / length for value in vector]


def cosine(left: list[float], right: list[float]) -> float:
    """Dot product of two unit vectors."""
    return sum(a * b for a, b in zip(left, right))


class ModelMismatchError(RuntimeError):
    """Query encoder and index were built by different embedding models."""


@dataclass
class VectorIndex:
    model_version: str
    vectors: dict[str, list[float]]

    def top_k(self, query_vector: list[float], k: int) -> list[str]:
        scored = []
        for product_id, vector in self.vectors.items():
            scored.append((cosine(query_vector, vector), product_id))
        scored.sort(reverse=True)
        return [product_id for _, product_id in scored[:k]]


def build_index(model: EmbeddingModel, catalog: dict[str, str]) -> VectorIndex:
    """Embed every product description with ``model``."""
    vectors = {}
    for product_id, description in catalog.items():
        vectors[product_id] = model.embed(description)
    return VectorIndex(model.version, vectors)


def naive_search(query_model: EmbeddingModel, index: VectorIndex, query: str, k: int = 1) -> list[str]:
    """Original: embeds with whatever model the query service runs."""
    return index.top_k(query_model.embed(query), k)


class SearchService:
    """Keeps the query encoder and the index it matches as one unit."""

    def __init__(self, model: EmbeddingModel, catalog: dict[str, str]):
        self.catalog = catalog
        self.model = model
        self.index = build_index(model, catalog)

    def search(self, query: str, k: int = 1) -> list[str]:
        if self.model.version != self.index.model_version:
            raise ModelMismatchError(
                f"query model {self.model.version} != index model {self.index.model_version}")
        return self.index.top_k(self.model.embed(query), k)

    def upgrade(self, new_model: EmbeddingModel) -> None:
        """Re-embed the whole catalog, then switch model and index together.

        Queries keep using the old pair while the new index is being built.
        """
        new_index = build_index(new_model, self.catalog)
        if len(new_index.vectors) != len(self.catalog):
            raise RuntimeError("new index is incomplete; keeping the old one")
        self.model, self.index = new_model, new_index


def hit_rate_at_1(search, labelled_queries: list[tuple[str, str]]) -> float:
    """Share of queries whose top result is the expected product."""
    hits = 0
    for query, expected_product in labelled_queries:
        if search(query)[0] == expected_product:
            hits += 1
    return hits / len(labelled_queries)
