from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.notifications.models import Notification, UserNotification

from .models import Offer
from .serializers import OfferCreateSerializer


class OfferDateValidationTests(TestCase):
    def test_update_requires_both_dates(self):
        now = timezone.now()
        offer = Offer(title='Weekend sale', start_date=now, end_date=now + timedelta(days=1))
        serializer = OfferCreateSerializer(instance=offer, data={'title': 'Updated sale'}, partial=True)

        self.assertFalse(serializer.is_valid())
        self.assertIn('start_date', serializer.errors)
        self.assertIn('end_date', serializer.errors)


class OfferCreateNotificationTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            phone='9000000001', name='Marketing', role='MARKETING',
        )
        self.customer_one = User.objects.create_user(
            phone='9000000002', name='Customer One', fcm_token='token-one', is_customer=True,
        )
        self.customer_two = User.objects.create_user(
            phone='9000000003', name='Customer Two', fcm_token='token-two', is_customer=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.staff)

    def _payload(self, now, active=True):
        return {
            'title': 'Weekend Sale',
            'description': 'Flat 50% off on selected items.',
            'start_date': (now - timedelta(hours=1)).isoformat(),
            'end_date': (now + timedelta(days=1)).isoformat(),
            'is_active': active,
        }

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_creating_live_offer_pushes_to_all_users(self, mock_push):
        now = timezone.now()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/offers/', self._payload(now), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        offer = Offer.objects.get(title='Weekend Sale')
        notification = Notification.objects.get(linked_offer=offer)
        self.assertEqual(notification.type, Notification.Type.OFFER)
        self.assertEqual(notification.title, offer.title)
        self.assertEqual(notification.body, offer.description)
        self.assertEqual(notification.created_by_id, self.staff.id)

        self.assertEqual(
            UserNotification.objects.filter(notification=notification).count(), 2
        )
        self.assertTrue(
            UserNotification.objects.filter(notification=notification, user=self.customer_one).exists()
        )
        self.assertTrue(
            UserNotification.objects.filter(notification=notification, user=self.customer_two).exists()
        )

        mock_push.assert_called_once()
        tokens = list(mock_push.call_args[0][0])
        self.assertCountEqual(tokens, ['token-one', 'token-two'])
        self.assertEqual(mock_push.call_args[0][3]['offer_id'], str(offer.id))

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_scheduled_offer_does_not_push_until_activated(self, mock_push):
        now = timezone.now()
        payload = self._payload(now)
        payload['start_date'] = (now + timedelta(days=1)).isoformat()
        payload['end_date'] = (now + timedelta(days=2)).isoformat()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/offers/', payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        offer = Offer.objects.get(title='Weekend Sale')
        self.assertFalse(offer.is_active)
        self.assertEqual(Notification.objects.filter(linked_offer=offer).count(), 0)
        mock_push.assert_not_called()

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_inactive_offer_does_not_push(self, mock_push):
        now = timezone.now()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/offers/', self._payload(now, active=False), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        offer = Offer.objects.get(title='Weekend Sale')
        self.assertFalse(offer.is_active)
        self.assertEqual(Notification.objects.filter(linked_offer=offer).count(), 0)
        mock_push.assert_not_called()
