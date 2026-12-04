import unittest

from solution import (ColumnSpec, DataPrepError, MISSING_FLAG_SUFFIX, churn_rate,
                      naive_dropna, prepare_training_rows, segment_shares,
                      simulate_customers)

CUSTOMER_COUNT = 10_000
SEED = 21

CHURN_SPEC = ColumnSpec(
    required=("signup_flow", "tenure_months", "monthly_spend", "churned"),
    # company_size is only filled by the business signup flow.
    optional_defaults={"company_size": 0},
)


def incident_customers() -> list[dict]:
    """The customer table on the day of the incident."""
    return simulate_customers(CUSTOMER_COUNT, SEED)


def labelled(rows: list[dict]) -> list[dict]:
    """Rows whose churn label is known: the population the model should learn."""
    return [row for row in rows if row["churned"] is not None]


def customer(**overrides) -> dict:
    """One complete consumer row, with chosen fields changed."""
    row = {"customer_id": 1, "signup_flow": "consumer_web", "tenure_months": 12,
           "monthly_spend": 20.0, "company_size": None, "referral_code": None,
           "churned": False}
    row.update(overrides)
    return row


class ReproduceProblem(unittest.TestCase):
    def setUp(self):
        self.kept = naive_dropna(incident_customers())

    def test_dropna_keeps_only_four_percent_of_customers(self):
        self.assertEqual(len(self.kept), 431)

    def test_dropna_keeps_only_business_customers(self):
        self.assertEqual(segment_shares(self.kept), {"business": 1.0})

    def test_dropna_training_churn_rate_is_a_third_of_the_real_one(self):
        self.assertAlmostEqual(churn_rate(self.kept), 0.067, places=3)
        self.assertAlmostEqual(churn_rate(labelled(incident_customers())), 0.217, places=3)


class FixRequiredColumnsOnly(unittest.TestCase):
    def setUp(self):
        self.customers = incident_customers()
        self.report = prepare_training_rows(self.customers, CHURN_SPEC)

    def test_only_rows_without_a_label_are_dropped(self):
        self.assertEqual(self.report.dropped_count, 96)
        self.assertEqual(self.report.missing_by_column["churned"], 96)
        self.assertEqual(self.report.missing_by_column["tenure_months"], 0)

    def test_training_set_matches_the_real_segment_mix(self):
        self.assertEqual(segment_shares(self.report.rows),
                         segment_shares(labelled(self.customers)))

    def test_training_churn_rate_matches_the_real_one(self):
        self.assertEqual(churn_rate(self.report.rows), churn_rate(labelled(self.customers)))

    def test_unused_columns_do_not_cause_drops_and_are_left_out(self):
        self.assertNotIn("referral_code", self.report.rows[0])
        self.assertNotIn("customer_id", self.report.rows[0])


class FixOptionalColumnFill(unittest.TestCase):
    def test_missing_optional_value_is_filled_and_flagged(self):
        report = prepare_training_rows([customer()], CHURN_SPEC)
        row = report.rows[0]
        self.assertEqual(row["company_size"], 0)
        self.assertTrue(row["company_size" + MISSING_FLAG_SUFFIX])

    def test_present_optional_value_is_kept_and_not_flagged(self):
        report = prepare_training_rows([customer(signup_flow="business", company_size=40)],
                                       CHURN_SPEC)
        row = report.rows[0]
        self.assertEqual(row["company_size"], 40)
        self.assertFalse(row["company_size" + MISSING_FLAG_SUFFIX])

    def test_zero_is_a_value_not_a_missing_field(self):
        report = prepare_training_rows([customer(monthly_spend=0.0, churned=False)], CHURN_SPEC)
        self.assertEqual(report.dropped_count, 0)


class FixDropGuard(unittest.TestCase):
    def test_too_many_dropped_rows_fail_the_prep(self):
        rows = [customer(churned=None)] * 10 + [customer()] * 90
        with self.assertRaises(DataPrepError) as caught:
            prepare_training_rows(rows, CHURN_SPEC)
        self.assertIn("churned", str(caught.exception))

    def test_drops_at_the_threshold_are_allowed(self):
        rows = [customer(tenure_months=None)] * 5 + [customer()] * 95
        report = prepare_training_rows(rows, CHURN_SPEC)
        self.assertEqual(report.drop_share(), 0.05)
        self.assertEqual(report.missing_by_column["tenure_months"], 5)

    def test_row_missing_two_required_columns_counts_once_as_dropped(self):
        rows = [customer(tenure_months=None, churned=None)] + [customer()] * 99
        report = prepare_training_rows(rows, CHURN_SPEC)
        self.assertEqual(report.dropped_count, 1)
        self.assertEqual(report.missing_by_column["tenure_months"], 1)
        self.assertEqual(report.missing_by_column["churned"], 1)

    def test_empty_input_gives_an_empty_report(self):
        report = prepare_training_rows([], CHURN_SPEC)
        self.assertEqual((report.rows, report.drop_share()), ([], 0.0))


if __name__ == "__main__":
    unittest.main()
