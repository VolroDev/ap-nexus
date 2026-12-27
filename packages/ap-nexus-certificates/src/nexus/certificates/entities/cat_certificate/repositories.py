from __future__ import annotations

from datetime import date, timedelta

from django.db.models import QuerySet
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

    # Шукає залізничного контрагента за ЄДРПОУ. Якщо їх кілька, вибір за людиною.
    def find_rail_counterparty(self, code: str) -> RailCounterparty | None:
        if not code:
            return None
        found = list(
            RailCounterparty.objects.filter(counterparty__company_reg_number=code)[:2]
        )
        return found[0] if len(found) == 1 else None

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
