from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, viewsets

from apps.accounts.permissions import IsSuperAdmin

from .models import ActivityLog
from .serializers import ActivityLogSerializer


def purge_old_activity_logs(days=None):
    retention_days = getattr(settings, 'ACTIVITY_LOG_RETENTION_DAYS', 35) if days is None else days
    cutoff = timezone.now() - timedelta(days=retention_days)
    deleted, _ = ActivityLog.objects.filter(created_at__lt=cutoff).delete()
    return deleted, retention_days


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ActivityLog.objects.all()
    serializer_class = ActivityLogSerializer
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['entity_type', 'action', 'user_id']
    search_fields = ['user_name', 'entity_name']
    ordering_fields = ['created_at']
    pagination_class = None

    def list(self, request, *args, **kwargs):
        purge_old_activity_logs()
        return super().list(request, *args, **kwargs)
