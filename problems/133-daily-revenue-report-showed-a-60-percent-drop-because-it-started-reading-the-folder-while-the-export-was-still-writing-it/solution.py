"""Read a partition only after the producer says it is complete.

The nightly revenue report was triggered as soon as the date folder for
yesterday's order export existed. The export writes one file per hour into
that folder over about 40 minutes, so the report often read only the first
few files and published revenue far below the truth. This module waits for
a completion marker that the producer writes last (a manifest listing every
file and its row count) and checks the files against it before reading.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable

# The producer writes this file only after every data file is complete.
MANIFEST_NAME = "_SUCCESS"
POLL_INTERVAL_SECONDS = 60
# The export normally finishes in under an hour; two hours means it is stuck.
READY_TIMEOUT_SECONDS = 2 * 60 * 60


class PartitionNotReady(Exception):
    """The partition is missing, still being written, or does not match its manifest."""


class PartitionTimeout(Exception):
    """The partition did not become ready before the deadline: alert a human."""


class ObjectStore:
    """Tiny stand-in for S3/GCS: folders of named files, each a list of text lines."""

    def __init__(self) -> None:
        self.folders: dict[str, dict[str, list[str]]] = {}

    def write(self, folder: str, name: str, lines: list[str]) -> None:
        self.folders.setdefault(folder, {})[name] = list(lines)

    def folder_exists(self, folder: str) -> bool:
        return folder in self.folders

    def list_files(self, folder: str) -> dict[str, list[str]]:
        return dict(self.folders.get(folder, {}))


def sum_amounts(files: dict[str, list[str]]) -> int:
    """Total revenue in cents; every data line is one order amount."""
    total = 0
    for name, lines in sorted(files.items()):
        if name == MANIFEST_NAME:
            continue
        for line in lines:
            total += int(line)
    return total


def naive_daily_revenue(store: ObjectStore, folder: str) -> int:
    """Original report: runs as soon as the folder exists, reads whatever is there."""
    if not store.folder_exists(folder):
        raise PartitionNotReady(f"{folder} does not exist yet")
    return sum_amounts(store.list_files(folder))


def check_against_manifest(files: dict[str, list[str]]) -> None:
    """Raise PartitionNotReady unless every file in the manifest is present and whole."""
    if MANIFEST_NAME not in files:
        raise PartitionNotReady("no completion marker yet")
    manifest = json.loads("\n".join(files[MANIFEST_NAME]))
    expected_rows: dict[str, int] = manifest["files"]
    for name, row_count in expected_rows.items():
        if name not in files:
            raise PartitionNotReady(f"manifest lists {name}, which is missing")
        # A row-count mismatch means a truncated or half-copied file.
        if len(files[name]) != row_count:
            raise PartitionNotReady(
                f"{name} has {len(files[name])} rows, manifest says {row_count}")
    extra = set(files) - set(expected_rows) - {MANIFEST_NAME}
    if extra:
        # Files the producer did not list may be leftovers from an earlier run.
        raise PartitionNotReady(f"files not in manifest: {sorted(extra)}")


def daily_revenue(store: ObjectStore, folder: str) -> int:
    """Fixed report: refuses to compute anything from an incomplete partition."""
    files = store.list_files(folder)
    check_against_manifest(files)
    return sum_amounts(files)


def wait_and_compute_revenue(store: ObjectStore, folder: str,
                             sleep: Callable[[float], None],
                             timeout: float = READY_TIMEOUT_SECONDS,
                             poll_interval: float = POLL_INTERVAL_SECONDS) -> int:
    """Poll until the partition is complete, then compute; give up loudly at timeout.

    ``sleep`` is injected so tests can drive time with a fake clock.
    """
    waited = 0.0
    while True:
        try:
            return daily_revenue(store, folder)
        except PartitionNotReady as not_ready:
            if waited >= timeout:
                raise PartitionTimeout(f"{folder} not ready after {waited:.0f}s: {not_ready}")
        sleep(poll_interval)
        waited += poll_interval


def write_manifest(store: ObjectStore, folder: str) -> None:
    """Producer side: list every data file and its row count, written last."""
    files = store.list_files(folder)
    row_counts = {name: len(lines) for name, lines in files.items() if name != MANIFEST_NAME}
    store.write(folder, MANIFEST_NAME, [json.dumps({"files": row_counts}, sort_keys=True)])
