import random
import unittest

from solution import (DELETE, INSERT, UPDATE, ChangeEvent, apply_batch, naive_apply_batch,
                      replay_one_by_one)

RANDOM_SEED = 129
RANDOM_BATCHES = 500


def row(name: str, status: str = "active") -> dict:
    return {"name": name, "status": status}


def reopened_account_batch() -> list[ChangeEvent]:
    """Asha closes her account and opens it again two minutes later."""
    return [
        ChangeEvent(101, DELETE, "c-asha"),
        ChangeEvent(102, INSERT, "c-asha", row("Asha")),
    ]


def random_batch(generator: random.Random) -> list[ChangeEvent]:
    """A shuffled batch of random changes to a handful of customers."""
    events = []
    for lsn in range(1, generator.randint(2, 12)):
        customer = f"c-{generator.randint(1, 4)}"
        operation = generator.choice([INSERT, UPDATE, DELETE])
        body = {} if operation == DELETE else row(f"name-{lsn}")
        events.append(ChangeEvent(lsn, operation, customer, body))
    generator.shuffle(events)
    return events


class ReproduceProblem(unittest.TestCase):
    def test_reopened_account_is_deleted(self):
        table = {"c-asha": row("Asha")}
        self.assertEqual(naive_apply_batch(table, reopened_account_batch()), {})

    def test_naive_loader_disagrees_with_the_source_on_many_random_batches(self):
        generator = random.Random(RANDOM_SEED)
        mismatches = 0
        for _ in range(RANDOM_BATCHES):
            batch = random_batch(generator)
            if naive_apply_batch({}, batch) != replay_one_by_one({}, batch):
                mismatches += 1
        self.assertEqual(mismatches, 289)


class FixAppliesInLogOrder(unittest.TestCase):
    def test_reopened_account_is_kept(self):
        table = {"c-asha": row("Asha")}
        self.assertEqual(apply_batch(table, reopened_account_batch()), {"c-asha": row("Asha")})

    def test_update_before_delete_ends_deleted(self):
        batch = [ChangeEvent(1, UPDATE, "c-1", row("Ben", "closing")),
                 ChangeEvent(2, DELETE, "c-1")]
        self.assertEqual(apply_batch({"c-1": row("Ben")}, batch), {})

    def test_insert_delete_insert_keeps_the_last_row(self):
        batch = [ChangeEvent(1, INSERT, "c-1", row("Old")),
                 ChangeEvent(2, DELETE, "c-1"),
                 ChangeEvent(3, INSERT, "c-1", row("New"))]
        self.assertEqual(apply_batch({}, batch), {"c-1": row("New")})

    def test_events_arriving_out_of_order_are_sorted_by_lsn(self):
        batch = list(reversed(reopened_account_batch()))
        self.assertEqual(apply_batch({}, batch), {"c-asha": row("Asha")})

    def test_duplicate_delivery_of_the_same_event_is_harmless(self):
        batch = reopened_account_batch() + reopened_account_batch()
        self.assertEqual(apply_batch({}, batch), {"c-asha": row("Asha")})

    def test_untouched_customers_are_kept(self):
        table = {"c-asha": row("Asha"), "c-other": row("Other")}
        result = apply_batch(table, reopened_account_batch())
        self.assertEqual(result["c-other"], row("Other"))

    def test_matches_one_by_one_replay_on_random_batches(self):
        generator = random.Random(RANDOM_SEED)
        for _ in range(RANDOM_BATCHES):
            batch = random_batch(generator)
            self.assertEqual(apply_batch({}, batch), replay_one_by_one({}, batch))

    def test_input_table_is_not_modified(self):
        table = {"c-asha": row("Asha")}
        apply_batch(table, [ChangeEvent(1, DELETE, "c-asha")])
        self.assertEqual(table, {"c-asha": row("Asha")})


class FixRejectsBadEvents(unittest.TestCase):
    def test_unknown_operation_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_batch({}, [ChangeEvent(1, "truncate", "c-1")])

    def test_insert_without_a_row_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_batch({}, [ChangeEvent(1, INSERT, "c-1")])

    def test_two_different_events_with_the_same_lsn_are_rejected(self):
        batch = [ChangeEvent(5, INSERT, "c-1", row("A")), ChangeEvent(5, DELETE, "c-1")]
        with self.assertRaises(ValueError):
            apply_batch({}, batch)


if __name__ == "__main__":
    unittest.main()
