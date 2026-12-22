"""Configuración de Django para bodega (local SQLite o producción Supabase + Railway)."""

import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from .db import comprobar_conexion

BASE_DIR = Path(__file__).resolve().parent.parent

EN_RAILWAY = bool(os.environ.get("RAILWAY_ENVIRONMENT") or os.environ.get("RAILWAY_PUBLIC_DOMAIN"))

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-bodega-dev-key-cambiar-en-produccion",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "False" if EN_RAILWAY else "True").lower() in (
    "1", "true", "yes", "si",
)

# Hosts permitidos
_hosts = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]
_railway_domain = os.environ.get("RAILWAY_PUBLIC_DOMAIN", "").strip()
if _railway_domain and _railway_domain not in _hosts:
    _hosts.append(_railway_domain)
if EN_RAILWAY and ".up.railway.app" not in _hosts:
    _hosts.append(".up.railway.app")
ALLOWED_HOSTS = _hosts

# CSRF trusted origins (obligatorio en Railway con HTTPS)
_csrf = [
    o.strip()
    for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]
if _railway_domain:
    _origin = f"https://{_railway_domain}"
    if _origin not in _csrf:
        _csrf.append(_origin)
CSRF_TRUSTED_ORIGINS = _csrf

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "apps.usuarios",
    "apps.clientes",
    "apps.inventario",
    "apps.agenda",
    "apps.facturacion",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "config.marca.contexto_marca",
                "apps.usuarios.context_processors.contexto_app",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Base de datos:
# 1) Si existe DATABASE_URL (formato Supabase / Railway) -> PostgreSQL con pool y SSL
# 2) Si existen DB_NAME + DB_USER + DB_PASSWORD -> PostgreSQL con pool y SSL
# 3) De lo contrario -> SQLite local (db.sqlite3)
def _pg_options(sslmode="require"):
    return {
        "sslmode": sslmode,
        "connect_timeout": 10,
        "pool": {
            "min_size": 1,
            "max_size": 4,
            "timeout": 15,
            "max_idle": 300,
            "check": comprobar_conexion,
        },
    }


_db_url = os.environ.get("DATABASE_URL", "").strip()
_db_name = os.environ.get("DB_NAME", "").strip()

if _db_url:
    parsed = urlparse(_db_url)
    qs = parse_qs(parsed.query)
    sslmode = qs.get("sslmode", ["require"])[0]
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")) or "postgres",
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 5432),
            "OPTIONS": _pg_options(sslmode),
        }
    }
elif _db_name and os.environ.get("DB_USER"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _db_name,
            "USER": os.environ["DB_USER"],
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "OPTIONS": _pg_options(os.environ.get("DB_SSLMODE", "require")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "usuarios.Usuario"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 6}},
]

LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

if DEBUG:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
    # Railway termina SSL en su proxy externo (evita ERR_TOO_MANY_REDIRECTS)
    SECURE_SSL_REDIRECT = False
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "usuarios:login"
LOGIN_REDIRECT_URL = "usuarios:dashboard"
LOGOUT_REDIRECT_URL = "usuarios:login"

MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
