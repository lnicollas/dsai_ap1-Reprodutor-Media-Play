"""Authenticated filesystem namespaces; mount MEDIA_PLAY_DATA on durable storage."""

from contextvars import ContextVar
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import json
import tempfile
import time

_user = ContextVar("media_user", default=None)
_locks = {}
_guard = threading.Lock()


def data_root():
    return Path(os.environ.get("MEDIA_PLAY_DATA", "storage/private")).resolve()


@contextmanager
def database():
    data_root().mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(data_root() / "accounts.sqlite", timeout=15)
    connection.execute("CREATE TABLE IF NOT EXISTS accounts (name TEXT PRIMARY KEY, salt TEXT NOT NULL, password TEXT NOT NULL)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS playback_tokens ("
        "jti TEXT PRIMARY KEY, account TEXT NOT NULL, fingerprint TEXT NOT NULL, "
        "track_id TEXT NOT NULL, exp INTEGER NOT NULL)"
    )
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def account_name(name):
    name = name.strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{3,40}", name):
        raise ValueError("Use de 3 a 40 letras sem acento, números, _ ou - no usuário.")
    return name


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()


def register(name, password):
    name = account_name(name)
    if len(password) < 12:
        raise ValueError("A senha deve ter pelo menos 12 caracteres.")
    salt = secrets.token_hex(32)
    try:
        with database() as connection:
            connection.execute("INSERT INTO accounts VALUES (?, ?, ?)", (name, salt, password_hash(password, salt)))
    except sqlite3.IntegrityError as error:
        raise ValueError("Não foi possível cadastrar esse usuário.") from error
    return name


def authenticate(name, password):
    try:
        name = account_name(name)
    except ValueError:
        return None
    with database() as connection:
        row = connection.execute("SELECT salt, password FROM accounts WHERE name = ?", (name,)).fetchone()
    salt, expected = row if row else ("00" * 32, "00" * 32)
    actual = password_hash(password, salt)
    return name if hmac.compare_digest(actual, expected) and row else None


def select_user(name):
    """Call only with an identity established by server-side authentication."""
    return _user.set(account_name(name) if name is not None else None)


def current_user():
    """Identity of the current context, or None when not authenticated."""
    return _user.get()


def reset_user(token):
    _user.reset(token)


def user_directory():
    name = _user.get()
    if name is None:
        return None
    key = hashlib.sha256(name.encode()).hexdigest()
    return data_root() / "users" / key


def scoped_path(legacy_path, relative):
    directory = user_directory()
    return str(directory / relative) if directory else legacy_path


def accessible_path(path):
    directory = user_directory()
    if directory is None:
        return True
    return Path(path).resolve().is_relative_to(directory)


def atomic_json(path, value):
    """Replace complete documents, so readers never observe a partial JSON file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=target.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False, indent=2)
            output.flush()
            os.fsync(output.fileno())
        for attempt in range(5):
            try:
                os.replace(temporary, target)
                break
            except PermissionError:
                if os.name != "nt" or attempt == 4:
                    raise
                time.sleep(.01 * (attempt + 1))
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def serialized(function):
    """Serialize read-modify-write operations within this single app process."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        key = str(user_directory() or "legacy")
        with _guard:
            lock = _locks.setdefault(key, threading.RLock())
        with lock:
            return function(*args, **kwargs)
    return wrapped


def change_password(name, current, new):
    """Verify the current password, then store the new one with a fresh salt."""
    name = account_name(name)
    if authenticate(name, current) is None:
        raise ValueError("Senha atual incorreta.")
    if len(new) < 12:
        raise ValueError("A senha deve ter pelo menos 12 caracteres.")
    if new == current:
        raise ValueError("A nova senha deve ser diferente da atual.")
    salt = secrets.token_hex(32)
    with database() as connection:
        connection.execute("UPDATE accounts SET salt = ?, password = ? WHERE name = ?", (salt, password_hash(new, salt), name))


def delete_account(name, password):
    """Remove the account row and every file of the account."""
    import shutil
    name = account_name(name)
    if authenticate(name, password) is None:
        raise ValueError("Senha incorreta.")
    token = select_user(name)
    try:
        directory = user_directory()
    finally:
        reset_user(token)
    with database() as connection:
        connection.execute("DELETE FROM accounts WHERE name = ?", (name,))
    if directory is not None and directory.is_relative_to(data_root()):
        shutil.rmtree(directory, ignore_errors=True)


def storage_usage():
    """Bytes per kind of file in the current account directory."""
    directory = user_directory()
    usage = {"media": 0, "podcasts": 0, "covers": 0, "data": 0}
    if directory is None or not directory.exists():
        return usage
    for path in directory.rglob("*"):
        if path.is_file():
            top = path.relative_to(directory).parts[0]
            usage[top if top in usage else "data"] += path.stat().st_size
    return usage
