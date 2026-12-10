from rest_framework import serializers
from apps.accounts.models import User
from .models import Notification, UserNotification


class NotificationListSerializer(serializers.ModelSerializer):
    target_user_phone = serializers.CharField(source='target_user.phone', read_only=True)
    target_user_name = serializers.CharField(source='target_user.name', read_only=True)

    class Meta:
        model = Notification
        fields = ['id', 'title', 'body', 'image', 'type', 'linked_offer', 'linked_invoice', 'target_user', 'target_user_name', 'target_user_phone', 'is_active', 'sent_at']


class NotificationDetailSerializer(serializers.ModelSerializer):
    target_user_phone = serializers.CharField(source='target_user.phone', read_only=True)
    target_user_name = serializers.CharField(source='target_user.name', read_only=True)

    class Meta:
        model = Notification
        fields = '__all__'


class UserNotificationSerializer(serializers.ModelSerializer):
    notification_detail = NotificationListSerializer(source='notification', read_only=True)

    class Meta:
        model = UserNotification
        fields = ['id', 'notification', 'notification_detail', 'is_read', 'read_at']


class MarkReadSerializer(serializers.Serializer):
    notification_id = serializers.IntegerField()


class SendToUserSerializer(serializers.ModelSerializer):
    user_id = serializers.PrimaryKeyRelatedField(
        source='target_user', queryset=User.objects.filter(is_active=True), write_only=True
    )

    class Meta:
        model = Notification
        fields = ['user_id', 'title', 'body', 'image', 'type', 'linked_offer', 'is_active']
        extra_kwargs = {
            'type': {'required': False},
            'is_active': {'required': False},
        }
