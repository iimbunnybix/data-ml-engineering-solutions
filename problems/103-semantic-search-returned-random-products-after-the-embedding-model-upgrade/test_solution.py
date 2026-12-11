import unittest

from solution import (EmbeddingModel, ModelMismatchError, SearchService, build_index,
                      hit_rate_at_1, naive_search)

PRODUCT_COUNT = 50
WORDS_PER_PRODUCT = 6
QUERY_WORDS = 3


def make_catalog() -> dict[str, str]:
    """50 products, each described by 6 words of its own vocabulary."""
    catalog = {}
    for product in range(PRODUCT_COUNT):
        words = [f"w{product}x{position}" for position in range(WORDS_PER_PRODUCT)]
        catalog[f"p{product:02d}"] = " ".join(words)
    return catalog


def make_queries() -> list[tuple[str, str]]:
    """Each query uses 3 of its product's words."""
    queries = []
    for product in range(PRODUCT_COUNT):
        words = [f"w{product}x{position}" for position in range(QUERY_WORDS)]
        queries.append((" ".join(words), f"p{product:02d}"))
    return queries


V1 = EmbeddingModel("v1")
V2 = EmbeddingModel("v2")


class ReproduceProblem(unittest.TestCase):
    def test_matching_models_find_the_right_product(self):
        index = build_index(V1, make_catalog())
        rate = hit_rate_at_1(lambda query: naive_search(V1, index, query), make_queries())
        self.assertEqual(rate, 1.0)

    def test_new_query_model_against_old_index_is_near_random(self):
        old_index = build_index(V1, make_catalog())
        rate = hit_rate_at_1(lambda query: naive_search(V2, old_index, query), make_queries())
        self.assertLess(rate, 0.1)


class FixVersionedIndex(unittest.TestCase):
    def test_mismatched_encoder_is_refused(self):
        service = SearchService(V1, make_catalog())
        service.model = V2  # someone deploys a new query model alone
        with self.assertRaises(ModelMismatchError):
            service.search("w1x0")

    def test_upgrade_rebuilds_index_and_keeps_quality(self):
        service = SearchService(V1, make_catalog())
        service.upgrade(V2)
        self.assertEqual(service.index.model_version, "v2")
        self.assertEqual(hit_rate_at_1(service.search, make_queries()), 1.0)

    def test_index_records_the_model_that_built_it(self):
        self.assertEqual(build_index(V2, make_catalog()).model_version, "v2")

    def test_embeddings_are_deterministic_across_runs(self):
        self.assertEqual(EmbeddingModel("v1").embed("red shoes"), V1.embed("red shoes"))


if __name__ == "__main__":
    unittest.main()
