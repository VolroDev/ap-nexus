import sqlite3
from datetime import date, timedelta

import pytest
from accounting.core.entities.cat_counterparty.models import Counterparty
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import connection
from django.urls import reverse
from nexus.certificates.entities.cat_certificate.exceptions import (
    PayerCodeConflictError,
)
from nexus.certificates.entities.cat_certificate.models import Certificate
from nexus.certificates.entities.cat_certificate.repositories import (
    CertificateRepository,
)
from nexus.certificates.entities.cat_certificate.services import CertificateService
from nexus.certificates.entities.cat_certificate.types import CertificateStatus
from nexus.certificates.features.import_archive import CertificateArchiveImporter
from rail.catalogs.entities.cat_rail_counterparty.models import RailCounterparty

PASSWORD = "Pa=ss<1>"
CODE = "11112222"
LIST_URL = "admin:nexus_certificates_certificate_changelist"

pytestmark = pytest.mark.django_db


# Імпортує архів і повертає записаний сертифікат.
def load(content):
    CertificateArchiveImporter().process_file("a.zip", content)
    return Certificate.objects.latest("created_at")


# Створює користувача з доступом до адмінки й переліченими правами.
def staff(*codenames):
    user = get_user_model().objects.create_user("u", password="p", is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    return user


# Створює базу у форматі NexusCert.
def nexuscert_db(path, rows, names=()):
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE certs (fingerprint TEXT PRIMARY KEY, edrpou TEXT, cert_org TEXT,"
        " cn TEXT, issuer TEXT, valid_from TEXT, valid_to TEXT, serial TEXT,"
        " password TEXT, payer_code TEXT NOT NULL DEFAULT '')"
    )
    db.execute("CREATE TABLE orgs (edrpou TEXT PRIMARY KEY, name TEXT)")
    db.executemany("INSERT INTO certs VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    db.executemany("INSERT INTO orgs VALUES (?,?)", names)
    db.commit()
    db.close()


def row(
    fingerprint="a" * 64,
    password=f"plain:{PASSWORD}",
    payer="777",
    valid_to="2027-05-01",
):
    return (
        fingerprint, CODE, "", f"client {PASSWORD}", "CA KPD-UZ",
        "2026-05-01", valid_to, "123456789012345678901234567890", password, payer,
    )  # fmt: skip


def test_archive_is_saved_and_password_is_nowhere_in_plain_text(archive):
    result = CertificateArchiveImporter().process_file("a.zip", archive)
    certificate = Certificate.objects.get()

    assert certificate.company_reg_number == CODE
    assert certificate.rail_counterparty is None
    assert CertificateService().get_password(certificate) == PASSWORD
    assert PASSWORD not in str(result)
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM nexus_certificates_certificate")
        assert PASSWORD not in str(cursor.fetchall())


def test_reimport_updates_and_keeps_manual_fields(archive):
    certificate = load(archive)
    certificate.name, certificate.payer_code = "Моя назва", "42"
    certificate.save()
    load(archive)

    certificate = Certificate.objects.get()
    assert (certificate.name, certificate.payer_code) == ("Моя назва", "42")


def test_reimport_of_deleted_certificate_does_not_fail(archive):
    load(archive).delete()
    CertificateArchiveImporter().process_file("a.zip", archive)
    assert Certificate.all_objects.count() == 1


@pytest.mark.parametrize("content", [b"not a zip", None])
def test_bad_archive_writes_nothing(make, content):
    content = content or make(text="Пароль: wrong")
    with pytest.raises(ValueError):
        CertificateArchiveImporter().process_file("a.zip", content)
    assert not Certificate.objects.exists()


def test_one_organization_has_counterparty_per_payer_code(tmp_path):
    path = tmp_path / "registry.db"
    rows = [
        row("a" * 64, payer="111"),
        row("b" * 64, payer="222"),
        row(
            "c" * 64, payer="111", valid_to="2028-05-01"
        ),  # продовження того ж договору
        row("d" * 64, payer=""),
    ]
    nexuscert_db(path, rows, [(CODE, "ТОВ Тест")])
    call_command("import_nexuscert", db=path)
    call_command("import_nexuscert", db=path)

    linked = {c.fingerprint[0]: c.rail_counterparty for c in Certificate.objects.all()}
    assert linked["a"] == linked["c"] != linked["b"]
    assert linked["d"] is None
    assert {c.name for c in RailCounterparty.objects.all()} == {
        "ТОВ Тест (111)",
        "ТОВ Тест (222)",
    }
    assert Counterparty.objects.get().company_reg_number == CODE


def test_wrong_code_gives_no_organization_but_still_protects_payer_code(make):
    # 12345670 не проходить перевірку контрольної цифри ЄДРПОУ.
    service = CertificateService()
    certificate = load(make(code="12345670"))
    certificate.payer_code = "111"
    service.link_counterparty(certificate)
    certificate.save()
    assert certificate.rail_counterparty.counterparty is None
    with pytest.raises(PayerCodeConflictError):
        service.find_counterparty("111", CODE)


def test_existing_ap_rail_counterparty_is_found_by_payer_data(archive):
    existing = RailCounterparty.objects.create(name="Наявний", full_name="Наявний")
    RailCounterparty.PayerData.objects.create(
        owner=existing, data_code="111", account="1", iban="UA1", railway_id="1"
    )
    certificate = load(archive)
    certificate.payer_code = "111"
    CertificateService().link_counterparty(certificate)
    assert certificate.rail_counterparty == existing
    assert RailCounterparty.objects.count() == 1


def test_payer_code_of_another_organization_is_rejected(client, make):
    service = CertificateService()
    first, second = load(make()), load(make(code="88887778"))
    first.payer_code = "111"
    service.link_counterparty(first)
    first.save()

    client.force_login(staff("view_certificate", "change_certificate"))
    url = reverse("admin:nexus_certificates_certificate_change", args=[second.pk])
    response = client.post(url, {"name": "Друга", "payer_code": "111"})
    assert "належить іншій організації" in response.content.decode()
    second.refresh_from_db()
    assert second.payer_code == ""

    assert client.post(url, {"name": "Друга", "payer_code": " 333 "}).status_code == 302
    second.refresh_from_db()
    assert second.payer_code == "333"
    assert second.rail_counterparty.name == "Друга (333)"
    assert second.rail_counterparty.counterparty.company_reg_number == "88887778"


def test_status_and_filter_agree():
    today = date(2026, 12, 28)
    periods = [(-400, -1), (-400, 0), (-400, 30), (-400, 31), (1, 300), (0, 300)]
    for i, (start, end) in enumerate(periods):
        Certificate.objects.create(
            name=str(i),
            fingerprint=str(i),
            valid_from=today + timedelta(days=start),
            valid_to=today + timedelta(days=end),
        )
    assert [c.get_status(today).value for c in Certificate.objects.order_by("name")] == [
        "expired", "expiring", "expiring", "active", "not_started", "active",
    ]  # fmt: skip
    for status in CertificateStatus:
        found = CertificateRepository.filter_by_status(
            Certificate.objects.all(), status, today
        )
        expected = {
            c.pk for c in Certificate.objects.all() if c.get_status(today) == status
        }
        assert {c.pk for c in found} == expected


def test_nexuscert_records_become_catalog_items(tmp_path, capsys):
    path = tmp_path / "registry.db"
    nexuscert_db(
        path,
        [row(), row("b" * 64, password="dpapi:AAAA", payer="", valid_to="2026-05-02")],
        [(CODE, "ТОВ Назва з довідника")],
    )
    call_command("import_nexuscert", db=path, dry_run=True)
    assert not Certificate.objects.exists()

    call_command("import_nexuscert", db=path)
    call_command("import_nexuscert", db=path)
    output = capsys.readouterr().out
    first = Certificate.objects.get(fingerprint="a" * 64)
    second = Certificate.objects.get(fingerprint="b" * 64)

    assert first.name == "ТОВ Назва з довідника"
    assert first.payer_code == "777"
    assert first.valid_to == date(2027, 5, 1)
    assert CertificateService().get_password(first) == PASSWORD
    assert PASSWORD not in first.common_name
    assert second.encrypted_password == ""
    assert PASSWORD not in second.common_name + second.name
    assert Certificate.objects.count() == 2
    assert "Без пароля" in output and PASSWORD not in output


def test_import_without_key_writes_nothing(tmp_path, settings):
    settings.NEXUS_PASSWORD_KEY = ""
    path = tmp_path / "registry.db"
    nexuscert_db(path, [row("b" * 64, password="dpapi:AAAA"), row()])
    with pytest.raises(CommandError, match="NEXUS_PASSWORD_KEY"):
        call_command("import_nexuscert", db=path)
    assert not Certificate.objects.exists()


def test_password_is_shown_only_with_permission(client, archive):
    certificate = load(archive)
    url = reverse("admin:nexus_certificates_certificate_change", args=[certificate.pk])
    user = staff("view_certificate", "change_certificate")
    client.force_login(user)
    response = client.get(url)
    assert response.status_code == 200
    assert "Pa=ss" not in response.content.decode()
    assert "(&#x27;active&#x27;" not in response.content.decode()

    user.user_permissions.add(
        Permission.objects.get(codename="view_certificate_password")
    )
    assert "Pa=ss&lt;1&gt;" in client.get(url).content.decode()


def test_list_and_import_page(client, archive):
    client.force_login(staff("view_certificate", "add_certificate"))
    page = reverse(LIST_URL)
    assert client.get(page).status_code == 200
    assert client.get(page, {"status": "expired"}).status_code == 200

    url = reverse(
        "admin:nexus_certificates_certificate_import_certificate_archive_action"
    )
    assert client.get(url).status_code == 200
    upload = SimpleUploadedFile("a.zip", archive)
    assert client.post(url, {"file": upload}).json()["status"] == "success"
    assert Certificate.objects.count() == 1


def test_import_page_requires_permission(client, archive):
    client.force_login(staff("view_certificate"))
    url = reverse(
        "admin:nexus_certificates_certificate_import_certificate_archive_action"
    )
    assert (
        client.post(url, {"file": SimpleUploadedFile("a.zip", archive)}).status_code
        == 403
    )
    assert not Certificate.objects.exists()
