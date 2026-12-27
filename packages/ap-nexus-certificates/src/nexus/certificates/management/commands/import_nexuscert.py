from pathlib import Path

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.management.base import BaseCommand, CommandError
from nexus.certificates.connectors.nexuscert_db import default_db_path
from nexus.certificates.features.import_nexuscert import ImportNexusCertUseCase


class Command(BaseCommand):
    help = "Переносить записи NexusCert у довідник сертифікатів"

    # Параметри: шлях до бази та пробний запуск.
    def add_arguments(self, parser):
        parser.add_argument("--db", type=Path, default=default_db_path())
        parser.add_argument(
            "--dry-run", action="store_true", help="нічого не записувати"
        )

    # Запускає перенесення й друкує підсумок без паролів.
    def handle(self, *args, **options):
        path, dry_run = options["db"], options["dry_run"]
        if not path.is_file():
            raise CommandError(f"Базу NexusCert не знайдено: {path}")
        try:
            report = ImportNexusCertUseCase().execute(path, dry_run=dry_run)
        except (ImproperlyConfigured, ValidationError) as exc:
            raise CommandError(f"Нічого не записано. {exc}") from exc

        if dry_run:
            self.stdout.write(self.style.WARNING("Пробний запуск, база не змінена"))
        self.stdout.write(f"Створено: {report.created}, оновлено: {report.updated}")
        for title, names in (
            ("Без пароля (завантаж архів ще раз)", report.without_password),
            (
                "Без коду платника УЗ (вкажи його в довіднику)",
                report.without_payer_code,
            ),
            ("Організацію не створено: перевір ЄДРПОУ", report.without_organization),
            ("Код платника зайнятий іншим контрагентом", report.conflicts),
        ):
            if names:
                self.stdout.write(f"{title}: {len(names)}")
                for name in names:
                    self.stdout.write(f"  - {name}")
