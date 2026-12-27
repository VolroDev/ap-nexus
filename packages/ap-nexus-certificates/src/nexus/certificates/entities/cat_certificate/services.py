from __future__ import annotations

from django.utils.translation import gettext as _
from rail.catalogs.entities.cat_rail_counterparty.models import (  # arch-ignore: ARCH003
    RailCounterparty,
)

from .exceptions import PayerCodeConflictError
from .models import Certificate
from .repositories import CertificateRepository
from .types import CertificateData
from .utils import decrypt_password, encrypt_password, mask_password


class CertificateService:
    """Запис сертифікатів у довідник і доступ до паролів."""

    def __init__(self, repository: CertificateRepository | None = None) -> None:
        self.repository = repository or CertificateRepository()

    # Створює або оновлює елемент за відбитком. Повертає (елемент, чи створено).
    # Назва й код платника, заповнені людиною, не перезаписуються.
    def save_from_data(self, data: CertificateData) -> tuple[Certificate, bool]:
        certificate = self.repository.find(data.fingerprint)
        created = certificate is None
        if certificate is None:
            certificate = Certificate(fingerprint=data.fingerprint)

        # Видавець може дублювати пароль в імені. Якщо пароль невідомий, сховати його
        # неможливо, тому таке ім'я взагалі не записуємо.
        common_name = (
            mask_password(data.common_name, data.password) if data.password else ""
        )
        certificate.company_reg_number = data.company_reg_number
        certificate.valid_from = data.valid_from
        certificate.valid_to = data.valid_to
        certificate.serial_number = data.serial_number
        certificate.issuer = data.issuer
        if data.password:
            certificate.common_name = common_name
            certificate.encrypted_password = encrypt_password(data.password)

        auto_names = {"", certificate.common_name, data.company_reg_number}
        if certificate.name in auto_names:
            certificate.name = (
                data.organization or data.company_reg_number or common_name
            )[:100] or data.serial_number
        certificate.payer_code = certificate.payer_code or data.payer_code.strip()
        try:
            self.link_counterparty(certificate)
        except PayerCodeConflictError:
            # Сертифікат важливіший за зв'язок: записуємо його без контрагента.
            certificate.rail_counterparty = None

        certificate.full_clean()
        certificate.save()
        return certificate, created

    # Шукає контрагента за кодом платника. None, якщо такого коду ще немає.
    # Один ЄДРПОУ може мати кілька контрагентів, тому за ним пошук не ведеться.
    def find_counterparty(
        self, payer_code: str, company_reg_number: str
    ) -> RailCounterparty | None:
        if not payer_code:
            return None
        found = self.repository.find_by_payer_code(payer_code)
        if not found:
            return None
        if len(found) > 1:
            raise PayerCodeConflictError(
                _("Several rail counterparties have the payer code %(code)s.")
                % {"code": payer_code}
            )
        owner_codes = self.repository.get_owner_codes(found[0])
        if owner_codes and company_reg_number and company_reg_number not in owner_codes:
            raise PayerCodeConflictError(
                _("The payer code %(code)s belongs to another organization: %(name)s.")
                % {"code": payer_code, "name": found[0]}
            )
        return found[0]

    # Ставить контрагента за кодом платника; якщо такого немає, створює його.
    def link_counterparty(self, certificate: Certificate) -> None:
        code = certificate.payer_code
        certificate.rail_counterparty = None
        if not code:
            return
        certificate.rail_counterparty = self.find_counterparty(
            code, certificate.company_reg_number
        ) or self.repository.create_rail_counterparty(
            certificate.name,
            code,
            self.repository.get_or_create_organization(
                certificate.company_reg_number, certificate.name
            ),
        )

    # Повертає пароль; None, якщо його немає або ключ шифрування інший.
    def get_password(self, certificate: Certificate) -> str | None:
        if not certificate.encrypted_password:
            return None
        return decrypt_password(certificate.encrypted_password)
