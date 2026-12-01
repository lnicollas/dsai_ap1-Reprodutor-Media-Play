"""MusicBrainz lookups with a polite process limiter and strict redirect checks."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import ipaddress
import json
import socket
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from core.i18n import N_

APP_VERSION = "1.0"
USER_AGENT = (
    f"MediaPlay/{APP_VERSION} (https://github.com/IcsPingu/dsai_ap2-Reprodutor-Media-Play)"
)
MB_BASE = "https://musicbrainz.org/ws/2"
COVER_BASE = "https://coverartarchive.org"
MB_HOSTS = ("musicbrainz.org",)
COVER_HOSTS = ("coverartarchive.org", "archive.org")
MIN_INTERVAL = 1.1
MAX_ATTEMPTS = 3
MAX_REDIRECTS = 3
MAX_RETRY_AFTER = 30.0
TIMEOUT = 10
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_IMAGE_BYTES = 10 * 1024 * 1024

MSG_INVALID_ID = N_("Identificador MusicBrainz inválido.")
MSG_INVALID_QUERY = N_("Informe título, artista ou identificador para a busca.")
MSG_CANCELLED = N_("Consulta cancelada.")
MSG_UNSAFE_URL = N_("A fonte tentou redirecionar para um endereço não permitido.")
MSG_RATE_LIMITED = N_("Limite de requisições da fonte atingido. Tente novamente mais tarde.")
MSG_UNAVAILABLE = N_("A fonte de metadados está indisponível no momento.")
MSG_TOO_LARGE = N_("A resposta da fonte excedeu o limite permitido.")
MSG_BAD_JSON = N_("A fonte devolveu uma resposta inválida.")
MSG_NO_RESULTS = N_("Nenhum resultado encontrado no MusicBrainz.")


class MusicBrainzError(Exception):
    """Base class for network failures that must be shown to the user."""


class Cancelled(MusicBrainzError):
    """The search was cancelled before a request completed."""


class UnsafeURL(MusicBrainzError):
    """A URL or redirect failed the HTTPS/public-host checks."""


class RateLimited(MusicBrainzError):
    """The source refused requests after the bounded retries."""


class ResponseError(MusicBrainzError):
    """The source returned an unusable response."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


_OPENER = build_opener(_NoRedirect)


class _Response:
    """Small response adapter used both by the opener and by deterministic tests."""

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


def _default_transport(url, headers, timeout=TIMEOUT):
    request = Request(url, headers=headers, method="GET")
    try:
        return _OPENER.open(request, timeout=timeout)
    except HTTPError as error:
        body = error.read()
        error.close()
        return _Response(error.code, error.headers, body)


def _sleep_cancellable(seconds, cancel, sleep):
    if cancel is not None and cancel():
        raise Cancelled(MSG_CANCELLED)
    remaining = max(0.0, min(float(seconds), MAX_RETRY_AFTER))
    while remaining > 0:
        sleep(remaining)
        remaining = 0
        if cancel is not None and cancel():
            raise Cancelled(MSG_CANCELLED)


class RateLimiter:
    """Shared monotonic gate: at most one request per interval in this process."""

    def __init__(self, interval=MIN_INTERVAL, clock=None, sleep=None):
        self.interval = float(interval)
        self._clock = clock or time.monotonic
        self._sleep = sleep or time.sleep
        self._next = 0.0
        self._guard = threading.Lock()

    def wait(self, cancel=None):
        while True:
            with self._guard:
                now = self._clock()
                delay = self._next - now
                if delay <= 0:
                    self._next = now + self.interval
                    return
            _sleep_cancellable(delay, cancel, self._sleep)


_RATE_LIMITER = RateLimiter()


def _validate_uuid(value):
    if not value:
        raise ValueError(MSG_INVALID_ID)
    text = str(value).strip().lower()
    try:
        from uuid import UUID
        return str(UUID(text))
    except (ValueError, AttributeError, TypeError) as error:
        raise ValueError(MSG_INVALID_ID) from error


