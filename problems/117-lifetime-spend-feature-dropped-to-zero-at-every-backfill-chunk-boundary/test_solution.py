import random
import unittest

from solution import (Purchase, backfill_chunk, chunk_ranges, count_wrong_rows,
                      full_history_reference, naive_backfill_chunk, run_backfill,
                      simulate_purchases)

# One customer who buys on day 5 and day 40, and one who only buys on day 40.
SMALL_HISTORY = [
    Purchase("ana", 5, 1000),
    Purchase("ana", 40, 500),
    Purchase("ben", 40, 700),
]
SIMULATION_SEED = 117


def simulated_history() -> list[Purchase]:
    return simulate_purchases(random.Random(SIMULATION_SEED), customer_count=500, day_count=90)


class ReproduceProblem(unittest.TestCase):
    def test_second_month_forgets_spend_from_the_first_month(self):
        rows = run_backfill(naive_backfill_chunk, SMALL_HISTORY, 0, 59)
        self.assertEqual(rows[("ana", 40)], 500)

    def test_most_rows_of_a_three_month_backfill_are_wrong(self):
        purchases = simulated_history()
        reference = full_history_reference(purchases)
        rows = run_backfill(naive_backfill_chunk, purchases, 0, 89)
        self.assertEqual(len(reference), 4402)
        self.assertEqual(count_wrong_rows(rows, reference), 2863)


class FixOpeningBalance(unittest.TestCase):
    def test_second_month_includes_spend_from_the_first_month(self):
        rows = run_backfill(backfill_chunk, SMALL_HISTORY, 0, 59)
        self.assertEqual(rows[("ana", 40)], 1500)

    def test_customer_with_no_earlier_spend_starts_from_their_first_purchase(self):
        rows = run_backfill(backfill_chunk, SMALL_HISTORY, 0, 59)
        self.assertEqual(rows[("ben", 40)], 700)

    def test_matches_a_single_full_pass_for_any_chunk_size(self):
        purchases = simulated_history()
        reference = full_history_reference(purchases)
        for days_per_chunk in (1, 7, 30, 45, 90, 365):
            with self.subTest(days_per_chunk=days_per_chunk):
                rows = run_backfill(backfill_chunk, purchases, 0, 89, days_per_chunk)
                self.assertEqual(count_wrong_rows(rows, reference), 0)

    def test_running_chunks_newest_first_gives_the_same_rows(self):
        purchases = simulated_history()
        forward = run_backfill(backfill_chunk, purchases, 0, 89)
        backward = run_backfill(backfill_chunk, purchases, 0, 89, reverse_order=True)
        self.assertEqual(forward, backward)

    def test_rerunning_one_chunk_alone_gives_correct_values(self):
        rows = backfill_chunk(SMALL_HISTORY, 30, 59)
        self.assertEqual(rows, {("ana", 40): 1500, ("ben", 40): 700})

    def test_unsorted_input_is_summed_in_day_order(self):
        shuffled = [SMALL_HISTORY[1], SMALL_HISTORY[2], SMALL_HISTORY[0]]
        rows = backfill_chunk(shuffled, 0, 59)
        self.assertEqual(rows[("ana", 5)], 1000)
        self.assertEqual(rows[("ana", 40)], 1500)

    def test_empty_history_gives_no_rows(self):
        self.assertEqual(run_backfill(backfill_chunk, [], 0, 89), {})


class ChunkRanges(unittest.TestCase):
    def test_last_chunk_is_shorter_when_days_do_not_divide_evenly(self):
        self.assertEqual(chunk_ranges(0, 69, 30), [(0, 29), (30, 59), (60, 69)])


if __name__ == "__main__":
    unittest.main()
