"""Browser-facing media sources for Navidrome tracks.

The Streamlit component receives either an opaque gateway URL or bounded audio
bytes. Credentials, server URLs and Subsonic tokens never enter either value.
"""

import base64
import ipaddress
import json
import os
import socket
import time
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from core import navidrome_config as config
from core import navidrome_library as remote_library
from core import navidrome_playback as playback
from core.i18n import N_
from core.sources import normalize_external_url
from core.subsonic_client import SubsonicClient, SubsonicError

ENV_API_BASE = "MEDIA_PLAY_API_BASE_URL"
CACHE_SECONDS = 60
MAX_CACHED_TOKENS = 100

MSG_API_UNAVAILABLE = N_(
    "A API de reprodução Navidrome não está disponível; usando áudio limitado a 30 MB."
)
MSG_NO_TRACK = N_("Não foi possível preparar a faixa Navidrome.")
MSG_FALLBACK_FAILED = N_("Não foi possível carregar a faixa Navidrome.")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _public_host(host, resolver):
    """Reject private or unresolved API hosts before any request is built."""
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        pass
    try:
        answers = resolver(host, None)
    except OSError:
        return False
    return bool(answers) and all(
        ipaddress.ip_address(info[4][0]).is_global for info in answers
    )


def api_base_url(value=None, *, resolver=None):
    """Return the configured API origin, or None when it is absent or unsafe."""
    raw = os.environ.get(ENV_API_BASE, "") if value is None else value
    if not isinstance(raw, str):
        return None
    raw = raw.strip().rstrip("/")
    if not raw or any(ord(char) < 32 or ord(char) == 127 or char.isspace() for char in raw):
        return None
    resolve = socket.getaddrinfo if resolver is None else resolver
    try:
        parts = urlsplit(raw)
        if (parts.scheme.lower() not in ("http", "https") or not parts.netloc
                or parts.username is not None or parts.password is not None
                or parts.query or parts.fragment or not parts.hostname):
            return None
        if parts.scheme.lower() == "https":
            parts = urlsplit(normalize_external_url(raw))
            if not _public_host(parts.hostname, resolve):
                return None
        elif parts.hostname.lower() not in ("localhost", "127.0.0.1", "::1"):
            return None
        path = parts.path.rstrip("/")
        return urlunsplit((parts.scheme.lower(), parts.netloc, path, "", ""))
    except (ValueError, UnicodeError, OSError):
        return None


def api_available(base, cache, *, now=None, opener=None, resolver=None):
    """Cache a bounded health check so every rerun does not hit the network."""
    if not base:
        return False
    parts = urlsplit(base)
    if parts.scheme.lower() == "https":
        resolve = socket.getaddrinfo if resolver is None else resolver
        try:
            if not _public_host(parts.hostname, resolve):
                return False
        except (ValueError, OSError):
            return False
    current = int(time.time() if now is None else now)
    if not isinstance(cache, dict):
        cache = {}
    previous = cache.get(base)
    if isinstance(previous, dict) and int(previous.get("exp", 0)) > current:
        return bool(previous.get("ok"))
    request = Request(f"{base}/health", headers={"Accept": "application/json"}, method="GET")
    try:
        transport = opener or build_opener(_NoRedirect)
        with transport.open(request, timeout=2) as response:
            payload = json.loads(response.read(1024).decode("utf-8"))
            ok = response.status == 200 and payload.get("status") == "ok"
    except Exception:
        ok = False
    cache[base] = {"ok": bool(ok), "exp": current + CACHE_SECONDS}
    return bool(ok)


def _playback_token(track, identity, connection, cache, now):
    tokens = cache.setdefault("tokens", {})
    key = (str(identity or ""), connection.key_fingerprint, track["id"])
    previous = tokens.get(key)
    if isinstance(previous, dict) and int(previous.get("exp", 0)) > now + 10:
        return previous["token"]
    token = playback.issue(identity, track["id"], connection, now=now)
    tokens[key] = {"token": token, "exp": now + playback.TOKEN_SECONDS}
    if len(tokens) > MAX_CACHED_TOKENS:
        for old_key in list(tokens)[:len(tokens) - MAX_CACHED_TOKENS]:
            tokens.pop(old_key, None)
    return token


def browser_source(track, identity, cache, *, now=None, opener=None):
    """Return a dict with `src` and an optional fixed warning for one track."""
    connection = config.load_connection()
    if (
        connection is None or not remote_library.is_navidrome(track)
        or track.get("connection_fingerprint") != connection.key_fingerprint
        or not track.get("remote_id")
    ):
        raise ValueError(MSG_NO_TRACK)
    base = api_base_url()
    if base and api_available(base, cache, now=now, opener=opener):
        token = _playback_token(track, identity, connection, cache, int(time.time() if now is None else now))
        return {"src": f"{base}/navidrome/stream/{token}", "fallback": False, "warning": None}
    try:
        result = build_client(connection).stream(track["remote_id"])
    except SubsonicError as error:
        raise ValueError(MSG_FALLBACK_FAILED) from error
    if not result.body:
        raise ValueError(MSG_FALLBACK_FAILED)
    encoded = base64.b64encode(result.body).decode("ascii")
    return {
        "src": f"data:{result.content_type};base64,{encoded}",
        "fallback": True,
        "warning": MSG_API_UNAVAILABLE,
    }


def build_client(connection):
    """Indirection used by deterministic tests; never called with a browser secret."""
    return SubsonicClient(connection.server, connection.username, connection.password())
