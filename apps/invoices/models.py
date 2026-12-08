import uuid

from django.db import models
from django.utils import timezone


class Invoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255, default='My Invoice')
    original_filename = models.CharField(max_length=255)
    file_url = models.TextField()
    file_key = models.CharField(max_length=500)
    file_size = models.PositiveBigIntegerField()
    uploaded_by = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20, db_index=True)
    uploaded_at = models.DateTimeField(default=timezone.now)
    slno = models.BigIntegerField(null=True, blank=True, db_index=True)
    invdate = models.DateField(null=True, blank=True)
    customerid = models.CharField(max_length=30, null=True, blank=True)
    nettotal = models.DecimalField(max_digits=16, decimal_places=3, null=True, blank=True)
    client_id = models.CharField(max_length=50, null=True, blank=True, db_index=True)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'invoice_master'
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.title} ({self.phone_number})"
