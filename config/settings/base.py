"""Налаштування ap-nexus. Секрети беруться лише зі змінних оточення або .env."""

import os
from pathlib import Path

# Рушій читає назву поля м'якого видалення ще під час завантаження застосунків.
SAFE_DELETE_FIELD_NAME = "is_deleted"

from ap.engine.utils.config import resolve_package_settings
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = [h for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h]

# Ключ шифрування паролів сертифікатів: manage.py generate_password_key
NEXUS_PASSWORD_KEY = os.environ.get("NEXUS_PASSWORD_KEY", "")

resolve_package_settings(["ap.engine", "nexus.certificates"], globals())
INSTALLED_APPS = [
    *INSTALLED_APPS,  # noqa: F821 - заповнює resolve_package_settings
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_countries",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "ap.engine.middleware.session_tracker.ActiveSessionMiddleware",
    "ap.engine.middleware.exceptions.ExceptionMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "hijack.middleware.HijackUserMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
X_FRAME_OPTIONS = "SAMEORIGIN"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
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

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "uk"
LANGUAGES = [("uk", _("Ukrainian")), ("en", _("English"))]
TIME_ZONE = "Europe/Kyiv"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "dbbackup": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(BASE_DIR / "backups")},
    },
}

CONSTANCE_BACKEND = "constance.backends.database.DatabaseBackend"

LOCATION_FIELD = {
    "map.provider": "openstreetmap",
    "search.provider": "nominatim",
}

UNFOLD = {
    "SITE_TITLE": "AP Nexus",
    "SITE_HEADER": "AP Nexus",
    "SITE_SYMBOL": "hub",
    "SHOW_LANGUAGES": True,
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "Nexus",
                "items": [
                    {
                        "title": _("Certificates"),
                        "icon": "badge",
                        "link": reverse_lazy(
                            "admin:nexus_certificates_certificate_changelist"
                        ),
                        "permission": lambda request: request.user.has_perm(
                            "nexus_certificates.view_certificate"
                        ),
                    },
                    {
                        "title": _("Rail counterparties"),
                        "icon": "apartment",
                        "link": reverse_lazy(
                            "admin:rail_core_catalogs_railcounterparty_changelist"
                        ),
                        "permission": lambda request: request.user.has_perm(
                            "rail_core_catalogs.view_railcounterparty"
                        ),
                    },
                ],
            },
        ],
    },
    "STYLES": [lambda request: "/static/ap/css/scrollbar.css"],
    "SCRIPTS": [
        lambda request: "/static/ap/js/sdk/dialogs.js",
        lambda request: "/static/ap/js/sdk/extensionSdk.js",
    ],
}
