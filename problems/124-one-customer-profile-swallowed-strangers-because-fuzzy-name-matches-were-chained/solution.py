"""One customer profile swallowed strangers because fuzzy matches were chained.

A customer-360 job linked records whose names differ by at most one letter in
the same postcode, and then merged everything that was linked, directly or
through other records. Ana matches Anna, Anna matches Hanna, Hanna matches
Hannah, so Ana and Hannah became one person. This version merges two groups
only if every record in one matches every record in the other, and lists the
matches it refused so that a person can review them.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

MAX_NAME_DISTANCE = 1


@dataclass(frozen=True)
class CustomerRecord:
    """One customer row from a source system."""

    record_id: int
    name: str
    postcode: str


# A group of records believed to be one person.
Group = list[CustomerRecord]
# (name distance, first record, second record)
Match = tuple[int, CustomerRecord, CustomerRecord]


def edit_distance(first: str, second: str) -> int:
    """Fewest single-letter inserts, deletes or replacements between two names."""
    previous_row = list(range(len(second) + 1))
    for row_number, first_letter in enumerate(first, start=1):
        current_row = [row_number]
        for column, second_letter in enumerate(second, start=1):
            replace_cost = 0 if first_letter == second_letter else 1
            current_row.append(min(
                previous_row[column] + 1,
                current_row[column - 1] + 1,
                previous_row[column - 1] + replace_cost,
            ))
        previous_row = current_row
    return previous_row[-1]


def records_match(first: CustomerRecord, second: CustomerRecord) -> bool:
    """True if two records look like the same person."""
    if first.postcode != second.postcode:
        return False
    return edit_distance(first.name.casefold(), second.name.casefold()) <= MAX_NAME_DISTANCE


def find_matches(records: list[CustomerRecord]) -> list[Match]:
    """All matching pairs, closest names first."""
    matches = []
    for first, second in combinations(records, 2):
        if records_match(first, second):
            distance = edit_distance(first.name.casefold(), second.name.casefold())
            matches.append((distance, first, second))
    matches.sort(key=lambda match: (match[0], match[1].record_id, match[2].record_id))
    return matches


def every_pair_matches(first_group: Group, second_group: Group) -> bool:
    """True if each record of one group matches each record of the other."""
    for first in first_group:
        for second in second_group:
            if not records_match(first, second):
                return False
    return True


def merge_groups(records: list[CustomerRecord], require_every_pair: bool) -> list[Group]:
    """Start with one group per record and join groups along the matches."""
    group_of: dict[int, Group] = {record.record_id: [record] for record in records}
    for _distance, first, second in find_matches(records):
        first_group = group_of[first.record_id]
        second_group = group_of[second.record_id]
        if first_group is second_group:
            continue
        if require_every_pair and not every_pair_matches(first_group, second_group):
            continue
        first_group.extend(second_group)
        for moved_record in second_group:
            group_of[moved_record.record_id] = first_group
    return unique_groups(records, group_of)


def unique_groups(records: list[CustomerRecord], group_of: dict[int, Group]) -> list[Group]:
    """List each group once, in the order of its first record."""
    groups: list[Group] = []
    for record in records:
        group = group_of[record.record_id]
        if not any(group is known_group for known_group in groups):
            groups.append(group)
    return groups


def naive_merge_customers(records: list[CustomerRecord]) -> list[Group]:
    """Original: anything linked through a chain of matches is one person."""
    return merge_groups(records, require_every_pair=False)


def merge_customers(records: list[CustomerRecord]) -> list[Group]:
    """Fixed: a group may only contain records that all match each other."""
    return merge_groups(records, require_every_pair=True)


def matches_to_review(records: list[CustomerRecord], groups: list[Group]) -> list[Match]:
    """Matching pairs that ended up in different groups: a person should decide."""
    group_number_of = {}
    for group_number, group in enumerate(groups):
        for record in group:
            group_number_of[record.record_id] = group_number
    refused = []
    for match in find_matches(records):
        _distance, first, second = match
        if group_number_of[first.record_id] != group_number_of[second.record_id]:
            refused.append(match)
    return refused
