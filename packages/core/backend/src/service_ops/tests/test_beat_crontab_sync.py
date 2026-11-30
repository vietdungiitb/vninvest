"""S9 (QĐ-5) — reconcile phải đồng bộ lịch crontab từ settings xuống PeriodicTask.

Bối cảnh: entrypoint.sh dùng DatabaseScheduler (runtime đọc lịch từ DB), nhưng nhánh
`exists` của `reconcile_beat_schedule()` trước đây chỉ sync interval số, comment
"crontab giữ nguyên" ⇒ đổi lịch trong settings.py KHÔNG lan xuống DB.

Test dùng mock (không cần DB thật), assert giá trị thật (hour/minute), có test
dương tính (idempotent). Chạy trước khi sửa code: test đầu phải ĐỎ.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from celery.schedules import crontab as celery_crontab
from django.test import SimpleTestCase

from service_ops import beat_reconcile

JOB_KEY = 'reconcile-market-data-invariants-1515'


def _fake_crontab(hour, minute, *, pk=None, timezone='Asia/Ho_Chi_Minh'):
    """CrontabSchedule giả — field dạng chuỗi như lưu trong DB."""
    return SimpleNamespace(
        pk=pk,
        minute=str(minute),
        hour=str(hour),
        day_of_week='1-5',
        day_of_month='*',
        month_of_year='*',
        timezone=timezone,
    )


def _fake_pt(existing_crontab, queue='enrichment_offhours'):
    return SimpleNamespace(
        enabled=True,
        interval=None,
        crontab=existing_crontab,
        queue=queue,
        expire_seconds=None,
        save=MagicMock(),
    )


class BeatCrontabSyncTest(SimpleTestCase):
    def _reconcile(self, existing_crontab, desired_schedule, *, dry_run=False):
        pt = _fake_pt(existing_crontab)
        # `from_schedule` trả instance chưa lưu, timezone UTC như celery crontab thật.
        desired_model = _fake_crontab(17, 30, pk=None, timezone='UTC')
        settings_stub = SimpleNamespace(CELERY_BEAT_SCHEDULE={
            JOB_KEY: {
                'task': 'market_serving.reconcile_market_data_invariants_daily',
                'schedule': desired_schedule,
                'options': {'queue': 'enrichment_offhours'},
            },
        })

        with patch.object(beat_reconcile, 'settings', settings_stub), \
                patch.object(beat_reconcile.PeriodicTask, 'objects') as pt_objects, \
                patch.object(beat_reconcile.CrontabSchedule, 'from_schedule',
                             return_value=desired_model) as from_schedule, \
                patch.object(beat_reconcile.CrontabSchedule, 'objects') as ct_objects:
            pt_objects.get.return_value = pt
            ct_objects.get_or_create.return_value = (desired_model, True)
            result = beat_reconcile.reconcile_beat_schedule(dry_run=dry_run)

        return pt, result, ct_objects, from_schedule

    def test_reconcile_updates_stale_crontab_15_15_to_17_30(self):
        """FAIL-BEFORE: row DB 15:15 + settings 17:30 ⇒ phải ghi crontab 17:30."""
        stale = _fake_crontab(15, 15)
        desired = celery_crontab(hour=17, minute=30, day_of_week='1-5')

        pt, result, _ct_objects, from_schedule = self._reconcile(stale, desired)

        from_schedule.assert_called_once_with(desired)
        self.assertIsNot(pt.crontab, stale, 'phải gán CrontabSchedule mới cho PeriodicTask')
        self.assertEqual(str(pt.crontab.hour), '17')
        self.assertEqual(str(pt.crontab.minute), '30')
        self.assertEqual(str(pt.crontab.timezone), 'Asia/Ho_Chi_Minh')
        self.assertEqual(str(stale.hour), '15', 'không được đổi object cũ')
        pt.save.assert_any_call(update_fields=['crontab'])
        self.assertTrue(
            any('crontab' in line for line in result['queue_fixed']),
            'phải ghi thay đổi vào queue_fixed để log',
        )

    def test_reconcile_leaves_matching_crontab_unchanged(self):
        """Dương tính/idempotent: crontab đã 17:30 thì không đổi, không save."""
        current = _fake_crontab(17, 30)
        desired = celery_crontab(hour=17, minute=30, day_of_week='1-5')

        pt, result, _ct_objects, _from_schedule = self._reconcile(current, desired)

        self.assertIs(pt.crontab, current, 'crontab đã đúng thì giữ nguyên')
        pt.save.assert_not_called()
        self.assertFalse(any('crontab' in line for line in result['queue_fixed']))
