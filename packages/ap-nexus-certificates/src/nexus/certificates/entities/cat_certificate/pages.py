from ap.engine.entities.file_import.pages import ImportPage
from django.core.exceptions import PermissionDenied


class CertificateImportPage(ImportPage):
    """Сторінка імпорту архівів; потрібне право додавати сертифікати."""

    # Перевіряє право до будь-якої обробки запиту.
    def dispatch(self, request, *args, **kwargs):
        if not request.user.has_perm("nexus_certificates.add_certificate"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
