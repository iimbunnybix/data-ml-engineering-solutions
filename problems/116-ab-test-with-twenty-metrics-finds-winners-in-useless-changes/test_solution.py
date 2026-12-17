import random
import unittest

from solution import MetricResult, decide, holm_significant, naive_should_ship, simulate_results

MAIN_METRIC = "orders"
METRIC_COUNT = 20
EXPERIMENTS = 2_000
SEED = 116
STANDARD_ERROR = 1.0


def no_effect_at_all() -> dict[str, float]:
    """20 metrics that the change does not influence."""
    true_lifts = {MAIN_METRIC: 0.0}
    for number in range(1, METRIC_COUNT):
        true_lifts[f"metric-{number}"] = 0.0
    return true_lifts


def many_useless_experiments() -> list[list[MetricResult]]:
    rng = random.Random(SEED)
    return [simulate_results(no_effect_at_all(), STANDARD_ERROR, rng) for _ in range(EXPERIMENTS)]


def result(name: str, z_score: float) -> MetricResult:
    """A metric whose lift is `z_score` times its uncertainty."""
    return MetricResult(name, lift=z_score, standard_error=1.0)


class ReproduceProblem(unittest.TestCase):
    def test_many_useless_changes_are_shipped(self):
        shipped = 0
        for results in many_useless_experiments():
            if naive_should_ship(results):
                shipped += 1
        self.assertEqual(shipped, 798)


class FixManyMetrics(unittest.TestCase):
    def test_few_useless_changes_are_shipped(self):
        shipped = 0
        for results in many_useless_experiments():
            if decide(results, MAIN_METRIC).ship:
                shipped += 1
        self.assertEqual(shipped, 52)

    def test_other_metrics_rarely_raise_a_false_alarm(self):
        false_alarms = 0
        for results in many_useless_experiments():
            if decide(results, MAIN_METRIC).other_changes:
                false_alarms += 1
        self.assertEqual(false_alarms, 103)


class FixDecision(unittest.TestCase):
    def test_real_gain_in_the_main_metric_is_shipped(self):
        self.assertTrue(decide([result(MAIN_METRIC, 3.0), result("clicks", 0.1)], MAIN_METRIC).ship)

    def test_significant_loss_in_the_main_metric_is_not_shipped(self):
        self.assertFalse(decide([result(MAIN_METRIC, -3.0)], MAIN_METRIC).ship)

    def test_lucky_side_metric_does_not_ship_the_change(self):
        self.assertFalse(decide([result(MAIN_METRIC, 0.1), result("clicks", 5.0)], MAIN_METRIC).ship)

    def test_strong_harm_to_another_metric_is_reported(self):
        results = [result(MAIN_METRIC, 3.0), result("refunds", 5.0), result("clicks", 0.2)]
        self.assertEqual(decide(results, MAIN_METRIC).other_changes, ["refunds"])

    def test_missing_main_metric_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "'orders' was not measured"):
            decide([result("clicks", 1.0)], MAIN_METRIC)


class FixHolmCorrection(unittest.TestCase):
    def test_one_metric_needs_no_correction(self):
        self.assertEqual(holm_significant([result("clicks", 2.0)]), ["clicks"])

    def test_same_result_is_not_enough_among_twenty_metrics(self):
        results = [result("clicks", 2.0)]
        for number in range(19):
            results.append(result(f"other-{number}", 0.0))
        self.assertEqual(holm_significant(results), [])

    def test_second_metric_is_compared_with_a_milder_limit(self):
        # p = 0.0455 would fail against 0.05 / 2, but only one metric is left by then.
        self.assertEqual(holm_significant([result("second", 2.0), result("first", 4.0)]), ["first", "second"])

    def test_no_metrics_give_no_changes(self):
        self.assertEqual(holm_significant([]), [])


if __name__ == "__main__":
    unittest.main()
