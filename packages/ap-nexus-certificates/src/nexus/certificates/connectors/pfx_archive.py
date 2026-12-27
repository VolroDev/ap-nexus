"""Читання ZIP-архіву з .pfx і паролем. Перенесено з NexusCert без зміни правил."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import PurePosixPath

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509 import Name
from cryptography.x509.oid import NameOID, ObjectIdentifier
from django.utils.translation import gettext as _
from nexus.certificates.entities.cat_certificate.types import CertificateData

MAX_FILE_SIZE = 5 * 1024 * 1024  # більші файли в архіві вважаємо помилковими


# Декодує текстовий файл: спершу UTF-8 (з BOM чи без), потім Windows-1251.
def decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1251", errors="replace")


# Повертає можливі паролі з тексту: частину після "Пароль:" і рядок цілком.
def password_candidates(text: str) -> list[str]:
    result: list[str] = []
    for line in map(str.strip, text.splitlines()):
        match = re.match(r"(?:пароль|password)\s*[:=]\s*(.+)", line, re.IGNORECASE)
        if match:
            result.insert(0, match.group(1).strip())
        if line:
            result.append(line)
    return list(dict.fromkeys(result))


# Дістає одне поле (CN, O тощо) з імені власника або видавця.
def _name_field(name: Name, oid: ObjectIdentifier) -> str:
    values = name.get_attributes_for_oid(oid)
    return str(values[0].value) if values else ""


# Відкриває .pfx паролем і повертає реквізити. Закритий ключ не зберігається.
def parse_pfx(data: bytes, password: str) -> CertificateData:
    _key, cert, _chain = pkcs12.load_key_and_certificates(data, password.encode())
    if cert is None:
        raise ValueError(_("the file has no owner certificate"))
    org = _name_field(cert.subject, NameOID.ORGANIZATION_NAME)
    common_name = _name_field(cert.subject, NameOID.COMMON_NAME)
    # У KPD-UZ код організації записано в полі O; запасний варіант - цифри в CN.
    match = re.fullmatch(r"\d{8,10}", org) or re.search(
        r"(?<!\d)\d{8,10}(?!\d)", common_name
    )
    return CertificateData(
        fingerprint=cert.fingerprint(hashes.SHA256()).hex(),
        valid_from=cert.not_valid_before_utc.date(),
        valid_to=cert.not_valid_after_utc.date(),
        serial_number=str(cert.serial_number),
        company_reg_number=match.group(0) if match else "",
        organization="" if org.isdigit() else org,
        common_name=common_name,
        issuer=_name_field(cert.issuer, NameOID.COMMON_NAME),
        password=password,
    )


# Читає ZIP у пам'яті, на диск нічого не розпаковує. Повертає (сертифікати, помилки).
def read_archive(content: bytes) -> tuple[list[CertificateData], list[str]]:
    certificates: list[CertificateData] = []
    errors: list[str] = []
    pfx_files: dict[str, bytes] = {}
    texts: dict[str, list[str]] = {}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for info in archive.infolist():
            name = PurePosixPath(info.filename).name
            ext = PurePosixPath(name).suffix.lower()
            if info.is_dir() or ext not in (".pfx", ".p12", ".txt"):
                continue
            if info.file_size > MAX_FILE_SIZE:
                errors.append(f"{name}: " + _("the file is too large"))
            elif info.flag_bits & 1:
                errors.append(f"{name}: " + _("the archive is password protected"))
            elif ext == ".txt":
                texts[name] = password_candidates(decode_text(archive.read(info)))
            else:
                pfx_files[name] = archive.read(info)

    if not pfx_files and not errors:
        errors.append(_("there is no .pfx file in the archive"))
    for name, data in pfx_files.items():
        stem = PurePosixPath(name).stem.lower()
        # Спершу пробуємо txt з такою ж назвою, далі всі інші.
        ordered = sorted(texts, key=lambda t, s=stem: not t.lower().startswith(s))
        for password in [p for t in ordered for p in texts[t]]:
            try:
                certificates.append(parse_pfx(data, password))
                break
            except ValueError:
                continue
        else:
            errors.append(
                f"{name}: "
                + (
                    _("no password from the archive fits or the file is damaged")
                    if texts
                    else _("there is no text file with the password")
                )
            )
    return certificates, errors
