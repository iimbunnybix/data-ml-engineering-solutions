import random
import unittest

from solution import (UNKNOWN_CATEGORY, Order, SourceProduct, build_dimension, load_facts,
                      natural_key_name, product_key, revenue_by_category)

SEED = 141
PRODUCT_COUNT = 500
CATEGORIES = ["Shoes", "Bags", "Shirts", "Jackets", "Accessories"]
DAYS = 30
ORDERS_PER_DAY = 400


def catalog() -> list[SourceProduct]:
    products = []
    for index in range(PRODUCT_COUNT):
        products.append(SourceProduct("erp", f"SKU-{index:04d}", CATEGORIES[index % len(CATEGORIES)]))
    return products


def orders_for_day(rng: random.Random) -> list[Order]:
    orders = []
    for _ in range(ORDERS_PER_DAY):
        sku = f"SKU-{rng.randrange(PRODUCT_COUNT):04d}"
        orders.append(Order("erp", sku, rng.randrange(500, 20_000)))
    return orders


def run_month(rng_for_keys: random.Random | None):
    """Rebuild the dimension every night, then load that day's orders."""
    order_rng = random.Random(SEED)
    facts, dimension = [], {}
    for _ in range(DAYS):
        dimension = build_dimension(catalog(), rng_for_keys)
        facts += load_facts(orders_for_day(order_rng), dimension)
    # The morning report runs after the next nightly rebuild.
    dimension = build_dimension(catalog(), rng_for_keys)
    return facts, dimension


def total_cents(facts) -> int:
    return sum(fact.amount_cents for fact in facts)


class ReproduceProblem(unittest.TestCase):
    def test_rebuild_gives_every_product_a_new_key(self):
        rng = random.Random(SEED)
        first = build_dimension(catalog(), rng)
        second = build_dimension(catalog(), rng)
        self.assertEqual(set(first) & set(second), set())

    def test_all_revenue_lands_in_unknown_after_the_nightly_rebuild(self):
        facts, dimension = run_month(random.Random(SEED))
        report = revenue_by_category(facts, dimension)
        self.assertEqual(report, {UNKNOWN_CATEGORY: total_cents(facts)})

    def test_rerunning_a_failed_load_orphans_the_facts_already_loaded(self):
        rng = random.Random(SEED)
        facts = load_facts([Order("erp", "SKU-0001", 1000)], build_dimension(catalog(), rng))
        rerun_dimension = build_dimension(catalog(), rng)
        self.assertEqual(revenue_by_category(facts, rerun_dimension), {UNKNOWN_CATEGORY: 1000})


class FixDeterministicKeys(unittest.TestCase):
    def test_rebuild_gives_every_product_the_same_key(self):
        self.assertEqual(set(build_dimension(catalog())), set(build_dimension(catalog())))

    def test_no_revenue_is_unknown_after_a_month_of_rebuilds(self):
        facts, dimension = run_month(None)
        report = revenue_by_category(facts, dimension)
        self.assertNotIn(UNKNOWN_CATEGORY, report)
        self.assertEqual(sum(report.values()), total_cents(facts))
        self.assertEqual(set(report), set(CATEGORIES))

    def test_key_does_not_depend_on_catalog_order(self):
        products = catalog()
        reversed_dimension = build_dimension(list(reversed(products)))
        self.assertEqual(set(build_dimension(products)), set(reversed_dimension))

    def test_same_sku_from_two_sources_gets_two_keys(self):
        self.assertNotEqual(product_key("erp", "SKU-1"), product_key("shopify", "SKU-1"))

    def test_parts_of_the_natural_key_cannot_run_together(self):
        self.assertNotEqual(natural_key_name("erp", "1|2"), natural_key_name("erp|1", "2"))
        self.assertNotEqual(product_key("erp", "1|2"), product_key("erp|1", "2"))

    def test_stray_whitespace_in_the_sku_does_not_change_the_key(self):
        self.assertEqual(product_key("erp", "SKU-1 "), product_key("erp", "SKU-1"))

    def test_key_is_stable_across_processes(self):
        # uuid5 is SHA-1 based, not Python's per-process salted hash().
        self.assertEqual(product_key("erp", "SKU-0001"), "5d1a690a-c260-552d-8fe0-2c9a604942f6")

    def test_order_for_an_unknown_product_is_reported_as_unknown(self):
        facts = load_facts([Order("erp", "SKU-9999", 700)], build_dimension(catalog()))
        self.assertEqual(revenue_by_category(facts, build_dimension(catalog())), {UNKNOWN_CATEGORY: 700})


if __name__ == "__main__":
    unittest.main()
