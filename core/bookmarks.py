"""Per-account bookmarks: named positions inside a track."""

import json
from pathlib import Path
import re
import uuid

from core.user_storage import atomic_json, scoped_path, serialized

LIMIT = 50
MAX_NAME = 80
LEGACY_FILE = "storage/bookmarks.json"


def _path():
    return Path(scoped_path(LEGACY_FILE, "bookmarks.json"))


@serialized
def load_bookmarks():
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def track_bookmarks(track_id):
    items = load_bookmarks().get(track_id, [])
    return sorted((item for item in items if isinstance(item, dict)), key=lambda item: item.get("position", 0))


def _position(value):
    try:
        position = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError("Posição inválida.") from error
    if not 0 <= position < 24 * 3600:
        raise ValueError("Posição inválida.")
    return round(position, 2)


def _name(value):
    name = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(name) > MAX_NAME:
        raise ValueError("O nome do marcador deve ter no máximo 80 caracteres.")
    return name


@serialized
def add_bookmark(track_id, position, name=""):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(track_id)):
        raise ValueError("Faixa inválida.")
    data = load_bookmarks()
    items = data.setdefault(track_id, [])
    if len(items) >= LIMIT:
        raise ValueError("Limite de 50 marcadores por faixa.")
    item = {"id": uuid.uuid4().hex, "position": _position(position), "name": _name(name)}
    items.append(item)
    atomic_json(_path(), data)
    return item


def _change(track_id, bookmark_id, change):
    data = load_bookmarks()
    items = data.get(track_id, [])
    item = next((entry for entry in items if entry.get("id") == bookmark_id), None)
    if item is None:
        return False
    change(items, item)
    if not items:
        data.pop(track_id, None)
    atomic_json(_path(), data)
    return True


@serialized
def rename_bookmark(track_id, bookmark_id, name):
    name = _name(name)
    return _change(track_id, bookmark_id, lambda items, item: item.update(name=name))


@serialized
def delete_bookmark(track_id, bookmark_id):
    return _change(track_id, bookmark_id, lambda items, item: items.remove(item))
