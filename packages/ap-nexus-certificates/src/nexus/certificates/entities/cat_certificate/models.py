from __future__ import annotations

from datetime import date, timedelta

from ap.engine.entities.cat.models import CatalogModel  # arch-ignore: ARCH003
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .types import WARN_DAYS, CertificateStatus


class Certificate(CatalogModel):
    """Клієнтський сертифікат. Файл .pfx і закритий ключ не зберігаються."""

    rail_counterparty = models.ForeignKey(
        "rail_core_catalogs.RailCounterparty",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificates",
        verbose_name=_("Rail counterparty"),
    )
    company_reg_number = models.CharField(
        _("EDRPOU"), max_length=10, blank=True, default="", db_index=True
    )
    payer_code = models.CharField(
        _("UZ payer code"), max_length=20, blank=True, default=""
    )
    valid_from = models.DateField(_("Valid from"))
    valid_to = models.DateField(_("Valid to"), db_index=True)
    serial_number = models.CharField(
        _("Serial number"), max_length=60, blank=True, default=""
    )
    common_name = models.CharField(
        _("Name in the certificate"), max_length=255, blank=True, default=""
    )
    issuer = models.CharField(_("Issuer"), max_length=255, blank=True, default="")
    fingerprint = models.CharField(
        _("SHA-256 fingerprint"), max_length=64, unique=True, editable=False
    )
    encrypted_password = models.TextField(
        _("Encrypted password"), blank=True, default="", editable=False
    )

    class Meta:
        verbose_name = _("Certificate")
        verbose_name_plural = _("Certificates")
        ordering = ["valid_to", "name"]
        permissions = [
            ("view_certificate_password", _("Can view certificate passwords")),
        ]

    # Визначає стан на вказану дату (за замовчуванням на сьогодні).
    def get_status(self, today: date | None = None) -> CertificateStatus:
        today = today or timezone.localdate()
        if self.valid_to < today:
            return CertificateStatus.EXPIRED
        if self.valid_from > today:
            return CertificateStatus.NOT_STARTED
        if self.valid_to <= today + timedelta(days=WARN_DAYS):
            return CertificateStatus.EXPIRING
        return CertificateStatus.ACTIVE
