"""Immutable provider contracts. Importing or constructing them performs no I/O."""

from abc import ABC
from dataclasses import dataclass
from enum import Enum
from typing import Generic, TypeVar
import re

from core.providers import normalize
from core.providers.errors import UnsupportedCapability


class Capability(str, Enum):
    CATALOG_SEARCH = "catalog_search"
    TRACK_READ = "track_read"
    ALBUM_READ = "album_read"
    ARTIST_READ = "artist_read"
    PLAYLIST_READ = "playlist_read"
    USER_LIBRARY_READ = "user_library_read"
    PREVIEW = "preview"
    WIDGET = "widget"
    DEEP_LINK = "deep_link"


class AuthMode(str, Enum):
    NONE = "none"
    OAUTH_PKCE = "oauth_pkce"
    OAUTH_AUTHORIZATION_CODE = "oauth_authorization_code"
    APP_CREDENTIALS = "app_credentials"


class SupportLevel(str, Enum):
    LINK_ONLY = "link_only"
    CATALOG = "catalog"
    USER_LIBRARY = "user_library"


class AccessStatus(str, Enum):
    PUBLIC = "public"
    APP_REGISTRATION = "app_registration"
    PARTNER_APPROVAL = "partner_approval"
    NO_PUBLIC_API = "no_public_api"


_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,31}\Z")
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_LINK_CAPABILITIES = frozenset({Capability.DEEP_LINK})


def _text(value, limit):
    return normalize.text(value, limit=limit)


def _required_text(value, limit):
    result = _text(value, limit)
    if not result:
        raise ValueError
    return result


def _optional_text(value, limit):
    return _text(value, limit) or None


def _optional_url(value):
    if value is None:
        return None
    result = normalize.public_url(value)
    if result is None:
        raise ValueError
    return result


def _enums(value, kind):
    if isinstance(value, (str, bytes)) or not isinstance(value, (tuple, list)):
        raise ValueError
    result = tuple(value)
    if any(not isinstance(item, kind) for item in result) or len(set(result)) != len(result):
        raise ValueError
    return result


def _hosts(value):
    if isinstance(value, (str, bytes)) or not isinstance(value, (tuple, list)):
        raise ValueError
    result = []
    for host in value:
        if not isinstance(host, str) or not 3 <= len(host) <= 253 or host != host.lower():
            raise ValueError
        if host != host.strip() or "." not in host:
            raise ValueError
        labels = host.split(".")
        if any(not _HOST_LABEL.fullmatch(label) for label in labels):
            raise ValueError
        if host in result:
            raise ValueError
        result.append(host)
    return tuple(result)


def _count(value, *, maximum=None):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError
    if maximum is not None and value > maximum:
        raise ValueError
    return value


@dataclass(frozen=True, slots=True)
class RemoteArtist:
    remote_id: str
    name: str
    url: str | None = None
    image_url: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "remote_id", normalize.remote_id(self.remote_id))
        object.__setattr__(self, "name", _required_text(self.name, 200))
        object.__setattr__(self, "url", _optional_url(self.url))
        object.__setattr__(self, "image_url", _optional_url(self.image_url))


@dataclass(frozen=True, slots=True)
class RemoteAlbum:
    remote_id: str
    title: str
    artists: tuple[str, ...] = ()
    release_date: str | None = None
    track_count: int | None = None
    url: str | None = None
    image_url: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "remote_id", normalize.remote_id(self.remote_id))
        object.__setattr__(self, "title", _required_text(self.title, 300))
        object.__setattr__(self, "artists", normalize.artists(self.artists))
        object.__setattr__(self, "release_date", normalize.release_date(self.release_date))
        object.__setattr__(self, "track_count", _count(self.track_count))
        object.__setattr__(self, "url", _optional_url(self.url))
        object.__setattr__(self, "image_url", _optional_url(self.image_url))


@dataclass(frozen=True, slots=True)
class RemoteTrack:
    remote_id: str
    title: str
    artists: tuple[str, ...] = ()
    album: str | None = None
    duration_ms: int | None = None
    url: str | None = None
    image_url: str | None = None
    isrc: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "remote_id", normalize.remote_id(self.remote_id))
        object.__setattr__(self, "title", _required_text(self.title, 300))
        object.__setattr__(self, "artists", normalize.artists(self.artists))
        object.__setattr__(self, "album", _optional_text(self.album, 300))
        object.__setattr__(self, "duration_ms", normalize.duration_ms(self.duration_ms, unit="milliseconds"))
        object.__setattr__(self, "url", _optional_url(self.url))
        object.__setattr__(self, "image_url", _optional_url(self.image_url))
        isrc = _optional_text(self.isrc, 12)
        object.__setattr__(self, "isrc", isrc.upper() if isrc else None)


