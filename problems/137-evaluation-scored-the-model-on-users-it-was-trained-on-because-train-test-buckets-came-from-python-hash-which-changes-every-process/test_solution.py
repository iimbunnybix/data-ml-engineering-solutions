import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from solution import is_holdout, leaked_share, split_users, stable_bucket

HERE = Path(__file__).resolve().parent
# SHA-256 based, so this value is the same on every machine and Python version.
PINNED_BUCKET = 843
USER_IDS = [f"user-{number:05d}" for number in range(10_000)]


def holdout_in_new_process(function_name: str, hash_seed: str) -> set[str]:
    """Run a split in a fresh interpreter, like a separate nightly job would."""
    code = (
        "import json, sys, solution\n"
        f"ids = [f'user-{{n:05d}}' for n in range({len(USER_IDS)})]\n"
        f"print(json.dumps([i for i in ids if solution.{function_name}(i)]))\n"
    )
    env = dict(os.environ, PYTHONHASHSEED=hash_seed)
    output = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env,
                            capture_output=True, text=True, check=True).stdout
    return set(json.loads(output))


class ReproduceProblem(unittest.TestCase):
    def test_training_and_evaluation_processes_disagree_on_the_holdout(self):
        training_job_holdout = holdout_in_new_process("naive_is_holdout", "1")
        evaluation_job_holdout = holdout_in_new_process("naive_is_holdout", "2")
        training_job_train = [u for u in USER_IDS if u not in training_job_holdout]
        share = leaked_share(sorted(evaluation_job_holdout), training_job_train)
        # Roughly 80%: the evaluation "holdout" is mostly training users.
        self.assertGreater(share, 0.7)


class FixStableSplit(unittest.TestCase):
    def test_every_process_draws_the_same_holdout(self):
        first = holdout_in_new_process("is_holdout", "1")
        second = holdout_in_new_process("is_holdout", "2")
        self.assertEqual(first, second)

    def test_no_holdout_user_is_in_the_training_set(self):
        train, holdout = split_users(USER_IDS)
        self.assertEqual(leaked_share(holdout, train), 0.0)

    def test_holdout_is_about_twenty_percent(self):
        _, holdout = split_users(USER_IDS)
        self.assertAlmostEqual(len(holdout) / len(USER_IDS), 0.20, delta=0.02)

    def test_bucket_is_a_known_fixed_value(self):
        # Pinning one value catches an accidental change of hash or salt format.
        self.assertEqual(stable_bucket("user-00042"), stable_bucket("user-00042", "churn-model-v1"))
        self.assertEqual(stable_bucket("user-00042"), PINNED_BUCKET)

    def test_different_salt_gives_an_independent_split(self):
        _, holdout_a = split_users(USER_IDS, salt="churn-model-v1")
        _, holdout_b = split_users(USER_IDS, salt="upsell-model-v1")
        overlap = len(set(holdout_a) & set(holdout_b)) / len(holdout_a)
        # Independent 20% samples overlap by about 20%, not 100%.
        self.assertAlmostEqual(overlap, 0.20, delta=0.03)

    def test_empty_holdout_has_no_leak(self):
        self.assertEqual(leaked_share([], ["user-1"]), 0.0)


if __name__ == "__main__":
    unittest.main()
