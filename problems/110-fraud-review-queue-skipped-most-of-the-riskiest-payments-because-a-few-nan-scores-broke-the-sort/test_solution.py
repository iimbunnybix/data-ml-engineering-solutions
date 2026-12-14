import math
import unittest

from solution import (
    REVIEW_CAPACITY,
    ScoredPayment,
    TooManyUnscoredPayments,
    build_review_queue,
    naive_review_queue,
    simulate_scores,
    true_top_ids,
)

PAYMENT_COUNT = 10_000
NAN_EVERY = 500          # 20 NaN scores, 0.2% of the day
SEED = 3


def nightly_scores() -> list[ScoredPayment]:
    return simulate_scores(PAYMENT_COUNT, NAN_EVERY, SEED)


def ids_of(payments: list[ScoredPayment]) -> set[int]:
    return {payment.payment_id for payment in payments}


class ReproduceProblem(unittest.TestCase):
    def test_a_few_nan_scores_push_most_riskiest_payments_out_of_the_queue(self):
        payments = nightly_scores()
        queue = naive_review_queue(payments)
        overlap = ids_of(queue) & true_top_ids(payments)
        self.assertLess(len(overlap), 20)

    def test_queue_contains_low_scores_while_higher_ones_are_skipped(self):
        payments = nightly_scores()
        queue = naive_review_queue(payments)
        real_scores = [payment.score for payment in queue if not math.isnan(payment.score)]
        self.assertLess(min(real_scores), 0.8)

    def test_without_nan_the_same_sort_is_correct(self):
        payments = simulate_scores(PAYMENT_COUNT, PAYMENT_COUNT + 1, SEED)
        payments = [payment for payment in payments if not math.isnan(payment.score)]
        self.assertEqual(ids_of(naive_review_queue(payments)), true_top_ids(payments))


class FixRankOnlyRealScores(unittest.TestCase):
    def test_queue_holds_exactly_the_true_top_scores(self):
        payments = nightly_scores()
        queue = build_review_queue(payments)
        self.assertEqual(ids_of(queue.top_risk), true_top_ids(payments))
        self.assertEqual(len(queue.top_risk), REVIEW_CAPACITY)

    def test_queue_is_ordered_highest_score_first(self):
        queue = build_review_queue(nightly_scores())
        scores = [payment.score for payment in queue.top_risk]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_nan_payments_are_returned_separately_not_dropped(self):
        queue = build_review_queue(nightly_scores())
        self.assertEqual(len(queue.unscored), PAYMENT_COUNT // NAN_EVERY)
        for payment in queue.unscored:
            self.assertTrue(math.isnan(payment.score))

    def test_too_many_nan_scores_fail_loudly(self):
        payments = simulate_scores(1000, 10, SEED)
        with self.assertRaises(TooManyUnscoredPayments):
            build_review_queue(payments)

    def test_equal_scores_are_ordered_by_payment_id(self):
        payments = [ScoredPayment(9, 0.5), ScoredPayment(2, 0.5), ScoredPayment(5, 0.9)]
        queue = build_review_queue(payments, capacity=3)
        self.assertEqual([payment.payment_id for payment in queue.top_risk], [5, 2, 9])

    def test_fewer_payments_than_capacity_returns_all_of_them(self):
        payments = [ScoredPayment(1, 0.2), ScoredPayment(2, 0.7)]
        queue = build_review_queue(payments)
        self.assertEqual([payment.payment_id for payment in queue.top_risk], [2, 1])

    def test_empty_day_gives_an_empty_queue(self):
        queue = build_review_queue([])
        self.assertEqual(queue.top_risk, [])
        self.assertEqual(queue.unscored, [])


if __name__ == "__main__":
    unittest.main()
