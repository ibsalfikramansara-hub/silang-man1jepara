"""
Konfigurasi Django untuk Sistem Manajemen Pengaduan & Barang Hilang Madrasah.

Diingatkan: ubah SECRET_KEY dan atur DEBUG=False sebelum deploy ke production.
"""
import os
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
# Deteksi lingkungan production/cloud: DEBUG otomatis False di sana kecuali diatur eksplisit.
IS_PRODUCTION = bool(
    os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV')
    or os.environ.get('RENDER') or os.environ.get('DATABASE_URL')
)
DEBUG = os.environ.get('DJANGO_DEBUG', 'False' if IS_PRODUCTION else 'True') == 'True'

_secret = os.environ.get('DJANGO_SECRET_KEY')
if not _secret:
    if DEBUG:
        _secret = 'django-insecure-dev-key-only-for-local-development'
    else:
        # Production tanpa DJANGO_SECRET_KEY: pakai kunci acak per proses (aman, tetapi sesi
        # login hilang saat instance restart). Setel DJANGO_SECRET_KEY agar sesi stabil.
        import secrets
        _secret = secrets.token_urlsafe(64)
SECRET_KEY = _secret

_hosts = os.environ.get('DJANGO_ALLOWED_HOSTS')
if _hosts:
    ALLOWED_HOSTS = [h.strip() for h in _hosts.split(',') if h.strip()]
elif DEBUG:
    ALLOWED_HOSTS = ['*']
else:
    ALLOWED_HOSTS = ['.vercel.app', '.onrender.com', '.trycloudflare.com', '.koyeb.app',
                     'localhost', '127.0.0.1']

# CSRF Trusted Origins untuk deployment HTTPS
csrf_origins = os.environ.get('CSRF_TRUSTED_ORIGINS', '')
if csrf_origins:
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in csrf_origins.split(',') if o.strip()]
else:
    CSRF_TRUSTED_ORIGINS = [
        'https://*.trycloudflare.com',
        'https://*.onrender.com',
        'https://*.koyeb.app',
        'https://*.vercel.app',
        'http://localhost:8000',
        'http://127.0.0.1:8000',
    ]

# Definisi aplikasi yang terinstal
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Aplikasi lokal (modular)
    'accounts',
    'pengaduan',
    'barang',
]

# Middleware
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Aktifkan WhiteNoise untuk static files di production jika terpasang
try:
    import whitenoise
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
    # Tanpa manifest & dengan finders: aman walau collectstatic tidak dijalankan (mis. Vercel).
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'
    WHITENOISE_USE_FINDERS = True
except ImportError:
    pass

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

# Database Configuration
# Lokal: SQLite (db.sqlite3)
# Production: PostgreSQL (Neon / Supabase / Render Postgres via DATABASE_URL)
database_url = os.environ.get('DATABASE_URL')
if database_url:
    import urllib.parse
    url = urllib.parse.urlparse(database_url)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': url.path[1:],
            'USER': urllib.parse.unquote(url.username or ''),
            'PASSWORD': urllib.parse.unquote(url.password or ''),
            'HOST': url.hostname,
            'PORT': url.port or 5432,
            'OPTIONS': {
                'sslmode': 'require',
            },
            'CONN_MAX_AGE': 600,
        }
    }
else:
    is_serverless = os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV') or '/var/task' in str(BASE_DIR)
    if is_serverless:
        db_path = Path('/tmp') / 'db.sqlite3'
    else:
        db_path = BASE_DIR / 'db.sqlite3'
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': db_path,
        }
    }

# Keamanan Production (Otomatis Aktif jika DEBUG=False)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = os.environ.get('SECURE_SSL_REDIRECT', 'True') == 'True'
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'

# Model user kustom
AUTH_USER_MODEL = 'accounts.User'

# Validasi password
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internasionalisasi
LANGUAGE_CODE = 'id-id'
TIME_ZONE = 'Asia/Jakarta'
USE_I18N = True
USE_TZ = True

# Berkas statis (CSS, JS, gambar)
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Berkas media (unggahan foto barang, tanda tangan, dll.)
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Di cloud (Postgres tersedia) simpan unggahan di database karena disk serverless bersifat sementara.
if os.environ.get('MEDIA_DB_STORAGE', 'True' if os.environ.get('DATABASE_URL') else 'False') == 'True':
    DEFAULT_FILE_STORAGE = 'accounts.storage.DatabaseStorage'

# Batas ukuran unggahan foto (byte)
MAX_UPLOAD_FOTO = 2 * 1024 * 1024

# Field primary key default
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Login / logout redirect (dengan namespace app 'accounts')
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'

# Pesan pengingat SLA (dalam jam) — default, bisa diatur ulang via admin
SLA_DEFAULT_JAM = 24
