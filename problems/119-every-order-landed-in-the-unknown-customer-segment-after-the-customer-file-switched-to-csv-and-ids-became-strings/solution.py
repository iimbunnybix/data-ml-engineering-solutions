"""Join orders to customers on keys of the same type, and fail when the join stops matching.

Orders arrive as JSON, so customer_id is an int (42). The customer dimension
used to come as JSON too, but the CRM export switched to CSV, and every CSV
field is a string ("42"). In Python, and in many engines' map lookups, 42 and
"42" are different keys, so every lookup missed and the enrichment step put
every order in the "unknown" segment without raising an error. This module
keeps that join, then fixes it: parse keys to one declared type at ingestion
(rejecting values that are not valid ids) and check the match rate.
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass

UNKNOWN_SEGMENT = "unknown"
# Below this share of orders finding their customer, the batch is not published.
MIN_MATCH_RATE = 0.99


class JoinMatchRateTooLow(Exception):
    """Too few orders found their customer; the output would be misleading."""


@dataclass(frozen=True)
class EnrichedOrder:
    order_id: int
    customer_id: int
    segment: str


def load_customers_naively(csv_text: str) -> dict[object, str]:
    """Original loader: keys are whatever type the file format produced."""
    segments: dict[object, str] = {}
    for row in csv.DictReader(io.StringIO(csv_text)):
        segments[row["customer_id"]] = row["segment"]
    return segments


def load_orders(json_lines: str) -> list[dict]:
    """Orders as parsed from JSON lines; JSON numbers become ints."""
    return [json.loads(line) for line in json_lines.splitlines() if line.strip()]


def naive_enrich(orders: list[dict], segments: dict[object, str]) -> list[EnrichedOrder]:
    """Original join: a missed lookup quietly becomes the 'unknown' segment."""
    enriched = []
    for order in orders:
        segment = segments.get(order["customer_id"], UNKNOWN_SEGMENT)
        enriched.append(EnrichedOrder(order["order_id"], order["customer_id"], segment))
    return enriched


def parse_customer_id(raw_value: object) -> int:
    """Turn any accepted representation of an id into the one declared type.

    Accept ints and digit strings (with surrounding spaces). Reject floats,
    booleans and anything else, because "42.0" or True silently becoming 42
    would hide a different upstream bug.
    """
    if isinstance(raw_value, bool):
        raise ValueError(f"customer_id must be an integer, got {raw_value!r}")
    if isinstance(raw_value, int):
        return raw_value
    if isinstance(raw_value, str) and raw_value.strip().isdigit():
        return int(raw_value.strip())
    raise ValueError(f"customer_id must be an integer, got {raw_value!r}")


def load_customers(csv_text: str) -> dict[int, str]:
    """Fixed loader: every key is parsed to int at the edge of the pipeline."""
    segments: dict[int, str] = {}
    for row in csv.DictReader(io.StringIO(csv_text)):
        segments[parse_customer_id(row["customer_id"])] = row["segment"]
    return segments


def match_rate(orders: list[dict], segments: dict[int, str]) -> float:
    """Share of orders whose customer exists in the dimension (1.0 for no orders)."""
    if not orders:
        return 1.0
    matched = 0
    for order in orders:
        if parse_customer_id(order["customer_id"]) in segments:
            matched += 1
    return matched / len(orders)


def enrich(orders: list[dict], segments: dict[int, str],
           min_match_rate: float = MIN_MATCH_RATE) -> list[EnrichedOrder]:
    """Fixed join: same key type on both sides, and refuse a batch that barely matches.

    A few unknown customers are normal (a customer created after the export);
    almost all of them missing means the join itself is broken.
    """
    rate = match_rate(orders, segments)
    if rate < min_match_rate:
        raise JoinMatchRateTooLow(f"only {rate:.1%} of orders matched a customer")
    enriched = []
    for order in orders:
        customer_id = parse_customer_id(order["customer_id"])
        segment = segments.get(customer_id, UNKNOWN_SEGMENT)
        enriched.append(EnrichedOrder(order["order_id"], customer_id, segment))
    return enriched


def segment_counts(enriched: list[EnrichedOrder]) -> dict[str, int]:
    """Orders per segment, the number the revenue dashboard shows."""
    counts: dict[str, int] = {}
    for order in enriched:
        counts[order.segment] = counts.get(order.segment, 0) + 1
    return counts
