import unittest

from solution import (
    CustomerRecord,
    edit_distance,
    matches_to_review,
    merge_customers,
    naive_merge_customers,
    records_match,
)

POSTCODE = "411001"
CHAIN_OF_NAMES = ["Ana Shah", "Anna Shah", "Hanna Shah", "Hannah Shah"]


def make_records(names: list[str], postcode: str = POSTCODE) -> list[CustomerRecord]:
    """One record per name, numbered from 1."""
    records = []
    for record_id, name in enumerate(names, start=1):
        records.append(CustomerRecord(record_id, name, postcode))
    return records


def names_in(groups: list[list[CustomerRecord]]) -> list[list[str]]:
    """Only the names, sorted inside each group."""
    return [sorted(record.name for record in group) for group in groups]


class ReproduceProblem(unittest.TestCase):
    def test_ana_and_hannah_do_not_match_each_other(self):
        ana, _anna, _hanna, hannah = make_records(CHAIN_OF_NAMES)
        self.assertEqual(edit_distance("ana shah", "hannah shah"), 3)
        self.assertFalse(records_match(ana, hannah))

    def test_chaining_merges_them_into_one_person_anyway(self):
        groups = naive_merge_customers(make_records(CHAIN_OF_NAMES))
        self.assertEqual(names_in(groups), [CHAIN_OF_NAMES])


class FixEveryPairMustMatch(unittest.TestCase):
    def test_chain_is_split_into_groups_that_agree(self):
        groups = merge_customers(make_records(CHAIN_OF_NAMES))
        self.assertEqual(names_in(groups),
                         [["Ana Shah", "Anna Shah"], ["Hanna Shah", "Hannah Shah"]])

    def test_every_pair_inside_every_group_matches(self):
        names = ["Jon Rao", "Jan Rao", "Dan Rao", "Don Rao", "Ian Rao", "Ivan Rao"]
        for group in merge_customers(make_records(names)):
            for first in group:
                for second in group:
                    self.assertTrue(records_match(first, second))

    def test_exact_duplicates_are_joined_before_near_matches(self):
        groups = merge_customers(make_records(["Ana Shah", "Anna Shah", "Hanna Shah", "Anna Shah", "Hanna Shah"]))
        self.assertIn(["Hanna Shah", "Hanna Shah"], names_in(groups))

    def test_real_duplicates_are_still_merged(self):
        groups = merge_customers(make_records(["Ravi Iyer", "RAVI IYER", "Ravi Iyers"]))
        self.assertEqual(len(groups), 1)

    def test_same_name_in_another_postcode_stays_separate(self):
        records = [CustomerRecord(1, "Ana Shah", "411001"), CustomerRecord(2, "Ana Shah", "560001")]
        self.assertEqual(len(merge_customers(records)), 2)

    def test_no_record_is_lost_or_duplicated(self):
        records = make_records(CHAIN_OF_NAMES + ["Zoya Khan"])
        merged_ids = []
        for group in merge_customers(records):
            for record in group:
                merged_ids.append(record.record_id)
        self.assertEqual(sorted(merged_ids), [1, 2, 3, 4, 5])

    def test_no_records_give_no_groups(self):
        self.assertEqual(merge_customers([]), [])


class FixReportsRefusedMatches(unittest.TestCase):
    def test_match_between_two_groups_is_sent_for_review(self):
        records = make_records(CHAIN_OF_NAMES)
        refused = matches_to_review(records, merge_customers(records))
        self.assertEqual([(first.name, second.name) for _, first, second in refused],
                         [("Anna Shah", "Hanna Shah")])

    def test_clean_duplicates_need_no_review(self):
        records = make_records(["Ravi Iyer", "Ravi Iyer"])
        self.assertEqual(matches_to_review(records, merge_customers(records)), [])


if __name__ == "__main__":
    unittest.main()
