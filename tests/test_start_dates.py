import unittest

from scripts.start_dates import first_visit_date, start_issue


class FirstVisitDateTests(unittest.TestCase):
    def test_weekly_start_is_the_first_matching_weekday_from_the_reference(self):
        # 2026-01-05 is a Monday
        self.assertEqual(first_visit_date("2026-01-05", "Wednesday", "FREQ=WEEKLY;INTERVAL=3"), "2026-01-07")
        self.assertEqual(first_visit_date("2026-01-05", "Monday", "FREQ=WEEKLY;INTERVAL=3"), "2026-01-05")

    def test_week_n_route_starts_n_minus_one_weeks_after_the_reference(self):
        freq = "FREQ=WEEKLY;INTERVAL=2"
        self.assertEqual(first_visit_date("2026-01-05", "Tuesday", freq, "Van - Week 1 - Tuesday"), "2026-01-06")
        self.assertEqual(first_visit_date("2026-01-05", "Tuesday", freq, "Van - Week 2 - Tuesday"), "2026-01-13")

    def test_week_label_beyond_the_interval_or_weekly_stops_are_not_offset(self):
        self.assertEqual(first_visit_date("2026-01-05", "Monday", "FREQ=WEEKLY;INTERVAL=1", "Week 2 Monday"), "2026-01-05")
        self.assertEqual(first_visit_date("2026-01-05", "Monday", "FREQ=WEEKLY;INTERVAL=2", "Week 3 Monday"), "2026-01-05")

    def test_monthly_start_is_the_first_nth_weekday_on_or_after_the_reference(self):
        self.assertEqual(first_visit_date("2026-01-01", "Thursday", "FREQ=MONTHLY;BYDAY=3TH"), "2026-01-15")
        self.assertEqual(first_visit_date("2026-01-20", "Thursday", "FREQ=MONTHLY;BYDAY=3TH"), "2026-02-19")

    def test_unknown_day_or_rule_is_rejected(self):
        with self.assertRaises(ValueError):
            first_visit_date("2026-01-05", "Mon", "FREQ=WEEKLY;INTERVAL=2")
        with self.assertRaises(ValueError):
            first_visit_date("2026-01-05", "Monday", "FREQ=DAILY")

    def test_start_issue_flags_a_start_on_the_wrong_weekday(self):
        row = {"start": "2026-01-05", "day": "Friday", "frequency": "FREQ=WEEKLY;INTERVAL=1"}
        self.assertIn("Monday", start_issue(row))
        row["start"] = "2026-01-09"
        self.assertEqual(start_issue(row), "")


if __name__ == "__main__":
    unittest.main()
