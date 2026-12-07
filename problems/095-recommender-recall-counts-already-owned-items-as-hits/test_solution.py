import random
import unittest

from solution import (CooccurrenceRecommender, PopularityRecommender, Purchase,
                      history_by_user, honest_offline_recall, naive_offline_recall,
                      owned_share, recall_at_k, split_by_time)

CATEGORIES = 10
ITEMS_PER_CATEGORY = 100
USERS = 600
PURCHASES_PER_USER = 10
DAYS = 90
CUTOFF_DAY = 60                 # days 0-59 train, days 60-89 test
FAVOURITE_CATEGORY_SHARE = 0.8  # most purchases come from one category
SEED = 7


def item_name(category: int, rank: int) -> str:
    return f"c{category}-item{rank:02d}"


def pick_item(rng: random.Random, category: int) -> str:
    """Lower-ranked items in a category are bought more often (Zipf-like)."""
    weights = [1.0 / (rank + 1) for rank in range(ITEMS_PER_CATEGORY)]
    rank = rng.choices(range(ITEMS_PER_CATEGORY), weights=weights)[0]
    return item_name(category, rank)


def make_purchases(seed: int = SEED) -> list[Purchase]:
    """Durable goods: each user buys distinct items, never the same one twice."""
    rng = random.Random(seed)
    purchases = []
    for user_number in range(USERS):
        user_id = f"user{user_number:03d}"
        favourite = rng.randrange(CATEGORIES)
        bought: set[str] = set()
        while len(bought) < PURCHASES_PER_USER:
            category = favourite
            if rng.random() > FAVOURITE_CATEGORY_SHARE:
                category = rng.randrange(CATEGORIES)
            item_id = pick_item(rng, category)
            if item_id not in bought:
                bought.add(item_id)
                purchases.append(Purchase(user_id, item_id, rng.randrange(DAYS)))
    return purchases


def production_recall(model: CooccurrenceRecommender, train_history, test_history,
                      use_fix: bool) -> float:
    """What users would actually buy from the carousel in the test period."""
    total = 0.0
    users = 0
    for user_id, bought_later in test_history.items():
        owned = train_history.get(user_id, set())
        if use_fix:
            shown = model.recommend(owned)
        else:
            shown = model.naive_recommend(owned)
        total += recall_at_k(shown, bought_later - owned)
        users += 1
    return total / users


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        purchases = make_purchases()
        train, test = split_by_time(purchases, CUTOFF_DAY)
        cls.full_history = history_by_user(purchases)
        cls.train_history = history_by_user(train)
        cls.test_history = history_by_user(test)
        cls.model = CooccurrenceRecommender(cls.train_history)
        cls.popularity = PopularityRecommender(cls.train_history)


class ReproduceProblem(Fixture):
    def test_naive_offline_recall_looks_great(self):
        recall = naive_offline_recall(self.model, self.train_history, self.full_history)
        self.assertGreater(recall, 0.6)

    def test_shipped_model_fills_most_slots_with_owned_items(self):
        share = owned_share(self.model, self.train_history, use_fix=False)
        self.assertGreater(share, 0.5)

    def test_shipped_model_finds_far_fewer_new_purchases_than_offline_claimed(self):
        offline = naive_offline_recall(self.model, self.train_history, self.full_history)
        shipped = production_recall(self.model, self.train_history, self.test_history,
                                    use_fix=False)
        self.assertLess(shipped, offline / 2)


class FixHonestEvaluation(Fixture):
    def test_fixed_model_never_shows_owned_items(self):
        self.assertEqual(owned_share(self.model, self.train_history, use_fix=True), 0.0)

    def test_honest_recall_is_far_below_naive_recall(self):
        naive = naive_offline_recall(self.model, self.train_history, self.full_history)
        honest = honest_offline_recall(self.model, self.train_history, self.test_history)
        self.assertLess(honest, naive * 0.6)

    def test_honest_recall_predicts_what_the_fixed_model_does_in_production(self):
        honest = honest_offline_recall(self.model, self.train_history, self.test_history)
        shipped = production_recall(self.model, self.train_history, self.test_history,
                                    use_fix=True)
        self.assertAlmostEqual(honest, shipped, delta=0.02)

    def test_excluding_owned_items_finds_more_new_purchases(self):
        before = production_recall(self.model, self.train_history, self.test_history,
                                   use_fix=False)
        after = production_recall(self.model, self.train_history, self.test_history,
                                  use_fix=True)
        self.assertGreater(after, before * 1.2)

    def test_model_beats_the_popularity_baseline_on_the_honest_metric(self):
        model_recall = honest_offline_recall(self.model, self.train_history, self.test_history)
        baseline = honest_offline_recall(self.popularity, self.train_history, self.test_history)
        self.assertGreater(model_recall, baseline * 1.5)


class FixEdgeCases(unittest.TestCase):
    def setUp(self):
        self.train_history = {"ann": {"tent", "stove"}, "bob": {"tent", "lamp"}}
        self.model = CooccurrenceRecommender(self.train_history)

    def test_naive_recommendations_start_with_owned_items(self):
        self.assertEqual(set(self.model.naive_recommend({"tent", "stove"}, k=2)),
                         {"tent", "stove"})

    def test_fixed_recommendations_skip_owned_items(self):
        self.assertEqual(self.model.recommend({"tent", "stove"}, k=2), ["lamp"])

    def test_cold_start_user_gets_most_popular_items(self):
        self.assertEqual(self.model.recommend(set(), k=1), ["tent"])

    def test_repurchase_of_owned_item_does_not_count_as_a_hit(self):
        test_history = {"ann": {"tent"}, "bob": {"stove"}}
        # ann only re-bought what she owned, so only bob is evaluated.
        recall = honest_offline_recall(self.model, self.train_history, test_history)
        self.assertEqual(recall, 1.0)

    def test_test_period_with_nothing_new_is_rejected(self):
        with self.assertRaises(ValueError):
            honest_offline_recall(self.model, self.train_history, {"ann": {"tent"}})

    def test_time_split_puts_cutoff_day_in_test(self):
        purchases = [Purchase("ann", "tent", 59), Purchase("ann", "lamp", 60)]
        train, test = split_by_time(purchases, cutoff_day=60)
        self.assertEqual([purchase.item_id for purchase in train], ["tent"])
        self.assertEqual([purchase.item_id for purchase in test], ["lamp"])


if __name__ == "__main__":
    unittest.main()
