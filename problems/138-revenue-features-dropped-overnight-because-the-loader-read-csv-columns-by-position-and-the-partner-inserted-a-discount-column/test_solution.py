import unittest

from solution import SchemaError, load_by_name, naive_load

OLD_FEED = (
    "order_id,sku,quantity,amount\n"
    "A1,TEA-250,2,499.00\n"
    "A2,KETTLE-1,1,1899.00\n"
)
# The partner inserted "discount" before "amount" (the same two orders).
NEW_FEED = (
    "order_id,sku,quantity,discount,amount\n"
    "A1,TEA-250,2,50.00,499.00\n"
    "A2,KETTLE-1,1,0.00,1899.00\n"
)


def total_revenue(orders) -> float:
    return sum(order.amount for order in orders)


class ReproduceProblem(unittest.TestCase):
    def test_naive_loader_reads_discount_as_amount_without_any_error(self):
        orders = naive_load(NEW_FEED)
        self.assertEqual([order.amount for order in orders], [50.0, 0.0])

    def test_naive_revenue_collapses_after_the_column_is_inserted(self):
        self.assertEqual(total_revenue(naive_load(OLD_FEED)), 2398.0)
        self.assertEqual(total_revenue(naive_load(NEW_FEED)), 50.0)


class FixLoadByName(unittest.TestCase):
    def test_inserted_column_does_not_change_the_amounts(self):
        result = load_by_name(NEW_FEED)
        self.assertEqual(total_revenue(result.orders), 2398.0)

    def test_new_column_is_reported_as_extra(self):
        self.assertEqual(load_by_name(NEW_FEED).extra_columns, ["discount"])

    def test_reordered_columns_still_load_correctly(self):
        feed = "amount,quantity,sku,order_id\n499.00,2,TEA-250,A1\n"
        order = load_by_name(feed).orders[0]
        self.assertEqual((order.order_id, order.quantity, order.amount), ("A1", 2, 499.0))

    def test_header_case_and_spaces_are_ignored(self):
        feed = " Order_ID ,SKU,Quantity, Amount\nA1,TEA-250,2,499.00\n"
        self.assertEqual(load_by_name(feed).orders[0].amount, 499.0)


class FixFailLoudly(unittest.TestCase):
    def test_renamed_required_column_is_rejected(self):
        feed = "order_id,sku,quantity,gross_amount\nA1,TEA-250,2,499.00\n"
        with self.assertRaisesRegex(SchemaError, "amount"):
            load_by_name(feed)

    def test_duplicate_column_name_is_rejected(self):
        feed = "order_id,sku,quantity,amount,amount\nA1,TEA-250,2,50.00,499.00\n"
        with self.assertRaisesRegex(SchemaError, "duplicate"):
            load_by_name(feed)

    def test_row_with_wrong_number_of_fields_is_rejected_with_line_number(self):
        feed = "order_id,sku,quantity,amount\nA1,TEA-250,2,499.00,extra\n"
        with self.assertRaisesRegex(SchemaError, "line 2"):
            load_by_name(feed)

    def test_empty_feed_is_rejected(self):
        with self.assertRaisesRegex(SchemaError, "empty"):
            load_by_name("")


if __name__ == "__main__":
    unittest.main()
