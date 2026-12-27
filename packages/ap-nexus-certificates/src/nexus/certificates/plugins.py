from ap.engine.entities.file_import.plugins import ImportPlugin
from django.utils.translation import gettext_lazy as _
from nexus.certificates.features.import_archive import CertificateArchiveImporter


class CertificateArchivePlugin(ImportPlugin):
    """Кнопка імпорту архівів у списку довідника."""

    config_key = "nexus_certificate_archive"
    importer = CertificateArchiveImporter
    slug = "certificate_archive"
    title = _("Import archives")
    icon = "upload_file"
    allowed_extensions = [".zip"]
