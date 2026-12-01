"""Encrypted, per-account Navidrome connection settings.

The Fernet key is derived from MEDIA_PLAY_CREDENTIAL_KEY. Without that key no
secret can be written or read, and a swapped key fails without overwriting the
previous record.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
from urllib.parse import urlsplit

from cryptography.fernet import InvalidToken

from core import secret_key
from core.i18n import N_
from core.sources import normalize_external_url
from core.user_storage import atomic_json, scoped_path, serialized

KEY_ENV = secret_key.KEY_ENV
LEGACY_FILE = "storage/navidrome/connection.json"
RELATIVE_FILE = "navidrome/connection.json"
MIN_KEY_LENGTH = secret_key.MIN_KEY_LENGTH
FORBIDDEN_FIELDS = ("password", "token", "secret", "api_key")

MSG_KEY_MISSING = N_("MEDIA_PLAY_CREDENTIAL_KEY não está configurada no servidor.")
MSG_KEY_WEAK = N_("MEDIA_PLAY_CREDENTIAL_KEY é muito curta.")
MSG_KEY_CHANGED = N_("A chave de credenciais mudou; remova a conexão antes de criar outra.")
MSG_INVALID_SERVER = N_("Servidor Navidrome inválido: use HTTPS público, sem credenciais na URL.")
MSG_INVALID_USER = N_("Informe um usuário Navidrome válido.")
MSG_INVALID_PASSWORD = N_("Informe uma senha Navidrome válida.")
MSG_BAD_RECORD = N_("Registro de conexão inválido.")


class ConfigError(ValueError):
    """Configuration problem that is safe to display in the UI."""


@dataclass(frozen=True)
class Connection:
    """Saved connection with only the ciphertext in memory."""

    server: str
    username: str
    ciphertext: str
    nonce: str
    key_fingerprint: str
    updated_at: str = ""

    def password(self):
        """Decrypt the secret only when a caller needs to authenticate."""
        return _fernet().decrypt(self.ciphertext.encode("utf-8")).decode("utf-8")

    def public(self):
        """Fields that may be rendered or logged; never the secret or nonce."""
        return {
            "server": self.server,
            "username": self.username,
            "key_fingerprint": self.key_fingerprint,
            "updated_at": self.updated_at,
        }

    def __repr__(self):
        return (
            f"Connection(server={self.server!r}, username={self.username!r}, "
            f"key_fingerprint={self.key_fingerprint!r}, updated_at={self.updated_at!r})"
        )


def _key_material():
    try:
        return secret_key.key_material()
    except secret_key.KeyConfigError as error:
        raise ConfigError(str(error)) from None


def credential_material():
    """Public accessor for the configured secret material (never returns a key file)."""
    return _key_material()


def _fernet(material=None):
    return secret_key.fernet(material or _key_material())


def fingerprint():
    """Short public identifier of the active credential key."""
    _key_material()
    return secret_key.key_fingerprint()


def _path():
    return Path(scoped_path(LEGACY_FILE, RELATIVE_FILE))


def _normalize_server(value):
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(MSG_INVALID_SERVER)
    try:
        normalized = normalize_external_url(value)
    except ValueError as error:
        raise ConfigError(MSG_INVALID_SERVER) from error
    parts = urlsplit(normalized)
    if parts.path not in ("", "/") or parts.query:
        raise ConfigError(MSG_INVALID_SERVER)
    return f"https://{parts.netloc}"


def _read_raw():
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise ConfigError(MSG_BAD_RECORD) from error
    if not isinstance(data, dict) or any(name in data for name in FORBIDDEN_FIELDS):
        raise ConfigError(MSG_BAD_RECORD)
    required = ("server", "username", "nonce", "key_fingerprint", "ciphertext")
    if any(not isinstance(data.get(name), str) or not data[name] for name in required):
        raise ConfigError(MSG_BAD_RECORD)
    return {name: data[name] for name in (*required, "updated_at") if name in data}


def _connection(raw):
    return Connection(
        server=raw["server"], username=raw["username"], ciphertext=raw["ciphertext"],
        nonce=raw["nonce"], key_fingerprint=raw["key_fingerprint"],
        updated_at=str(raw.get("updated_at") or ""),
    )


@serialized
def has_connection():
    """Whether a record exists, without needing the key to decrypt it."""
    return _read_raw() is not None


@serialized
def load_connection():
    """Return the saved connection, or None when this account has none."""
    raw = _read_raw()
    if raw is None:
        return None
    material = _key_material()
    if raw["key_fingerprint"] != hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]:
        raise ConfigError(MSG_KEY_CHANGED)
    try:
        _fernet(material).decrypt(raw["ciphertext"].encode("utf-8"))
    except InvalidToken as error:
        raise ConfigError(MSG_KEY_CHANGED) from error
    return _connection(raw)


@serialized
def save_connection(server, username, password, *, now=None):
    """Validate, encrypt and atomically save one connection for this account."""
    material = _key_material()
    previous = _read_raw()
    current_fingerprint = hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]
    if previous and previous["key_fingerprint"] != current_fingerprint:
        raise ConfigError(MSG_KEY_CHANGED)
    server = _normalize_server(server)
    username = username.strip() if isinstance(username, str) else ""
    if not username or any(ord(char) < 32 for char in username):
        raise ConfigError(MSG_INVALID_USER)
    password = password if isinstance(password, str) else ""
    if not password:
        raise ConfigError(MSG_INVALID_PASSWORD)
    timestamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    record = {
        "server": server,
        "username": username,
        "nonce": previous["nonce"] if previous else secrets.token_hex(16),
        "key_fingerprint": current_fingerprint,
        "ciphertext": _fernet(material).encrypt(password.encode("utf-8")).decode("ascii"),
        "updated_at": timestamp,
    }
    atomic_json(_path(), record)
    return _connection(record)


@serialized
def clear_connection():
    """Delete only this account's connection record; never touch local media."""
    path = _path()
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    try:
        path.parent.rmdir()
    except OSError:
        pass
    return True
