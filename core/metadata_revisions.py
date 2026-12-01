"""Account-scoped metadata revisions with exact local-file restore and conflict checks."""

from datetime import datetime, timezone
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

from core import jobs, library, tag_editor
from core.i18n import N_
from core.library import load_library, resolve_filepath, save_custom_cover, save_library
from core.metadata_enrichment import SUPPORTED_FIELDS
from core.sources import is_local_track
from core.user_storage import accessible_path, atomic_json, current_user, scoped_path, serialized

LEGACY_REVISIONS = "storage/metadata_revisions"
REVISION_VERSION = 1
REVISION_ID = re.compile(r"[0-9a-f]{32}\Z")
MAX_REVISIONS = 10
MAX_COPIES_BYTES = 1024 * 1024 * 1024

MSG_INVALID_ID = N_("Identificador de revisão inválido.")
MSG_NOT_FOUND = N_("Revisão não encontrada nesta conta.")
MSG_TRACK_NOT_FOUND = N_("Faixa não encontrada nesta biblioteca.")
MSG_LIMIT = N_("Limite de revisões atingido. Remova uma revisão antiga para continuar.")
MSG_SPACE = N_("Limite de espaço para desfazer atingido.")
MSG_CONFLICT = N_("A faixa mudou desde a aplicação. Desfazer foi recusado para não apagar a edição mais recente.")
MSG_BAD_STATE = N_("Esta revisão não pode ser usada neste estado.")
MSG_NO_CHANGES = N_("Não há alterações confirmadas nesta revisão.")
MSG_APPLY_FAILED = N_("Não foi possível aplicar os metadados; o arquivo original foi restaurado.")
MSG_REPAIRED = N_("Revisão incompleta marcada como falha; ela exige decisão manual.")
MSG_REMOVED = N_("Revisão removida. Desfazer não estará mais disponível.")


class RevisionError(ValueError):
    """A revision could not be applied or restored without losing newer data."""


