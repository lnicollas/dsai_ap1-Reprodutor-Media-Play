"""Podcast feeds: safe HTTPS fetching (SSRF guards) and RSS/Atom parsing."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree

FEED_LIMIT = 5 * 1024 * 1024
AUDIO_LIMIT = 300 * 1024 * 1024
MAX_EPISODES = 500
MAX_REDIRECTS = 3
TIMEOUT = 10
MAX_DESCRIPTION = 2000
AUDIO_TYPES = {
    "audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/mp4": "m4a", "audio/x-m4a": "m4a",
    "audio/m4a": "m4a", "audio/aac": "m4a", "audio/ogg": "ogg", "application/ogg": "ogg",
}
EXTENSION_MIME = {"mp3": "audio/mpeg", "m4a": "audio/mp4", "ogg": "audio/ogg"}
NAMESPACES = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd", "atom": "http://www.w3.org/2005/Atom"}


class FeedError(ValueError):
    """Feed or episode could not be fetched or understood."""


# ----------------------------------------------------------------------
# Rede: só HTTPS para hosts públicos, com redirecionamentos revalidados
# ----------------------------------------------------------------------

def _public_host(host):
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as error:
        raise FeedError("Não foi possível encontrar o servidor do feed.") from error
    addresses = {info[4][0] for info in infos}
    if not addresses or not all(ipaddress.ip_address(address.split("%")[0]).is_global for address in addresses):
        raise FeedError("O endereço do feed aponta para uma rede privada ou local.")


def validate_url(url):
    if not isinstance(url, str) or len(url) > 2000:
        raise FeedError("Informe uma URL HTTPS válida.")
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise FeedError("Use uma URL que comece com https://.")
    if parts.username or parts.password:
        raise FeedError("A URL não pode conter usuário ou senha.")
    if parts.port not in (None, 443):
        raise FeedError("Só a porta padrão do HTTPS (443) é aceita.")
    try:
        ipaddress.ip_address(parts.hostname)
    except ValueError:
        pass
    else:
        raise FeedError("Use o nome do servidor, não um endereço IP.")
    return url.strip()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _open(url):
    """Single request without following redirects; separated so tests can replace it."""
    request = urllib.request.Request(url, headers={"User-Agent": "MediaPlay-Podcasts/1.0"})
    try:
        return _opener.open(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as error:
        if error.code in (301, 302, 303, 307, 308):
            return error
        raise FeedError(f"O servidor respondeu com erro {error.code}.") from error
    except (urllib.error.URLError, OSError) as error:
        raise FeedError("Não foi possível conectar ao servidor.") from error


def fetch(url, limit, sink=None):
    """Fetch `url` following up to 3 validated redirects; bytes or written to `sink`."""
    for _ in range(MAX_REDIRECTS + 1):
        url = validate_url(url)
        _public_host(urlsplit(url).hostname)
        response = _open(url)
        status = getattr(response, "status", None) or response.getcode()
        if status in (301, 302, 303, 307, 308):
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise FeedError("Redirecionamento sem destino.")
            url = urljoin(url, location)
            continue
        with response:
            declared = response.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > limit:
                raise FeedError("O arquivo é maior que o limite permitido.")
            content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            total, chunks = 0, []
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise FeedError("O arquivo é maior que o limite permitido.")
                if sink is None:
                    chunks.append(chunk)
                else:
                    sink.write(chunk)
            return (b"".join(chunks) if sink is None else total), content_type
    raise FeedError("Redirecionamentos demais.")


# ----------------------------------------------------------------------
# Interpretação do feed
# ----------------------------------------------------------------------

class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "p", "li", "div"):
            self.parts.append("\n")


def plain_text(value):
    parser = _Text()
    parser.feed(unescape(value or ""))
    text = re.sub(r"[ \t]+", " ", "".join(parser.parts))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text[:MAX_DESCRIPTION]


def parse_duration(value):
    """Seconds from `3600`, `59:30` or `1:02:03`; 0 when unknown."""
    value = str(value or "").strip()
    if not value:
        return 0
    if re.fullmatch(r"\d+(\.\d+)?", value):
        return int(float(value))
    if re.fullmatch(r"\d{1,3}(:\d{1,2}){1,2}", value):
        total = 0
        for part in value.split(":"):
            total = total * 60 + int(part)
        return total
    return 0


def _date(value):
    value = (value or "").strip()
    if not value:
        return ""
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat()


def _text(node, path):
    found = node.find(path, NAMESPACES)
    return (found.text or "").strip() if found is not None and found.text else ""


def _episode(guid, title, published, duration, description, url, kind, size):
    return {
        "guid": guid[:500], "title": (title or "Episódio sem título")[:300], "published": published,
        "duration": duration, "description": plain_text(description), "audio_url": url,
        "audio_type": kind, "size": size,
    }


def _size(value):
    return int(value) if str(value or "").isdigit() else 0


def parse_feed(content):
    """Return feed metadata and episodes from RSS 2.0 or Atom bytes."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    if len(content) > FEED_LIMIT:
        raise FeedError("O feed é maior que 5 MB.")
    head = content[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in content.lower():
        raise FeedError("Feeds com DOCTYPE ou entidades não são aceitos.")
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise FeedError("O conteúdo não é um feed XML válido.") from error
    episodes = []
    if root.tag == "rss":
        channel = root.find("channel")
        if channel is None:
            raise FeedError("Feed RSS sem canal.")
        image = channel.find("itunes:image", NAMESPACES)
        feed = {
            "title": _text(channel, "title") or "Podcast sem título",
            "author": _text(channel, "itunes:author") or _text(channel, "managingEditor"),
            "description": plain_text(_text(channel, "description") or _text(channel, "itunes:summary")),
            "image": image.get("href", "") if image is not None else _text(channel, "image/url"),
        }
        for item in channel.findall("item"):
            enclosure = item.find("enclosure")
            if enclosure is None or not enclosure.get("url"):
                continue
            url = enclosure.get("url").strip()
            episodes.append(_episode(
                _text(item, "guid") or url, _text(item, "title"), _date(_text(item, "pubDate")),
                parse_duration(_text(item, "itunes:duration")),
                _text(item, "description") or _text(item, "itunes:summary"),
                url, (enclosure.get("type") or "").lower(), _size(enclosure.get("length")),
            ))
    elif root.tag == f"{{{NAMESPACES['atom']}}}feed":
        feed = {
            "title": _text(root, "atom:title") or "Podcast sem título",
            "author": _text(root, "atom:author/atom:name"),
            "description": plain_text(_text(root, "atom:subtitle")),
            "image": _text(root, "atom:logo") or _text(root, "atom:icon"),
        }
        for entry in root.findall("atom:entry", NAMESPACES):
            link = next((node for node in entry.findall("atom:link", NAMESPACES)
                         if node.get("rel") == "enclosure" and node.get("href")), None)
            if link is None:
                continue
            url = link.get("href").strip()
            episodes.append(_episode(
                _text(entry, "atom:id") or url, _text(entry, "atom:title"),
                _date(_text(entry, "atom:published") or _text(entry, "atom:updated")), 0,
                _text(entry, "atom:summary") or _text(entry, "atom:content"),
                url, (link.get("type") or "").lower(), _size(link.get("length")),
            ))
    else:
        raise FeedError("Formato de feed desconhecido (use RSS 2.0 ou Atom).")
    feed["title"] = feed["title"][:300]
    feed["episodes"] = sorted(episodes, key=lambda item: item["published"], reverse=True)[:MAX_EPISODES]
    return feed
