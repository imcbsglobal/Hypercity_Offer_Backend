from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    # Admin
    path('django-admin/', admin.site.urls),

    # API
    path('api/', include('apps.accounts.urls')),
    path('api/branches/', include('apps.branches.urls')),
    path('api/offers/', include('apps.offers.urls')),
    path('api/banners/', include('apps.banners.urls')),
    path('api/notifications/', include('apps.notifications.urls')),
    path('api/custom-forms/', include('apps.custom_forms.urls')),
    path('api/public/forms/', include('apps.custom_forms.public_urls')),
    path('api/activity-logs/', include('apps.activity_logs.urls')),
    path('api/dashboard/', include('apps.admin_dashboard.urls')),
    path('api/synctool/', include('apps.synctool.urls')),
    path('api/invoices/', include('apps.invoices.urls')),

    # Swagger docs
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]

# Serve media files in development
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