class RevisionConflict(RevisionError):
    """The target changed after the revision was applied."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def revisions_directory() -> Path:
    return Path(scoped_path(LEGACY_REVISIONS, "metadata_revisions"))


def revision_path(revision_id: str) -> Path:
    if not REVISION_ID.fullmatch(str(revision_id)):
        raise ValueError(MSG_INVALID_ID)
    return revisions_directory() / f"{revision_id}.json"


def revision_directory(revision_id: str) -> Path:
    if not REVISION_ID.fullmatch(str(revision_id)):
        raise ValueError(MSG_INVALID_ID)
    return revisions_directory() / str(revision_id)


@serialized
def load_revision(revision_id: str):
    try:
        path = revision_path(revision_id)
    except ValueError:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("id") == path.stem else None


@serialized
def list_revisions():
    directory = revisions_directory()
    if not directory.is_dir():
        return []
    revisions = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("id") == path.stem and REVISION_ID.fullmatch(path.stem):
            revisions.append(data)
    return sorted(revisions, key=lambda item: item.get("created_at", ""), reverse=True)


@serialized
def revisions_usage() -> int:
    directory = revisions_directory()
    if not directory.is_dir():
        return 0
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


def _find_track(track_id):
    library_data = load_library()
    track = next((item for item in library_data if str(item.get("id")) == str(track_id)), None)
    if track is None:
        raise ValueError(MSG_TRACK_NOT_FOUND)
    path = None
    if is_local_track(track):
        path = resolve_filepath(str(track.get("filepath") or ""))
        if not path:
            raise ValueError(MSG_TRACK_NOT_FOUND)
        path = Path(path)
        if not path.is_file() or not accessible_path(str(path)):
            raise ValueError(MSG_TRACK_NOT_FOUND)
    return library_data, track, path


def _cover_file(track):
    value = str(track.get("cover_path") or "")
    if not value or not accessible_path(value):
        return None
    path = Path(value)
    if not path.is_file() or not path.name.startswith("cover_"):
        return None
    return path


def _cover_target(track_id):
    return Path(scoped_path(library.COVERS_DIR, "covers")) / f"cover_{track_id}.png"


def _file_digest(path):
    if not path:
        return ""
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot(track, path):
    """The identity of the exact data a revision promises to restore."""
    return {
        "fields": {field: str(track.get(field) or "") for field in SUPPORTED_FIELDS},
        "cover": str(track.get("cover_path") or ""),
        "cover_file": bool(_cover_file(track)),
        "identifiers": dict(track.get("identifiers") or {}),
        "file": _file_digest(path),
    }


def fingerprint(snapshot_data):
    return jobs.digest_payload(snapshot_data)


def _save(revision):
    revision["version"] = REVISION_VERSION
    revision["updated_at"] = _now()
    atomic_json(revision_path(revision["id"]), revision)
    return revision


def _safe_error(error):
    text = str(error) or error.__class__.__name__
    text = re.sub(r"(?:[A-Za-z]:)?\\[^\s\"']+", lambda match: os.path.basename(match.group(0)), text)
    text = re.sub(r"/(?:Users|home|tmp|var)/[^\s\"']+", lambda match: os.path.basename(match.group(0)), text)
    return text[:300]


def _size(path):
    return path.stat().st_size if path and path.is_file() else 0


@serialized
def prepare_revision(track_id, values, cover_bytes=None, identifiers=None, source=None, url=None):
    """Capture exact bytes and values before any change is written."""
    cleaned = tag_editor.validate_tags(dict(values or {}), require_title=False)
    cleaned = {field: value for field, value in cleaned.items() if value and field in SUPPORTED_FIELDS}
    additions = {
        str(key): str(value)[:200] for key, value in (identifiers or {}).items()
        if key in ("musicbrainz_recording_id", "musicbrainz_release_id", "isrc") and value
    }
    if not cleaned and not cover_bytes and not additions:
        raise ValueError(MSG_NO_CHANGES)
    if len(list_revisions()) >= MAX_REVISIONS:
        raise ValueError(MSG_LIMIT)
    _, track, path = _find_track(track_id)
    cover_after = tag_editor.cover_jpeg(cover_bytes) if cover_bytes else None
    cover_before = _cover_file(track)
    directory = revision_directory(uuid.uuid4().hex)
    projected = revisions_usage()
    projected += _size(path) + _size(cover_before) + len(cover_after or b"")
    if projected > MAX_COPIES_BYTES:
        raise ValueError(MSG_SPACE)
    directory.mkdir(parents=True, exist_ok=True)
    try:
        if path:
            shutil.copy2(path, directory / "audio.before")
        if cover_before:
            shutil.copy2(cover_before, directory / "cover.before")
        if cover_after:
            (directory / "cover.after").write_bytes(cover_after)
    except OSError as error:
        shutil.rmtree(directory, ignore_errors=True)
        raise RevisionError(MSG_APPLY_FAILED) from error
    before = snapshot(track, path)
    before["fingerprint"] = fingerprint(before)
    revision = {
        "id": directory.name,
        "version": REVISION_VERSION,
        "state": "prepared",
        "owner": current_user(),
        "track_id": str(track_id),
        "created_at": _now(),
        "updated_at": _now(),
        "values": cleaned,
        "identifiers": additions,
        "source": str(source or "MusicBrainz")[:100],
        "url": str(url or "")[:500],
        "before": before,
        "after": None,
        "error": None,
        "applied_at": None,
        "undone_at": None,
    }
    return _save(revision)


def _restore_cover(track_id, revision):
    directory = revision_directory(revision["id"])
    target = _cover_target(track_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    backup = directory / "cover.before"
    if backup.is_file() and (revision.get("before") or {}).get("cover_file"):
        shutil.copy2(backup, target)
    elif target.exists():
        target.unlink()


@serialized
def apply_revision(revision_id):
    """Write only confirmed values, then record the resulting fingerprint."""
    revision = load_revision(revision_id)
    if revision is None:
        raise RevisionError(MSG_NOT_FOUND)
    if revision["state"] == "applied":
        return revision
    if revision["state"] != "prepared":
        raise ValueError(MSG_BAD_STATE)
    library_data, track, path = _find_track(revision["track_id"])
    original_library = json.loads(json.dumps(library_data, ensure_ascii=False, default=str))
    if fingerprint(snapshot(track, path)) != (revision.get("before") or {}).get("fingerprint"):
        revision["state"] = "failed"
        revision["error"] = MSG_CONFLICT
        _save(revision)
        raise RevisionConflict(MSG_CONFLICT)
    directory = revision_directory(revision["id"])
    cover_after_path = directory / "cover.after"
    cover_after = cover_after_path.read_bytes() if cover_after_path.is_file() else None
    try:
        if path:
            tag_editor.write_verified(path, revision["values"], cover_after)
        if cover_after:
            save_custom_cover(revision["track_id"], BytesIO(cover_after))
        updated_library = load_library()
        updated = next((item for item in updated_library if str(item.get("id")) == str(revision["track_id"])), None)
        if updated is None:
            raise ValueError(MSG_TRACK_NOT_FOUND)
        updated.update(revision["values"])
        identifiers = dict(updated.get("identifiers") or {})
        identifiers.update(revision.get("identifiers") or {})
        updated["identifiers"] = identifiers
        sources = [item for item in (updated.get("metadata_sources") or []) if isinstance(item, dict)]
        sources = [item for item in sources if item.get("revision_id") != revision["id"]]
        sources.append({
            "source": revision.get("source") or "MusicBrainz",
            "url": revision.get("url") or "",
            "revision_id": revision["id"],
            "applied_at": _now(),
        })
        updated["metadata_sources"] = sources[-10:]
        save_library(updated_library)
    except Exception as error:
        backup = directory / "audio.before"
        if path and backup.is_file():
            shutil.copy2(backup, path)
        _restore_cover(revision["track_id"], revision)
        save_library(original_library)
        revision["state"] = "failed"
        revision["error"] = _safe_error(error)
        _save(revision)
        raise RevisionError(MSG_APPLY_FAILED) from error
    final, final_track, final_path = _find_track(revision["track_id"])
    revision["after"] = snapshot(final_track, final_path)
    revision["after"]["fingerprint"] = fingerprint(revision["after"])
    revision["state"] = "applied"
    revision["applied_at"] = _now()
    revision["error"] = None
    return _save(revision)


@serialized
def undo_revision(revision_id):
    """Restore only this revision's fields and bytes, refusing stale targets."""
    revision = load_revision(revision_id)
    if revision is None:
        raise RevisionError(MSG_NOT_FOUND)
    if revision["state"] == "undone":
        return revision
    if revision["state"] != "applied":
        raise ValueError(MSG_BAD_STATE)
    library_data, track, path = _find_track(revision["track_id"])
    if fingerprint(snapshot(track, path)) != (revision.get("after") or {}).get("fingerprint"):
        raise RevisionConflict(MSG_CONFLICT)
    original_library = json.loads(json.dumps(load_library(), ensure_ascii=False, default=str))
    try:
        backup = revision_directory(revision["id"]) / "audio.before"
        if path and backup.is_file():
            shutil.copy2(backup, path)
        _restore_cover(revision["track_id"], revision)
        before = revision["before"]
        for field in SUPPORTED_FIELDS:
            if field in (revision.get("values") or {}):
                track[field] = (before.get("fields") or {}).get(field, "")
        track["identifiers"] = dict(before.get("identifiers") or {})
        track["cover_path"] = before.get("cover", "")
        track["metadata_sources"] = [
            item for item in (track.get("metadata_sources") or [])
            if not (isinstance(item, dict) and item.get("revision_id") == revision["id"])
        ]
        save_library(library_data)
    except Exception as error:
        save_library(original_library)
        raise RevisionError(MSG_APPLY_FAILED) from error
    revision["state"] = "undone"
    revision["undone_at"] = _now()
    revision["error"] = None
    return _save(revision)


@serialized
def reconcile_revisions():
    """Never guess success from an incomplete journal; mark it failed explicitly."""
    changed = 0
    for revision in list_revisions():
        if revision.get("state") != "prepared":
            continue
        try:
            _, track, path = _find_track(revision["track_id"])
            current = fingerprint(snapshot(track, path))
        except ValueError:
            current = ""
        if (revision.get("after") or {}).get("fingerprint") and current == revision["after"]["fingerprint"]:
            revision["state"] = "applied"
            revision["error"] = None
        else:
            revision["state"] = "failed"
            revision["error"] = MSG_REPAIRED
        _save(revision)
        changed += 1
    return changed


@serialized
def delete_revision(revision_id):
    revision = load_revision(revision_id)
    if revision is None:
        return False
    directory = revision_directory(revision_id)
    if directory.is_dir():
        shutil.rmtree(directory, ignore_errors=True)
    path = revision_path(revision_id)
    if path.exists():
        path.unlink()
    return True
