"""Remember the last queue of an account and save a queue as a playlist."""

import json
import math
from pathlib import Path

from core.playback_queue import queue_entry
from core.sources import is_local_track
from core.user_storage import accessible_path, atomic_json, scoped_path, serialized

LEGACY_FILE = "storage/last_queue.json"
MAX_ENTRIES = 2000
PODCAST_FIELDS = ("id", "title", "artist", "album", "genre", "filepath", "duration", "duration_str",
                  "source_type", "podcast", "mime_type")


def _path():
    return Path(scoped_path(LEGACY_FILE, "last_queue.json"))


def snapshot(player):
    """Small, JSON-ready description of the queue (library ids; podcast episodes in full)."""
    entries = []
    for track in player.queue[:MAX_ENTRIES]:
        if track.get("podcast"):
            entries.append({field: track.get(field) for field in PODCAST_FIELDS})
        else:
            entries.append({"id": track["id"]})
    position = getattr(player, "_paused_at_pos", 0) or 0
    return {"version": 1, "entries": entries, "index": player.current_index,
            "position": round(float(position), 1) if math.isfinite(position) else 0.0, "repeat": player.repeat_mode}


@serialized
def save_last_queue(player):
    data = snapshot(player)
    atomic_json(_path(), data)
    return data


@serialized
def clear_last_queue():
    _path().unlink(missing_ok=True)


@serialized
def load_last_queue(library):
    """(tracks, index, position, repeat, skipped) or None when nothing usable was saved."""
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        return None
    lookup = {track["id"]: track for track in library if is_local_track(track)}
    tracks, skipped, index_map = [], 0, {}
    for position, entry in enumerate(data["entries"][:MAX_ENTRIES]):
        if not isinstance(entry, dict):
            skipped += 1
            continue
        if entry.get("podcast"):
            path = str(entry.get("filepath") or "")
            track = dict(entry) if path and accessible_path(path) and Path(path).is_file() else None
        else:
            track = lookup.get(entry.get("id"))
        if track is None:
            skipped += 1
            continue
        index_map[position] = len(tracks)
        tracks.append(track)
    if not tracks:
        return None
    index = data.get("index")
    index = index_map.get(index, 0) if isinstance(index, int) else 0
    try:
        position = max(0.0, float(data.get("position", 0)))
    except (TypeError, ValueError):
        position = 0.0
    if not math.isfinite(position):
        position = 0.0
    repeat = data.get("repeat") if data.get("repeat") in ("off", "all", "one") else "off"
    return tracks, index, position, repeat, skipped


def restore_into(player, library):
    """Load the saved queue paused at its position; returns (count, skipped) or None."""
    saved = load_last_queue(library)
    if saved is None:
        return None
    tracks, index, position, repeat, skipped = saved
    player.queue = [queue_entry(track) for track in tracks]
    player.original_queue = list(player.queue)
    player.current_index = index
    player.queue_version += 1
    player.repeat_mode = repeat
    player.is_playing, player.is_paused = True, True
    player._paused_at_pos = player._play_start_pos = position
    player.command_version += 1
    player.last_action = "restore"
    return len(tracks), skipped


def save_queue_as_playlist(player, name):
    """Manual playlist with the library tracks of the queue, in order, without repeats."""
    from core.playlist import create_playlist, reorder_playlist_tracks
    name = str(name or "").strip()
    if not name or len(name) > 100:
        raise ValueError("O nome deve ter de 1 a 100 caracteres.")
    ids = list(dict.fromkeys(track["id"] for track in player.queue if not track.get("podcast")))
    if not ids:
        raise ValueError("A fila não tem faixas da biblioteca.")
    playlist = create_playlist(name)
    reorder_playlist_tracks(playlist["id"], ids)
    return dict(playlist, track_ids=ids)
