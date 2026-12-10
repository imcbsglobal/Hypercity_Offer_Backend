from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import User
from apps.branches.models import Branch
from apps.notifications.models import Notification, UserNotification
from apps.invoices.models import Invoice
from apps.notifications.tasks import (
    activate_scheduled_offers,
    deactivate_expired_offers,
    notification_image_url,
    notify_invoice_uploaded,
    send_notification_push,
)
from apps.offers.models import Offer


class NotificationPushTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(name='Main', address='Addr', phone='9999999999')
        self.user = User.objects.create_user(phone='9000000001', name='Push User', fcm_token='token-1')

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_sends_to_all_users_with_tokens(self, mock_push):
        notif = Notification.objects.create(title='Hello', body='World')

        send_notification_push(notif.id)

        mock_push.assert_called_once()
        tokens, title, body, data = mock_push.call_args[0]
        self.assertEqual(list(tokens), ['token-1'])
        self.assertEqual(title, 'Hello')
        self.assertEqual(body, 'World')
        self.assertEqual(data, {})

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_excludes_users_without_tokens(self, mock_push):
        User.objects.create_user(phone='9000000002', name='No Token', fcm_token='')
        User.objects.create_user(phone='9000000003', name='Null Token')
        notif = Notification.objects.create(title='Hi', body='There')

        send_notification_push(notif.id)

        tokens = mock_push.call_args[0][0]
        self.assertEqual(list(tokens), ['token-1'])

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_filters_by_target_branches(self, mock_push):
        other = Branch.objects.create(name='Other', address='Addr2', phone='8888888888')
        outsider = User.objects.create_user(phone='9000000004', name='Outsider', fcm_token='token-2')
        outsider.preferred_branches.add(other)

        notif = Notification.objects.create(title='Scoped', body='Body')
        notif.target_branches.add(self.branch)
        self.user.preferred_branches.add(self.branch)

        send_notification_push(notif.id)

        tokens = list(mock_push.call_args[0][0])
        self.assertIn('token-1', tokens)
        self.assertNotIn('token-2', tokens)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_offer_notification_includes_offer_id(self, mock_push):
        offer = Offer.objects.create(
            title='Buy 2',
            description='Cheap',
            start_date=timezone.now(),
            end_date=timezone.now() + timedelta(days=1),
        )
        notif = Notification.objects.create(
            title='Buy 2', body='Cheap', type=Notification.Type.OFFER, linked_offer=offer,
        )

        send_notification_push(notif.id)

        self.assertEqual(mock_push.call_args[0][3], {'offer_id': str(offer.id)})

    @patch('apps.notifications.tasks.send_bulk_push')
    @override_settings(PUBLIC_BASE_URL='https://api.hypercity.example')
    def test_notification_image_is_included_in_push_payload(self, mock_push):
        image = SimpleUploadedFile('sale.jpg', b'image-bytes', content_type='image/jpeg')
        notif = Notification.objects.create(title='Sale', body='Details', image=image)

        send_notification_push(notif.id)

        data = mock_push.call_args.args[3]
        image_url = mock_push.call_args.kwargs['image_url']
        self.assertTrue(image_url.startswith('https://api.hypercity.example/media/notifications/'))
        self.assertEqual(data['image_url'], image_url)

    @override_settings(PUBLIC_BASE_URL='')
    def test_absolute_notification_image_url_does_not_require_api_base_url(self):
        image_url = 'https://images.example.com/notifications/sale.jpg'
        notification = Mock(image=Mock(url=image_url))

        self.assertEqual(notification_image_url(notification), image_url)

    @override_settings(PUBLIC_BASE_URL='')
    def test_relative_notification_image_url_requires_api_base_url(self):
        notification = Mock(image=Mock(url='/media/notifications/sale.jpg'))

        self.assertEqual(notification_image_url(notification), '')

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_creates_user_notification_rows(self, mock_push):
        notif = Notification.objects.create(title='Hi', body='There')

        send_notification_push(notif.id)

        self.assertTrue(UserNotification.objects.filter(user=self.user, notification=notif).exists())

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_is_idempotent_for_user_notifications(self, mock_push):
        notif = Notification.objects.create(title='Hi', body='There')

        send_notification_push(notif.id)
        send_notification_push(notif.id)

        self.assertEqual(UserNotification.objects.filter(notification=notif).count(), 1)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_inactive_notification_is_skipped(self, mock_push):
        notif = Notification.objects.create(title='Hi', body='There', is_active=False)

        send_notification_push(notif.id)

        mock_push.assert_not_called()


class OfferScheduleTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.user = User.objects.create_user(phone='9000000005', name='Sched', fcm_token='token-3')

    def test_deactivate_expired_marks_past_offers_inactive(self):
        offer = Offer.objects.create(
            title='Old', start_date=self.now - timedelta(days=10),
            end_date=self.now - timedelta(days=1), is_active=True,
        )

        result = deactivate_expired_offires_fix = deactivate_expired_offers()

        offer.refresh_from_db()
        self.assertFalse(offer.is_active)
        self.assertIn('1', result)

    def test_deactivate_leaves_current_offers_active(self):
        offer = Offer.objects.create(
            title='Live', start_date=self.now - timedelta(days=1),
            end_date=self.now + timedelta(days=1), is_active=True,
        )

        deactivate_expired_offers()

        offer.refresh_from_db()
        self.assertTrue(offer.is_active)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_activate_scheduled_pushes_and_creates_notification(self, mock_push):
        branch = Branch.objects.create(name='B1', address='A', phone='9111111111')
        offer = Offer.objects.create(
            title='Fresh', description='New deal', start_date=self.now - timedelta(hours=1),
            end_date=self.now + timedelta(days=1), is_active=False,
        )
        offer.branches.add(branch)
        self.user.preferred_branches.add(branch)

        result = activate_scheduled_offers()

        offer.refresh_from_db()
        self.assertTrue(offer.is_active)
        self.assertIn('1', result)
        mock_push.assert_called_once()
        self.assertEqual(mock_push.call_args[0][0], ['token-3'])
        self.assertEqual(mock_push.call_args[0][3], {'offer_id': str(offer.id)})

        notif = Notification.objects.filter(linked_offer=offer).first()
        self.assertIsNotNone(notif)
        self.assertEqual(notif.type, Notification.Type.OFFER)
        self.assertTrue(UserNotification.objects.filter(user=self.user, notification=notif).exists())

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_activate_skips_already_active_offers(self, mock_push):
        Offer.objects.create(
            title='Live', start_date=self.now - timedelta(hours=1),
            end_date=self.now + timedelta(days=1), is_active=True,
        )

        activate_scheduled_offers()

        mock_push.assert_not_called()

from rest_framework import status as drf_status
from rest_framework.test import APIClient


class SendToUserAPITests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(phone='9000000099', name='Admin', role='SUPER_ADMIN')
        self.staff.is_staff = True
        self.staff.save(update_fields=['is_staff'])
        self.target = User.objects.create_user(phone='9000000100', name='Target', fcm_token='token-target')
        self.other = User.objects.create_user(phone='9000000101', name='Other', fcm_token='token-other')
        self.client = APIClient()
        self.client.force_authenticate(self.staff)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_send_to_specific_user_only(self, mock_push):
        res = self.client.post('/api/notifications/send-to-user/', {
            'user_id': self.target.id,
            'title': 'Hi Target',
            'body': 'Only you',
            'type': 'COMMON',
        }, format='json')

        self.assertEqual(res.status_code, drf_status.HTTP_201_CREATED)
        self.assertEqual(res.data['target_user'], self.target.id)
        self.assertTrue(res.data['push_sent'])
        tokens = list(mock_push.call_args[0][0])
        self.assertEqual(tokens, ['token-target'])
        self.assertTrue(UserNotification.objects.filter(user=self.target, notification_id=res.data['id']).exists())
        self.assertFalse(UserNotification.objects.filter(user=self.other, notification_id=res.data['id']).exists())

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_send_to_user_without_token_creates_record(self, mock_push):
        no_token = User.objects.create_user(phone='9000000102', name='NoToken')
        res = self.client.post('/api/notifications/send-to-user/', {
            'user_id': no_token.id,
            'title': 'Hi',
            'body': 'Body',
        }, format='json')

        self.assertEqual(res.status_code, drf_status.HTTP_201_CREATED)
        self.assertFalse(res.data['push_sent'])
        self.assertEqual(res.data['push_reason'], 'no_fcm_token')
        mock_push.assert_not_called()
        self.assertTrue(UserNotification.objects.filter(user=no_token, notification_id=res.data['id']).exists())


class MyNotificationsRetentionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone='9000000200', name='Feed User')
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _notification(self, title, days_ago, is_read=False):
        notification = Notification.objects.create(title=title, body='Body')
        Notification.objects.filter(pk=notification.pk).update(
            sent_at=timezone.now() - timedelta(days=days_ago),
        )
        notification.refresh_from_db()
        UserNotification.objects.create(
            user=self.user, notification=notification, is_read=is_read,
        )
        return notification

    def test_my_returns_only_last_two_weeks_and_erases_older(self):
        old = self._notification('Old', 15)
        recent = self._notification('Recent', 13)

        res = self.client.get('/api/notifications/my/')

        self.assertEqual(res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(
            [row['notification_detail']['title'] for row in res.data], ['Recent']
        )
        self.assertFalse(
            UserNotification.objects.filter(user=self.user, notification=old).exists()
        )
        self.assertTrue(
            UserNotification.objects.filter(user=self.user, notification=recent).exists()
        )

    def test_unread_count_ignores_older_notifications(self):
        self._notification('Old unread', 15, is_read=False)
        self._notification('Recent unread', 13, is_read=False)
        self._notification('Recent read', 12, is_read=True)

        res = self.client.get('/api/notifications/unread_count/')

        self.assertEqual(res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(res.data['unread_count'], 1)


class InvoiceNotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone='7306969819', name='Invoice User', fcm_token='token-invoice',
        )

    def _invoice(self, phone_number='7306969819', **overrides):
        data = {
            'title': 'My Invoice',
            'original_filename': 'invoice.pdf',
            'file_url': 'https://cdn.example.com/invoice.pdf',
            'file_key': 'pdf_invoices/7306969819/invoice.pdf',
            'file_size': 100,
            'uploaded_by': 'user_7306969819',
            'phone_number': phone_number,
        }
        data.update(overrides)
        return Invoice.objects.create(**data)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_creates_notification_with_invoice_details(self, mock_push):
        invoice = self._invoice(
            slno=4567,
            invdate=date(2026, 5, 20),
            nettotal=Decimal('1299.500'),
        )

        result = notify_invoice_uploaded(invoice.id)

        self.assertTrue(result['push_sent'])
        notification = Notification.objects.get(linked_invoice=invoice)
        self.assertEqual(notification.target_user_id, self.user.id)
        self.assertEqual(notification.type, Notification.Type.COMMON)
        self.assertEqual(notification.body, 'Invoice #4567 · ₹1,299.50 · 20 May 2026')
        self.assertTrue(
            UserNotification.objects.filter(user=self.user, notification=notification).exists()
        )

        tokens, title, body, data = mock_push.call_args[0]
        self.assertEqual(list(tokens), ['token-invoice'])
        self.assertEqual(title, 'New invoice available')
        self.assertEqual(body, notification.body)
        self.assertEqual(data['type'], 'invoice')
        self.assertEqual(data['screen'], 'invoice_detail')
        self.assertEqual(data['invoice_id'], str(invoice.id))
        self.assertEqual(data['slno'], '4567')
        self.assertEqual(data['nettotal'], '1299.500')
        self.assertEqual(data['invdate'], '2026-05-20')
        self.assertEqual(data['invoice_url'], invoice.file_url)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_uses_fallback_body_without_invoice_details(self, mock_push):
        invoice = self._invoice()

        notify_invoice_uploaded(invoice.id)

        notification = Notification.objects.get(linked_invoice=invoice)
        self.assertEqual(notification.body, 'Your new invoice is ready to view.')
        self.assertEqual(mock_push.call_args[0][3]['slno'], '')

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_skips_user_that_does_not_exist(self, mock_push):
        invoice = self._invoice(phone_number='7000000000')

        result = notify_invoice_uploaded(invoice.id)

        self.assertEqual(result['push_reason'], 'no_user')
        self.assertEqual(Notification.objects.count(), 0)
        mock_push.assert_not_called()
