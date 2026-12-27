import io
import zipfile
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import (
    BestAvailableEncryption,
    pkcs12,
)
from cryptography.x509.oid import NameOID

PASSWORD = "Pa=ss<1>"
CODE = "12345678"


# Створює ZIP з вигаданим сертифікатом: як у KPD-UZ, код у полі O, пароль у CN.
def make_archive(days=200, password=PASSWORD, text=None, code=CODE):
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(UTC)
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, code),
            x509.NameAttribute(NameOID.COMMON_NAME, f"client {password}"),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CA TEST")]))
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=400))
        .not_valid_after(now + timedelta(days=days))
        .sign(key, hashes.SHA256())
    )
    pfx = pkcs12.serialize_key_and_certificates(
        b"c", key, cert, None, BestAvailableEncryption(password.encode())
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("client.pfx", pfx)
        archive.writestr("client_Psw.txt", text or f"Пароль: {password}")
    return buffer.getvalue()


@pytest.fixture
def archive():
    return make_archive()


@pytest.fixture
def make():
    return make_archive