def _public_address(host, resolver):
    try:
        answers = resolver(host, None, socket.SOCK_STREAM)
    except OSError as error:
        raise UnsafeURL(MSG_UNSAFE_URL) from error
    if not answers:
        raise UnsafeURL(MSG_UNSAFE_URL)
    for answer in answers:
        address = answer[4][0]
        try:
            ip = ipaddress.ip_address(address.split("%", 1)[0])
        except ValueError as error:
            raise UnsafeURL(MSG_UNSAFE_URL) from error
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            raise UnsafeURL(MSG_UNSAFE_URL)


def _check_url(url, allowed_hosts, resolver):
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise UnsafeURL(MSG_UNSAFE_URL) from error
    if parts.scheme != "https" or parts.username or parts.password or parts.fragment:
        raise UnsafeURL(MSG_UNSAFE_URL)
    if port not in (None, 443):
        raise UnsafeURL(MSG_UNSAFE_URL)
    host = (parts.hostname or "").lower().rstrip(".")
    if not any(host == name or host.endswith("." + name) for name in allowed_hosts):
        raise UnsafeURL(MSG_UNSAFE_URL)
    _public_address(host, resolver)


def _retry_delay(headers):
    raw = str(headers.get("Retry-After", "")).strip()
    if raw.isdigit():
        return min(float(raw), MAX_RETRY_AFTER)
    if raw:
        try:
            when = parsedate_to_datetime(raw)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            return min(max(0.0, (when - datetime.now(timezone.utc)).total_seconds()), MAX_RETRY_AFTER)
        except (TypeError, ValueError, OverflowError):
            pass
    return 1.0


def _limited_read(response, maximum, cancel):
    chunks = []
    total = 0
    while True:
        if cancel is not None and cancel():
            raise Cancelled(MSG_CANCELLED)
        chunk = response.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > maximum:
            raise ResponseError(MSG_TOO_LARGE)
        chunks.append(chunk)
    return b"".join(chunks)


def escape_query(value):
    """Escape a phrase for the MusicBrainz Lucene-style query language."""
    text = str(value or "").strip().replace("\\", "\\\\")
    for character in '+-&|!(){}[]^"~*?:;/':
        text = text.replace(character, "\\" + character)
    return text


def _artist_name(item):
    credits = item.get("artist-credit") or []
    if isinstance(credits, list) and credits:
        names = []
        for credit in credits:
            if not isinstance(credit, dict):
                continue
            names.append(str(credit.get("name") or (credit.get("artist") or {}).get("name") or ""))
        joined = "".join(names).strip()
        if joined:
            return joined
    artist = item.get("artist") or {}
    return str(artist.get("name") or "") if isinstance(artist, dict) else str(artist or "")


def _release(item):
    group = item.get("release-group") or {}
    date = str(item.get("date") or "")
    year = date[:4] if date[:4].isdigit() else ""
    release_id = str(item.get("id") or "")
    return {
        "id": release_id,
        "title": str(item.get("title") or ""),
        "artist": _artist_name(item),
        "year": year,
        "status": str(item.get("status") or ""),
        "country": str(item.get("country") or ""),
        "release_group": str(group.get("id") or "") if isinstance(group, dict) else "",
    }


def normalize_recording(item):
    """Return only the fields the UI is allowed to propose."""
    if not isinstance(item, dict):
        return {}
    recording_id = str(item.get("id") or "")
    releases = [_release(release) for release in item.get("releases", [])[:10]
                if isinstance(release, dict)]
    return {
        "id": recording_id,
        "title": str(item.get("title") or ""),
        "artist": _artist_name(item),
        "score": int(item.get("score") or 0),
        "isrcs": [str(value) for value in item.get("isrcs", []) if value][:10],
        "releases": releases,
        "source": "MusicBrainz",
        "url": f"https://musicbrainz.org/recording/{recording_id}" if recording_id else "",
    }


def normalize_search(payload):
    recordings = []
    for item in (payload or {}).get("recordings", []) or []:
        recording = normalize_recording(item)
        if recording["id"]:
            recordings.append(recording)
    return {"source": "MusicBrainz", "recordings": recordings[:10]}


