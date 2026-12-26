import json
import unittest

from solution import (MANIFEST_NAME, ObjectStore, PartitionNotReady, PartitionTimeout,
                      daily_revenue, naive_daily_revenue, wait_and_compute_revenue,
                      write_manifest)

FOLDER = "orders/date=2026-12-25"
HOURS_IN_DAY = 24
ORDERS_PER_HOUR = 100


def hourly_lines(hour: int) -> list[str]:
    """100 orders per hour; later hours have larger baskets (evening shoppers)."""
    return [str(2000 + hour * 100)] * ORDERS_PER_HOUR


def full_day_revenue() -> int:
    return sum(sum(int(line) for line in hourly_lines(hour)) for hour in range(HOURS_IN_DAY))


class SlowExporter:
    """Writes one hourly file per minute, then the manifest, like the real export."""

    def __init__(self, store: ObjectStore) -> None:
        self.store = store
        self.next_hour = 0
        self.done = False

    def write_hours(self, count: int) -> None:
        for _ in range(count):
            if self.next_hour < HOURS_IN_DAY:
                self.store.write(FOLDER, f"part-{self.next_hour:02d}.csv",
                                 hourly_lines(self.next_hour))
                self.next_hour += 1
        if self.next_hour == HOURS_IN_DAY and not self.done:
            write_manifest(self.store, FOLDER)
            self.done = True


class FakeSleep:
    """Each sleep lets the exporter write one more file, and records time passed."""

    def __init__(self, exporter: SlowExporter | None = None) -> None:
        self.exporter = exporter
        self.total_seconds = 0.0

    def __call__(self, seconds: float) -> None:
        self.total_seconds += seconds
        if self.exporter is not None:
            self.exporter.write_hours(1)


def complete_partition() -> ObjectStore:
    store = ObjectStore()
    SlowExporter(store).write_hours(HOURS_IN_DAY)
    return store


class ReproduceProblem(unittest.TestCase):
    def test_report_reading_mid_export_shows_a_60_percent_drop(self):
        store = ObjectStore()
        SlowExporter(store).write_hours(12)
        revenue = naive_daily_revenue(store, FOLDER)
        self.assertEqual(revenue, 3_060_000)
        self.assertEqual(full_day_revenue(), 7_560_000)
        drop_percent = 100 * (1 - revenue / full_day_revenue())
        self.assertAlmostEqual(drop_percent, 59.5, places=1)

    def test_report_accepts_a_folder_with_a_single_file(self):
        store = ObjectStore()
        SlowExporter(store).write_hours(1)
        self.assertEqual(naive_daily_revenue(store, FOLDER), 200_000)


class FixWaitsForCompletionMarker(unittest.TestCase):
    def test_complete_partition_gives_full_revenue(self):
        self.assertEqual(daily_revenue(complete_partition(), FOLDER), full_day_revenue())

    def test_partition_without_marker_is_not_ready(self):
        store = ObjectStore()
        SlowExporter(store).write_hours(12)
        with self.assertRaisesRegex(PartitionNotReady, "no completion marker"):
            daily_revenue(store, FOLDER)

    def test_missing_folder_is_not_ready(self):
        with self.assertRaises(PartitionNotReady):
            daily_revenue(ObjectStore(), FOLDER)

    def test_truncated_file_is_caught_by_row_count(self):
        store = complete_partition()
        store.write(FOLDER, "part-07.csv", hourly_lines(7)[:40])
        with self.assertRaisesRegex(PartitionNotReady, "part-07.csv has 40 rows"):
            daily_revenue(store, FOLDER)

    def test_file_listed_in_manifest_but_missing_is_caught(self):
        store = complete_partition()
        del store.folders[FOLDER]["part-23.csv"]
        with self.assertRaisesRegex(PartitionNotReady, "part-23.csv, which is missing"):
            daily_revenue(store, FOLDER)

    def test_leftover_file_not_in_manifest_is_caught(self):
        store = complete_partition()
        store.write(FOLDER, "part-99.csv", ["5000"])
        with self.assertRaisesRegex(PartitionNotReady, "not in manifest"):
            daily_revenue(store, FOLDER)

    def test_manifest_lists_every_hour_with_its_row_count(self):
        manifest = json.loads(complete_partition().folders[FOLDER][MANIFEST_NAME][0])
        self.assertEqual(len(manifest["files"]), HOURS_IN_DAY)
        self.assertEqual(set(manifest["files"].values()), {ORDERS_PER_HOUR})


class FixPollsUntilReady(unittest.TestCase):
    def test_waits_for_the_export_and_reports_the_full_day(self):
        store = ObjectStore()
        exporter = SlowExporter(store)
        exporter.write_hours(1)
        sleep = FakeSleep(exporter)
        self.assertEqual(wait_and_compute_revenue(store, FOLDER, sleep), full_day_revenue())
        # 23 more files at one per minute; the manifest arrives with the last one.
        self.assertEqual(sleep.total_seconds, 23 * 60)

    def test_stuck_export_raises_timeout_instead_of_a_wrong_number(self):
        store = ObjectStore()
        SlowExporter(store).write_hours(5)
        sleep = FakeSleep(exporter=None)
        with self.assertRaises(PartitionTimeout):
            wait_and_compute_revenue(store, FOLDER, sleep, timeout=600, poll_interval=60)
        self.assertEqual(sleep.total_seconds, 600)


if __name__ == "__main__":
    unittest.main()
