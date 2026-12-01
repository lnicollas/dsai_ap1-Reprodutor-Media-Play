"""Explicit import and conflict-aware sync of Navidrome metadata.

Imported tracks stay in the same account library JSON as local files and links, but
carry a stable prefix, the remote id and a baseline signature. Nothing here writes to
the remote server; removing connections never deletes local audio or playlists.
"""

from dataclasses import dataclass, field
import hashlib
import json

from core import library as library_store
from core import navidrome_config as config
from core import playlist as playlist_store
from core.i18n import N_
from core.user_storage import serialized

SOURCE_TYPE = "navidrome"
PLATFORM = "Navidrome"
MAX_IMPORT = 200
BASELINE_FIELDS = ("title", "artist", "album", "duration")

MSG_NO_CONNECTION = N_("Nenhuma conexão Navidrome salva nesta conta.")
MSG_TOO_MANY = N_("Selecione no máximo 200 faixas por importação.")
MSG_BAD_RECORD = N_("Registro remoto inválido.")
MSG_BAD_SELECTION = N_("Seleção inválida para sincronização.")


class LibraryError(ValueError):
    """Library problem that is safe to display in the UI."""


@dataclass(frozen=True)
class SyncPreview:
    """Only differences; categories can be approved one by one in the UI."""

    added: tuple = ()
    changed: tuple = ()
    removed: tuple = ()
    conflict: tuple = ()

    def total(self):
        return sum(len(items) for items in (self.added, self.changed, self.removed, self.conflict))

    def __repr__(self):
        return (
            f"SyncPreview(added={len(self.added)}, changed={len(self.changed)}, "
            f"removed={len(self.removed)}, conflict={len(self.conflict)})"
        )


@dataclass
class PlaylistImport:
    """Result of importing one remote playlist."""

    playlist: dict
    resolved: int = 0
    pending: list = field(default_factory=list)


def track_id(fingerprint, remote_id):
    """Stable local id: the same remote track never becomes two local entries."""
    return f"navidrome:{fingerprint}:{remote_id}"


def is_navidrome(track):
    return isinstance(track, dict) and track.get("source_type") == SOURCE_TYPE


def _connection(connection):
    resolved = connection or config.load_connection()
    if resolved is None:
        raise LibraryError(MSG_NO_CONNECTION)
    return resolved


def _remote_id(record):
    if not isinstance(record, dict):
        raise LibraryError(MSG_BAD_RECORD)
    remote_id = str(record.get("remote_id") or "").strip()
    if not remote_id or any(ord(char) < 32 for char in remote_id):
        raise LibraryError(MSG_BAD_RECORD)
    return remote_id


def _clean_text(value, default):
    value = str(value or "").strip()
    return value or default


def _signature(fields):
    payload = {name: fields.get(name, "") for name in BASELINE_FIELDS}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _track(record, connection):
    remote_id = _remote_id(record)
    fields = {
        "title": _clean_text(record.get("title"), "Faixa"),
        "artist": _clean_text(record.get("artist"), "Artista Desconhecido"),
        "album": _clean_text(record.get("album"), "Album Desconhecido"),
        "duration": max(0, int(record.get("duration") or 0)),
    }
    return {
        "id": track_id(connection.key_fingerprint, remote_id),
        "source_type": SOURCE_TYPE,
        "platform": PLATFORM,
        "external_url": "",
        "filepath": "",
        "filename": "",
        "title": fields["title"],
        "artist": fields["artist"],
        "album": fields["album"],
        "year": str(record.get("year") or "N/A"),
        "genre": "Genero Desconhecido",
        "duration": fields["duration"],
        "duration_str": f"{fields['duration'] // 60:02d}:{fields['duration'] % 60:02d}",
        "cover_path": "",
        "favorite": False,
        "remote_id": remote_id,
        "connection_fingerprint": connection.key_fingerprint,
        "sync_signature": _signature(fields),
    }


def _fields(track):
    return {name: track.get(name, "") for name in BASELINE_FIELDS}


def _changed(track, record):
    proposed = {
        "title": _clean_text(record.get("title"), "Faixa"),
        "artist": _clean_text(record.get("artist"), "Artista Desconhecido"),
        "album": _clean_text(record.get("album"), "Album Desconhecido"),
        "duration": max(0, int(record.get("duration") or 0)),
    }
    return proposed if proposed != _fields(track) else None


@serialized
def import_tracks(records, connection=None):
    """Import only the selected remote records, reusing already imported ids."""
    connection = _connection(connection)
    records = list(records or [])
    if len(records) > MAX_IMPORT:
        raise LibraryError(MSG_TOO_MANY)
    library = library_store.load_library()
    imported, reused = [], []
    for record in records:
        remote_id = _remote_id(record)
        local_id = track_id(connection.key_fingerprint, remote_id)
        existing = next((item for item in library if item.get("id") == local_id), None)
        if existing is not None:
            reused.append(existing["id"])
            continue
        track = _track(record, connection)
        library.append(track)
        imported.append(track["id"])
    if imported:
        library_store.save_library(library)
    return {"imported": tuple(imported), "reused": tuple(reused)}