class MusicBrainzClient:
    """Injectable client: tests supply a transport, resolver, clock and sleeper."""

    def __init__(self, transport=None, resolver=None, limiter=None, clock=None, sleep=None):
        self._transport = transport or _default_transport
        self._resolver = resolver or socket.getaddrinfo
        self._limiter = limiter or _RATE_LIMITER
        self._sleep = sleep or time.sleep
        if limiter is not None and (clock is not None or sleep is not None):
            self._limiter = RateLimiter(clock=clock, sleep=sleep)

    def _request(self, url, allowed_hosts, maximum, cancel=None, allow_missing=False):
        seen = set()
        redirects = 0
        attempts = 0
        while True:
            if cancel is not None and cancel():
                raise Cancelled(MSG_CANCELLED)
            _check_url(url, allowed_hosts, self._resolver)
            if url in seen:
                raise UnsafeURL(MSG_UNSAFE_URL)
            seen.add(url)
            self._limiter.wait(cancel)
            response = self._transport(url, {"User-Agent": USER_AGENT, "Accept": "application/json, image/*"}, TIMEOUT)
            try:
                status = int(getattr(response, "status", 0) or 0)
                if status in (301, 302, 303, 307, 308):
                    location = (response.headers or {}).get("Location", "")
                    if redirects >= MAX_REDIRECTS or not location:
                        raise UnsafeURL(MSG_UNSAFE_URL)
                    redirects += 1
                    url = urljoin(url, str(location))
                    continue
                if status == 404 and allow_missing:
                    return None
                if status in (429, 500, 502, 503, 504):
                    attempts += 1
                    delay = _retry_delay(response.headers or {}) if status == 429 else min(float(attempts), MAX_RETRY_AFTER)
                    if attempts >= MAX_ATTEMPTS:
                        raise RateLimited(MSG_RATE_LIMITED if status == 429 else MSG_UNAVAILABLE)
                    _sleep_cancellable(delay, cancel, self._sleep)
                    seen.clear()
                    continue
                if status != 200:
                    raise ResponseError(MSG_UNAVAILABLE)
                return _limited_read(response, maximum, cancel)
            finally:
                close = getattr(response, "close", None)
                if callable(close):
                    close()

    def _json(self, url, params=(), cancel=None):
        query = urlencode(list(params) + [("fmt", "json")])
        raw = self._request(f"{url}?{query}", MB_HOSTS, MAX_JSON_BYTES, cancel)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as error:
            raise ResponseError(MSG_BAD_JSON) from error
        if not isinstance(data, dict):
            raise ResponseError(MSG_BAD_JSON)
        return data

    def search_recordings(self, title="", artist="", limit=10, cancel=None):
        clauses = []
        if title:
            clauses.append(f'recording:"{escape_query(title)}"')
        if artist:
            clauses.append(f'artist:"{escape_query(artist)}"')
        if not clauses:
            raise ValueError(MSG_INVALID_QUERY)
        amount = max(1, min(int(limit or 10), 10))
        data = self._json(f"{MB_BASE}/recording/", (("query", " AND ".join(clauses)), ("limit", amount)), cancel)
        result = normalize_search(data)
        if not result["recordings"]:
            raise ResponseError(MSG_NO_RESULTS)
        return result

    def lookup_recording(self, recording_id, cancel=None):
        recording_id = _validate_uuid(recording_id)
        data = self._json(
            f"{MB_BASE}/recording/{recording_id}",
            (("inc", "artist-credits+releases+release-groups"),),
            cancel,
        )
        recording = normalize_recording(data)
        if not recording["id"]:
            raise ResponseError(MSG_BAD_JSON)
        return {"source": "MusicBrainz", "recordings": [recording]}

    def cover_art(self, release_id, cancel=None):
        """Return a validated JPEG for a selected release, or None when absent."""
        release_id = _validate_uuid(release_id)
        data = self._request(
            f"{COVER_BASE}/release/{release_id}",
            COVER_HOSTS,
            MAX_IMAGE_BYTES,
            cancel,
            allow_missing=True,
        )
        if data is None:
            return None
        from core.tag_editor import cover_jpeg
        try:
            return cover_jpeg(data)
        except ValueError as error:
            raise ResponseError(str(error)) from error


_CLIENT = MusicBrainzClient()


def search_recordings(title="", artist="", limit=10, cancel=None):
    return _CLIENT.search_recordings(title, artist, limit, cancel)


def lookup_recording(recording_id, cancel=None):
    return _CLIENT.lookup_recording(recording_id, cancel)


def cover_art(release_id, cancel=None):
    return _CLIENT.cover_art(release_id, cancel)
