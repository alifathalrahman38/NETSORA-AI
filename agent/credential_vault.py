"""Windows DPAPI-backed credential storage for NETSORA Local Agent.

Only ciphertext is written to disk. DPAPI CurrentUser protection makes the
vault readable only in the Windows user context that created it.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any


class VaultUnavailable(RuntimeError):
    """The operating-system credential protection service is unavailable."""


class CredentialVault:
    MAX_RECORD_BYTES = 32768
    MAX_VAULT_BYTES = 2 * 1024 * 1024
    _ID = re.compile(r"^[A-Za-z0-9._:-]{1,96}$")

    def __init__(self, path: str | os.PathLike | None = None):
        if path is None:
            root = os.environ.get("LOCALAPPDATA")
            base = Path(root) if root else Path.home() / "AppData" / "Local"
            path = base / "NETSORA AI" / "credentials.dpapi.json"
        self.path = Path(path)
        self._lock = threading.RLock()

    @classmethod
    def validate_id(cls, record_id: str) -> str:
        if not isinstance(record_id, str) or not cls._ID.fullmatch(record_id):
            raise ValueError("Invalid credential record identifier.")
        return record_id

    def _crypt(self, raw: bytes, *, decrypt: bool) -> bytes:
        if os.name != "nt":
            raise VaultUnavailable("Windows DPAPI credential storage is available only on Windows.")
        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", ctypes.c_ulong),
                        ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

        source_buffer = ctypes.create_string_buffer(raw, len(raw))
        source = DATA_BLOB(len(raw), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_ubyte)))
        output = DATA_BLOB()
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        flags = 0x1  # CRYPTPROTECT_UI_FORBIDDEN
        if decrypt:
            protect = crypt32.CryptUnprotectData
            protect.restype = ctypes.c_int
            protect.argtypes = [ctypes.POINTER(DATA_BLOB),
                ctypes.POINTER(ctypes.c_wchar_p), ctypes.POINTER(DATA_BLOB),
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong,
                ctypes.POINTER(DATA_BLOB)]
            description = ctypes.c_wchar_p()
            ok = protect(ctypes.byref(source), ctypes.byref(description),
                         None, None, None, flags, ctypes.byref(output))
        else:
            protect = crypt32.CryptProtectData
            protect.restype = ctypes.c_int
            protect.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.c_wchar_p,
                ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_ulong, ctypes.POINTER(DATA_BLOB)]
            ok = protect(ctypes.byref(source), "NETSORA AI credential",
                         None, None, None, flags, ctypes.byref(output))
        if not ok:
            error = ctypes.get_last_error()
            raise VaultUnavailable("Windows DPAPI operation failed (Windows error %d)." % error)
        try:
            return ctypes.string_at(output.pbData, output.cbData)
        finally:
            kernel32.LocalFree.argtypes = [ctypes.c_void_p]
            kernel32.LocalFree.restype = ctypes.c_void_p
            kernel32.LocalFree(ctypes.cast(output.pbData, ctypes.c_void_p))
            if decrypt and description.value:
                kernel32.LocalFree(ctypes.cast(description, ctypes.c_void_p))

    def _read_records(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        raw = self.path.read_bytes()
        if len(raw) > self.MAX_VAULT_BYTES:
            raise VaultUnavailable("Credential vault file exceeds its safety limit.")
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict) or parsed.get("schema") != 1:
            raise VaultUnavailable("Credential vault format is invalid.")
        records = parsed.get("records")
        if not isinstance(records, dict):
            raise VaultUnavailable("Credential vault records are invalid.")
        valid = {}
        for key, value in records.items():
            self.validate_id(key)
            if isinstance(value, str) and len(value) <= 100000:
                valid[key] = value
        return valid

    def _write_records(self, records: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"schema": 1, "records": records},
                             separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        if len(payload) > self.MAX_VAULT_BYTES:
            raise ValueError("Credential vault reached its size limit.")
        handle = tempfile.NamedTemporaryFile(
            mode="wb", prefix=".netsora-vault-", suffix=".tmp",
            dir=str(self.path.parent), delete=False
        )
        temp_path = Path(handle.name)
        try:
            with handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self.path)
        finally:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass

    def save(self, record_id: str, credential: dict[str, Any]) -> None:
        record_id = self.validate_id(record_id)
        if not isinstance(credential, dict) or not credential:
            raise ValueError("Credential record must be a non-empty object.")
        raw = json.dumps(credential, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > self.MAX_RECORD_BYTES:
            raise ValueError("Credential record exceeds its safety limit.")
        encrypted = base64.b64encode(self._crypt(raw, decrypt=False)).decode("ascii")
        with self._lock:
            records = self._read_records()
            records[record_id] = encrypted
            self._write_records(records)

    def load(self, record_id: str) -> dict[str, Any] | None:
        record_id = self.validate_id(record_id)
        with self._lock:
            encoded = self._read_records().get(record_id)
        if encoded is None:
            return None
        try:
            encrypted = base64.b64decode(encoded, validate=True)
            raw = self._crypt(encrypted, decrypt=True)
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise VaultUnavailable("Credential record could not be decrypted.") from exc
        if not isinstance(parsed, dict):
            raise VaultUnavailable("Credential record content is invalid.")
        return parsed

    def delete(self, record_id: str) -> bool:
        record_id = self.validate_id(record_id)
        with self._lock:
            records = self._read_records()
            if record_id not in records:
                return False
            del records[record_id]
            self._write_records(records)
            return True

    def list_ids(self) -> list[str]:
        with self._lock:
            return sorted(self._read_records().keys())
