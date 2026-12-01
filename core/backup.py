"""Account backup as a zip with a checksummed manifest, and guarded restore."""

from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import uuid
import zipfile

from core.user_storage import atomic_json, data_root, serialized, user_directory

FORMAT = "media-play-backup"
VERSION = 1
MAX_TOTAL = 2 * 1024 ** 3
MAX_FILES = 10000
MAX_RATIO = 100
JSON_FILES = ("library.json", "playlists.json", "history.json", "audio_settings.json", "preferences.json",
              "goals.json", "bookmarks.json", "last_queue.json", "podcasts/podcasts.json")
ALLOWED = re.compile(r"^(?:" + "|".join(re.escape(name) for name in JSON_FILES) +
                     r"|lyrics/[A-Za-z0-9_-]{1,80}\.lrc|covers/[^/\\]{1,200}\.png"
                     r"|media/[^/\\]{1,255}\.(?:mp3|wav|flac)|podcasts/feed_[0-9a-f]{16}/pod_[0-9a-f]{16}\.(?:mp3|m4a|ogg))$", re.I)
MEDIA = re.compile(r"^(media|podcasts/feed_[0-9a-f]{16})/", re.I)


class BackupError(ValueError):
    """Invalid or unsafe backup file."""


def _account():
    directory = user_directory()
    if directory is None:
        raise BackupError("Entre na sua conta para usar o backup.")
    return directory


