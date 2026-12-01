"""Online radio stations as a library source; the browser plays the stream directly."""

import hashlib
import ipaddress
from urllib.parse import urlsplit

from core.library import DEFAULT_COVER, load_library, save_library
from core.sources import normalize_external_url, source_type
from core.user_storage import scoped_path, serialized

MAX_TEXT = 120


def validate_stream_url(url):
    """HTTPS only, and never a private, loopback or link-local address."""
    url = normalize_external_url(url)
    host = urlsplit(url).hostname
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            raise ValueError("O endereço da rádio aponta para a rede local.")
    else:
        if not address.is_global:
            raise ValueError("O endereço da rádio aponta para a rede local.")
    return url


def _text(value, label, required=False):
    value = " ".join(str(value or "").split())
    if required and not value:
        raise ValueError(f"Informe {label}.")
    if len(value) > MAX_TEXT:
        raise ValueError(f"{label.capitalize()}: use no máximo {MAX_TEXT} caracteres.")
    return value


def _station(url, name, genre, country):
    return {
        "id": "radio_" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:24], "source_type": "radio",
        "platform": "Rádio online", "external_url": url, "filepath": "", "filename": "",
        "title": name, "artist": country or "Rádio online", "album": "Rádio online",
        "genre": genre or "Genero Desconhecido", "country": country, "year": "N/A", "duration": 0,
        "duration_str": "ao vivo", "cover_path": scoped_path(DEFAULT_COVER, "covers/default_cover.png"), "favorite": False,
    }


@serialized
def add_station(url, name, genre="", country=""):
    url = validate_stream_url(url)
    station = _station(url, _text(name, "o nome da rádio", True), _text(genre, "o gênero"), _text(country, "o país"))
    library = load_library()
    if any(source_type(track) == "radio" and track.get("external_url") == url for track in library):
        raise ValueError("Esta rádio já está na biblioteca.")
    library.append(station)
    save_library(library)
    return station


def import_stations(content, filename):
    """Add every valid HTTPS stream of an M3U/PLS file; returns (added, skipped)."""
    from core.playlist_io import parse_playlist
    _, entries = parse_playlist(content, filename)
    added, skipped = [], []
    for entry in entries:
        location = entry.get("location", "")
        name = entry.get("title") or entry.get("artist") or urlsplit(location).hostname or ""
        try:
            added.append(add_station(location, name or location))
        except ValueError as error:
            skipped.append({"location": location, "reason": str(error)})
    return added, skipped
