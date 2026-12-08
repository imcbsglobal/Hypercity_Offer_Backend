from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.invoices.models import Invoice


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
