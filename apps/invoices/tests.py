from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.invoices.models import Invoice
from apps.notifications.models import Notification, UserNotification


class MyInvoicesViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone='+91 81291 91379', name='Invoice User')
        self.client.force_authenticate(self.user)

    def test_returns_only_current_users_invoices(self):
        Invoice.objects.create(
            title='Mine',
            original_filename='a.pdf',
            file_url='https://cdn.example.com/a.pdf',
            file_key='pdf_invoices/8129191379/a.pdf',
            file_size=100,
            uploaded_by='user_8129191379',
            phone_number='8129191379',
            uploaded_at=timezone.now(),
            slno=4567,
            customerid='13744',
        )
        Invoice.objects.create(
            title='Other',
            original_filename='b.pdf',
            file_url='https://cdn.example.com/b.pdf',
            file_key='pdf_invoices/9999999999/b.pdf',
            file_size=100,
            uploaded_by='user_9999999999',
            phone_number='9999999999',
            uploaded_at=timezone.now(),
        )

        response = self.client.get('/api/synctool/my-invoices/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total'], 1)
        self.assertEqual(response.data['results'][0]['title'], 'Mine')
        self.assertEqual(response.data['results'][0]['phone_number'], '8129191379')
        self.assertEqual(response.data['results'][0]['slno'], 4567)
        self.assertEqual(response.data['results'][0]['customerid'], '13744')

    def test_unauthenticated_request_is_rejected(self):
        response = APIClient().get('/api/synctool/my-invoices/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class InvoiceUploadViewTests(APITestCase):
    @override_settings(MEDIA_ROOT='C:/Users/MUHAMM~1/AppData/Local/Temp/hoffer-test-media')
    def test_public_upload_creates_invoice(self):
        upload = SimpleUploadedFile('technicalsupport.pdf', b'%PDF-1.4 test', content_type='application/pdf')

        response = APIClient().post(
            '/api/invoices/upload/',
            {'file': upload, 'title': 'My Invoice', 'phone_number': '7306969819'},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'My Invoice')
        self.assertEqual(response.data['original_filename'], 'technicalsupport.pdf')
        self.assertEqual(response.data['phone_number'], '7306969819')
        self.assertEqual(response.data['uploaded_by'], 'user_7306969819')
        self.assertIn('pdf_invoices/7306969819/', response.data['file_key'])
        self.assertTrue(response.data['file_url'])
        self.assertIsNone(response.data['slno'])
        self.assertIsNone(response.data['invdate'])
        self.assertEqual(Invoice.objects.count(), 1)

    @override_settings(MEDIA_ROOT='C:/Users/MUHAMM~1/AppData/Local/Temp/hoffer-test-media')
    @patch('apps.invoices.views.AccMaster')
    @patch('apps.invoices.views.AccInvMast')
    def test_public_upload_enriches_when_phone_matches_accmaster(self, mock_acc, mock_master):
        mock_match = type('Match', (), {
            'invdate': timezone.now().date(),
            'customerid': '13744',
            'nettotal': '1299.500',
            'client_id': 'hypercity-main',
            'synced_at': timezone.now(),
        })()
        mock_acc.objects.filter.return_value.order_by.return_value.first.return_value = mock_match
        mock_master.objects.filter.return_value.exclude.return_value.exclude.return_value.filter.return_value.values_list.return_value = ['+91 73069 69819']
        upload = SimpleUploadedFile('technicalsupport.pdf', b'%PDF-1.4 test', content_type='application/pdf')

        response = APIClient().post(
            '/api/invoices/upload/',
            {'file': upload, 'phone_number': '7306969819', 'slno': 4567},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['slno'], 4567)
        self.assertEqual(response.data['customerid'], '13744')
        self.assertEqual(response.data['client_id'], 'hypercity-main')
        self.assertEqual(str(response.data['nettotal']), '1299.500')

    @override_settings(MEDIA_ROOT='C:/Users/MUHAMM~1/AppData/Local/Temp/hoffer-test-media')
    @patch('apps.invoices.views.AccMaster')
    @patch('apps.invoices.views.AccInvMast')
    def test_public_upload_nulls_sync_fields_when_phone_does_not_match(self, mock_acc, mock_master):
        mock_match = type('Match', (), {
            'invdate': timezone.now().date(),
            'customerid': '13744',
            'nettotal': '95.000',
            'client_id': 'info@hypercityllp.in',
            'synced_at': timezone.now(),
        })()
        mock_acc.objects.filter.return_value.order_by.return_value.first.return_value = mock_match
        mock_master.objects.filter.return_value.exclude.return_value.exclude.return_value.filter.return_value.values_list.return_value = ['9999999999']
        mock_master.objects.filter.return_value.exclude.return_value.exclude.return_value.values_list.return_value = ['9999999999']
        upload = SimpleUploadedFile('technicalsupport.pdf', b'%PDF-1.4 test', content_type='application/pdf')

        response = APIClient().post(
            '/api/invoices/upload/',
            {'file': upload, 'phone_number': '7306969819', 'slno': 4567},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['slno'], 4567)
        self.assertIsNone(response.data['invdate'])
        self.assertIsNone(response.data['customerid'])
        self.assertIsNone(response.data['nettotal'])
        self.assertIsNone(response.data['client_id'])
        self.assertIsNone(response.data['synced_at'])


@override_settings(MEDIA_ROOT='C:/Users/MUHAMM~1/AppData/Local/Temp/hoffer-test-media')
class InvoiceUploadNotificationTests(APITestCase):
    def _upload(self, phone_number='7306969819', slno=None):
        upload = SimpleUploadedFile('invoice.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        data = {'file': upload, 'title': 'My Invoice', 'phone_number': phone_number}
        if slno is not None:
            data['slno'] = slno
        with self.captureOnCommitCallbacks(execute=True):
            return APIClient().post('/api/invoices/upload/', data, format='multipart')

    @patch('apps.notifications.tasks.send_bulk_push')
    @patch('apps.invoices.views._acc_invmast_match', return_value=None)
    def test_upload_notifies_matching_user(self, mock_match, mock_push):
        user = User.objects.create_user(
            phone='7306969819', name='Invoice User', fcm_token='token-invoice',
        )

        response = self._upload(slno=4567)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        invoice = Invoice.objects.get(phone_number='7306969819')
        notification = Notification.objects.get(linked_invoice=invoice)
        self.assertEqual(notification.target_user_id, user.id)
        self.assertEqual(notification.type, Notification.Type.COMMON)
        self.assertIn('Invoice #4567', notification.body)
        self.assertTrue(
            UserNotification.objects.filter(user=user, notification=notification).exists()
        )

        mock_push.assert_called_once()
        tokens, title, body, data = mock_push.call_args[0]
        self.assertEqual(list(tokens), ['token-invoice'])
        self.assertEqual(title, 'New invoice available')
        self.assertEqual(body, notification.body)
        self.assertEqual(data['type'], 'invoice')
        self.assertEqual(data['screen'], 'invoice_detail')
        self.assertEqual(data['invoice_id'], str(invoice.id))
        self.assertEqual(data['slno'], '4567')
        self.assertEqual(data['invoice_url'], invoice.file_url)

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_upload_without_matching_user_creates_no_notification(self, mock_push):
        response = self._upload(phone_number='7306969818')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Notification.objects.count(), 0)
        mock_push.assert_not_called()

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_upload_user_without_token_still_creates_in_app_notification(self, mock_push):
        user = User.objects.create_user(phone='7306969819', name='No Token')

        response = self._upload()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        invoice = Invoice.objects.get(phone_number='7306969819')
        notification = Notification.objects.get(linked_invoice=invoice)
        self.assertTrue(
            UserNotification.objects.filter(user=user, notification=notification).exists()
        )
        mock_push.assert_not_called()

    @patch('apps.notifications.tasks.send_bulk_push')
    def test_upload_matches_formatted_user_phone(self, mock_push):
        user = User.objects.create_user(
            phone='+91 81291 91379', name='Formatted Phone', fcm_token='token-formatted',
        )

        response = self._upload(phone_number='8129191379')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        invoice = Invoice.objects.get(phone_number='8129191379')
        self.assertTrue(
            Notification.objects.filter(linked_invoice=invoice, target_user=user).exists()
        )
        mock_push.assert_called_once()

    def test_upload_succeeds_when_notification_fails(self):
        upload = SimpleUploadedFile('invoice.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        User.objects.create_user(phone='7306969819', name='Invoice User', fcm_token='token-invoice')

        with patch('apps.notifications.tasks.notify_invoice_uploaded', side_effect=RuntimeError('boom')):
            with self.captureOnCommitCallbacks(execute=True):
                response = APIClient().post(
                    '/api/invoices/upload/',
                    {'file': upload, 'phone_number': '7306969819'},
                    format='multipart',
                )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Invoice.objects.count(), 1)