def _counts(directory):
    def size(name, key=None):
        try:
            data = json.loads((directory / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0
        data = data.get(key, []) if key and isinstance(data, dict) else data
        return len(data) if isinstance(data, list) else 0
    return {"tracks": size("library.json"), "playlists": size("playlists.json"), "plays": size("history.json", "events")}


def create_backup(include_media=False):
    """Zip bytes of the current account; media and podcast audio only when asked."""
    directory = _account()
    files, buffer = {}, BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            name = path.relative_to(directory).as_posix()
            if not ALLOWED.match(name) or (MEDIA.match(name) and not include_media):
                continue
            content = path.read_bytes()
            files[name] = {"sha256": hashlib.sha256(content).hexdigest(), "size": len(content)}
            archive.writestr(name, content)
        manifest = {"format": FORMAT, "version": VERSION, "created_at": datetime.now(timezone.utc).isoformat(),
                    "include_media": include_media, "counts": _counts(directory), "files": files}
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return buffer.getvalue()


def _check_entry(info):
    name = info.filename
    path = PurePosixPath(name)
    if name.startswith("/") or "\\" in name or ".." in path.parts or ":" in name:
        raise BackupError(f"Caminho não permitido no backup: {name}")
    if stat.S_ISLNK(info.external_attr >> 16):
        raise BackupError(f"Links simbólicos não são aceitos: {name}")
    if name != "manifest.json" and not ALLOWED.match(name):
        raise BackupError(f"Arquivo não esperado no backup: {name}")
    if info.file_size > 1024 * 1024 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
        raise BackupError("Compressão suspeita no backup (possível zip bomb).")


def _validate_json(name, data):
    expected = {"library.json": list, "playlists.json": list, "bookmarks.json": dict, "podcasts/podcasts.json": dict}
    if name in expected and not isinstance(data, expected[name]):
        raise BackupError(f"Formato inválido em {name}.")
    if name == "history.json" and not (isinstance(data, dict) and isinstance(data.get("events"), list)
                                       and isinstance(data.get("generation"), str)):
        raise BackupError("Formato inválido em history.json.")
    if name == "library.json" and not all(isinstance(item, dict) and isinstance(item.get("id"), str) for item in data):
        raise BackupError("Faixa inválida em library.json.")


def read_backup(content):
    """Validate the zip and return (manifest, {name: bytes})."""
    if len(content) > MAX_TOTAL:
        raise BackupError("O backup é maior que 2 GB.")
    try:
        archive = zipfile.ZipFile(BytesIO(content))
    except zipfile.BadZipFile as error:
        raise BackupError("O arquivo não é um zip válido.") from error
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_FILES:
            raise BackupError("O backup tem arquivos demais.")
        if sum(info.file_size for info in infos) > MAX_TOTAL:
            raise BackupError("O conteúdo do backup passa de 2 GB.")
        for info in infos:
            _check_entry(info)
        try:
            manifest = json.loads(archive.read("manifest.json"))
        except KeyError as error:
            raise BackupError("Backup sem manifest.json.") from error
        except ValueError as error:
            raise BackupError("manifest.json inválido.") from error
        if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or manifest.get("version") != VERSION:
            raise BackupError("Este arquivo não é um backup do Media Play compatível.")
        listed = manifest.get("files")
        names = {info.filename for info in infos if not info.is_dir()} - {"manifest.json"}
        if not isinstance(listed, dict) or set(listed) != names:
            raise BackupError("A lista de arquivos do manifest não confere com o zip.")
        files = {}
        for name in names:
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != listed[name].get("sha256"):
                raise BackupError(f"Arquivo corrompido no backup: {name}")
            if name.endswith(".json"):
                try:
                    _validate_json(name, json.loads(data))
                except ValueError as error:
                    if isinstance(error, BackupError):
                        raise
                    raise BackupError(f"JSON inválido em {name}.") from error
            files[name] = data
    return manifest, files


def _relocate(library, directory):
    """Paths from another machine or account point to this account's folders."""
    for track in library:
        if track.get("filepath"):
            track["filepath"] = str(directory / "media" / Path(track["filepath"].replace("\\", "/")).name)
        if track.get("cover_path") and "default_cover" not in track["cover_path"]:
            track["cover_path"] = str(directory / "covers" / Path(track["cover_path"].replace("\\", "/")).name)
    return library


def _load(directory, name, default):
    try:
        return json.loads((directory / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _merge(current, incoming, files):
    """Merge JSON documents by id; current data wins on conflicts."""
    library = _load(current, "library.json", [])
    known = {track["id"] for track in library}
    library += [track for track in json.loads(files.get("library.json", b"[]")) if track["id"] not in known]
    playlists = _load(current, "playlists.json", [])
    known = {playlist.get("id") for playlist in playlists}
    playlists += [item for item in json.loads(files.get("playlists.json", b"[]")) if item.get("id") not in known]
    history = _load(current, "history.json", None)
    if "history.json" in files:
        new = json.loads(files["history.json"])
        if history is None:
            history = new
        else:
            seen = {event.get("attempt_id") for event in history["events"]}
            history["events"] += [event for event in new["events"] if event.get("attempt_id") not in seen]
    marks = _load(current, "bookmarks.json", {})
    for track_id, items in json.loads(files.get("bookmarks.json", b"{}")).items():
        ids = {item.get("id") for item in marks.get(track_id, [])}
        marks.setdefault(track_id, []).extend(item for item in items if item.get("id") not in ids)
    documents = {"library.json": _relocate(library, current), "playlists.json": playlists, "bookmarks.json": marks}
    if history is not None:
        documents["history.json"] = history
    return documents


@serialized
def restore_backup(content, mode="merge"):
    """Restore into the current account; `replace` drops current data first."""
    if mode not in ("merge", "replace"):
        raise BackupError("Modo de restauração inválido.")
    directory = _account()
    manifest, files = read_backup(content)
    data_root().mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="restore_", dir=data_root()))
    try:
        if mode == "merge" and directory.exists():
            shutil.copytree(directory, staging, dirs_exist_ok=True)
        for name, data in files.items():
            target = staging / name
            if mode == "merge" and (name.endswith(".json") or target.exists()):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        if mode == "merge":
            for name in JSON_FILES:
                if name in files and not (directory / name).exists():
                    (staging / name).parent.mkdir(parents=True, exist_ok=True)
                    (staging / name).write_bytes(files[name])
            documents = _merge(directory, staging, files)
        else:
            documents = {"library.json": _relocate(json.loads(files.get("library.json", b"[]")), directory)}
        for name, value in documents.items():
            atomic_json(staging / name, value)
        # Troca no fim: falhas antes deste ponto deixam os dados atuais intactos.
        trash = directory.with_name(f"{directory.name}.old-{uuid.uuid4().hex[:8]}")
        if directory.exists():
            directory.rename(trash)
        staging.rename(directory)
        shutil.rmtree(trash, ignore_errors=True)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return manifest
