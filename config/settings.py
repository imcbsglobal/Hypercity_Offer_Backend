from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from decouple import config
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY', default='django-insecure-dev-key-change-in-production')
DEBUG = config('DEBUG', default=True, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='127.0.0.1,localhost').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'drf_spectacular',

    # Local apps
    'apps.accounts',
    'apps.branches',
    'apps.offers',
      'apps.banners',
      'apps.notifications',
      'apps.custom_forms',
      'apps.activity_logs',
      'apps.admin_dashboard',
      'apps.synctool',
      'apps.invoices',
  ]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

_DB_ENGINE = config('DB_ENGINE', default='sqlite3')
DATABASES = {
    'default': {
        'ENGINE': f"django.db.backends.{_DB_ENGINE}",
        'NAME': config('DB_NAME', default=BASE_DIR / 'db.sqlite3'),
        'USER': config('DB_USER', default=''),
        'PASSWORD': config('DB_PASSWORD', default=''),
        'HOST': config('DB_HOST', default=''),
        'PORT': config('DB_PORT', default=''),
    }
}

if _DB_ENGINE == 'postgresql':
    # Isolate this project's tables in its own schema; keep 'public'
    # (sync tables + other project's tables) untouched but reachable.
    DATABASES['default']['OPTIONS'] = {
        'options': '-c search_path=hypercity,public',
    }

AUTHENTICATION_BACKENDS = [
    'apps.accounts.authentication.PhoneAuthBackend',
    'django.contrib.auth.backends.ModelBackend',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

CLOUDFLARE_R2_ENABLED = config('CLOUDFLARE_R2_ENABLED', default=False, cast=bool)
CLOUDFLARE_R2_ACCOUNT_ID = config('CLOUDFLARE_R2_ACCOUNT_ID', default='')
CLOUDFLARE_R2_BUCKET = config('CLOUDFLARE_R2_BUCKET', default='')
CLOUDFLARE_R2_BUCKET_ENDPOINT = config(
    'CLOUDFLARE_R2_BUCKET_ENDPOINT',
    default=(
        f'https://{CLOUDFLARE_R2_ACCOUNT_ID}.r2.cloudflarestorage.com'
        if CLOUDFLARE_R2_ACCOUNT_ID else ''
    ),
)
CLOUDFLARE_R2_ACCESS_KEY = config('CLOUDFLARE_R2_ACCESS_KEY', default='')
CLOUDFLARE_R2_SECRET_KEY = config('CLOUDFLARE_R2_SECRET_KEY', default='')
CLOUDFLARE_R2_PUBLIC_URL = config('CLOUDFLARE_R2_PUBLIC_URL', default='').rstrip('/')

if CLOUDFLARE_R2_ENABLED:
    _r2_required_settings = {
        'CLOUDFLARE_R2_BUCKET': CLOUDFLARE_R2_BUCKET,
        'CLOUDFLARE_R2_BUCKET_ENDPOINT': CLOUDFLARE_R2_BUCKET_ENDPOINT,
        'CLOUDFLARE_R2_ACCESS_KEY': CLOUDFLARE_R2_ACCESS_KEY,
        'CLOUDFLARE_R2_SECRET_KEY': CLOUDFLARE_R2_SECRET_KEY,
        'CLOUDFLARE_R2_PUBLIC_URL': CLOUDFLARE_R2_PUBLIC_URL,
    }
    _r2_missing_settings = [
        name for name, value in _r2_required_settings.items() if not value
    ]
    if _r2_missing_settings:
        raise ImproperlyConfigured(
            'Cloudflare R2 is enabled but these settings are missing: '
            + ', '.join(_r2_missing_settings)
        )

    _r2_endpoint = urlsplit(CLOUDFLARE_R2_BUCKET_ENDPOINT)
    _r2_public_url = urlsplit(CLOUDFLARE_R2_PUBLIC_URL)
    if (
        _r2_endpoint.scheme != 'https'
        or not _r2_endpoint.netloc
        or _r2_endpoint.path not in ('', '/')
        or _r2_endpoint.query
        or _r2_endpoint.fragment
    ):
        raise ImproperlyConfigured(
            'CLOUDFLARE_R2_BUCKET_ENDPOINT must be an HTTPS endpoint URL.'
        )
    if (
        _r2_public_url.scheme != 'https'
        or not _r2_public_url.netloc
        or _r2_public_url.path not in ('', '/')
        or _r2_public_url.query
        or _r2_public_url.fragment
    ):
        raise ImproperlyConfigured(
            'CLOUDFLARE_R2_PUBLIC_URL must be an HTTPS public URL origin.'
        )

    STORAGES = {
        'default': {
            'BACKEND': 'storages.backends.s3.S3Storage',
            'OPTIONS': {
                'access_key': CLOUDFLARE_R2_ACCESS_KEY,
                'secret_key': CLOUDFLARE_R2_SECRET_KEY,
                'bucket_name': CLOUDFLARE_R2_BUCKET,
                'endpoint_url': CLOUDFLARE_R2_BUCKET_ENDPOINT,
                'region_name': 'auto',
                'signature_version': 's3v4',
                'addressing_style': 'path',
                'custom_domain': _r2_public_url.netloc,
                'url_protocol': 'https:',
                'querystring_auth': False,
                'file_overwrite': False,
            },
        },
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'accounts.User'

# CORS
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', default='http://localhost:3000').split(',')

# DRF
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# JWT
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=config('JWT_ACCESS_TOKEN_LIFETIME', default=60, cast=int)),
    'REFRESH_TOKEN_LIFETIME': timedelta(minutes=config('JWT_REFRESH_TOKEN_LIFETIME', default=1440, cast=int)),
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
}

