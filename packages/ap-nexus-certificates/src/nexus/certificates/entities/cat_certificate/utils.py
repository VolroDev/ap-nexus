"""Шифрування паролів сертифікатів ключем NEXUS_PASSWORD_KEY."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext as _

MASK = "••••"


# Створює шифратор із ключа в налаштуваннях; без правильного ключа зупиняє роботу.
def _cipher() -> Fernet:
    key = getattr(settings, "NEXUS_PASSWORD_KEY", "")
    if not key:
        raise ImproperlyConfigured(
            _("NEXUS_PASSWORD_KEY is not set. Run: manage.py generate_password_key")
        )
    try:
        return Fernet(key)
    except ValueError as exc:
        raise ImproperlyConfigured(_("NEXUS_PASSWORD_KEY has a wrong format.")) from exc


# Шифрує пароль для запису в базу.
def encrypt_password(password: str) -> str:
    return _cipher().encrypt(password.encode()).decode()


# Розшифровує пароль; None означає, що його зашифровано іншим ключем.
def decrypt_password(token: str) -> str | None:
    try:
        return _cipher().decrypt(token.encode()).decode()
    except InvalidToken:
        return None


# Ховає пароль у тексті: деякі видавці дублюють його в імені сертифіката.
def mask_password(text: str, password: str | None) -> str:
    return text.replace(password, MASK) if password else text
