from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.activity_logs.models import ActivityLog


class Command(BaseCommand):
    help = 'Delete activity logs older than the retention period.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=getattr(settings, 'ACTIVITY_LOG_RETENTION_DAYS', 35),
            help='Keep activity logs for this many days.',
        )
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=options['days'])
        qs = ActivityLog.objects.filter(created_at__lt=cutoff)
        count = qs.count()

        if options['dry_run']:
            self.stdout.write(f'Would delete {count} activity log rows older than {options["days"]} days.')
            return

        deleted, _ = qs.delete()
        self.stdout.write(self.style.SUCCESS(f'Deleted {deleted} activity log rows older than {options["days"]} days.'))
