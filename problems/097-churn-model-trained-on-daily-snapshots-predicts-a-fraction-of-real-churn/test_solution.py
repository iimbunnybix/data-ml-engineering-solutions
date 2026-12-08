import unittest

from solution import (Customer, actual_churn_rate_by_plan, check_one_row_per_customer,
                      fit_churn_rate_by_plan, naive_training_rows,
                      per_customer_training_rows, predicted_churners)

MONTHLY_CUSTOMERS = 400
MONTHLY_CHURNERS = 160
ANNUAL_CUSTOMERS = 600
ANNUAL_CHURNERS = 60


def build_plan(plan: str, first_id: int, size: int, churners: int,
               churn_step: int, churn_spread: int) -> list[Customer]:
    """Customers on one plan; the first ``churners`` leave on spread-out days."""
    customers = []
    for index in range(size):
        churn_day = None
        if index < churners:
            churn_day = 1 + (index * churn_step) % churn_spread
        customers.append(Customer(first_id + index, plan, churn_day))
    return customers


def build_customers() -> list[Customer]:
    """1,000 customers: monthly plans churn early and often, annual rarely."""
    monthly = build_plan("monthly", 0, MONTHLY_CUSTOMERS, MONTHLY_CHURNERS, 7, 120)
    annual = build_plan("annual", 10_000, ANNUAL_CUSTOMERS, ANNUAL_CHURNERS, 11, 300)
    return monthly + annual


class ReproduceProblem(unittest.TestCase):
    def test_snapshot_rows_repeat_loyal_customers_365_times(self):
        rows = naive_training_rows([Customer(1, "annual", None)])
        self.assertEqual(len(rows), 365)

    def test_snapshot_model_predicts_a_fraction_of_real_churn(self):
        customers = build_customers()
        model = fit_churn_rate_by_plan(naive_training_rows(customers))
        actual = MONTHLY_CHURNERS + ANNUAL_CHURNERS
        self.assertLess(predicted_churners(model, customers), actual / 3)

    def test_snapshot_rows_fail_the_one_row_per_customer_guard(self):
        rows = naive_training_rows(build_customers())
        with self.assertRaises(ValueError):
            check_one_row_per_customer(rows)


class FixOneRowPerCustomer(unittest.TestCase):
    def test_each_customer_contributes_exactly_one_row(self):
        rows = per_customer_training_rows(build_customers())
        self.assertEqual(len(rows), MONTHLY_CUSTOMERS + ANNUAL_CUSTOMERS)
        check_one_row_per_customer(rows)

    def test_model_rates_match_real_churn_per_plan(self):
        customers = build_customers()
        model = fit_churn_rate_by_plan(per_customer_training_rows(customers))
        self.assertAlmostEqual(model["monthly"], 0.40)
        self.assertAlmostEqual(model["annual"], 0.10)
        self.assertEqual(model, actual_churn_rate_by_plan(customers))

    def test_predicted_churners_equal_actual_churners(self):
        customers = build_customers()
        model = fit_churn_rate_by_plan(per_customer_training_rows(customers))
        self.assertAlmostEqual(predicted_churners(model, customers), 220)

    def test_churn_after_the_horizon_counts_as_retained(self):
        late_leaver = Customer(7, "monthly", 200)
        rows = per_customer_training_rows([late_leaver], horizon_days=90)
        self.assertFalse(rows[0].churned)

    def test_churn_on_the_last_horizon_day_counts_as_churned(self):
        leaver = Customer(8, "monthly", 89)
        rows = per_customer_training_rows([leaver], horizon_days=90)
        self.assertTrue(rows[0].churned)

    def test_empty_customer_list_gives_empty_model(self):
        self.assertEqual(fit_churn_rate_by_plan(per_customer_training_rows([])), {})


if __name__ == "__main__":
    unittest.main()
