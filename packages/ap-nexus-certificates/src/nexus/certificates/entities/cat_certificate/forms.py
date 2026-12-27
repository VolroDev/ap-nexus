from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from .exceptions import PayerCodeConflictError
from .services import CertificateService


class CertificateForm(forms.ModelForm):
    """Форма сертифіката: код платника визначає залізничного контрагента."""

    # Пояснює біля поля, що саме станеться після збереження.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "payer_code" in self.fields:
            self.fields["payer_code"].help_text = _(
                "Unique code of one UZ contract. The rail counterparty is found by it or created."
            )

    # Не дає зберегти код, який уже належить контрагенту іншої організації.
    def clean_payer_code(self):
        code = self.cleaned_data["payer_code"].strip()
        try:
            CertificateService().find_counterparty(
                code, self.instance.company_reg_number
            )
        except PayerCodeConflictError as exc:
            raise forms.ValidationError(str(exc)) from exc
        return code
