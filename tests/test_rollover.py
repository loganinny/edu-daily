import datetime as dt
import unittest

from scripts.edition import scheduled_region, target_day


class ScheduleTests(unittest.TestCase):
    def test_evening_job_delayed_until_after_midnight(self):
        now = dt.datetime.fromisoformat("2026-12-27T05:01:19+00:00")
        target = target_day(now)
        old = {"publication_day": "2026-12-25", "regional_updates": {"美国": {"met": True}}}
        self.assertEqual(scheduled_region("中国", old, target, True), "all")
        self.assertEqual(scheduled_region("中国", old, target, False), "中国")

    def test_underfilled_region_retries_with_the_other_region(self):
        target = dt.date(2026, 12, 26)
        old = {"publication_day": str(target), "regional_updates": {"美国": {"met": True}}}
        self.assertEqual(scheduled_region("中国", old, target, True), "中国")
        self.assertEqual(scheduled_region("美国", old, target, True), "all")
        old["regional_updates"]["美国"]["met"] = False
        self.assertEqual(scheduled_region("中国", old, target, True), "all")
