import random
import unittest

from solution import (MIN_HISTORY_DAYS, BiasCorrectedEmaDetector, NaiveEmaDetector,
                      new_store_history, opening_wave, run_detector)

SEED = 108
STEADY_REVENUE = 1_000.0


def spike_days(detector, revenues: list[float]) -> list[int]:
    """Days on which the detector raised an alert."""
    alerts = []
    for day, revenue in enumerate(revenues):
        if detector.observe(revenue):
            alerts.append(day)
    return alerts


class ReproduceProblem(unittest.TestCase):
    def test_perfectly_steady_new_store_alerts_for_its_first_11_days(self):
        alerts = spike_days(NaiveEmaDetector(), [STEADY_REVENUE] * 30)
        self.assertEqual(alerts, list(range(11)))

    def test_opening_wave_produces_222_false_alerts(self):
        summary = run_detector(NaiveEmaDetector, opening_wave(SEED))
        self.assertEqual(summary.false_alerts, 222)
        self.assertEqual(summary.last_false_alert_day, 12)

    def test_zero_started_baseline_is_far_below_real_sales_after_five_days(self):
        detector = NaiveEmaDetector()
        spike_days(detector, [STEADY_REVENUE] * 5)
        self.assertAlmostEqual(detector.baseline, 409.51)


class FixBiasCorrection(unittest.TestCase):
    def test_steady_new_store_never_alerts(self):
        self.assertEqual(spike_days(BiasCorrectedEmaDetector(), [STEADY_REVENUE] * 30), [])

    def test_baseline_equals_real_sales_from_the_first_day(self):
        detector = BiasCorrectedEmaDetector()
        detector.observe(STEADY_REVENUE)
        self.assertAlmostEqual(detector.baseline(), STEADY_REVENUE)

    def test_opening_wave_has_no_false_alerts_and_keeps_the_real_spike(self):
        summary = run_detector(BiasCorrectedEmaDetector, opening_wave(SEED))
        self.assertEqual(summary.false_alerts, 0)
        self.assertEqual(summary.real_spikes_caught, 1)

    def test_spike_during_warm_up_is_not_judged(self):
        revenues = [STEADY_REVENUE, STEADY_REVENUE, 5 * STEADY_REVENUE]
        self.assertEqual(spike_days(BiasCorrectedEmaDetector(), revenues), [])

    def test_spike_right_after_warm_up_is_caught(self):
        revenues = [STEADY_REVENUE] * MIN_HISTORY_DAYS + [2 * STEADY_REVENUE]
        self.assertEqual(spike_days(BiasCorrectedEmaDetector(), revenues), [MIN_HISTORY_DAYS])

    def test_baseline_is_none_before_any_data(self):
        self.assertIsNone(BiasCorrectedEmaDetector().baseline())

    def test_noisy_store_without_anomalies_stays_quiet(self):
        store = new_store_history(random.Random(1), 90, 8_000, real_spike_day=None)
        self.assertEqual(spike_days(BiasCorrectedEmaDetector(), store.revenues), [])

    def test_invalid_smoothing_is_rejected(self):
        with self.assertRaises(ValueError):
            BiasCorrectedEmaDetector(smoothing=0)


if __name__ == "__main__":
    unittest.main()
