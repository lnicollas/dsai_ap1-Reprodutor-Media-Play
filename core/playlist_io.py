"""Playlist exchange as M3U, PLS and JSON; imports only match, never open, paths."""

import configparser
import json
import ntpath
import posixpath

from core.library_filters import normalized
from core.playback_queue import duration_seconds
from core.sources import is_local_track, normalize_external_url
from core.user_storage import user_directory

FORMATS = ("m3u", "pls", "json")
MAX_BYTES = 1024 * 1024
MAX_ENTRIES = 5000
JSON_FORMAT = "media-play-playlist"


def _location(track):
    """Web accounts export only file names, never server paths."""
    if not is_local_track(track):
        return track.get("external_url", "")
    path = track.get("filepath", "")
    if user_directory() is not None:
        return track.get("filename") or ntpath.basename(path)
    return path


def _label(track):
    artist = track.get("artist", "")
    return f"{artist} - {track.get('title', '')}" if artist else track.get("title", "")


def _seconds(track):
    duration = int(duration_seconds(track))
    return duration if duration > 0 else -1


def export_playlist(name, tracks, kind):
    if kind == "m3u":
        lines = ["#EXTM3U", f"#PLAYLIST:{name}"]
        for track in tracks:
            lines += [f"#EXTINF:{_seconds(track)},{_label(track)}", _location(track)]
        return "\n".join(lines) + "\n"
    if kind == "pls":
        lines = ["[playlist]"]
        for number, track in enumerate(tracks, 1):
            lines += [f"File{number}={_location(track)}", f"Title{number}={_label(track)}", f"Length{number}={_seconds(track)}"]
        lines += [f"NumberOfEntries={len(tracks)}", "Version=2"]
        return "\n".join(lines) + "\n"
    if kind == "json":
        return json.dumps({"format": JSON_FORMAT, "version": 1, "name": name, "tracks": [{
            "title": track.get("title", ""), "artist": track.get("artist", ""), "album": track.get("album", ""),
            "duration": duration_seconds(track), "source_type": "local" if is_local_track(track) else "external",
            "external_url": track.get("external_url", ""), "filename": track.get("filename") or ntpath.basename(track.get("filepath", "")),
            "location": _location(track),
        } for track in tracks]}, ensure_ascii=False, indent=2)
    raise ValueError("Formato de playlist inválido.")


def _split_label(label):
    artist, separator, title = label.partition(" - ")
    return (artist.strip(), title.strip()) if separator else ("", label.strip())


def _parse_m3u(text):
    entries, pending, name = [], None, ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#PLAYLIST:"):
            name = line[10:].strip()
        elif line.startswith("#EXTINF:"):
            _, _, label = line[8:].partition(",")
            artist, title = _split_label(label)
            pending = {"artist": artist, "title": title}
        elif line and not line.startswith("#"):
            entries.append(dict(pending or {}, location=line))
            pending = None
    return name, entries


def _parse_pls(text):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str.lower
    try:
        parser.read_string(text)
    except configparser.Error as error:
        raise ValueError("Arquivo PLS inválido.") from error
    if not parser.has_section("playlist"):
        raise ValueError("Arquivo PLS sem seção [playlist].")
    section = parser["playlist"]
    numbers = sorted(int(key[4:]) for key in section if key.startswith("file") and key[4:].isdigit())
    entries = []
    for number in numbers:
        artist, title = _split_label(section.get(f"title{number}", ""))
        entries.append({"location": section[f"file{number}"].strip(), "artist": artist, "title": title})
    return "", entries


def _parse_json(text):
    try:
        data = json.loads(text)
    except ValueError as error:
        raise ValueError("JSON de playlist inválido.") from error
    if not isinstance(data, dict) or data.get("format") != JSON_FORMAT or not isinstance(data.get("tracks"), list):
        raise ValueError("JSON não é uma playlist do Media Play.")
    entries = []
    for item in data["tracks"]:
        if isinstance(item, dict):
            entries.append({key: str(item.get(key) or "") for key in ("location", "title", "artist", "external_url", "filename")})
    return str(data.get("name") or ""), entries


def parse_playlist(content, filename=""):
    """Return (name, entries). Format comes from the extension, else from the content."""
    if isinstance(content, bytes):
        if len(content) > MAX_BYTES:
            raise ValueError("A playlist deve ter no máximo 1 MB.")
        content = content.decode("utf-8-sig", errors="replace")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    stripped = content.lstrip()
    if extension == "json" or stripped.startswith("{"):
        name, entries = _parse_json(content)
    elif extension == "pls" or stripped.lower().startswith("[playlist]"):
        name, entries = _parse_pls(content)
    else:
        name, entries = _parse_m3u(content)
    if len(entries) > MAX_ENTRIES:
        raise ValueError(f"A playlist deve ter no máximo {MAX_ENTRIES} faixas.")
    return name, entries


def parse_path_map(text):
    """`origem => destino` lines; longest source prefix wins."""
    mapping = []
    for number, raw in enumerate((text or "").splitlines(), 1):
        if not raw.strip():
            continue
        source, separator, target = raw.partition("=>")
        if not separator or not source.strip():
            raise ValueError(f"Linha {number} do mapeamento: use 'origem => destino'.")
        mapping.append((_slashes(source.strip()), _slashes(target.strip())))
    return sorted(mapping, key=lambda item: -len(item[0]))


def _slashes(path):
    return path.replace("\\", "/")


def _mapped(location, mapping):
    location = _slashes(location)
    for source, target in mapping:
        if location.casefold().startswith(source.casefold()):
            return target + location[len(source):]
    return location


def _url(value):
    try:
        return normalize_external_url(value)
    except ValueError:
        return None


def match_entries(entries, library, mapping=()):
    """Return (track_ids without repeats, unmatched entries)."""
    by_url, by_path, by_name, by_label = {}, {}, {}, {}
    for track in library:
        if is_local_track(track):
            path = _slashes(track.get("filepath", ""))
            by_path.setdefault(path.casefold(), track["id"])
            for name in (track.get("filename"), posixpath.basename(path)):
                if name:
                    by_name.setdefault(name.casefold(), track["id"])
        else:
            url = _url(track.get("external_url", ""))
            if url:
                by_url.setdefault(url, track["id"])
        by_label.setdefault((normalized(track.get("title", "")), normalized(track.get("artist", ""))), track["id"])
    found, missing = [], []
    for entry in entries:
        location = entry.get("external_url") or entry.get("location", "")
        url = _url(location) if location.lower().startswith("https://") else None
        path = _mapped(entry.get("location", ""), mapping)
        name = entry.get("filename") or posixpath.basename(path)
        title = normalized(entry.get("title", ""))
        identity = (by_url.get(url) if url else None) or (by_path.get(path.casefold()) if path else None) \
            or (by_name.get(name.casefold()) if name else None) \
            or (by_label.get((title, normalized(entry.get("artist", "")))) if title else None)
        if identity:
            if identity not in found:
                found.append(identity)
        else:
            missing.append(entry)
    return found, missing


def import_playlist(content, filename, library, path_map=""):
    """Parse, match and create a manual playlist; returns (playlist, missing entries)."""
    from core.playlist import create_playlist, reorder_playlist_tracks
    mapping = parse_path_map(path_map)
    name, entries = parse_playlist(content, filename)
    found, missing = match_entries(entries, library, mapping)
    fallback = filename.rsplit(".", 1)[0] if filename else "Playlist importada"
    playlist = create_playlist((name or fallback)[:100])
    reorder_playlist_tracks(playlist["id"], found)
    playlist["track_ids"] = found
    return playlist, missing
