from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Notification, UserNotification
from .serializers import (
    NotificationListSerializer, NotificationDetailSerializer,
    UserNotificationSerializer, MarkReadSerializer, SendToUserSerializer
)
from .tasks import send_notification_push
from apps.accounts.permissions import IsSuperAdminOrMarketing


class NotificationViewSet(viewsets.ModelViewSet):
    queryset = Notification.objects.all()

    def get_serializer_class(self):
        if self.action == 'list':
            return NotificationListSerializer
        if self.action == 'send_to_user':
            return SendToUserSerializer
        return NotificationDetailSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy', 'send_to_user']:
            return [permissions.IsAuthenticated(), IsSuperAdminOrMarketing()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        notification = serializer.save(created_by=self.request.user)
        send_notification_push(notification.id)

    @action(detail=False, methods=['post'], url_path='send-to-user')
    def send_to_user(self, request):
        serializer = SendToUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notification = serializer.save(created_by=request.user)
        push_result = send_notification_push(notification.id) or {
            'push_sent': False, 'push_reason': 'unknown', 'recipient_count': 0, 'token_count': 0
        }
        data = NotificationDetailSerializer(notification).data
        data.update(push_result)
        return Response(data, status=status.HTTP_201_CREATED)

    def _notification_cutoff(self):
        days = getattr(settings, 'NOTIFICATION_RETENTION_DAYS', 14)
        return timezone.now() - timedelta(days=days)

    @action(detail=False, methods=['get'])
    def my(self, request):
        cutoff = self._notification_cutoff()
        UserNotification.objects.filter(
            user=request.user, notification__sent_at__lt=cutoff,
        ).delete()
        notifications = (
            UserNotification.objects
            .filter(user=request.user, notification__sent_at__gte=cutoff)
            .select_related('notification', 'notification__target_user')
        )
        serializer = UserNotificationSerializer(notifications, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def mark_read(self, request):
        serializer = MarkReadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_notif, created = UserNotification.objects.get_or_create(
            user=request.user,
            notification_id=serializer.validated_data['notification_id'],
            defaults={'is_read': True, 'read_at': timezone.now()}
        )
        if not user_notif.is_read:
            user_notif.is_read = True
            user_notif.read_at = timezone.now()
            user_notif.save()

        return Response({'status': 'marked as read'})

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        cutoff = self._notification_cutoff()
        count = UserNotification.objects.filter(
            user=request.user, is_read=False, notification__sent_at__gte=cutoff,
        ).count()
        return Response({'unread_count': count})
