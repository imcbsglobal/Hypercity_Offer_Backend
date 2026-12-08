from django.contrib import admin

from .models import Invoice


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'slno', 'phone_number', 'customerid', 'nettotal', 'uploaded_at']
    search_fields = ['title', 'original_filename', 'phone_number', 'uploaded_by', 'file_key', 'slno', 'customerid', 'client_id']
    readonly_fields = ['id', 'uploaded_at', 'synced_at']
