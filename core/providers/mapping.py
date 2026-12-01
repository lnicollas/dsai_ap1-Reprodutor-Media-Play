"""Pure conversion of remote tracks into external-library records."""

import hashlib

from core.providers import normalize
from core.providers.base import ProviderDescriptor, RemoteTrack

DEFAULT_COVER = "covers/default_cover.png"
UNKNOWN_ARTIST = "Artista Desconhecido"
UNKNOWN_ALBUM = "Album Desconhecido"
UNKNOWN_GENRE = "Genero Desconhecido"


def _stable_id(provider, remote_id):
    digest = hashlib.sha256(f"{provider}:{remote_id}".encode("utf-8")).hexdigest()
    return f"ext_{digest}"


def _duration(seconds):
    if seconds is None:
        return "—"
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def as_library_record(track, descriptor):
    """Return a library-compatible dict; never writes and never mutates input."""
    if not isinstance(track, RemoteTrack) or not isinstance(descriptor, ProviderDescriptor):
        raise TypeError
    url = normalize.public_url(track.url)
    if url is None:
        raise ValueError
    seconds = None if track.duration_ms is None else round(track.duration_ms / 1000)
    return {
        "id": _stable_id(descriptor.id, track.remote_id),
        "source_type": "external",
        "platform": descriptor.name,
        "external_url": url,
        "filepath": "",
        "filename": "",
        "title": track.title,
        "artist": ", ".join(track.artists) or UNKNOWN_ARTIST,
        "album": track.album or UNKNOWN_ALBUM,
        "year": "N/A",
        "genre": UNKNOWN_GENRE,
        "duration": seconds or 0,
        "duration_str": _duration(seconds),
        "cover_path": track.image_url or DEFAULT_COVER,
        "favorite": False,
    }
