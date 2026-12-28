"""Django settings for the SyRH backend (SIRH de l'ARPTC).

Configuration comes from environment variables, loaded from backend/.env in
development. See backend/.env.example for the expected keys.
"""

import sys
import tempfile
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, []),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")
# Cookies travel over HTTPS only, except in development. A test server on the
# local network without HTTPS sets DJANGO_SECURE_COOKIES=False (see docs/deployment.md).
SECURE_COOKIES = env.bool("DJANGO_SECURE_COOKIES", default=not DEBUG)

# test, formation or production (production D3): the first two say so on every page.
SYRH_ENVIRONNEMENT = env("SYRH_ENVIRONNEMENT", default="developpement" if DEBUG else "production")
if not DEBUG:
    # nginx holds the certificate and always writes this header itself (production D2).
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    # nginx also sends HTTP to HTTPS and tells the browsers to remember it.
    SILENCED_SYSTEM_CHECKS = ["security.W004", "security.W008"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "django_tasks_db",
    "apps.accounts",
    "apps.core",
    "apps.audit",
    "apps.referentiels",
    "apps.agents",
    "apps.validations",
    "apps.stagiaires",
    "apps.journaliers",
    "apps.paie",
    "apps.social",
    "apps.formation",
    "apps.editions",
    "apps.listes",
    "apps.alertes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "apps.accounts.middleware.terminer_les_sessions_inactives",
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
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# PostgreSQL only: DATABASE_URL=postgres://user:password@host:port/name
DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"

# Session cookie + CSRF, no token in the browser. The session cookie is hidden
# from JavaScript; the CSRF cookie is readable so the SPA can echo it back in
# the X-CSRFToken header. Both travel over HTTPS only (SECURE_COOKIES).
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = SECURE_COOKIES
# Signed out after so many minutes without activity, and after twelve hours whatever is done
# (hardening D8).
SYRH_INACTIVITE = env.int("SYRH_INACTIVITE", default=30)
SESSION_COOKIE_AGE = 12 * 60 * 60
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = SECURE_COOKIES

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# French first: no LocaleMiddleware, so every message (API validation errors
# included) is in French whatever language the browser asks for.
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Kinshasa"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Scanned supporting documents (document storage D7 to D9, D12). Every file is
# encrypted with Fernet before it reaches the disk, under a directory no URL
# serves; only the authenticated documents endpoints read it back. The first key
# encrypts, all of them decrypt (key rotation); system check core.E002 refuses to
# start without a valid one. A test run gets a throwaway key and directory.
TESTING = sys.argv[1:2] == ["test"]
# The code of a phone for the sensitive profiles (hardening D2, D11).
SYRH_DOUBLE_AUTHENTIFICATION = env.bool(
    "SYRH_DOUBLE_AUTHENTIFICATION", default=not DEBUG and not TESTING
)
SYRH_DOCUMENT_KEYS = env.list("SYRH_DOCUMENT_KEYS", default=[])
# The address users open SyRH at: links in the emails (notifications D12).
SYRH_URL = env("SYRH_URL", default="http://localhost:5173")
SYRH_DOCUMENT_ROOT = Path(env("SYRH_DOCUMENT_ROOT", default=str(BASE_DIR / "var" / "documents")))
if TESTING:
    from cryptography.fernet import Fernet

    SYRH_DOCUMENT_KEYS = [Fernet.generate_key().decode()]
    SYRH_DOCUMENT_ROOT = Path(tempfile.mkdtemp(prefix="syrh-documents-"))

# The daily backup (docs/deployment.md): its folder, the file of the passphrase that encrypts the
# database, and the copy on another site, as rsync writes it (user@host:/path).
SYRH_SAUVEGARDE_DOSSIER = env("SYRH_SAUVEGARDE_DOSSIER", default="")
SYRH_SAUVEGARDE_PHRASE = env("SYRH_SAUVEGARDE_PHRASE", default="")
SYRH_SAUVEGARDE_DISTANTE = env("SYRH_SAUVEGARDE_DISTANTE", default="")

# No request body above 50 Mo, the highest value of the size limit parameter (D12).
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024

# Background tasks (alert engine D1): Django's Tasks framework, queued in PostgreSQL by
# django-tasks-db and executed by its db_worker command (systemd unit syrh-worker). Tests
# run every task at once.
TASKS = {
    "default": {
        "BACKEND": (
            "django.tasks.backends.immediate.ImmediateBackend"
            if TESTING
            else "django_tasks_db.DatabaseBackend"
        ),
        "QUEUES": ["default"],
    },
}


def mailer(url: str) -> dict:
    """A MAILERS entry from an EMAIL_URL (notifications D13): smtp+tls://user:password@host:587,
    smtp+ssl://... for SSL; the console backend, which prints the emails in the worker's log,
    without one."""
    config = environ.Env.email_url_config(url)
    entry = {"BACKEND": config["EMAIL_BACKEND"]}
    if config["EMAIL_BACKEND"].endswith("smtp.EmailBackend"):
        entry["OPTIONS"] = {
            "host": config.get("EMAIL_HOST", ""),
            "port": config.get("EMAIL_PORT") or 25,
            "username": config.get("EMAIL_HOST_USER", ""),
            "password": config.get("EMAIL_HOST_PASSWORD", ""),
            "use_tls": bool(config.get("EMAIL_USE_TLS")),
            "use_ssl": bool(config.get("EMAIL_USE_SSL")),
            # A mail server that does not answer must not hold the worker.
            "timeout": 30,
        }
    return entry


# SyRH's own settings when saved in « Messagerie », else EMAIL_URL (payslips by email D1, D5).
MAILERS = {
    "default": {
        "BACKEND": "apps.core.messagerie.Backend",
        "OPTIONS": {"repli": mailer(env("EMAIL_URL", default="consolemail://"))},
    }
}
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="SyRH <syrh@localhost>")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}
