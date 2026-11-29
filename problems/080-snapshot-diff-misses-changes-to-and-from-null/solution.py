"""Nightly change detection silently skipped every change to or from NULL.

The warehouse finds changed customer rows by comparing yesterday's and
today's snapshots with ``WHERE old.col <> new.col``. In SQL, ``NULL <> 'x'``
is NULL (unknown), not TRUE, and WHERE keeps only TRUE rows. So a phone
number being added (NULL -> value) or cleared (value -> NULL) never
counted as a change, and downstream copies kept the stale value.

This module models SQL's three-valued logic so the bug can be reproduced
in plain Python, and fixes the diff with ``IS DISTINCT FROM`` semantics,
which treat NULL as an ordinary comparable value.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# SQL's three truth values. None plays the role of UNKNOWN.
SqlBool = Optional[bool]
Row = dict[str, object]

TRACKED_COLUMNS = ("email", "phone", "city")


def sql_not_equal(left: object, right: object) -> SqlBool:
    """SQL ``left <> right``: UNKNOWN (None) if either side is NULL."""
    if left is None or right is None:
        return None
    return left != right


def sql_or(left: SqlBool, right: SqlBool) -> SqlBool:
    """SQL OR under three-valued logic: TRUE wins, then UNKNOWN, then FALSE."""
    if left is True or right is True:
        return True
    if left is None or right is None:
        return None
    return False


def is_distinct_from(left: object, right: object) -> bool:
    """SQL ``left IS DISTINCT FROM right``: NULL equals NULL, NULL differs from a value."""
    if left is None and right is None:
        return False
    if left is None or right is None:
        return True
    return left != right


def naive_row_changed(old_row: Row, new_row: Row) -> bool:
    """Original WHERE clause: col1 <> col1' OR col2 <> col2' OR ..."""
    condition: SqlBool = False
    for column in TRACKED_COLUMNS:
        condition = sql_or(condition, sql_not_equal(old_row[column], new_row[column]))
    # WHY: WHERE keeps a row only when the condition is TRUE; UNKNOWN is dropped.
    return condition is True


def row_changed(old_row: Row, new_row: Row) -> bool:
    """Fixed WHERE clause: col1 IS DISTINCT FROM col1' OR ..."""
    for column in TRACKED_COLUMNS:
        if is_distinct_from(old_row[column], new_row[column]):
            return True
    return False


@dataclass
class SnapshotDiff:
    inserted: list[int]
    deleted: list[int]
    updated: list[int]


def diff_snapshots(old_snapshot: dict[int, Row], new_snapshot: dict[int, Row],
                   changed_test=row_changed) -> SnapshotDiff:
    """Compare two snapshots keyed by customer id."""
    inserted = []
    updated = []
    for customer_id in sorted(new_snapshot):
        if customer_id not in old_snapshot:
            inserted.append(customer_id)
        elif changed_test(old_snapshot[customer_id], new_snapshot[customer_id]):
            updated.append(customer_id)
    deleted = []
    for customer_id in sorted(old_snapshot):
        if customer_id not in new_snapshot:
            deleted.append(customer_id)
    return SnapshotDiff(inserted, deleted, updated)


def naive_diff_snapshots(old_snapshot: dict[int, Row],
                         new_snapshot: dict[int, Row]) -> SnapshotDiff:
    """The original pipeline: same diff, but with the ``<>`` comparison."""
    return diff_snapshots(old_snapshot, new_snapshot, changed_test=naive_row_changed)
