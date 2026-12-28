from __future__ import annotations

from datetime import date, timedelta

from accounting.core.entities.cat_counterparty.models import (  # arch-ignore: ARCH003
    Counterparty,
)
from django.core.exceptions import ValidationError
from django.db.models import Q, QuerySet
from rail.catalogs.entities.cat_rail_counterparty.models import (  # arch-ignore: ARCH003
    RailCounterparty,
)

from .models import Certificate
from .types import WARN_DAYS, CertificateStatus


class CertificateRepository:
    """Усі запити до бази для довідника сертифікатів."""

    # Шукає сертифікат за відбитком, зокрема й позначений на видалення.
    def find(self, fingerprint: str) -> Certificate | None:
        return Certificate.all_objects.filter(fingerprint=fingerprint).first()

    # Шукає залізничних контрагентів за кодом платника УЗ (у нормі він один):
    # у його платіжних даних ap-rail та в уже записаних сертифікатах.
    def find_by_payer_code(self, code: str) -> list[RailCounterparty]:
        return list(
            RailCounterparty.objects.filter(
                Q(payerdata__data_code=code) | Q(certificates__payer_code=code)
            )
            .select_related("counterparty")
            .distinct()[:2]
        )

    # Повертає коди організації контрагента. Якщо організацію не вказано,
    # бере їх з його сертифікатів.
    def get_owner_codes(self, rail_counterparty: RailCounterparty) -> set[str]:
        owner = rail_counterparty.counterparty
        if owner is not None:
            codes = {owner.company_reg_number, owner.TIN}
        else:
            codes = set(
                Certificate.objects.filter(
                    rail_counterparty=rail_counterparty
                ).values_list("company_reg_number", flat=True)
            )
        return codes - {None, ""}

    # Повертає організацію за ЄДРПОУ (8 цифр) або ІПН (10 цифр), за потреби створює.
    # None, якщо код неправильний або організацію позначено на видалення.
    def get_or_create_organization(self, code: str, name: str) -> Counterparty | None:
        # Перелік беремо з поля моделі: у різних версіях ap-accounting-core
        # він лежить у різних модулях.
        counterparty_type = Counterparty._meta.get_field("counterparty_type").enum
        if len(code) == 10:
            fields = {"TIN": code}
            kind = counterparty_type.PHYSICAL
        else:
            fields = {"company_reg_number": code}
            kind = counterparty_type.LEGAL
        if not code:
            return None
        found = Counterparty.all_objects.filter(**fields).first()
        if found is not None:
            return None if found.is_deleted else found
        organization = Counterparty(name=name[:100], counterparty_type=kind, **fields)
        try:
            organization.full_clean()
        except ValidationError:
            return None
        organization.save()
        return organization

    # Створює залізничного контрагента. Код додано до назви, щоб розрізняти
    # контрагентів однієї організації. PayerData тут не заповнюємо: ap-rail вимагає
    # для неї ще рахунок, IBAN і код залізниці, а їх у сертифікаті немає.
    def create_rail_counterparty(
        self, name: str, payer_code: str, organization: Counterparty | None
    ) -> RailCounterparty:
        suffix = f" ({payer_code})"
        return RailCounterparty.objects.create(
            name=name[: 100 - len(suffix)] + suffix,
            full_name=name,
            counterparty=organization,
        )

    # Відбирає сертифікати за станом; умови мають збігатися з Certificate.get_status().
    @staticmethod
    def filter_by_status(
        queryset: QuerySet[Certificate], status: str, today: date
    ) -> QuerySet[Certificate]:
        soon = today + timedelta(days=WARN_DAYS)
        started = queryset.filter(valid_from__lte=today, valid_to__gte=today)
        match status:
            case CertificateStatus.EXPIRED:
                return queryset.filter(valid_to__lt=today)
            case CertificateStatus.NOT_STARTED:
                return queryset.filter(valid_from__gt=today, valid_to__gte=today)
            case CertificateStatus.EXPIRING:
                return started.filter(valid_to__lte=soon)
            case CertificateStatus.ACTIVE:
                return started.filter(valid_to__gt=soon)
        return queryset
