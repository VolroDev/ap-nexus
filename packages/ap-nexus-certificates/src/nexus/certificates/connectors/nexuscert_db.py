"""Читання бази NexusCert (SQLite). Базу відкрито лише для читання."""

from __future__ import annotations

import base64
import ctypes
import os
import sqlite3
import sys
from contextlib import closing
from datetime import date
from pathlib import Path

from nexus.certificates.entities.cat_certificate.types import CertificateData


# Повертає шлях, де NexusCert тримає базу у профілі користувача.
def default_db_path() -> Path:
    root = Path(os.environ.get("APPDATA") or Path.home())
    return root / "NexusCert" / "registry.db"


# Розшифровує дані через Windows DPAPI: працює лише під тим самим обліковим записом.
def _dpapi_decrypt(data: bytes) -> bytes:
    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("ptr", ctypes.c_void_p)]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    buffer = ctypes.create_string_buffer(data, len(data))
    source = Blob(len(data), ctypes.cast(buffer, ctypes.c_void_p))
    target = Blob()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(target.ptr, target.size)
    finally:
        kernel32.LocalFree(target.ptr)


# Відновлює пароль із запису NexusCert; None, якщо на цьому комп'ютері це неможливо.
def read_password(stored: str | None) -> str | None:
    kind, _sep, value = (stored or "").partition(":")
    if kind == "plain":
        return value
    if kind != "dpapi" or sys.platform != "win32":
        return None
    try:
        return _dpapi_decrypt(base64.b64decode(value)).decode()
    except (OSError, ValueError):
        return None


# Читає всі сертифікати; назва з довідника NexusCert важливіша за назву із сертифіката.
def read_nexuscert(path: Path) -> list[CertificateData]:
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT c.*, COALESCE(o.name, c.cert_org) AS org_name "
            "FROM certs c LEFT JOIN orgs o ON o.edrpou = c.edrpou"
        ).fetchall()
    return [
        CertificateData(
            fingerprint=row["fingerprint"],
            valid_from=date.fromisoformat(row["valid_from"]),
            valid_to=date.fromisoformat(row["valid_to"]),
            serial_number=row["serial"] or "",
            company_reg_number=row["edrpou"] or "",
            organization=row["org_name"] or "",
            common_name=row["cn"] or "",
            issuer=row["issuer"] or "",
            # У першій версії NexusCert цієї колонки ще не було.
            payer_code=(row["payer_code"] or "") if "payer_code" in row.keys() else "",
            password=read_password(row["password"]),
        )
        for row in rows
    ]
