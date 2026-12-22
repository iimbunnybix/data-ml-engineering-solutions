import unittest

from solution import (
    UNKNOWN_INDEX,
    build_embeddings,
    checked_row,
    cosine_similarity,
    naive_embedding,
)

# Trained vectors; "garden" sorts last, so it is the last row of the table.
TRAINED = {
    "bath": [0.9, 0.1, 0.0],
    "garden": [0.0, 0.2, 0.9],
    "decor": [0.1, 0.9, 0.1],
}
NEW_CATEGORY = "pets"


def naive_table() -> tuple[list[list[float]], list[str]]:
    """The original layout: trained categories only, sorted."""
    vocabulary = sorted(TRAINED)
    return [TRAINED[name] for name in vocabulary], vocabulary


class ReproduceProblem(unittest.TestCase):
    def test_new_category_silently_gets_the_garden_vector(self):
        table, vocabulary = naive_table()
        self.assertEqual(naive_embedding(table, vocabulary, NEW_CATEGORY), TRAINED["garden"])

    def test_new_category_looks_identical_to_garden(self):
        table, vocabulary = naive_table()
        pets = naive_embedding(table, vocabulary, NEW_CATEGORY)
        self.assertAlmostEqual(cosine_similarity(pets, TRAINED["garden"]), 1.0)


class FixUnknownRow(unittest.TestCase):
    def test_known_categories_keep_their_vectors(self):
        embeddings = build_embeddings(TRAINED)
        for name, vector in TRAINED.items():
            self.assertEqual(embeddings.embedding(name), vector)

    def test_new_category_uses_the_reserved_unknown_row(self):
        embeddings = build_embeddings(TRAINED)
        self.assertEqual(embeddings.index_of(NEW_CATEGORY), UNKNOWN_INDEX)

    def test_new_category_is_similar_to_nothing(self):
        embeddings = build_embeddings(TRAINED)
        pets = embeddings.embedding(NEW_CATEGORY)
        for vector in TRAINED.values():
            self.assertEqual(cosine_similarity(pets, vector), 0.0)

    def test_unknown_lookups_are_counted_per_category(self):
        embeddings = build_embeddings(TRAINED)
        embeddings.embedding(NEW_CATEGORY)
        embeddings.embedding(NEW_CATEGORY)
        embeddings.embedding("toys")
        self.assertEqual(embeddings.unknown_lookups, {NEW_CATEGORY: 2, "toys": 1})

    def test_known_lookups_are_not_counted(self):
        embeddings = build_embeddings(TRAINED)
        embeddings.embedding("bath")
        self.assertEqual(embeddings.unknown_lookups, {})


class FixCheckedIndex(unittest.TestCase):
    def test_negative_index_is_refused(self):
        table, _ = naive_table()
        with self.assertRaises(IndexError):
            checked_row(table, -1)

    def test_index_past_the_end_is_refused(self):
        table, _ = naive_table()
        with self.assertRaises(IndexError):
            checked_row(table, len(table))

    def test_last_valid_index_is_allowed(self):
        table, _ = naive_table()
        self.assertEqual(checked_row(table, len(table) - 1), TRAINED["garden"])


class FixValidatesTraining(unittest.TestCase):
    def test_empty_training_is_rejected(self):
        with self.assertRaises(ValueError):
            build_embeddings({})

    def test_vectors_of_different_length_are_rejected(self):
        with self.assertRaises(ValueError):
            build_embeddings({"bath": [1.0, 0.0], "garden": [1.0]})


if __name__ == "__main__":
    unittest.main()
