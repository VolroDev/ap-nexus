from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from django.utils.translation import gettext_lazy as _
from django_enum.choices import TextChoices

# За скільки днів до завершення сертифікат вважається таким, що скоро мине.
WARN_DAYS = 30


class CertificateStatus(TextChoices):
    """Стан сертифіката. Не зберігається, а рахується за строком дії."""

    ACTIVE = "active", _("Active")
    EXPIRING = "expiring", _("Expires soon")
    EXPIRED = "expired", _("Expired")
    NOT_STARTED = "not_started", _("Not valid yet")


@dataclass(frozen=True)
class CertificateData:
    """Реквізити сертифіката з будь-якого джерела (архів або база NexusCert)."""

    fingerprint: str
    valid_from: date
    valid_to: date
    serial_number: str = ""
    company_reg_number: str = ""
    organization: str = ""
    common_name: str = ""
    issuer: str = ""
    payer_code: str = ""
    password: str | None = None
