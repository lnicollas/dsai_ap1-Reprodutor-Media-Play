"""Strict Subsonic client for user-chosen public HTTPS Navidrome servers.

The browser never sees this client's URL, password, salt or token. Every request
is revalidated immediately before transport, redirects are followed manually and
all error messages are fixed, translatable strings without private details.
"""

from dataclasses import dataclass
import hashlib
import ipaddress
import json
import re
import secrets
import socket
import ssl
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from core.i18n import N_
from core.sources import normalize_external_url

API_VERSION = "1.16.1"
APP_CLIENT = "MediaPlay"
TIMEOUT = 10
MAX_REDIRECTS = 3
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_STREAM_BYTES = 30 * 1024 * 1024
READ_CHUNK = 64 * 1024
METHODS = frozenset({
    "ping", "getArtists", "getAlbumList2", "getAlbum", "getSearch3", "getPlaylists", "getPlaylist", "stream",
})
ALLOWED_HEADERS = ("content-type", "content-length", "accept-ranges", "content-range", "etag")
PARAM_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
RANGE_VALUE = re.compile(r"^bytes=(?:\d+-\d*|\d*-\d+)$")

MSG_INVALID_SERVER = N_("Servidor Navidrome inválido: use HTTPS público, sem credenciais na URL.")
MSG_UNSAFE_HOST = N_("O servidor Navidrome precisa ser um domínio público, não um IP ou endereço local.")
MSG_UNSAFE_URL = N_("O servidor Navidrome tentou redirecionar para um endereço não permitido.")
MSG_UNAVAILABLE = N_("O servidor Navidrome está indisponível no momento.")
MSG_INVALID_JSON = N_("O servidor Navidrome devolveu uma resposta inválida.")
MSG_TOO_LARGE = N_("A resposta do servidor Navidrome excedeu o limite permitido.")
MSG_API_ERROR = N_("O servidor Navidrome recusou a operação (código {code}).")
MSG_AUTH = N_("Usuário ou senha do Navidrome incorretos.")
MSG_BAD_AUDIO = N_("O servidor Navidrome não devolveu um áudio válido.")
MSG_BAD_RANGE = N_("Intervalo de áudio inválido.")


class SubsonicError(Exception):
    """Base class for errors that are safe to show to the user."""


class ConfigError(SubsonicError):
    """The configured server is not acceptable."""


class UnsafeURL(SubsonicError):
    """A URL or redirect failed the HTTPS/public-host checks."""


class NetworkError(SubsonicError):
    """The server could not be reached."""


class AuthError(SubsonicError):
    """The server rejected the supplied credentials."""


class ProtocolError(SubsonicError):
    """The response did not follow the expected Subsonic protocol."""


