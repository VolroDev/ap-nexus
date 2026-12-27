from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction
from nexus.certificates.connectors.nexuscert_db import read_nexuscert
from nexus.certificates.entities.cat_certificate.services import CertificateService


@dataclass
class NexusCertReport:
    """Підсумок перенесення."""

    created: int = 0
    updated: int = 0
    without_password: list[str] = field(default_factory=list)
    without_counterparty: list[str] = field(default_factory=list)


class ImportNexusCertUseCase:
    """Переносить записи NexusCert у довідник. Повторний запуск дублів не створює."""

    def __init__(self, service: CertificateService | None = None) -> None:
        self.service = service or CertificateService()

    # Усе або нічого: помилка в одному записі скасовує перенесення. dry_run теж.
    @transaction.atomic
    def execute(self, path: Path, *, dry_run: bool = False) -> NexusCertReport:
        report = NexusCertReport()
        for data in read_nexuscert(path):
            certificate, created = self.service.save_from_data(data)
            report.created += created
            report.updated += not created
            if data.password is None:
                report.without_password.append(str(certificate))
            if certificate.rail_counterparty_id is None:
                report.without_counterparty.append(str(certificate))
        if dry_run:
            transaction.set_rollback(True)
        return report
