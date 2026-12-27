from cryptography.fernet import Fernet
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Друкує новий ключ NEXUS_PASSWORD_KEY для файлу .env"

    # Лише друкує ключ: у файл його записує людина.
    def handle(self, *args, **options):
        self.stdout.write(f"NEXUS_PASSWORD_KEY={Fernet.generate_key().decode()}")
