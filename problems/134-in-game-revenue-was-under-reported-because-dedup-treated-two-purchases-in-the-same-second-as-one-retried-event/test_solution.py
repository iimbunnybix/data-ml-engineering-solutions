import random
import unittest

from solution import (PurchaseEvent, dedup_by_event_id, naive_dedup, total_revenue_cents)

PURCHASE_COUNT = 1000
COIN_PACK_CENTS = 499
RETRY_SHARE = 0.15
QUICK_REPEAT_SHARE = 0.10


def build_purchases() -> list[PurchaseEvent]:
    """1000 real purchases; about 10% are a second pack bought 300 ms after the first."""
    rng = random.Random(2026)
    purchases = []
    clock_ms = 1_766_700_000_000
    for number in range(PURCHASE_COUNT):
        user = f"player-{rng.randrange(200)}"
        if purchases and rng.random() < QUICK_REPEAT_SHARE:
            previous = purchases[-1]
            user = previous.user_id
            clock_ms = previous.timestamp_ms + 300
        else:
            clock_ms += rng.randrange(5_000, 60_000)
        purchases.append(PurchaseEvent(f"evt-{number:05d}", user, "purchase",
                                       clock_ms, COIN_PACK_CENTS))
    return purchases


def delivered_stream(purchases: list[PurchaseEvent]) -> list[PurchaseEvent]:
    """What the pipeline receives: about 15% of events arrive twice (SDK retries)."""
    rng = random.Random(7)
    stream = []
    for event in purchases:
        stream.append(event)
        if rng.random() < RETRY_SHARE:
            stream.append(event)
    return stream


def event(event_id, user="p1", timestamp_ms=1_000_000, amount=COIN_PACK_CENTS):
    return PurchaseEvent(event_id, user, "purchase", timestamp_ms, amount)


class ReproduceProblem(unittest.TestCase):
    def setUp(self):
        self.purchases = build_purchases()
        self.stream = delivered_stream(self.purchases)

    def test_stream_contains_retried_copies(self):
        self.assertEqual(len(self.stream) - PURCHASE_COUNT, 168)

    def test_naive_dedup_drops_real_purchases(self):
        kept = naive_dedup(self.stream)
        self.assertEqual(len(kept), 932)

    def test_naive_revenue_is_short_by_the_dropped_purchases(self):
        missing = total_revenue_cents(self.purchases) - total_revenue_cents(naive_dedup(self.stream))
        self.assertEqual(missing, 68 * COIN_PACK_CENTS)

    def test_two_packs_bought_300ms_apart_become_one(self):
        first = event("a", timestamp_ms=10_100)
        second = event("b", timestamp_ms=10_400)
        self.assertEqual(naive_dedup([first, second]), [first])


class FixDedupsByEventId(unittest.TestCase):
    def setUp(self):
        self.purchases = build_purchases()
        self.stream = delivered_stream(self.purchases)

    def test_every_real_purchase_survives_exactly_once(self):
        result = dedup_by_event_id(self.stream)
        self.assertEqual(result.kept, self.purchases)
        self.assertEqual(result.duplicates_removed, 168)

    def test_revenue_matches_the_real_purchases(self):
        kept = dedup_by_event_id(self.stream).kept
        self.assertEqual(total_revenue_cents(kept), PURCHASE_COUNT * COIN_PACK_CENTS)

    def test_quick_repeat_purchases_are_both_kept(self):
        result = dedup_by_event_id([event("a", timestamp_ms=10_100), event("b", timestamp_ms=10_400)])
        self.assertEqual(len(result.kept), 2)

    def test_retry_with_same_id_is_removed_even_seconds_later(self):
        # A retry after a long network outage still carries the original id.
        result = dedup_by_event_id([event("a", timestamp_ms=10_000), event("a", timestamp_ms=10_000)])
        self.assertEqual(len(result.kept), 1)
        self.assertEqual(result.duplicates_removed, 1)

    def test_events_without_an_id_are_kept_and_counted(self):
        result = dedup_by_event_id([event(None), event(None), event("a")])
        self.assertEqual(len(result.kept), 3)
        self.assertEqual(result.missing_id_count, 2)

    def test_empty_stream(self):
        result = dedup_by_event_id([])
        self.assertEqual((result.kept, result.duplicates_removed, result.missing_id_count), ([], 0, 0))


if __name__ == "__main__":
    unittest.main()