class LimitError(SubsonicError):
    """A response exceeded a bounded size."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


_OPENER = build_opener(_NoRedirect)


class _Response:
    """Small response adapter shared by the opener and deterministic tests."""

    def __init__(self, status, headers=None, body=b""):
        self.status = int(status)
        self.headers = headers or {}
        self._body = bytes(body or b"")
        self._offset = 0

    def read(self, size=-1):
        if size is None or size < 0:
            chunk = self._body[self._offset:]
        else:
            chunk = self._body[self._offset:self._offset + size]
        self._offset += len(chunk)
        return chunk

    def close(self):
        return None


@dataclass(frozen=True)
class StreamResult:
    """Audio bytes and only the headers the gateway is allowed to forward."""

    body: bytes
    content_type: str
    headers: dict
    status: int = 200

    def __repr__(self):
        return f"StreamResult(status={self.status}, bytes={len(self.body)}, content_type={self.content_type!r})"


def _is_ip_literal(host):
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _addresses(host, resolver):
    try:
        return list(resolver(host, 443, type=socket.SOCK_STREAM))
    except (OSError, ValueError) as error:
        raise NetworkError(MSG_UNAVAILABLE) from error


def _check_public_host(host, resolver):
    if _is_ip_literal(host) or host.lower().endswith((".local", ".internal", ".localhost")):
        raise UnsafeURL(MSG_UNSAFE_HOST)
    infos = _addresses(host, resolver)
    if not infos:
        raise UnsafeURL(MSG_UNSAFE_HOST)
    for info in infos:
        try:
            address = info[4][0]
        except (IndexError, TypeError):
            raise UnsafeURL(MSG_UNSAFE_HOST) from None
        try:
            parsed = ipaddress.ip_address(address.split("%", 1)[0])
        except ValueError:
            raise UnsafeURL(MSG_UNSAFE_HOST) from None
        if not parsed.is_global:
            raise UnsafeURL(MSG_UNSAFE_HOST)


def _validate_endpoint(value, resolver, expected_host=None):
    try:
        normalized = normalize_external_url(value)
    except ValueError as error:
        raise UnsafeURL(MSG_UNSAFE_URL) from error
    parts = urlsplit(normalized)
    host = parts.hostname.lower()
    if parts.port not in (None, 443):
        raise UnsafeURL(MSG_UNSAFE_URL)
    if expected_host is not None and host != expected_host:
        raise UnsafeURL(MSG_UNSAFE_URL)
    _check_public_host(host, resolver)
    return host


def validate_server(value, resolver=None):
    """Return the canonical public HTTPS base URL or raise ConfigError."""
    resolver = resolver or socket.getaddrinfo
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(MSG_INVALID_SERVER)
    try:
        normalized = normalize_external_url(value)
    except ValueError as error:
        raise ConfigError(MSG_INVALID_SERVER) from error
    parts = urlsplit(normalized)
    if parts.path not in ("", "/") or parts.query or parts.port not in (None, 443):
        raise ConfigError(MSG_INVALID_SERVER)
    try:
        _check_public_host(parts.hostname.lower(), resolver)
    except UnsafeURL as error:
        raise ConfigError(MSG_UNSAFE_HOST) from error
    return f"https://{parts.hostname.lower()}"


def _default_transport(url, headers, timeout, opener):
    request = Request(url, headers=headers, method="GET")
    try:
        return opener.open(request, timeout=timeout)
    except HTTPError as error:
        body = error.read()
        error.close()
        return _Response(error.code, error.headers, body)
    except (TimeoutError, socket.timeout, ssl.SSLError, OSError) as error:
        raise NetworkError(MSG_UNAVAILABLE) from error


def _header(headers, name):
    if not headers:
        return None
    wanted = name.lower()
    items = getattr(headers, "items", None)
    if items is not None:
        for key, value in items():
            if str(key).lower() == wanted:
                return value
    getter = getattr(headers, "get", None)
    if getter is not None:
        for candidate in (name, name.lower(), name.title()):
            value = getter(candidate)
            if value is not None:
                return value
    return None


def _read_limited(response, limit, error_message):
    chunks = []
    total = 0
    while True:
        chunk = response.read(READ_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise LimitError(error_message)
        chunks.append(chunk)
    return b"".join(chunks)


def _clean_params(params):
    clean = {}
    for name, value in (params or {}).items():
        if not isinstance(name, str) or not PARAM_NAME.match(name) or value is None:
            continue
        if isinstance(value, bool):
            clean[name] = "true" if value else "false"
        elif isinstance(value, (str, int, float)):
            clean[name] = str(value)
    return clean


class SubsonicClient:
    """Deterministic client: inject `transport`, `resolver` and `opener` in tests."""

    def __init__(self, server, username, password, *, transport=None, resolver=None, opener=None):
        self._resolver = resolver or socket.getaddrinfo
        self.server = validate_server(server, self._resolver)
        self._username = username
        self._password = password
        self._transport = transport or _default_transport
        self._opener = opener or _OPENER

    def __repr__(self):
        return f"SubsonicClient(server={self.server!r}, username={self._username!r})"

    def _auth_params(self):
        salt = secrets.token_hex(8)
        token = hashlib.md5(f"{self._password}{salt}".encode("utf-8")).hexdigest()
        return {
            "u": self._username, "t": token, "s": salt,
            "v": API_VERSION, "c": APP_CLIENT, "f": "json",
        }

    def _open(self, path, params, headers):
        query = dict(self._auth_params())
        query.update(_clean_params(params))
        url = f"{self.server}/rest/{path}.view?{urlencode(query)}"
        expected = urlsplit(self.server).hostname.lower()
        current = url
        for hop in range(MAX_REDIRECTS + 1):
            _validate_endpoint(current, self._resolver, expected)
            try:
                response = self._transport(current, headers, TIMEOUT, opener=self._opener)
            except SubsonicError:
                raise
            except (TimeoutError, socket.timeout, ssl.SSLError, OSError) as error:
                raise NetworkError(MSG_UNAVAILABLE) from error
            if response.status in (301, 302, 303, 307, 308):
                location = _header(response.headers, "Location")
                response.close()
                if not location or hop == MAX_REDIRECTS:
                    raise UnsafeURL(MSG_UNSAFE_URL)
                current = urljoin(current, str(location))
                continue
            return response
        raise UnsafeURL(MSG_UNSAFE_URL)

    def json(self, method, params=None):
        """Call a read-only Subsonic method and return its normalized envelope."""
        if method not in METHODS or method == "stream":
            raise ProtocolError(MSG_INVALID_JSON)
        response = self._open(method, params, {"Accept": "application/json"})
        try:
            raw = _read_limited(response, MAX_JSON_BYTES, MSG_TOO_LARGE)
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError) as error:
            raise ProtocolError(MSG_INVALID_JSON) from error
        finally:
            response.close()
        envelope = payload.get("subsonic-response", payload) if isinstance(payload, dict) else None
        if not isinstance(envelope, dict):
            raise ProtocolError(MSG_INVALID_JSON)
        status = str(envelope.get("status") or "").lower()
        if status != "ok":
            error = envelope.get("error") if isinstance(envelope.get("error"), dict) else {}
            code = str(error.get("code") or "erro")
            if code in ("40", "41", "42"):
                raise AuthError(MSG_AUTH)
            raise ProtocolError(MSG_API_ERROR.format(code=code))
        return envelope

    def ping(self):
        """Test credentials and connectivity without changing remote data."""
        return self.json("ping")

    def stream(self, track_id, *, range_header=None, max_bytes=MAX_STREAM_BYTES):
        """Fetch an audio range; only bounded audio bytes leave the server."""
        if not isinstance(track_id, str) or not track_id:
            raise ProtocolError(MSG_BAD_AUDIO)
        headers = {"Accept": "audio/*"}
        if range_header is not None:
            if not isinstance(range_header, str) or not RANGE_VALUE.match(range_header):
                raise ProtocolError(MSG_BAD_RANGE)
            headers["Range"] = range_header
        limit = int(max_bytes)
        if limit <= 0 or limit > MAX_STREAM_BYTES:
            raise LimitError(MSG_TOO_LARGE)
        response = self._open("stream", {"id": track_id}, headers)
        try:
            content_type = str(_header(response.headers, "Content-Type") or "").split(";", 1)[0].strip().lower()
            declared = _header(response.headers, "Content-Length")
            if declared is not None and str(declared).isdigit() and int(declared) > limit:
                raise LimitError(MSG_TOO_LARGE)
            if not (content_type.startswith("audio/") or content_type == "application/octet-stream"):
                raise ProtocolError(MSG_BAD_AUDIO)
            body = _read_limited(response, limit, MSG_TOO_LARGE)
        finally:
            response.close()
        forwarded = {
            name.lower(): str(_header(response.headers, name))
            for name in ALLOWED_HEADERS
            if _header(response.headers, name) is not None
        }
        return StreamResult(body=body, content_type=content_type, headers=forwarded, status=response.status)
