import unittest
from typing import Callable

from solution import (FrequencyClassifier, KnownCases, ModelRejected, Payment, find_class_column,
                      load_scorer, naive_fraud_score, should_block)

RISKY_SIGNAL = "new_device_foreign_card"
SAFE_SIGNAL = "known_device"
KNOWN_CASES = KnownCases(clearly_fraud=RISKY_SIGNAL, clearly_legit=SAFE_SIGNAL)


def make_payments(legit_label: str, fraud_label: str) -> list[Payment]:
    """1,000 payments, 50 of them fraud; 40 of the 50 have the risky signal."""
    payments = []
    payments += [Payment(SAFE_SIGNAL, legit_label)] * 940
    payments += [Payment(SAFE_SIGNAL, fraud_label)] * 10
    payments += [Payment(RISKY_SIGNAL, legit_label)] * 10
    payments += [Payment(RISKY_SIGNAL, fraud_label)] * 40
    return payments


def train(payments: list[Payment]) -> FrequencyClassifier:
    model = FrequencyClassifier()
    model.fit(payments)
    return model


def count_blocked(payments: list[Payment], label: str, score: Callable[[str], float]) -> int:
    """How many payments with this label the service would block."""
    blocked = 0
    for payment in payments:
        if payment.label == label and should_block(score(payment.risk_signal)):
            blocked += 1
    return blocked


class ReproduceProblem(unittest.TestCase):
    def test_column_one_is_correct_with_the_old_numeric_labels(self):
        payments = make_payments("0", "1")
        model = train(payments)
        self.assertEqual(count_blocked(payments, "1", lambda s: naive_fraud_score(model, s)), 40)
        self.assertEqual(count_blocked(payments, "0", lambda s: naive_fraud_score(model, s)), 10)

    def test_renamed_labels_block_940_good_payments_and_only_10_frauds(self):
        payments = make_payments("legit", "fraud")
        model = train(payments)
        self.assertEqual(count_blocked(payments, "legit", lambda s: naive_fraud_score(model, s)), 940)
        self.assertEqual(count_blocked(payments, "fraud", lambda s: naive_fraud_score(model, s)), 10)

    def test_renaming_moves_fraud_to_the_first_column(self):
        self.assertEqual(train(make_payments("legit", "fraud")).classes, ["fraud", "legit"])


class FixLookupByName(unittest.TestCase):
    def test_renamed_labels_give_the_same_decisions_as_before(self):
        payments = make_payments("legit", "fraud")
        scorer = load_scorer(train(payments), "fraud", KNOWN_CASES)
        self.assertEqual(count_blocked(payments, "fraud", scorer.score), 40)
        self.assertEqual(count_blocked(payments, "legit", scorer.score), 10)

    def test_old_numeric_model_still_works(self):
        payments = make_payments("0", "1")
        scorer = load_scorer(train(payments), "1", KNOWN_CASES)
        self.assertEqual(count_blocked(payments, "1", scorer.score), 40)

    def test_additional_class_does_not_shift_the_fraud_score(self):
        payments = make_payments("legit", "fraud") + [Payment(SAFE_SIGNAL, "chargeback")] * 20
        model = train(payments)
        self.assertEqual(find_class_column(model, "fraud"), 1)
        self.assertGreater(load_scorer(model, "fraud", KNOWN_CASES).score(RISKY_SIGNAL), 0.7)

    def test_unknown_signal_gets_an_undecided_score(self):
        scorer = load_scorer(train(make_payments("legit", "fraud")), "fraud", KNOWN_CASES)
        self.assertEqual(scorer.score("never_seen"), 0.5)


class FixRejectBadModels(unittest.TestCase):
    def test_missing_class_name_is_rejected(self):
        with self.assertRaisesRegex(ModelRejected, "no class 'fraud'"):
            load_scorer(train(make_payments("0", "1")), "fraud", KNOWN_CASES)

    def test_class_name_with_different_case_is_rejected(self):
        with self.assertRaises(ModelRejected):
            load_scorer(train(make_payments("Legit", "Fraud")), "fraud", KNOWN_CASES)

    def test_training_data_with_swapped_labels_is_rejected(self):
        swapped = make_payments(legit_label="fraud", fraud_label="legit")
        with self.assertRaisesRegex(ModelRejected, "known fraud scores"):
            load_scorer(train(swapped), "fraud", KNOWN_CASES)

    def test_model_trained_without_any_fraud_is_rejected(self):
        with self.assertRaises(ModelRejected):
            load_scorer(train([Payment(SAFE_SIGNAL, "legit")]), "fraud", KNOWN_CASES)


if __name__ == "__main__":
    unittest.main()