# Spectacular (Swagger)
SPECTACULAR_SETTINGS = {
    'TITLE': 'Hypercity Offer App API',
    'DESCRIPTION': 'Backend for Hypercity supermarket offer management',
    'VERSION': '1.0.0',
}

# Firebase
_fb_path = config('FIREBASE_CREDENTIALS_PATH', default='')
FIREBASE_CREDENTIALS_PATH = (
    str((BASE_DIR / _fb_path).resolve())
    if _fb_path and not Path(_fb_path).is_absolute()
    else _fb_path
)
PUBLIC_BASE_URL = config('PUBLIC_BASE_URL', default='').rstrip('/')
PUBLIC_FRONTEND_URL = config('PUBLIC_FRONTEND_URL', default='').rstrip('/')
NOTIFICATION_RETENTION_DAYS = config('NOTIFICATION_RETENTION_DAYS', default=14, cast=int)
ACTIVITY_LOG_RETENTION_DAYS = config('ACTIVITY_LOG_RETENTION_DAYS', default=35, cast=int)

# SMS (IMCBS / RITS v1.0)
SMS_ENABLED = config('SMS_ENABLED', default=False, cast=bool)
SMS_API_BASE_URL = config('SMS_API_BASE_URL', default='https://sms.imcbs.com/api/sms/v1.0')
SMS_API_ACCOUNT_URL = config('SMS_API_ACCOUNT_URL', default='https://sms.imcbs.com/api/account/v1.0')
SMS_ACCESS_TOKEN = config('SMS_ACCESS_TOKEN', default='')
SMS_ACCESS_TOKEN_KEY = config('SMS_ACCESS_TOKEN_KEY', default='')
SMS_SENDER_ID = config('SMS_SENDER_ID', default='')
SMS_ROUTE = config('SMS_ROUTE', default='transactional')
SMS_CONTENT_TYPE = config('SMS_CONTENT_TYPE', default='text')
SMS_DLT_ENTITY_ID = config('SMS_DLT_ENTITY_ID', default='')
SMS_DLT_TEMPLATE_ID = config('SMS_DLT_TEMPLATE_ID', default='')
SMS_OTP_TEMPLATE = config('SMS_OTP_TEMPLATE', default='')
SMS_OTP_EXPIRY_MINUTES = config('SMS_OTP_EXPIRY_MINUTES', default=5, cast=int)
SMS_MAX_ATTEMPTS = config('SMS_MAX_ATTEMPTS', default=5, cast=int)
SMS_RESEND_COOLDOWN = config('SMS_RESEND_COOLDOWN', default=60, cast=int)
SMS_SIGNATURE_TTL = config('SMS_SIGNATURE_TTL', default=60, cast=int)
SMS_REQUEST_TIMEOUT = config('SMS_REQUEST_TIMEOUT', default=10, cast=int)
