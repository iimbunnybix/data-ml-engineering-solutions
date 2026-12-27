import random
import unittest

from solution import (QueryResult, evaluate, naive_precision_at_k, precision_at_k,
                      recall_at_k, zero_result_rate)

QUERIES = 200
RELEVANT_PER_QUERY = 10


def ranked_list(rng: random.Random, query_index: int) -> tuple[list[str], frozenset[str]]:
    """Ten ranked results; the higher the rank, the likelier the result is relevant."""
    relevant = [f"q{query_index}-rel{n}" for n in range(RELEVANT_PER_QUERY)]
    returned = []
    for rank in range(10):
        if rng.random() < 0.8 - rank * 0.07:
            returned.append(relevant[rank])
        else:
            returned.append(f"q{query_index}-junk{rank}")
    return returned, frozenset(relevant)


def build_variants() -> tuple[list[QueryResult], list[QueryResult]]:
    """Baseline shows 10 results; the strict variant shows only its top 0-3."""
    rng = random.Random(11)
    baseline, strict = [], []
    for query_index in range(QUERIES):
        returned, relevant = ranked_list(rng, query_index)
        baseline.append(QueryResult(f"q{query_index}", returned, relevant))
        kept = rng.randint(0, 3)
        strict.append(QueryResult(f"q{query_index}", returned[:kept], relevant))
    return baseline, strict


BASELINE, STRICT = build_variants()


class ReproduceProblem(unittest.TestCase):
    def test_strict_variant_wins_on_the_naive_metric(self):
        self.assertGreater(naive_precision_at_k(STRICT), naive_precision_at_k(BASELINE))

    def test_naive_metric_skips_empty_result_pages(self):
        one_hit = QueryResult("a", ["d1"], frozenset({"d1"}))
        nothing = QueryResult("b", [], frozenset({"d2"}))
        self.assertEqual(naive_precision_at_k([one_hit, nothing]), 1.0)


class FixPrecisionOverKSlots(unittest.TestCase):
    def test_baseline_wins_on_true_precision_at_10(self):
        self.assertGreater(precision_at_k(BASELINE), precision_at_k(STRICT))

    def test_one_relevant_result_scores_one_tenth(self):
        result = QueryResult("a", ["d1"], frozenset({"d1"}))
        self.assertAlmostEqual(precision_at_k([result]), 0.1)

    def test_empty_result_page_scores_zero_and_counts(self):
        one_hit = QueryResult("a", ["d1"], frozenset({"d1"}))
        nothing = QueryResult("b", [], frozenset({"d2"}))
        self.assertAlmostEqual(precision_at_k([one_hit, nothing]), 0.05)

    def test_results_beyond_k_are_ignored(self):
        returned = ["junk"] * 10 + ["d1"]
        result = QueryResult("a", returned, frozenset({"d1"}))
        self.assertEqual(precision_at_k([result]), 0.0)

    def test_full_page_matches_the_naive_metric(self):
        self.assertAlmostEqual(precision_at_k(BASELINE), naive_precision_at_k(BASELINE))

    def test_invalid_k_and_empty_query_set_are_rejected(self):
        with self.assertRaises(ValueError):
            precision_at_k(BASELINE, k=0)
        with self.assertRaises(ValueError):
            precision_at_k([])


class FixScorecardShowsTheTradeOff(unittest.TestCase):
    def test_strict_variant_has_lower_recall_and_more_empty_pages(self):
        baseline, strict = evaluate(BASELINE), evaluate(STRICT)
        self.assertLess(strict.recall_at_k, baseline.recall_at_k)
        self.assertGreater(strict.zero_result_rate, baseline.zero_result_rate)

    def test_queries_without_relevant_documents_are_left_out_of_recall(self):
        found = QueryResult("a", ["d1"], frozenset({"d1"}))
        unanswerable = QueryResult("b", ["d9"], frozenset())
        self.assertEqual(recall_at_k([found, unanswerable]), 1.0)

    def test_zero_result_rate_counts_empty_pages(self):
        pages = [QueryResult("a", [], frozenset()), QueryResult("b", ["d1"], frozenset())]
        self.assertEqual(zero_result_rate(pages), 0.5)


if __name__ == "__main__":
    unittest.main()
