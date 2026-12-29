import unittest

from solution import (EvaluationReport, dcg, evaluate, naive_evaluate, naive_ndcg_at_k,
                      ndcg_at_k)

# Graded judgments: 3 = perfect, 2 = good, 1 = fair, 0 = not relevant.
QRELS = {
    "running shoes": {"d1": 3, "d2": 2, "d3": 2, "d4": 1, "d5": 0},
    "rain jacket": {"j1": 3, "j2": 3, "j3": 2},
}

# The old ranker finds every relevant document, but not in perfect order.
OLD_RANKER = {
    "running shoes": ["d2", "d1", "d3", "d5", "d4"],
    "rain jacket": ["j2", "j3", "j1"],
}
# The new ranker returns one great result and then irrelevant or unjudged ones.
NEW_RANKER = {
    "running shoes": ["d1", "x1", "x2", "x3", "x4"],
    "rain jacket": ["j1", "y1", "y2"],
}


class ReproduceProblem(unittest.TestCase):
    def test_one_relevant_hit_at_rank_one_scores_perfect(self):
        score = naive_ndcg_at_k(["d1", "x1", "x2"], QRELS["running shoes"])
        self.assertEqual(score, 1.0)

    def test_new_ranker_wins_the_naive_evaluation(self):
        self.assertEqual(naive_evaluate(NEW_RANKER, QRELS), 1.0)
        self.assertLess(naive_evaluate(OLD_RANKER, QRELS), 1.0)


class FixIdealFromJudgments(unittest.TestCase):
    def test_missing_relevant_documents_lower_the_score(self):
        score = ndcg_at_k(["d1", "x1", "x2"], QRELS["running shoes"])
        self.assertLess(score, 0.7)

    def test_perfect_ranking_scores_one(self):
        score = ndcg_at_k(["d1", "d2", "d3", "d4"], QRELS["running shoes"])
        self.assertAlmostEqual(score, 1.0)

    def test_old_ranker_beats_new_ranker(self):
        old = evaluate(OLD_RANKER, QRELS).mean_ndcg
        new = evaluate(NEW_RANKER, QRELS).mean_ndcg
        self.assertGreater(old, new)
        self.assertAlmostEqual(old, 0.910, places=3)
        self.assertAlmostEqual(new, 0.594, places=3)

    def test_graded_relevance_prefers_the_better_document_first(self):
        better_first = ndcg_at_k(["d1", "d4"], QRELS["running shoes"], k=2)
        worse_first = ndcg_at_k(["d4", "d1"], QRELS["running shoes"], k=2)
        self.assertGreater(better_first, worse_first)

    def test_only_top_k_results_count(self):
        late_hit = ["x1", "x2", "d1"]
        self.assertEqual(ndcg_at_k(late_hit, QRELS["running shoes"], k=2), 0.0)

    def test_empty_ranking_scores_zero(self):
        self.assertEqual(ndcg_at_k([], QRELS["rain jacket"]), 0.0)

    def test_dcg_of_single_perfect_result_is_its_gain(self):
        self.assertEqual(dcg([3], k=10), 7.0)


class FixUnscorableAndSkippedQueries(unittest.TestCase):
    def test_query_with_no_relevant_documents_returns_none(self):
        self.assertIsNone(ndcg_at_k(["a", "b"], {"a": 0, "b": 0}))

    def test_query_with_no_relevant_documents_is_reported_not_averaged(self):
        qrels = dict(QRELS, **{"gift ideas": {"g1": 0}})
        report = evaluate(OLD_RANKER, qrels)
        self.assertEqual(report.queries_without_relevant_documents, ["gift ideas"])
        self.assertEqual(report.scored_queries, 2)

    def test_query_the_ranker_skipped_counts_as_zero(self):
        partial = {"running shoes": OLD_RANKER["running shoes"]}
        full = evaluate(OLD_RANKER, QRELS).mean_ndcg
        self.assertLess(evaluate(partial, QRELS).mean_ndcg, full)

    def test_no_judged_queries_gives_empty_report(self):
        self.assertEqual(evaluate({}, {}), EvaluationReport(0.0, 0, []))


if __name__ == "__main__":
    unittest.main()
