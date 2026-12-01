"""Import ratings, favorites, play counts and playlists from iTunes/Music and Rhythmbox."""

from datetime import datetime, timezone
import plistlib
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ElementTree

from core.library import load_library, save_library
from core.playlist_io import match_entries, parse_path_map
from core.user_storage import serialized

MAX_BYTES = 20 * 1024 * 1024
MAX_TRACKS = 50000


class LibraryImportError(ValueError):
    """The exported library file could not be read."""


def _guard(content):
    if len(content) > MAX_BYTES:
        raise LibraryImportError("O arquivo deve ter no máximo 20 MB.")
    if b"<!ENTITY" in content.upper():
        raise LibraryImportError("Arquivos com entidades XML não são aceitos.")


def file_path(location):
    """file:///home/a/b%20c.mp3 -> /home/a/b c.mp3 (Windows drive letters kept)."""
    parts = urlsplit(str(location or ""))
    if parts.scheme != "file":
        return str(location or "")
    path = unquote(parts.path)
    if len(path) > 2 and path[0] == "/" and path[2] == ":":
        path = path[1:]
    return path


def _iso(moment):
    if isinstance(moment, datetime):
        return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()
    return ""


def _stars(value, scale):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(5, round(number / scale)))


def _int(value):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def parse_itunes(content):
    """iTunes/Music Library.xml -> (tracks, playlists)."""
    _guard(content)
    try:
        data = plistlib.loads(content)
    except Exception as error:
        raise LibraryImportError("Arquivo do iTunes inválido.") from error
    if not isinstance(data, dict) or not isinstance(data.get("Tracks"), dict):
        raise LibraryImportError("O arquivo não tem a lista de faixas do iTunes.")
    if len(data["Tracks"]) > MAX_TRACKS:
        raise LibraryImportError("O arquivo tem faixas demais.")
    tracks = {}
    for key, item in data["Tracks"].items():
        if not isinstance(item, dict):
            continue
        tracks[str(key)] = {
            "title": str(item.get("Name", "")), "artist": str(item.get("Artist", "")),
            "album": str(item.get("Album", "")), "genre": str(item.get("Genre", "")),
            "year": str(item.get("Year", "")), "rating": _stars(item.get("Rating", 0), 20),
            "plays": _int(item.get("Play Count", 0)), "last_played": _iso(item.get("Play Date UTC")),
            "favorite": bool(item.get("Loved") or item.get("Favorited")),
            "location": file_path(item.get("Location", "")),
        }
    playlists = []
    for item in data.get("Playlists", []) or []:
        if not isinstance(item, dict) or item.get("Master") or item.get("Distinguished Kind") or item.get("Folder"):
            continue
        ids = [str(entry.get("Track ID")) for entry in item.get("Playlist Items", []) or [] if isinstance(entry, dict)]
        playlists.append({"name": str(item.get("Name", "Playlist importada"))[:100],
                          "tracks": [tracks[i] for i in ids if i in tracks]})
    return list(tracks.values()), playlists


def _xml(content):
    _guard(content)
    if b"<!DOCTYPE" in content.upper():
        raise LibraryImportError("Arquivos com DOCTYPE não são aceitos.")
    try:
        return ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise LibraryImportError("XML inválido.") from error


def _text(node, name):
    found = node.find(name)
    return (found.text or "").strip() if found is not None and found.text else ""


def parse_rhythmbox(content, playlists_content=None):
    """rhythmdb.xml (+ optional playlists.xml) -> (tracks, playlists)."""
    root = _xml(content)
    if root.tag != "rhythmdb":
        raise LibraryImportError("O arquivo não é um rhythmdb.xml.")
    tracks, by_location = [], {}
    for entry in root.findall("entry"):
        if entry.get("type") != "song":
            continue
        if len(tracks) >= MAX_TRACKS:
            raise LibraryImportError("O arquivo tem faixas demais.")
        last = _int(_text(entry, "last-played"))
        year = ""
        days = _int(_text(entry, "date"))
        if days:
            # Rhythmbox guarda a data como dia juliano (1 = 1º de janeiro do ano 1).
            year = str(datetime.fromordinal(days).year)
        track = {
            "title": _text(entry, "title"), "artist": _text(entry, "artist"), "album": _text(entry, "album"),
            "genre": _text(entry, "genre"), "year": year, "rating": _stars(_text(entry, "rating") or 0, 1),
            "plays": _int(_text(entry, "play-count")),
            "last_played": datetime.fromtimestamp(last, timezone.utc).isoformat() if last else "",
            "favorite": False, "location": file_path(_text(entry, "location")),
        }
        tracks.append(track)
        by_location[_text(entry, "location")] = track
    playlists = []
    if playlists_content:
        lists = _xml(playlists_content)
        for item in lists.findall("playlist"):
            if item.get("type") != "static":
                continue
            entries = [by_location[node.text.strip()] for node in item.findall("location")
                       if node.text and node.text.strip() in by_location]
            playlists.append({"name": (item.get("name") or "Playlist importada")[:100], "tracks": entries})
    return tracks, playlists


def _entry(track):
    return {"location": track["location"], "title": track["title"], "artist": track["artist"]}


@serialized
def apply_import(tracks, playlists, path_map=""):
    """Update matched tracks and create missing playlists; returns a summary."""
    from core.playlist import create_playlist, load_playlists, reorder_playlist_tracks
    mapping = parse_path_map(path_map)
    library = load_library()
    lookup = {track["id"]: track for track in library}
    matched, missing = 0, []
    for track in tracks:
        found, _ = match_entries([_entry(track)], library, mapping)
        if not found:
            missing.append(track)
            continue
        target = lookup[found[0]]
        matched += 1
        if track["rating"]:
            target["rating"] = track["rating"]
        if track["favorite"]:
            target["favorite"] = True
        if track["plays"] > target.get("imported_plays", 0):
            target["imported_plays"] = track["plays"]
        if track["last_played"] > target.get("imported_last_played", ""):
            target["imported_last_played"] = track["last_played"]
    save_library(library)
    existing = {playlist["name"] for playlist in load_playlists()}
    created = 0
    for playlist in playlists:
        if playlist["name"] in existing:
            continue
        ids, _ = match_entries([_entry(track) for track in playlist["tracks"]], library, mapping)
        if not ids:
            continue
        new = create_playlist(playlist["name"])
        reorder_playlist_tracks(new["id"], ids)
        existing.add(playlist["name"])
        created += 1
    return {"tracks": len(tracks), "matched": matched, "missing": missing, "playlists": created}
