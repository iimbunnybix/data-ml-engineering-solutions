"""Keep fact rows joined to their dimension when the dimension is rebuilt.

The warehouse gave every product in ``dim_product`` a random UUID as its
surrogate key and rebuilt the table from the ERP every night. Facts loaded
earlier kept the keys of the old build, so after a rebuild (or a re-run of a
failed load) none of them matched and revenue moved to "Unknown".

The fix derives each surrogate key from the product's natural key with
``uuid5`` and a fixed namespace, so every rebuild produces the same key for
the same product and facts loaded on any day still join.
"""
from __future__ import annotations

import json
import random
import uuid
from dataclasses import dataclass

# Fixed forever: changing it changes every key in the warehouse.
PRODUCT_KEY_NAMESPACE = uuid.UUID("6f1c2b1e-5d4a-4c39-9a57-2e0b8f3d7c11")
UNKNOWN_CATEGORY = "Unknown"


@dataclass(frozen=True)
class SourceProduct:
    """A product row as the ERP exports it; (source, sku) is the natural key."""
    source: str
    sku: str
    category: str


@dataclass(frozen=True)
class Order:
    source: str
    sku: str
    amount_cents: int


@dataclass(frozen=True)
class FactRow:
    product_key: str | None
    amount_cents: int


def naive_product_key(rng: random.Random) -> str:
    """Original: a fresh random UUID4 every time the dimension is built."""
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def natural_key_name(source: str, sku: str) -> str:
    """An unambiguous text for the natural key.

    JSON keeps the parts apart, so ("erp", "1|2") and ("erp|1", "2") cannot
    collide the way a plain "|".join would.
    """
    return json.dumps([source, sku.strip()])


def product_key(source: str, sku: str) -> str:
    """Deterministic surrogate key: same natural key, same UUID, every build."""
    return str(uuid.uuid5(PRODUCT_KEY_NAMESPACE, natural_key_name(source, sku)))


def build_dimension(products: list[SourceProduct], rng: random.Random | None = None) -> dict[str, SourceProduct]:
    """Rebuild dim_product from scratch: surrogate key -> product.

    With ``rng`` it uses the original random keys; without, deterministic keys.
    """
    dimension = {}
    for product in products:
        if rng is not None:
            key = naive_product_key(rng)
        else:
            key = product_key(product.source, product.sku)
        dimension[key] = product
    return dimension


def key_lookup(dimension: dict[str, SourceProduct]) -> dict[tuple[str, str], str]:
    """Natural key -> surrogate key, used while loading facts."""
    lookup = {}
    for key, product in dimension.items():
        lookup[(product.source, product.sku.strip())] = key
    return lookup


def load_facts(orders: list[Order], dimension: dict[str, SourceProduct]) -> list[FactRow]:
    """Stamp each order with the product's surrogate key from today's dimension."""
    lookup = key_lookup(dimension)
    facts = []
    for order in orders:
        facts.append(FactRow(lookup.get((order.source, order.sku.strip())), order.amount_cents))
    return facts


def revenue_by_category(facts: list[FactRow], dimension: dict[str, SourceProduct]) -> dict[str, int]:
    """Join facts to the CURRENT dimension, as the BI report does."""
    totals: dict[str, int] = {}
    for fact in facts:
        product = dimension.get(fact.product_key) if fact.product_key else None
        category = product.category if product else UNKNOWN_CATEGORY
        totals[category] = totals.get(category, 0) + fact.amount_cents
    return totals
