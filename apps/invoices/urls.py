from django.urls import path

from .views import InvoiceUploadView

urlpatterns = [
    path('upload/', InvoiceUploadView.as_view(), name='invoice-upload'),
]
