import random
import unittest
from datetime import datetime, timedelta, timezone

from solution import (InvalidTimestampError, StatusEvent, latest_status,
                      naive_latest_status, parse_utc)

ORDER_COUNT = 5_000
IST = timezone(timedelta(hours=5, minutes=30))   # warehouse app's local time
REFUND_SHARE = 0.10
FIRST_ORDER = datetime(2026, 11, 1, tzinfo=timezone.utc)


def warehouse_text(moment: datetime) -> str:
    """The warehouse app sends local India time with a +05:30 offset."""
    return moment.astimezone(IST).isoformat()


def courier_text(moment: datetime) -> str:
    """The courier and payments feeds send UTC with a trailing Z."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def order_events(number: int, rng: random.Random) -> tuple[list[StatusEvent], str]:
    """One order's events from three systems, and its true final status."""
    order_id = f"ord-{number:05d}"
    created = FIRST_ORDER + timedelta(minutes=rng.randrange(0, 30 * 24 * 60))
    shipped = created + timedelta(hours=rng.uniform(2, 30))
    delivered = shipped + timedelta(hours=rng.uniform(1, 48))
    events = [
        StatusEvent(order_id, "created", warehouse_text(created), f"{order_id}-1"),
        StatusEvent(order_id, "shipped", warehouse_text(shipped), f"{order_id}-2"),
        StatusEvent(order_id, "delivered", courier_text(delivered), f"{order_id}-3"),
    ]
    final_status = "delivered"
    if rng.random() < REFUND_SHARE:
        refunded = delivered + timedelta(hours=rng.uniform(1, 72))
        events.append(StatusEvent(order_id, "refunded", courier_text(refunded),
                                  f"{order_id}-4"))
        final_status = "refunded"
    return events, final_status


def make_feed(seed: int = 92) -> tuple[list[StatusEvent], dict[str, str]]:
    """All events, shuffled into arrival order, and the true final statuses."""
    rng = random.Random(seed)
    events: list[StatusEvent] = []
    truth: dict[str, str] = {}
    for number in range(ORDER_COUNT):
        order, final_status = order_events(number, rng)
        events.extend(order)
        truth[order[0].order_id] = final_status
    rng.shuffle(events)
    return events, truth


def wrong_orders(latest: dict[str, str], truth: dict[str, str]) -> int:
    """How many orders show a status other than their true final one."""
    return sum(1 for order_id, status in truth.items() if latest.get(order_id) != status)


class ReproduceProblem(unittest.TestCase):
    def test_older_ist_event_sorts_after_newer_utc_event(self):
        events = [StatusEvent("o1", "shipped", "2026-11-20T14:30:00+05:30", "e1"),
                  StatusEvent("o1", "delivered", "2026-11-20T10:00:00Z", "e2")]
        self.assertEqual(naive_latest_status(events), {"o1": "shipped"})

    def test_many_orders_show_a_stale_status(self):
        events, truth = make_feed()
        latest = naive_latest_status(events)
        self.assertEqual(wrong_orders(latest, truth), 473)


class FixUtcOrdering(unittest.TestCase):
    def test_newer_utc_event_wins_over_older_ist_event(self):
        events = [StatusEvent("o1", "shipped", "2026-11-20T14:30:00+05:30", "e1"),
                  StatusEvent("o1", "delivered", "2026-11-20T10:00:00Z", "e2")]
        self.assertEqual(latest_status(events).latest, {"o1": "delivered"})

    def test_every_order_shows_its_true_final_status(self):
        events, truth = make_feed()
        result = latest_status(events)
        self.assertEqual(wrong_orders(result.latest, truth), 0)
        self.assertEqual(result.rejected, [])

    def test_result_does_not_depend_on_arrival_order(self):
        events, _ = make_feed()
        reversed_result = latest_status(list(reversed(events)))
        self.assertEqual(latest_status(events).latest, reversed_result.latest)


class EdgeCases(unittest.TestCase):
    def test_fractional_seconds_are_compared_as_time(self):
        # As text, "00Z" sorts after "00.500Z" because "Z" > "."
        events = [StatusEvent("o1", "delivered", "2026-11-20T10:00:00.500Z", "e1"),
                  StatusEvent("o1", "shipped", "2026-11-20T10:00:00Z", "e2")]
        self.assertEqual(naive_latest_status(events), {"o1": "shipped"})
        self.assertEqual(latest_status(events).latest, {"o1": "delivered"})

    def test_timestamp_without_offset_is_rejected_not_guessed(self):
        events = [StatusEvent("o1", "shipped", "2026-11-20T10:00:00Z", "e1"),
                  StatusEvent("o1", "delivered", "2026-11-20T12:00:00", "e2")]
        result = latest_status(events)
        self.assertEqual(result.latest, {"o1": "shipped"})
        self.assertEqual([event.event_id for event in result.rejected], ["e2"])

    def test_garbage_timestamp_is_rejected(self):
        with self.assertRaises(InvalidTimestampError):
            parse_utc("20/11/2026 10:00")

    def test_same_instant_in_two_offsets_breaks_tie_by_lifecycle_stage(self):
        events = [StatusEvent("o1", "refunded", "2026-11-20T10:00:00Z", "e1"),
                  StatusEvent("o1", "delivered", "2026-11-20T15:30:00+05:30", "e2")]
        self.assertEqual(latest_status(events).latest, {"o1": "refunded"})

    def test_full_tie_is_broken_by_event_id_in_any_arrival_order(self):
        first = StatusEvent("o1", "packed", "2026-11-20T10:00:00Z", "e1")
        second = StatusEvent("o1", "packed", "2026-11-20T10:00:00Z", "e2")
        self.assertEqual(latest_status([first, second]).latest,
                         latest_status([second, first]).latest)

    def test_parsed_time_is_in_utc(self):
        parsed = parse_utc("2026-11-20T14:30:00+05:30")
        self.assertEqual(parsed, datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc))
        self.assertEqual(parsed.utcoffset(), timedelta(0))


if __name__ == "__main__":
    unittest.main()
