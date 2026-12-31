import unittest

from solution import (ATTRIBUTION_WINDOW_SECONDS, DAY, HOUR, UNATTRIBUTED, Click, Purchase,
                      credit_per_campaign, fixed_attribute, last_click_before, naive_attribute)

EMAIL = "spring-email"
RETARGETING = "retargeting-ads"


def campaign_week():
    """Four purchases; retargeting ads are shown right after people buy."""
    clicks = [
        Click("u1", 0, EMAIL),
        Click("u1", 1 * DAY + 1 * HOUR, RETARGETING),   # an hour after u1's purchase
        Click("u2", 2 * DAY, EMAIL),
        Click("u3", 5 * DAY + HOUR // 2, RETARGETING),   # 30 minutes after u3's purchase
        Click("u4", 0, EMAIL),                           # 10 days before u4's purchase
        Click("other", 5 * DAY, EMAIL),                  # someone else's click
    ]
    purchases = [
        Purchase("u1", 1 * DAY, "order-1"),
        Purchase("u2", 2 * DAY + 2 * HOUR, "order-2"),
        Purchase("u3", 5 * DAY, "order-3"),
        Purchase("u4", 10 * DAY, "order-4"),
    ]
    return purchases, clicks


class ReproduceProblem(unittest.TestCase):
    def test_click_after_the_purchase_steals_the_credit(self):
        purchases, clicks = campaign_week()
        self.assertEqual(naive_attribute(purchases, clicks)["order-1"], RETARGETING)

    def test_purchase_with_no_earlier_click_is_credited_to_a_later_one(self):
        purchases, clicks = campaign_week()
        self.assertEqual(naive_attribute(purchases, clicks)["order-3"], RETARGETING)

    def test_retargeting_gets_half_of_all_credit(self):
        purchases, clicks = campaign_week()
        credit = credit_per_campaign(naive_attribute(purchases, clicks))
        self.assertEqual(credit, {RETARGETING: 2, EMAIL: 2})


class FixBackwardAsOfJoin(unittest.TestCase):
    def setUp(self):
        purchases, clicks = campaign_week()
        self.result = fixed_attribute(purchases, clicks)

    def test_purchase_goes_to_the_click_that_came_before_it(self):
        self.assertEqual(self.result["order-1"], EMAIL)
        self.assertEqual(self.result["order-2"], EMAIL)

    def test_purchase_with_only_later_clicks_is_unattributed(self):
        self.assertEqual(self.result["order-3"], UNATTRIBUTED)

    def test_click_outside_the_window_does_not_count(self):
        self.assertEqual(self.result["order-4"], UNATTRIBUTED)

    def test_retargeting_gets_no_credit(self):
        self.assertEqual(credit_per_campaign(self.result), {EMAIL: 2, UNATTRIBUTED: 2})

    def test_other_users_clicks_are_never_used(self):
        purchases = [Purchase("lonely", 5 * DAY, "order-9")]
        clicks = [Click("other", 5 * DAY, EMAIL)]
        self.assertEqual(fixed_attribute(purchases, clicks)["order-9"], UNATTRIBUTED)


class FixBoundaries(unittest.TestCase):
    def test_click_at_the_exact_purchase_time_counts(self):
        purchases = [Purchase("u", 100, "o")]
        self.assertEqual(fixed_attribute(purchases, [Click("u", 100, EMAIL)])["o"], EMAIL)

    def test_click_exactly_one_window_before_counts(self):
        purchases = [Purchase("u", ATTRIBUTION_WINDOW_SECONDS, "o")]
        self.assertEqual(fixed_attribute(purchases, [Click("u", 0, EMAIL)])["o"], EMAIL)

    def test_click_one_second_older_than_the_window_does_not(self):
        purchases = [Purchase("u", ATTRIBUTION_WINDOW_SECONDS + 1, "o")]
        self.assertEqual(fixed_attribute(purchases, [Click("u", 0, EMAIL)])["o"], UNATTRIBUTED)

    def test_latest_of_several_earlier_clicks_wins(self):
        clicks = [Click("u", 0, "first"), Click("u", 50, "second"), Click("u", 200, "later")]
        self.assertEqual(last_click_before(clicks, 100).campaign, "second")


if __name__ == "__main__":
    unittest.main()
