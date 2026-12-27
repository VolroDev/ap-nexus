from ap.engine.apps import BaseAppConfig
from django.utils.translation import gettext_lazy as _


class NexusCertificatesConfig(BaseAppConfig):
    default = True
    default_auto_field = "django.db.models.BigAutoField"
    name = "nexus.certificates"
    label = "nexus_certificates"
    verbose_name = _("Nexus: certificates")

    # Підключає імпорт архівів до довідника після завантаження всіх моделей.
    def ready(self) -> None:
        super().ready()
        from nexus.certificates.entities.cat_certificate import models
        from nexus.certificates.entities.cat_certificate.admin import CertificateAdmin
        from nexus.certificates.plugins import CertificateArchivePlugin

        # Без models_module Django після migrate не створює права доступу (перегляд,
        # зміна, паролі), бо в застосунку немає models.py: моделі лежать в entities/.
        self.models_module = models

        CertificateAdmin.register_plugin(
            CertificateArchivePlugin, registration_id="nexus_certificate_archive"
        )
