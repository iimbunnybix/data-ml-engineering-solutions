import json
import unittest

from solution import (JoinMatchRateTooLow, enrich, load_customers, load_customers_naively,
                      load_orders, naive_enrich, parse_customer_id, segment_counts)

SEGMENTS = ("retail", "business", "vip")
CUSTOMERS = 100
ORDERS = 1_000


def customer_csv(customer_count: int = CUSTOMERS) -> str:
    lines = ["customer_id,segment"]
    for customer_id in range(1, customer_count + 1):
        lines.append(f"{customer_id},{SEGMENTS[customer_id % len(SEGMENTS)]}")
    return "\n".join(lines) + "\n"


def order_json_lines(order_count: int = ORDERS, customer_count: int = CUSTOMERS) -> str:
    lines = []
    for order_id in range(1, order_count + 1):
        customer_id = (order_id % customer_count) + 1
        lines.append(json.dumps({"order_id": order_id, "customer_id": customer_id}))
    return "\n".join(lines)


class ReproduceProblem(unittest.TestCase):
    def test_every_order_falls_into_the_unknown_segment(self):
        enriched = naive_enrich(load_orders(order_json_lines()), load_customers_naively(customer_csv()))
        self.assertEqual(segment_counts(enriched), {"unknown": 1_000})

    def test_the_keys_look_identical_but_have_different_types(self):
        naive_keys = load_customers_naively(customer_csv())
        self.assertIn("42", naive_keys)
        self.assertNotIn(42, naive_keys)


class FixTypedKeysAndMatchRate(unittest.TestCase):
    def test_every_order_gets_its_real_segment(self):
        enriched = enrich(load_orders(order_json_lines()), load_customers(customer_csv()))
        counts = segment_counts(enriched)
        self.assertNotIn("unknown", counts)
        self.assertEqual(sum(counts.values()), ORDERS)

    def test_padded_string_ids_parse_to_the_same_key(self):
        self.assertEqual(parse_customer_id(" 42 "), 42)
        self.assertEqual(parse_customer_id(42), 42)

    def test_float_and_boolean_ids_are_rejected(self):
        for bad_value in ("42.0", 42.0, True, "", "abc"):
            with self.subTest(bad_value=bad_value):
                with self.assertRaises(ValueError):
                    parse_customer_id(bad_value)

    def test_a_broken_join_stops_the_batch(self):
        orders = load_orders(order_json_lines())
        other_customers = {customer_id + 10_000: "retail" for customer_id in range(CUSTOMERS)}
        with self.assertRaises(JoinMatchRateTooLow):
            enrich(orders, other_customers)

    def test_a_few_new_customers_are_still_allowed_as_unknown(self):
        orders = load_orders(order_json_lines(order_count=1_000, customer_count=100))
        orders.append({"order_id": 1_001, "customer_id": 999})
        counts = segment_counts(enrich(orders, load_customers(customer_csv())))
        self.assertEqual(counts["unknown"], 1)

    def test_empty_batch_is_accepted(self):
        self.assertEqual(enrich([], load_customers(customer_csv())), [])


if __name__ == "__main__":
    unittest.main()
