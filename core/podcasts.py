"""Podcast subscriptions per account: downloads, resume points and listened state."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from core.podcast_feed import (  # noqa: F401  (reexportados para a interface e os testes)
    AUDIO_LIMIT, AUDIO_TYPES, EXTENSION_MIME, FEED_LIMIT, FeedError, fetch, parse_duration,
    parse_feed, plain_text, validate_url,
)
from core.user_storage import atomic_json, scoped_path, serialized

LEGACY_DIR = "storage/podcasts"


# ----------------------------------------------------------------------
# Assinaturas por conta
# ----------------------------------------------------------------------

def _root():
    return Path(scoped_path(LEGACY_DIR, "podcasts"))


def _state_path():
    return _root() / "podcasts.json"


def feed_id(url):
    return "feed_" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def episode_id(url, guid):
    return "pod_" + hashlib.sha256(f"{url}\n{guid}".encode("utf-8")).hexdigest()[:16]


@serialized
def load_podcasts():
    try:
        data = json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data.get("feeds", []) if isinstance(data, dict) and isinstance(data.get("feeds"), list) else []


@serialized
def _save(feeds):
    atomic_json(_state_path(), {"version": 1, "feeds": feeds})


def _merge(url, parsed, previous=None):
    known = {episode["id"]: episode for episode in (previous or {}).get("episodes", [])}
    episodes = []
    for item in parsed["episodes"]:
        identity = episode_id(url, item["guid"])
        old = known.get(identity, {})
        episodes.append(dict(item, id=identity, position=old.get("position", 0.0),
                             listened=old.get("listened", False), file=old.get("file", "")))
    return {"id": feed_id(url), "url": url, "title": parsed["title"], "author": parsed["author"],
            "description": parsed["description"], "image": parsed["image"],
            "updated_at": datetime.now(timezone.utc).isoformat(), "episodes": episodes}


@serialized
def subscribe(url):
    url = validate_url(url)
    feeds = load_podcasts()
    if any(feed["url"] == url for feed in feeds):
        raise FeedError("Você já assina este podcast.")
    content, _ = fetch(url, FEED_LIMIT)
    feed = _merge(url, parse_feed(content))
    feeds.append(feed)
    _save(feeds)
    return feed


def _find_feed(feeds, identity):
    feed = next((item for item in feeds if item["id"] == identity), None)
    if feed is None:
        raise FeedError("Podcast não encontrado.")
    return feed


def _find_episode(feeds, identity):
    for feed in feeds:
        for episode in feed["episodes"]:
            if episode["id"] == identity:
                return feed, episode
    raise FeedError("Episódio não encontrado.")


@serialized
def refresh(identity):
    feeds = load_podcasts()
    feed = _find_feed(feeds, identity)
    content, _ = fetch(feed["url"], FEED_LIMIT)
    updated = _merge(feed["url"], parse_feed(content), feed)
    # Episódios baixados que sumiram do feed continuam disponíveis.
    current = {episode["id"] for episode in updated["episodes"]}
    updated["episodes"] += [episode for episode in feed["episodes"] if episode["id"] not in current and episode.get("file")]
    feeds[feeds.index(feed)] = updated
    _save(feeds)
    return updated


@serialized
def unsubscribe(identity):
    feeds = load_podcasts()
    feed = _find_feed(feeds, identity)
    shutil.rmtree(_root() / identity, ignore_errors=True)
    feeds.remove(feed)
    _save(feeds)


def _extension(episode, content_type):
    for kind in (content_type, episode.get("audio_type", "")):
        if kind in AUDIO_TYPES:
            return AUDIO_TYPES[kind]
    suffix = Path(urlsplit(episode["audio_url"]).path).suffix.lower().lstrip(".")
    if suffix in EXTENSION_MIME:
        return suffix
    raise FeedError("Formato de áudio do episódio não suportado (use MP3, M4A ou OGG).")


@serialized
def download(identity):
    feeds = load_podcasts()
    feed, episode = _find_episode(feeds, identity)
    folder = _root() / feed["id"]
    folder.mkdir(parents=True, exist_ok=True)
    partial = folder / f"{identity}.part"
    try:
        with open(partial, "wb") as output:
            _, content_type = fetch(episode["audio_url"], AUDIO_LIMIT, sink=output)
        target = folder / f"{identity}.{_extension(episode, content_type)}"
        partial.replace(target)
    finally:
        if partial.exists():
            partial.unlink()
    episode["file"] = target.name
    if target.suffix == ".mp3":
        try:
            from mutagen.mp3 import MP3
            episode["duration"] = int(MP3(target).info.length) or episode["duration"]
        except Exception:
            pass
    _save(feeds)
    return episode


@serialized
def delete_download(identity):
    feeds = load_podcasts()
    feed, episode = _find_episode(feeds, identity)
    if episode.get("file"):
        (_root() / feed["id"] / episode["file"]).unlink(missing_ok=True)
        episode["file"] = ""
        _save(feeds)


def finished(position, duration):
    return duration > 0 and (position >= duration * 0.95 or duration - position <= 30)


@serialized
def save_progress(identity, position, duration=0):
    """Store the resume point; reaching the end marks the episode as listened."""
    try:
        position = max(0.0, float(position))
    except (TypeError, ValueError):
        return None
    feeds = load_podcasts()
    try:
        _, episode = _find_episode(feeds, identity)
    except FeedError:
        return None
    duration = duration or episode.get("duration", 0)
    episode["position"] = round(position, 1)
    if finished(position, duration):
        episode["listened"] = True
        episode["position"] = 0.0
    _save(feeds)
    return episode


@serialized
def set_listened(identity, listened=True):
    feeds = load_podcasts()
    _, episode = _find_episode(feeds, identity)
    episode["listened"] = bool(listened)
    episode["position"] = 0.0
    _save(feeds)
    return episode


def status(episode):
    if episode.get("listened"):
        return "listened"
    return "in_progress" if episode.get("position", 0) > 0 else "new"


def episode_track(feed, episode):
    """Player-ready track for a downloaded episode (not part of the music library)."""
    if not episode.get("file"):
        raise FeedError("Baixe o episódio antes de tocar.")
    path = _root() / feed["id"] / episode["file"]
    duration = int(episode.get("duration") or 0)
    return {
        "id": episode["id"], "title": episode["title"], "artist": feed["title"], "album": feed["title"],
        "genre": "Podcast", "filepath": str(path), "duration": duration,
        "duration_str": f"{duration // 60:02d}:{duration % 60:02d}", "source_type": "local",
        "podcast": True, "mime_type": EXTENSION_MIME.get(path.suffix.lstrip("."), "audio/mpeg"),
    }
