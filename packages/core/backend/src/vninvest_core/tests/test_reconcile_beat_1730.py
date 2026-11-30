"""Q-4 — daily invariant reconciliation must run at 17:30 ICT, after the
17:05 DailyPrice writer (REQ-BE-M09 regression guard).

`celery.schedules.crontab` normalises its arguments into sets, so the real
values are ``schedule.hour == {17}`` / ``schedule.minute == {30}``; the
``_orig_*`` attributes keep the textual form. Both are asserted below — an
empty/`assertIsNotNone` check would pass on the old 15:15 configuration.
"""

from celery.schedules import crontab
from django.conf import settings
from django.test import SimpleTestCase

RECONCILE_KEY = 'reconcile-market-data-invariants-1515'
WRITER_KEY = 'daily-backfill-prices-1700'


class ReconcileBeat1730Tests(SimpleTestCase):
    def setUp(self):
        self.schedule_map = settings.CELERY_BEAT_SCHEDULE

    def test_reconcile_runs_1730_ict_on_weekdays(self):
        self.assertIn(RECONCILE_KEY, self.schedule_map)
        entry = self.schedule_map[RECONCILE_KEY]
        schedule = entry['schedule']
        self.assertIsInstance(schedule, crontab)
        self.assertEqual(schedule.hour, {17}, schedule._orig_hour)
        self.assertEqual(schedule.minute, {30}, schedule._orig_minute)
        self.assertEqual(schedule.day_of_week, {1, 2, 3, 4, 5}, schedule._orig_day_of_week)
        self.assertEqual(schedule._orig_hour, 17)
        self.assertEqual(schedule._orig_minute, 30)
        self.assertEqual(
            entry['task'],
            'market_serving.reconcile_market_data_invariants_daily',
        )

    def test_reconcile_runs_after_daily_price_writer(self):
        writer = self.schedule_map[WRITER_KEY]['schedule']
        reconcile = self.schedule_map[RECONCILE_KEY]['schedule']
        self.assertIsInstance(writer, crontab)
        self.assertEqual(writer.hour, {17})
        self.assertEqual(writer.minute, {5})
        # Same ICT hour, strictly later minute: invariants see the freshly
        # written DailyPrice rows instead of the previous trading day's.
        self.assertEqual(reconcile.hour, writer.hour)
        # crontab exposes sets ({30}, {5}); compare the scalar originals.
        self.assertGreater(reconcile._orig_minute, writer._orig_minute)

    def test_timezone_is_ict_not_utc(self):
        self.assertEqual(settings.CELERY_TIMEZONE, 'Asia/Ho_Chi_Minh')
