from __future__ import annotations

from .models import Certificate
from .repositories import CertificateRepository
from .types import CertificateData
from .utils import decrypt_password, encrypt_password, mask_password


class CertificateService:
    """Запис сертифікатів у довідник і доступ до паролів."""

    def __init__(self, repository: CertificateRepository | None = None) -> None:
        self.repository = repository or CertificateRepository()

    # Створює або оновлює елемент за відбитком. Повертає (елемент, чи створено).
    # Назва, код платника й контрагент, заповнені людиною, не перезаписуються.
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
        certificate.payer_code = certificate.payer_code or data.payer_code
        self.link_counterparty(certificate)

        certificate.full_clean()
        certificate.save()
        return certificate, created

    # Підставляє залізничного контрагента за ЄДРПОУ, якщо його ще не вказано.
    def link_counterparty(self, certificate: Certificate) -> None:
        if certificate.rail_counterparty_id is None:
            certificate.rail_counterparty = self.repository.find_rail_counterparty(
                certificate.company_reg_number
            )

    # Повертає пароль; None, якщо його немає або ключ шифрування інший.
    def get_password(self, certificate: Certificate) -> str | None:
        if not certificate.encrypted_password:
            return None
        return decrypt_password(certificate.encrypted_password)
