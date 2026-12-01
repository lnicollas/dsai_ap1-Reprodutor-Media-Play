"""Duplicate detection, merging and library cleanup."""

import hashlib
import os
from pathlib import Path

from core.library import COVERS_DIR, MEDIA_DIR, load_library, resolve_filepath, save_library
from core.library_filters import normalized
from core.playback_queue import duration_seconds
from core.sources import is_local_track, normalize_external_url
from core.user_storage import accessible_path, scoped_path, serialized

UNKNOWN = {"artista desconhecido", "album desconhecido", "genero desconhecido", "n/a", ""}
LOSSLESS = {"flac": 2, "wav": 1}


def file_hash(path, chunk=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def _url(track):
    try:
        return normalize_external_url(track.get("external_url", ""))
    except ValueError:
        return None


def quality(track):
    """Higher is better: favorite, real cover, filled tags, lossless and duration."""
    tags = sum(normalized(track.get(field, "")) not in UNKNOWN for field in ("artist", "album", "genre", "year"))
    cover = bool(track.get("cover_path")) and "default" not in str(track.get("cover_path"))
    return (bool(track.get("favorite")), cover, tags, LOSSLESS.get(track.get("format", ""), 0), duration_seconds(track))


def find_duplicates(library, hasher=file_hash):
    """Groups of duplicates: content (same bytes), song (title+artist+duration) and link."""
    groups, grouped = [], set()

    def add(kind, tracks):
        tracks = [track for track in tracks if track["id"] not in grouped]
        if len(tracks) > 1:
            grouped.update(track["id"] for track in tracks)
            keep = max(tracks, key=quality)
            groups.append({"kind": kind, "tracks": tracks, "keep": keep["id"]})

    by_hash, by_url = {}, {}
    for track in library:
        if is_local_track(track):
            path = resolve_filepath(track.get("filepath", ""))
            if path and os.path.isfile(path):
                try:
                    by_hash.setdefault(hasher(path), []).append(track)
                except OSError:
                    pass
        else:
            url = _url(track)
            if url:
                by_url.setdefault(url, []).append(track)
    for tracks in by_hash.values():
        add("content", tracks)
    for tracks in by_url.values():
        add("link", tracks)
    songs = {}
    for track in library:
        title, artist = normalized(track.get("title", "")), normalized(track.get("artist", ""))
        if is_local_track(track) and title and artist not in UNKNOWN:
            songs.setdefault((title, artist), []).append(track)
    for tracks in songs.values():
        tracks = sorted(tracks, key=duration_seconds)
        cluster = [tracks[0]]
        for track in tracks[1:]:
            if duration_seconds(track) - duration_seconds(cluster[-1]) <= 2:
                cluster.append(track)
            else:
                add("song", cluster)
                cluster = [track]
        add("song", cluster)
    return groups


def _delete_file(track):
    path = resolve_filepath(track.get("filepath", ""))
    media = Path(scoped_path(MEDIA_DIR, "media")).resolve()
    if path and accessible_path(path) and Path(path).resolve().is_relative_to(media) and os.path.isfile(path):
        os.unlink(path)
        return True
    return False


@serialized
def merge_duplicates(keep_id, remove_ids, delete_files=False):
    """Keep one track; playlists, favorite, gain and lyrics move to it."""
    from core.lyrics import _uploaded_path
    from core.playlist import load_playlists, save_playlists
    remove_ids = [identity for identity in remove_ids if identity != keep_id]
    library = load_library()
    lookup = {track["id"]: track for track in library}
    if keep_id not in lookup or not remove_ids or any(identity not in lookup for identity in remove_ids):
        raise ValueError("Escolha faixas da biblioteca para mesclar.")
    keep = lookup[keep_id]
    removed = [lookup[identity] for identity in remove_ids]
    keep["favorite"] = bool(keep.get("favorite")) or any(track.get("favorite") for track in removed)
    if not keep.get("gain_db"):
        keep["gain_db"] = next((track["gain_db"] for track in removed if track.get("gain_db")), keep.get("gain_db", 0))
    merged = set(keep.get("merged_ids", [])) | set(remove_ids)
    for track in removed:
        merged |= set(track.get("merged_ids", []))
    keep["merged_ids"] = sorted(merged)
    target = _uploaded_path(keep_id)
    for track in removed:
        source = _uploaded_path(track["id"])
        if source.is_file():
            if not target.is_file():
                source.replace(target)
            else:
                source.unlink()
    playlists = load_playlists()
    for playlist in playlists:
        ids = playlist.get("track_ids", [])
        if any(identity in remove_ids for identity in ids):
            replaced = [keep_id if identity in remove_ids else identity for identity in ids]
            playlist["track_ids"] = list(dict.fromkeys(replaced))
    save_playlists(playlists)
    _repoint_history(keep_id, set(remove_ids))
    save_library([track for track in library if track["id"] not in remove_ids])
    deleted = sum(_delete_file(track) for track in removed) if delete_files else 0
    return {"kept": keep_id, "removed": len(removed), "deleted_files": deleted}


def _repoint_history(keep_id, remove_ids):
    """Plays of merged tracks count for the kept one; the old id stays in the event."""
    from core.listening_history import history_path, history_state
    from core.user_storage import atomic_json, user_directory
    if user_directory() is None:
        return
    try:
        state = history_state()
    except ValueError:
        return
    changed = False
    for event in state["events"]:
        if event["track_id"] in remove_ids:
            event.setdefault("original_track_id", event["track_id"])
            event["track_id"] = keep_id
            changed = True
    if changed:
        atomic_json(history_path(), state)


def missing_files(library):
    return [track for track in library if is_local_track(track)
            and not (resolve_filepath(track.get("filepath", "")) and os.path.isfile(resolve_filepath(track.get("filepath", ""))))]


def _folder_files(folder):
    folder = Path(folder)
    return sorted(path for path in folder.iterdir() if path.is_file()) if folder.is_dir() else []


def orphan_media(library):
    known = {os.path.realpath(resolve_filepath(track.get("filepath", ""))) for track in library if is_local_track(track)}
    return [path for path in _folder_files(scoped_path(MEDIA_DIR, "media")) if os.path.realpath(path) not in known]


def orphan_covers(library):
    known = {os.path.realpath(track.get("cover_path", "")) for track in library if track.get("cover_path")}
    return [path for path in _folder_files(scoped_path(COVERS_DIR, "covers"))
            if os.path.realpath(path) not in known and "default" not in path.name]


def outside_playlists(library, playlists):
    used = {identity for playlist in playlists if playlist.get("type") != "smart" for identity in playlist.get("track_ids", [])}
    return [track for track in library if track["id"] not in used]


@serialized
def remove_missing():
    library = load_library()
    gone = {track["id"] for track in missing_files(library)}
    save_library([track for track in library if track["id"] not in gone])
    return len(gone)


@serialized
def delete_orphans(paths):
    """Delete only files that are still orphans inside the account media/cover folders."""
    library = load_library()
    allowed = {os.path.realpath(path) for path in orphan_media(library) + orphan_covers(library)}
    count = 0
    for path in paths:
        if os.path.realpath(path) in allowed:
            os.unlink(path)
            count += 1
    return count
