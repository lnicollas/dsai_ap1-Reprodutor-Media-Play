"""Group the library by artist, album or genre for the cover grid."""

from core.i18n import N_
from collections import Counter

from core.library_filters import normalized
from core.playback_queue import duration_seconds

KINDS = ("artist", "album", "genre")
UNKNOWN = {"artista desconhecido", "album desconhecido", "genero desconhecido", "", "n/a"}
UNKNOWN_LABEL = {"artist": N_("Artista desconhecido"), "album": N_("Álbum desconhecido"), "genre": N_("Gênero desconhecido")}


def _value(track, kind):
    value = str(track.get(kind) or "").strip()
    return "" if normalized(value) in UNKNOWN else value


def group_key(track, kind):
    if kind == "album":
        album = _value(track, "album")
        if not album:
            return ""
        artist = _value(track, "album_artist") or _value(track, "artist")
        return f"{normalized(album)}\n{normalized(artist)}"
    return normalized(_value(track, kind))


def groups(library, kind, sort="name", has_cover=None):
    """Return groups with name, count, duration, cover and tracks; unknown goes last."""
    if kind not in KINDS:
        raise ValueError("Agrupamento inválido.")
    if sort not in ("name", "count"):
        raise ValueError("Ordenação inválida.")
    has_cover = has_cover or (lambda track: bool(track.get("cover_path")) and "default" not in str(track.get("cover_path")))
    found = {}
    for track in library:
        key = group_key(track, kind)
        group = found.get(key)
        if group is None:
            name = _value(track, kind) or UNKNOWN_LABEL[kind]
            group = found[key] = {"key": key, "kind": kind, "name": name, "tracks": [], "duration": 0.0,
                                  "cover": "", "known": bool(key), "spellings": Counter()}
            if kind == "album":
                group["artist"] = _value(track, "album_artist") or _value(track, "artist")
                group["year"] = str(track.get("year") or "").strip() if str(track.get("year") or "") not in ("N/A",) else ""
        group["tracks"].append(track)
        if key:
            group["spellings"][_value(track, kind)] += 1
        group["duration"] += duration_seconds(track)
        if not group["cover"] and has_cover(track):
            group["cover"] = track.get("cover_path", "")
    result = list(found.values())
    for group in result:
        # A grafia mais usada nomeia o grupo ("Disco" vence "disco").
        spellings = group.pop("spellings")
        if spellings:
            group["name"] = spellings.most_common(1)[0][0]
        group["count"] = len(group["tracks"])
        group["tracks"].sort(key=_track_order)
    if sort == "count":
        result.sort(key=lambda group: (not group["known"], -group["count"], normalized(group["name"])))
    else:
        result.sort(key=lambda group: (not group["known"], normalized(group["name"])))
    return result


def _track_order(track):
    number = str(track.get("track_number") or "").split("/")[0]
    return (int(number) if number.isdigit() else 10 ** 6, normalized(track.get("title", "")))


def find_group(library, kind, key):
    return next((group for group in groups(library, kind) if group["key"] == key), None)


def sub_groups(group):
    """Artist pages list their albums; genre pages list their artists."""
    if group["kind"] == "artist":
        return groups(group["tracks"], "album")
    if group["kind"] == "genre":
        return groups(group["tracks"], "artist")
    return []


def paginate(items, page, size=24):
    pages = max(1, (len(items) + size - 1) // size)
    page = min(max(1, page), pages)
    return items[(page - 1) * size:page * size], pages
