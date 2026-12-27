from __future__ import annotations

from ap.engine.entities.cat.admin import CatalogModelAdmin
from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from .forms import CertificateForm
from .models import Certificate
from .pages import CertificateImportPage
from .repositories import CertificateRepository
from .services import CertificateService
from .types import CertificateStatus


class CertificateStatusFilter(admin.SimpleListFilter):
    title = _("Status")
    parameter_name = "status"

    # Перелік станів для відбору.
    def lookups(self, request, model_admin):
        return CertificateStatus.choices

    # Застосовує вибраний стан на сьогоднішню дату.
    def queryset(self, request, queryset):
        return CertificateRepository.filter_by_status(
            queryset, self.value() or "", timezone.localdate()
        )


@admin.register(Certificate)
class CertificateAdmin(CatalogModelAdmin):
    form = CertificateForm
    import_page_class = CertificateImportPage

    list_display = [
        "name",
        "company_reg_number",
        "payer_code",
        "valid_from",
        "valid_to",
        "show_status",
        "rail_counterparty",
        "issuer",
    ]
    list_filter = [
        CertificateStatusFilter,
        ("payer_code", admin.EmptyFieldListFilter),
    ]
    list_select_related = ["rail_counterparty"]
    search_fields = [
        "name",
        "company_reg_number",
        "payer_code",
        "serial_number",
        "common_name",
    ]
    # Реквізити з сертифіката лише для читання: їх змінює тільки імпорт.
    readonly_fields = [
        "rail_counterparty",
        "company_reg_number",
        "valid_from",
        "valid_to",
        "status_text",
        "serial_number",
        "common_name",
        "issuer",
        "fingerprint",
        "show_password",
    ]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "name",
                    "payer_code",
                    "rail_counterparty",
                    "company_reg_number",
                    ("valid_from", "valid_to", "status_text"),
                    "show_password",
                ]
            },
        ),
        (
            _("Certificate"),
            {
                "classes": ["tab"],
                "fields": ["serial_number", "common_name", "issuer", "fingerprint"],
            },
        ),
    ]

    # Вручну сертифікат не створюють: реквізити беруться з архіву.
    def has_add_permission(self, request):
        return False

    # Визначає контрагента за кодом платника перед записом.
    def save_model(self, request, obj, form, change):
        CertificateService().link_counterparty(obj)
        super().save_model(request, obj, form, change)

    # Ховає поле пароля від тих, хто не має окремого права.
    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if request.user.has_perm("nexus_certificates.view_certificate_password"):
            return fieldsets
        return [
            (
                title,
                {
                    **options,
                    "fields": [f for f in options["fields"] if f != "show_password"],
                },
            )
            for title, options in fieldsets
        ]

    # Показує стан кольоровою міткою.
    @display(
        description=_("Status"),
        label={
            CertificateStatus.ACTIVE.value: "success",
            CertificateStatus.EXPIRING.value: "warning",
            CertificateStatus.EXPIRED.value: "danger",
            CertificateStatus.NOT_STARTED.value: "info",
        },
    )
    def show_status(self, obj):
        status = obj.get_status()
        return status.value, status.label

    # Стан звичайним текстом: кольорова мітка працює лише у списку.
    @admin.display(description=_("Status"))
    def status_text(self, obj):
        return obj.get_status().label

    # Показує пароль згорнутим, щоб його не було видно одразу після відкриття.
    @admin.display(description=_("Password"))
    def show_password(self, obj):
        if not obj.encrypted_password:
            return "-"
        password = CertificateService().get_password(obj)
        if password is None:
            return _("Encrypted with another key: import the archive again")
        return format_html(
            "<details><summary>{}</summary><code>{}</code></details>",
            _("Show"),
            password,
        )
