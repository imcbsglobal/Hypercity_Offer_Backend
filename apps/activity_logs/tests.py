from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.activity_logs.models import ActivityLog


class PurgeActivityLogsCommandTests(TestCase):
    def _log(self, name, days_ago):
        log = ActivityLog.objects.create(
            user_id=1,
            user_name='Admin',
            action='CREATE',
            entity_type='offer',
            entity_name=name,
        )
        ActivityLog.objects.filter(pk=log.pk).update(created_at=timezone.now() - timedelta(days=days_ago))
        return log

    def test_purges_logs_older_than_35_days(self):
        old = self._log('Old', 36)
        boundary = self._log('Recent', 34)

        out = StringIO()
        call_command('purge_activity_logs', stdout=out)

        self.assertFalse(ActivityLog.objects.filter(pk=old.pk).exists())
        self.assertTrue(ActivityLog.objects.filter(pk=boundary.pk).exists())
        self.assertIn('Deleted 1 activity log rows older than 35 days.', out.getvalue())

    def test_dry_run_does_not_delete(self):
        old = self._log('Old', 40)

        out = StringIO()
        call_command('purge_activity_logs', dry_run=True, stdout=out)

        self.assertTrue(ActivityLog.objects.filter(pk=old.pk).exists())
        self.assertIn('Would delete 1 activity log rows older than 35 days.', out.getvalue())

class ActivityLogRetentionViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(phone='9999999998', name='Admin', password='adminpass123')

    def _log(self, name, days_ago):
        log = ActivityLog.objects.create(
            user_id=1,
            user_name='Admin',
            action='CREATE',
            entity_type='offer',
            entity_name=name,
        )
        ActivityLog.objects.filter(pk=log.pk).update(created_at=timezone.now() - timedelta(days=days_ago))
        return log

    def test_list_prunes_logs_older_than_retention(self):
        old = self._log('Old', 36)
        recent = self._log('Recent', 10)
        self.client.force_authenticate(self.admin)

        res = self.client.get('/api/activity-logs/')

        self.assertEqual(res.status_code, 200)
        self.assertEqual([row['entity_name'] for row in res.data], ['Recent'])
        self.assertFalse(ActivityLog.objects.filter(pk=old.pk).exists())
        self.assertTrue(ActivityLog.objects.filter(pk=recent.pk).exists())
