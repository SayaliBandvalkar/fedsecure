import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load settings such as DATABASE_URL from a local .env file, if there is one.
# Real environment variables (e.g. on Render) take priority.
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get('SECRET_KEY', 'fedsecure-local-dev-secret-key-change-in-production')

# Off unless the DEBUG environment variable is set to "True".
DEBUG = os.environ.get("DEBUG", "False") == "True"

ALLOWED_HOSTS = [
    "fedsecure-1.onrender.com",
    ".onrender.com",
    "127.0.0.1",
    "localhost",
]
# Extra host names, comma separated, e.g. ALLOWED_HOSTS=fedsecure.example.com,10.0.0.5
ALLOWED_HOSTS += [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]

# Sites served over https need their address here for logins/forms to work,
# e.g. CSRF_TRUSTED_ORIGINS=https://fedsecure.example.com
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

# Render sets RENDER_EXTERNAL_HOSTNAME automatically.
_render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if _render_host:
    ALLOWED_HOSTS.append(_render_host)
    CSRF_TRUSTED_ORIGINS.append(f"https://{_render_host}")

# Behind an https proxy (Render, Railway, nginx...), trust its "this was https" header.
# Turned on automatically on Render, or with BEHIND_HTTPS_PROXY=True.
if _render_host or os.environ.get("BEHIND_HTTPS_PROXY", "False") == "True":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core.apps.CoreConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    # Admin panel for the website admin only + no cached pages after logout
    'core.middleware.AdminOnlyAndNoCacheMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'fedsecure.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'fedsecure.wsgi.application'

# PostgreSQL everywhere. Set DATABASE_URL in the environment (Render does this)
# or in a local .env file, e.g.
#   DATABASE_URL=postgres://postgres:yourpassword@localhost:5432/fedsecure
DATABASE_URL = os.environ.get("DATABASE_URL")
# docker-compose: no DATABASE_URL, but POSTGRES_HOST/USER/PASSWORD/DB are set.
if not DATABASE_URL and os.environ.get("POSTGRES_HOST"):
    from urllib.parse import quote

    def _q(name, default=""):
        return quote(os.environ.get(name, default), safe="")

    DATABASE_URL = (
        f"postgres://{_q('POSTGRES_USER', 'postgres')}:{_q('POSTGRES_PASSWORD')}"
        f"@{os.environ['POSTGRES_HOST']}:{os.environ.get('POSTGRES_PORT', '5432')}"
        f"/{_q('POSTGRES_DB', 'fedsecure')}"
    )
if not DATABASE_URL:
    raise ImproperlyConfigured(
        "DATABASE_URL is not set. Copy .env.example to .env and fill in your "
        "PostgreSQL connection details."
    )

DATABASES = {
    "default": dj_database_url.parse(DATABASE_URL, conn_max_age=600)
}
# Encrypted (SSL) database connection:
#  - DB_SSLMODE in the environment wins (e.g. "disable" for the PostgreSQL
#    container in docker-compose, "require" for a cloud database);
#  - otherwise SSL is required for remote databases (e.g. Render) but not for
#    a server on this computer, which usually has SSL turned off.
_sslmode = os.environ.get("DB_SSLMODE")
if not _sslmode and DATABASES["default"].get("HOST") not in ("localhost", "127.0.0.1", "", None):
    _sslmode = "require"
if _sslmode:
    DATABASES["default"].setdefault("OPTIONS", {})["sslmode"] = _sslmode

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Use hashed/compressed static files once `collectstatic` has been run.
# Before that (e.g. a plain local `runserver`), fall back to plain storage so
# pages don't crash with "Missing staticfiles manifest entry".
if "collectstatic" in sys.argv or (STATIC_ROOT / "staticfiles.json").exists():
    _STATIC_BACKEND = "fedsecure.storage.ForgivingManifestStaticFilesStorage"
else:
    _STATIC_BACKEND = "django.contrib.staticfiles.storage.StaticFilesStorage"
# Django 5.x uses STORAGES (the old STATICFILES_STORAGE setting was removed).
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": _STATIC_BACKEND},
}
# Let WhiteNoise also serve files straight from static/ (works with DEBUG off).
WHITENOISE_USE_FINDERS = True

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
# Used by the Admin Panel's logout: back to the admin login page.
# (The app's own Logout button always goes to /login/.)
LOGOUT_REDIRECT_URL = '/admin/login/'
