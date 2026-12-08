import re

from rest_framework import serializers

from .models import Invoice


def normalize_phone(value):
    digits = re.sub(r'\D', '', value or '')
    return digits[-10:] if len(digits) >= 10 else digits


class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = [
            'id', 'title', 'original_filename', 'file_url', 'file_key',
            'file_size', 'uploaded_by', 'phone_number', 'uploaded_at',
            'slno', 'invdate', 'customerid', 'nettotal', 'client_id', 'synced_at',
        ]
        read_only_fields = fields


class InvoiceUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    title = serializers.CharField(max_length=255, required=False, default='My Invoice')
    phone_number = serializers.CharField(max_length=20)
    uploaded_by = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    slno = serializers.IntegerField(required=False, allow_null=True)

    def validate_phone_number(self, value):
        normalized = normalize_phone(value)
        if len(normalized) != 10:
            raise serializers.ValidationError('A valid phone number is required.')
        return normalized

    def validate_file(self, value):
        max_size = 10 * 1024 * 1024
        if value.size > max_size:
            raise serializers.ValidationError('File size must be 10 MB or less.')
        name = (value.name or '').lower()
        content_type = (getattr(value, 'content_type', '') or '').lower()
        if not name.endswith('.pdf') and content_type not in ('application/pdf',):
            raise serializers.ValidationError('Only PDF files are allowed.')
        return value
