from __future__ import annotations

import zipfile

from django.db import transaction
from django.http import HttpRequest
from django.utils.translation import gettext as _
from nexus.certificates.connectors.pfx_archive import read_archive
from nexus.certificates.entities.cat_certificate.services import CertificateService


class CertificateArchiveImporter:
    """Імпорт одного ZIP-архіву: викликається зі сторінки імпорту довідника."""

    def __init__(self, service: CertificateService | None = None) -> None:
        self.service = service or CertificateService()

    # Записує всі сертифікати архіву. Пароль у результат не потрапляє.
    def process_file(
        self, filename: str, content: bytes, request: HttpRequest | None = None
    ) -> dict[str, object]:
        try:
            certificates, errors = read_archive(content)
        except zipfile.BadZipFile as exc:
            raise ValueError(_("This is not a ZIP archive.")) from exc
        if not certificates:
            raise ValueError("; ".join(errors))

        messages: list[str] = []
        with transaction.atomic():
            for data in certificates:
                certificate, created = self.service.save_from_data(data)
                action = _("created") if created else _("updated")
                messages.append(
                    f"{certificate.name} ({certificate.valid_to:%d.%m.%Y}): {action}"
                )
        return {"message": "; ".join(messages + errors)}
