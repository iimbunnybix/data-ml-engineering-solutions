import unittest

from solution import (classes_below_recall, macro_f1, micro_f1, naive_release_gate,
                      per_class_scores, release_gate)

# (true class, predicted class) -> number of tickets in the evaluation set.
# 1,000 tickets: general 800, technical 140, billing 60.
ROUTER_CONFUSION = {
    ("general", "general"): 800,
    ("technical", "technical"): 130,
    ("technical", "general"): 10,
    ("billing", "billing"): 6,
    ("billing", "general"): 54,
}


def expand(confusion):
    """Turn a confusion table into parallel lists of true and predicted labels."""
    true_labels, predicted_labels = [], []
    for (truth, prediction), count in confusion.items():
        true_labels.extend([truth] * count)
        predicted_labels.extend([prediction] * count)
    return true_labels, predicted_labels


def scores_by_label(true_labels, predicted_labels):
    return {row.label: row for row in per_class_scores(true_labels, predicted_labels)}


class ReproduceProblem(unittest.TestCase):
    def setUp(self):
        self.true_labels, self.predicted_labels = expand(ROUTER_CONFUSION)

    def test_micro_f1_looks_excellent(self):
        self.assertAlmostEqual(micro_f1(self.true_labels, self.predicted_labels), 0.936)

    def test_micro_f1_equals_accuracy(self):
        correct = sum(t == p for t, p in zip(self.true_labels, self.predicted_labels))
        self.assertAlmostEqual(micro_f1(self.true_labels, self.predicted_labels),
                               correct / len(self.true_labels))

    def test_old_gate_ships_the_broken_router(self):
        self.assertTrue(naive_release_gate(self.true_labels, self.predicted_labels))

    def test_billing_recall_is_only_ten_percent(self):
        billing = scores_by_label(self.true_labels, self.predicted_labels)["billing"]
        self.assertAlmostEqual(billing.recall, 0.10)


class FixPerClassEvaluation(unittest.TestCase):
    def setUp(self):
        self.true_labels, self.predicted_labels = expand(ROUTER_CONFUSION)

    def test_gate_blocks_release_and_names_billing(self):
        self.assertEqual(release_gate(self.true_labels, self.predicted_labels), (False, ["billing"]))

    def test_macro_f1_exposes_the_weak_class(self):
        self.assertAlmostEqual(macro_f1(self.true_labels, self.predicted_labels), 0.7021, places=4)

    def test_per_class_support_matches_the_data(self):
        scores = scores_by_label(self.true_labels, self.predicted_labels)
        self.assertEqual({label: row.support for label, row in scores.items()},
                         {"billing": 60, "general": 800, "technical": 140})

    def test_good_router_passes_the_gate(self):
        confusion = {("general", "general"): 790, ("general", "billing"): 10,
                     ("technical", "technical"): 140, ("billing", "billing"): 55,
                     ("billing", "general"): 5}
        true_labels, predicted_labels = expand(confusion)
        self.assertEqual(release_gate(true_labels, predicted_labels), (True, []))

    def test_never_predicted_class_has_zero_precision_not_a_crash(self):
        true_labels, predicted_labels = expand({("billing", "general"): 5, ("general", "general"): 5})
        billing = scores_by_label(true_labels, predicted_labels)["billing"]
        self.assertEqual((billing.precision, billing.recall, billing.f1), (0.0, 0.0, 0.0))

    def test_class_only_predicted_is_left_out_of_macro_and_gate(self):
        true_labels, predicted_labels = expand({("general", "general"): 9, ("general", "spam"): 1})
        self.assertEqual(classes_below_recall(true_labels, predicted_labels), [])
        self.assertAlmostEqual(macro_f1(true_labels, predicted_labels), 2 * 0.9 / 1.9)

    def test_length_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            per_class_scores(["general"], [])

    def test_empty_evaluation_set_is_rejected(self):
        with self.assertRaises(ValueError):
            micro_f1([], [])


if __name__ == "__main__":
    unittest.main()
