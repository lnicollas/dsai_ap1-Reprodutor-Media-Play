"""Bounded normalization of untrusted metadata; no implicit network activity."""

import calendar
import html
from html.parser import HTMLParser
import ipaddress
import math
import re
import socket
import unicodedata
from urllib.parse import urlsplit, urlunsplit


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag in ("br", "p", "div", "li"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif tag in ("p", "div", "li"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def text(value, *, limit=500):
    """Strip markup, entities, controls and redundant spaces; return NFC text."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit <= 10000:
        raise ValueError("Invalid text limit")
    if not isinstance(value, str):
        return ""
    value = value[:100000]
    # Nested entities are decoded to a fixed point before stripping tags.
    for _ in range(16):
        decoded = html.unescape(value)
        if decoded == value:
            break
        value = decoded
    else:
        return ""
    parser = _PlainText()
    parser.feed(value)
    parser.close()
    value = "".join(parser.parts)
    value = "".join(" " if char.isspace() else char
                    for char in value if not unicodedata.category(char).startswith("C") or char.isspace())
    # A dangling '<' or '&' cannot become markup/entities on a later pass.
    value = value.replace("<", "").replace(">", "").replace("&", " e ")
    return unicodedata.normalize("NFC", " ".join(value.split()))[:limit].strip()


def artists(value):
    if isinstance(value, (str, dict)):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return ()
    result = []
    for entry in value[:100]:
        name = text(entry.get("name") if isinstance(entry, dict) else entry, limit=200)
        if name and name not in result:
            result.append(name)
    return tuple(result)


def duration_ms(value, *, unit="seconds"):
    """Accept seconds, explicit milliseconds, or bounded mm:ss / hh:mm:ss."""
    if unit not in ("seconds", "milliseconds"):
        raise ValueError("Invalid duration unit")
    if isinstance(value, bool):
        return None
    try:
        if isinstance(value, str) and ":" in value:
            parts = value.split(":")
            if len(parts) not in (2, 3) or any(not re.fullmatch(r"\d+(?:\.\d+)?", part) for part in parts):
                return None
            numbers = [float(part) for part in parts]
            if any(number >= 60 for number in numbers[1:]):
                return None
            seconds = sum(number * 60 ** index for index, number in enumerate(reversed(numbers)))
            result = seconds * 1000
        else:
            number = float(value)
            result = number * (1000 if unit == "seconds" else 1)
        if not math.isfinite(result) or not 0 <= result <= 7 * 24 * 3600 * 1000:
            return None
        return round(result)
    except (TypeError, ValueError, OverflowError):
        return None


def release_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value):
        return None
    parts = [int(part) for part in value.split("-")]
    year = parts[0]
    if not 1 <= year <= 9999:
        return None
    if len(parts) > 1 and not 1 <= parts[1] <= 12:
        return None
    if len(parts) > 2 and not 1 <= parts[2] <= calendar.monthrange(year, parts[1])[1]:
        return None
    return value


def remote_id(value):
    """Reject rather than silently change provider identifiers."""
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if (not isinstance(value, str) or not 1 <= len(value) <= 500
            or any(char.isspace() or unicodedata.category(char).startswith("C") for char in value)):
        raise ValueError("Invalid remote identifier")
    return value


def public_url(value):
    """Pure HTTPS/public-hostname shape check; never resolves DNS."""
    if not isinstance(value, str) or len(value) > 4096:
        return None
    if any(char.isspace() or unicodedata.category(char).startswith("C") for char in value) or "\\" in value:
        return None
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").encode("idna").decode("ascii").lower()
        if (parts.scheme != "https" or not host or parts.username is not None
                or parts.password is not None or parts.port not in (None, 443) or parts.fragment):
            return None
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            literal = None
        if literal is not None or "." not in host or host.endswith((".local", ".localhost", ".internal")):
            return None
        if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")):
            return None
        return urlunsplit(("https", host, parts.path or "/", parts.query, ""))
    except (ValueError, UnicodeError):
        return None


def media_url(value, *, resolver=socket.getaddrinfo):
    """Optional media URL. Validate DNS now; transports must revalidate at use."""
    normalized = public_url(value)
    if normalized is None:
        return None
    host = urlsplit(normalized).hostname
    try:
        answers = resolver(host, 443, type=socket.SOCK_STREAM)
        if not answers or any(not ipaddress.ip_address(answer[4][0]).is_global for answer in answers):
            return None
        return normalized
    except (ValueError, UnicodeError, OSError):
        return None
