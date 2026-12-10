import os
import uuid

from django.core.files.storage import default_storage
from django.db import DatabaseError, transaction
from django.utils.text import get_valid_filename
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.synctool.models import AccInvMast, AccMaster

from .models import Invoice
from .serializers import InvoiceSerializer, InvoiceUploadSerializer, normalize_phone


def _last_ten_digits(value):
    digits = ''.join(ch for ch in str(value or '') if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else ''


def _acc_invmast_match(slno, phone_number):
    if slno is None:
        return None
    try:
        candidate = (
            AccInvMast.objects.filter(slno=slno)
            .order_by('-synced_at', '-id')
            .first()
        )
    except DatabaseError:
        return None
    if not candidate or not candidate.customerid:
        return None

    phone = _last_ten_digits(phone_number)
    if not phone:
        return None

    try:
        masters = AccMaster.objects.filter(code=candidate.customerid).exclude(phone2__isnull=True).exclude(phone2='')
        if candidate.client_id:
            same_client = list(masters.filter(client_id=candidate.client_id).values_list('phone2', flat=True))
            phone_candidates = same_client or list(masters.values_list('phone2', flat=True))
        else:
            phone_candidates = list(masters.values_list('phone2', flat=True))
    except DatabaseError:
        return None

    for phone2 in phone_candidates:
        if _last_ten_digits(phone2) == phone:
            return candidate
    return None


class InvoiceUploadView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        serializer = InvoiceUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        upload = serializer.validated_data['file']
        phone_number = serializer.validated_data['phone_number']
        title = serializer.validated_data.get('title') or 'My Invoice'
        uploaded_by = serializer.validated_data.get('uploaded_by') or f'user_{phone_number}'
        slno = serializer.validated_data.get('slno')
        original_filename = upload.name or 'invoice.pdf'
        safe_name = get_valid_filename(os.path.basename(original_filename)) or 'invoice.pdf'

        file_key = f"pdf_invoices/{phone_number}/{uuid.uuid4().hex}_{safe_name}"
        saved_key = default_storage.save(file_key, upload)
        file_url = default_storage.url(saved_key)
        if file_url.startswith('/'):
            file_url = request.build_absolute_uri(file_url)

        match = _acc_invmast_match(slno, phone_number)
        invoice = Invoice.objects.create(
            id=uuid.uuid4(),
            title=title,
            original_filename=original_filename,
            file_url=file_url,
            file_key=saved_key,
            file_size=upload.size,
            uploaded_by=uploaded_by,
            phone_number=phone_number,
            slno=slno,
            invdate=getattr(match, 'invdate', None),
            customerid=getattr(match, 'customerid', None),
            nettotal=getattr(match, 'nettotal', None),
            client_id=getattr(match, 'client_id', None),
            synced_at=getattr(match, 'synced_at', None),
        )

        def _notify_invoice():
            try:
                from apps.notifications.tasks import notify_invoice_uploaded
                notify_invoice_uploaded(invoice.id)
            except Exception as exc:
                print(f"[Invoices] Failed to notify invoice {invoice.id}: {exc}")

        transaction.on_commit(_notify_invoice)
        return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)
