"""Noesis settings.

Everything that changes between installs comes from environment variables
(see .env.example). Data (database + uploaded files) lives in NOESIS_DATA_DIR,
which is the single Docker volume.
"""
import os
import secrets
import sys
from pathlib import Path

from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent
VERSION = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()


def env(name, default=None):
    return os.environ.get(f"NOESIS_{name}", default)


def env_bool(name, default=False):
    return env(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


RUNNING_TESTS = len(sys.argv) > 1 and sys.argv[1] == "test"

DATA_DIR = Path(env("DATA_DIR", BASE_DIR / "data")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _secret_key():
    """Use NOESIS_SECRET_KEY, or generate one once and keep it in the data dir."""
    if env("SECRET_KEY"):
        return env("SECRET_KEY")
    path = DATA_DIR / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(50), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


SECRET_KEY = _secret_key()
DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = [h.strip() for h in env("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "common",
    "accounts",
    "contacts",
    "inventory",
    "tickets",
    "knowledge",
    "reminders",
    "transfer",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    # Pages compressed: a list is ~160 KB of HTML, ~20 KB gzipped, which matters on a phone. Django's GZip
    # pads each response at random against BREACH-style guessing of the CSRF token.
    "django.middleware.gzip.GZipMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.FirstRunMiddleware",
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "accounts.middleware.UserPreferencesMiddleware",
    "common.middleware.FreshPagesMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "accounts.access.HonoraryAccessMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "common.context.app_info",
            ],
        },
    },
]

# Database: SQLite in the data dir by default; PostgreSQL when NOESIS_DB=postgres.
if env("DB", "sqlite") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", "noesis"),
            "USER": env("DB_USER", "noesis"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "db"),
            "PORT": env("DB_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": DATA_DIR / "noesis.sqlite3",
            "OPTIONS": {"init_command": "PRAGMA journal_mode=WAL;"},
        }
    }

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["accounts.backends.EmailOrUsernameBackend"]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = env("LANGUAGE", "pt")
LANGUAGES = [("pt", _("Português")), ("en", _("English"))]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = env("TIME_ZONE", "Atlantic/Cape_Verde")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Only what browsers load. static/src holds the Tailwind sources, which are built into static/build.
STATICFILES_DIRS = [(d, BASE_DIR / "static" / d) for d in ("build", "js", "vendor", "img")]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        # Hashed, compressed files in production; plain ones while developing or running tests.
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        if DEBUG or RUNNING_TESTS
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}

# Uploaded files are never served directly: common.views.serve_attachment checks login.
MEDIA_ROOT = DATA_DIR / "files"
IMPORT_DIR = DATA_DIR / "imports"  # files waiting between an import preview and its confirmation
MEDIA_URL = "/files/"
UPLOAD_MAX_BYTES = int(float(env("UPLOAD_MAX_MB", "10")) * 1024 * 1024)
DATA_UPLOAD_MAX_MEMORY_SIZE = UPLOAD_MAX_BYTES + 1024 * 1024
IMAGE_WEBP_QUALITY = int(env("IMAGE_WEBP_QUALITY", "82"))

ORG_NAME = env("ORG_NAME", "Gabinete de Informática")

# Phone numbers (common/phones.py): the country code shown before national numbers, and what a
# direct line looks like: the office prefix and then the extension, which is the part kept.
PHONE_COUNTRY_CODE = env("PHONE_COUNTRY_CODE", "238")
PHONE_DIRECT_LINE = env("PHONE_DIRECT_LINE", r"333(4\d{3})")

SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
# Own cookie names: browsers share cookies between ports of one host, so another Django app on
# localhost would otherwise overwrite Noesis's "csrftoken" and every form would fail with 403.
SESSION_COOKIE_NAME = "noesis_session"
CSRF_COOKIE_NAME = "noesis_csrftoken"
# A form whose security token went stale shows "page expired" instead of Django's bare 403.
CSRF_FAILURE_VIEW = "common.views.csrf_failure"
SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", False)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if env_bool("BEHIND_PROXY", False) else None
# For being reachable from the internet (Tailscale Funnel; docs in README "From the internet"): HTTPS only
# for a year once NOESIS_HSTS_SECONDS is set, and the usual headers. The login slows down guessing
# (accounts/throttle.py). Search engines are asked not to index anything (common/middleware.py).
SECURE_HSTS_SECONDS = int(env("HSTS_SECONDS", "0"))
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}