@dataclass(frozen=True, slots=True)
class RemotePlaylist:
    remote_id: str
    name: str
    owner: str | None = None
    track_count: int | None = None
    url: str | None = None
    image_url: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "remote_id", normalize.remote_id(self.remote_id))
        object.__setattr__(self, "name", _required_text(self.name, 300))
        object.__setattr__(self, "owner", _optional_text(self.owner, 200))
        object.__setattr__(self, "track_count", _count(self.track_count))
        object.__setattr__(self, "url", _optional_url(self.url))
        object.__setattr__(self, "image_url", _optional_url(self.image_url))


T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class RemotePage(Generic[T]):
    items: tuple[T, ...] = ()
    next_cursor: str | None = None
    total: int | None = None

    def __post_init__(self):
        if isinstance(self.items, (str, bytes)) or not isinstance(self.items, (tuple, list)):
            raise ValueError
        items = tuple(self.items)
        if any(item is None for item in items):
            raise ValueError
        object.__setattr__(self, "items", items)
        if self.next_cursor is not None:
            object.__setattr__(self, "next_cursor", normalize.remote_id(self.next_cursor))
        object.__setattr__(self, "total", _count(self.total))


@dataclass(frozen=True, slots=True)
class ProviderDescriptor:
    id: str
    name: str
    support: SupportLevel
    access: AccessStatus
    auth_modes: tuple[AuthMode, ...]
    capabilities: tuple[Capability, ...]
    api_hosts: tuple[str, ...]
    auth_hosts: tuple[str, ...]
    rate_per_minute: int
    page_size: int
    docs_url: str

    def __post_init__(self):
        if not isinstance(self.id, str) or not _IDENTIFIER.fullmatch(self.id):
            raise ValueError
        object.__setattr__(self, "name", _required_text(self.name, 80))
        if not isinstance(self.support, SupportLevel) or not isinstance(self.access, AccessStatus):
            raise ValueError
        object.__setattr__(self, "auth_modes", _enums(self.auth_modes, AuthMode))
        object.__setattr__(self, "capabilities", _enums(self.capabilities, Capability))
        object.__setattr__(self, "api_hosts", _hosts(self.api_hosts))
        object.__setattr__(self, "auth_hosts", _hosts(self.auth_hosts))
        object.__setattr__(self, "rate_per_minute", _count(self.rate_per_minute, maximum=600))
        object.__setattr__(self, "page_size", _count(self.page_size, maximum=100))
        if not self.auth_modes or not self.rate_per_minute or not self.page_size:
            raise ValueError
        if AuthMode.NONE in self.auth_modes and len(self.auth_modes) != 1:
            raise ValueError
        if self.access in (AccessStatus.NO_PUBLIC_API, AccessStatus.PARTNER_APPROVAL) \
                and self.support is not SupportLevel.LINK_ONLY:
            raise ValueError
        if self.support is SupportLevel.LINK_ONLY and not set(self.capabilities) <= _LINK_CAPABILITIES:
            raise ValueError
        if self.support is not SupportLevel.USER_LIBRARY and Capability.USER_LIBRARY_READ in self.capabilities:
            raise ValueError
        docs_url = normalize.public_url(self.docs_url)
        if docs_url is None:
            raise ValueError
        object.__setattr__(self, "docs_url", docs_url)

    @property
    def enabled(self):
        """True only when an adapter announced at least one capability."""
        return bool(self.capabilities)


class ProviderAdapter(ABC):
    """Read-only adapter base. Undeclared capabilities fail before any I/O."""

    __slots__ = ("_descriptor",)

    def __init__(self, descriptor):
        if not isinstance(descriptor, ProviderDescriptor):
            raise TypeError
        self._descriptor = descriptor

    @property
    def descriptor(self):
        return self._descriptor

    def _require(self, capability):
        if capability not in self._descriptor.capabilities:
            raise UnsupportedCapability()

    def search(self, query, *, limit=25, cursor=None):
        self._require(Capability.CATALOG_SEARCH)
        raise NotImplementedError

    def track(self, remote_id):
        self._require(Capability.TRACK_READ)
        raise NotImplementedError

    def album(self, remote_id, *, limit=25, cursor=None):
        self._require(Capability.ALBUM_READ)
        raise NotImplementedError

    def artist(self, remote_id):
        self._require(Capability.ARTIST_READ)
        raise NotImplementedError

    def playlists(self, *, limit=25, cursor=None):
        self._require(Capability.PLAYLIST_READ)
        raise NotImplementedError

    def playlist(self, remote_id, *, limit=25, cursor=None):
        self._require(Capability.PLAYLIST_READ)
        raise NotImplementedError

    def library(self, *, limit=25, cursor=None):
        self._require(Capability.USER_LIBRARY_READ)
        raise NotImplementedError
