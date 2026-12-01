"""Tolerant, paginated views of a Subsonic catalog.

Every function accepts an injected client so tests never open a socket. Only small
normalized dictionaries leave this module: no authenticated URL, token or raw JSON
is kept in UI state.
"""

from dataclasses import dataclass

from core.i18n import N_

DEFAULT_SIZE = 50
MAX_SIZE = 100
MAX_PAGES = 20

MSG_BAD_PAGE = N_("Página inválida.")
MSG_PAGE_LIMIT = N_("Limite de páginas atingido.")
MSG_BAD_RESPONSE = N_("O catálogo remoto devolveu dados inesperados.")
MSG_BAD_ID = N_("Identificador remoto inválido.")


class CatalogError(ValueError):
    """Catalog problem that is safe to display in the UI."""


@dataclass(frozen=True)
class CatalogPage:
    """One bounded page of normalized records."""

    items: tuple
    offset: int
    size: int
    total: int

    @property
    def next_offset(self):
        following = self.offset + len(self.items)
        return following if following < self.total else None

    def __repr__(self):
        return f"CatalogPage(offset={self.offset}, size={self.size}, total={self.total})"


def _bounds(offset, size):
    offset = _integer(offset, 0)
    size = _integer(size, DEFAULT_SIZE)
    if offset < 0 or size <= 0 or size > MAX_SIZE or offset // size >= MAX_PAGES:
        raise CatalogError(MSG_PAGE_LIMIT if size > 0 and offset // size >= MAX_PAGES else MSG_BAD_PAGE)
    return offset, size


def _integer(value, default=0):
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _text(value, default=""):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return default


def _remote_id(value):
    result = _text(value)
    if not result or any(ord(char) < 32 for char in result):
        raise CatalogError(MSG_BAD_ID)
    return result


def _entries(envelope, *names):
    """Accept the several list shapes used by Subsonic servers and fakes."""
    if not isinstance(envelope, dict):
        raise CatalogError(MSG_BAD_RESPONSE)
    for name in names:
        value = envelope.get(name)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            nested = value.get(name[:-1] if name.endswith("s") else name)
            if isinstance(nested, dict):
                nested = [nested]
            if isinstance(nested, list):
                return [item for item in nested if isinstance(item, dict)]
            # getArtists uses one key ("artist") inside a wrapper ("artists").
            for key, item in value.items():
                if isinstance(item, list):
                    return [entry for entry in item if isinstance(entry, dict)]
                if isinstance(item, dict) and key != "album":
                    return [item]
    return []


def _page(items, offset, size):
    if offset >= len(items):
        return CatalogPage((), offset, size, len(items))
    return CatalogPage(tuple(items[offset:offset + size]), offset, size, len(items))


def _server_page(items, offset, size):
    """Subsonic does not report a total for these endpoints.

    A full page is the only safe signal that another request may return more, so the
    estimated total leaves exactly one extra item available to the pager.
    """
    total = offset + len(items) + (1 if len(items) == size else 0)
    return CatalogPage(tuple(items), offset, size, total)


def _artist(item):
    return {
        "remote_id": _remote_id(item.get("id")),
        "name": _text(item.get("name"), "Artista"),
        "album_count": max(0, _integer(item.get("albumCount"))),
    }


def _album(item):
    return {
        "remote_id": _remote_id(item.get("id")),
        "title": _text(item.get("name"), "Álbum"),
        "artist": _text(item.get("artist"), "Artista"),
        "year": max(0, _integer(item.get("year"))),
        "song_count": max(0, _integer(item.get("songCount"))),
        "cover_id": _text(item.get("coverArt")),
    }


def _track(item):
    return {
        "remote_id": _remote_id(item.get("id")),
        "title": _text(item.get("title"), "Faixa"),
        "artist": _text(item.get("artist"), "Artista"),
        "album": _text(item.get("album"), "Álbum"),
        "duration": max(0, _integer(item.get("duration"))),
        "track": max(0, _integer(item.get("track"))),
        "cover_id": _text(item.get("coverArt")),
    }


def _playlist(item):
    return {
        "remote_id": _remote_id(item.get("id")),
        "name": _text(item.get("name"), "Playlist"),
        "song_count": max(0, _integer(item.get("songCount"))),
        "owner": _text(item.get("owner")),
        "public": bool(item.get("public")),
    }


def artists(client, offset=0, size=DEFAULT_SIZE):
    """Artists in alphabetical order; Subsonic returns them in one response."""
    offset, size = _bounds(offset, size)
    envelope = client.json("getArtists")
    items = [_artist(item) for item in _entries(envelope, "artists", "artist")]
    items.sort(key=lambda item: item["name"].casefold())
    return _page(items, offset, size)


def albums(client, offset=0, size=DEFAULT_SIZE):
    """Albums fetched one page at a time from getAlbumList2."""
    offset, size = _bounds(offset, size)
    envelope = client.json("getAlbumList2", {"type": "alphabetical", "offset": offset, "size": size})
    items = [_album(item) for item in _entries(envelope, "albumList2", "album")]
    return _server_page(items, offset, size)


def album_tracks(client, album_id, offset=0, size=DEFAULT_SIZE):
    """Songs of one album, bounded locally because getAlbum returns them all."""
    offset, size = _bounds(offset, size)
    envelope = client.json("getAlbum", {"id": _remote_id(album_id)})
    items = [_track(item) for item in _entries(envelope, "album", "song")]
    return _page(items, offset, size)


def search(client, query, offset=0, size=DEFAULT_SIZE):
    """Song search with Subsonic-side pagination."""
    offset, size = _bounds(offset, size)
    query = _text(query)
    if not query:
        raise CatalogError(MSG_BAD_RESPONSE)
    envelope = client.json("getSearch3", {
        "query": query, "songOffset": offset, "songCount": size,
        "artistCount": 0, "albumCount": 0,
    })
    items = [_track(item) for item in _entries(envelope, "searchResults3", "song")]
    return _server_page(items, offset, size)


def playlists(client, offset=0, size=DEFAULT_SIZE):
    """Remote playlists visible to the authenticated account."""
    offset, size = _bounds(offset, size)
    envelope = client.json("getPlaylists")
    items = [_playlist(item) for item in _entries(envelope, "playlists", "playlist")]
    return _page(items, offset, size)


def playlist_tracks(client, playlist_id, offset=0, size=DEFAULT_SIZE):
    """Ordered songs of one remote playlist, with no fallback substitution."""
    offset, size = _bounds(offset, size)
    envelope = client.json("getPlaylist", {"id": _remote_id(playlist_id)})
    items = [_track(item) for item in _entries(envelope, "playlist", "song")]
    return _page(items, offset, size)