@serialized
def preview_sync(records, connection=None):
    """Compare remote records with the account library; do not modify anything."""
    connection = _connection(connection)
    records = [record for record in (records or []) if isinstance(record, dict)]
    if len(records) > MAX_IMPORT:
        raise LibraryError(MSG_TOO_MANY)
    library = library_store.load_library()
    local = {
        item.get("remote_id"): item for item in library
        if is_navidrome(item) and item.get("connection_fingerprint") == connection.key_fingerprint
    }
    added, changed, conflict = [], [], []
    seen = set()
    for record in records:
        remote_id = _remote_id(record)
        seen.add(remote_id)
        track = local.get(remote_id)
        if track is None:
            added.append({"remote_id": remote_id, "title": _clean_text(record.get("title"), "Faixa")})
            continue
        proposal = _changed(track, record)
        if proposal is None:
            continue
        entry = {"remote_id": remote_id, "id": track["id"], "title": proposal["title"]}
        if track.get("sync_signature") != _signature(_fields(track)):
            conflict.append({**entry, "local_title": track.get("title", "")})
        else:
            changed.append(entry)
    removed = [
        {"remote_id": remote_id, "id": track["id"], "title": track.get("title", "")}
        for remote_id, track in local.items() if remote_id not in seen
    ]
    return SyncPreview(tuple(added), tuple(changed), tuple(removed), tuple(conflict))


@serialized
def apply_sync(preview, approved, connection=None):
    """Apply only explicitly approved categories; conflicts need their own choice."""
    connection = _connection(connection)
    if not isinstance(preview, SyncPreview) or not isinstance(approved, dict):
        raise LibraryError(MSG_BAD_SELECTION)
    library = library_store.load_library()
    wanted = {name: set(approved.get(name) or ()) for name in ("added", "changed", "removed", "conflict")}
    remote = {entry["remote_id"]: entry for entry in (*preview.added, *preview.changed, *preview.conflict)}
    records = {entry["remote_id"]: entry for entry in approved.get("records", ()) if isinstance(entry, dict)}
    applied = {"added": 0, "changed": 0, "removed": 0, "conflict": 0}
    for entry in preview.removed:
        if entry["id"] in wanted["removed"]:
            library = [item for item in library if item.get("id") != entry["id"]]
            applied["removed"] += 1
    for category in ("changed", "conflict"):
        for entry in getattr(preview, category):
            if entry["id"] not in wanted[category]:
                continue
            record = records.get(entry["remote_id"]) or remote.get(entry["remote_id"])
            track = next((item for item in library if item.get("id") == entry["id"]), None)
            if track is None or record is None:
                continue
            updated = _track(record, connection)
            track.update({name: updated[name] for name in (*BASELINE_FIELDS, "sync_signature", "duration_str")})
            applied[category] += 1
    for entry in preview.added:
        if entry["remote_id"] in wanted["added"]:
            record = records.get(entry["remote_id"])
            if record is not None:
                library.append(_track(record, connection))
                applied["added"] += 1
    library_store.save_library(library)
    return applied


@serialized
def import_playlist(playlist, tracks, connection=None):
    """Preserve remote order; unresolved positions stay pending, never substituted."""
    connection = _connection(connection)
    if not isinstance(playlist, dict) or not isinstance(tracks, list):
        raise LibraryError(MSG_BAD_RECORD)
    remote_id = _remote_id(playlist)
    library = library_store.load_library()
    by_remote = {
        item.get("remote_id"): item.get("id") for item in library
        if is_navidrome(item) and item.get("connection_fingerprint") == connection.key_fingerprint
    }
    existing = next((item for item in playlist_store.load_playlists() if item.get("navidrome_playlist_id") == remote_id), None)
    if existing is not None:
        return PlaylistImport(existing, len(existing.get("track_ids", ())), list(existing.get("pending_positions", ())))
    track_ids, pending = [], []
    for position, record in enumerate(tracks, start=1):
        remote_track_id = _remote_id(record)
        local_id = by_remote.get(remote_track_id)
        if local_id is None:
            pending.append({"position": position, "remote_id": remote_track_id})
        else:
            track_ids.append(local_id)
    created = playlist_store.create_playlist(
        _clean_text(playlist.get("name"), "Playlist Navidrome"), track_ids,
    )
    playlists = playlist_store.load_playlists()
    for item in playlists:
        if item.get("id") == created["id"]:
            item["navidrome_playlist_id"] = remote_id
            item["navidrome_fingerprint"] = connection.key_fingerprint
            item["pending_positions"] = pending
            created = item
            break
    playlist_store.save_playlists(playlists)
    return PlaylistImport(created, len(track_ids), pending)


@serialized
def imported_tracks(connection=None):
    """Only this connection's imported markers, never files from other accounts."""
    connection = _connection(connection)
    return [
        item for item in library_store.load_library()
        if is_navidrome(item) and item.get("connection_fingerprint") == connection.key_fingerprint
    ]


def clear_associations():
    """Disconnect keeps all local tracks and playlists; only the link is removed."""
    return config.clear_connection()
