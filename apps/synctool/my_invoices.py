import re

from django.db import DatabaseError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.invoices.models import Invoice
from apps.invoices.serializers import InvoiceSerializer


def _last_ten_digits(value):
    digits = re.sub(r'\D', '', value or '')
    return digits[-10:] if len(digits) >= 10 else ''


class MyInvoicesView(APIView):
    def get(self, request):
        try:
            limit_raw = request.query_params.get('limit', '20')
            offset_raw = request.query_params.get('offset', '0')
            limit = int(limit_raw)
            offset = int(offset_raw)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'limit and offset must be integers.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if limit < 1:
            limit = 1
        elif limit > 100:
            limit = 100
        if offset < 0:
            offset = 0

        phone = _last_ten_digits(getattr(request.user, 'phone', ''))

        try:
            queryset = Invoice.objects.all().order_by('-uploaded_at')
            if phone:
                # phone_number is stored normalized; also match legacy formatted values.
                queryset = queryset.filter(phone_number__regex=rf'(^|[^0-9]){re.escape(phone)}$')
            else:
                queryset = queryset.none()

            total = queryset.count()
            results = queryset[offset:offset + limit]
            serializer = InvoiceSerializer(results, many=True)
        except DatabaseError:
            return Response(
                {'detail': 'Invoice data unavailable.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response({
            'total': total,
            'limit': limit,
            'offset': offset,
            'phone_number': phone,
            'results': serializer.data,
        })
