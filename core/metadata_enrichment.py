"""MusicBrainz suggestions, per-account cache and field-by-field diffs."""

import hashlib
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

from core import musicbrainz
from core.i18n import N_, t
from core.tag_editor import LABELS
from core.user_storage import atomic_json, scoped_path, serialized

LEGACY_CACHE = "storage/metadata_cache.json"
CACHE_VERSION = 1
CACHE_TTL = 24 * 60 * 60
MAX_CACHE_ENTRIES = 200
SUPPORTED_FIELDS = ("title", "artist", "album", "album_artist", "year")
IDENTIFIER_KEYS = ("musicbrainz_recording_id", "musicbrainz_release_id", "isrc")

MSG_NO_QUERY = N_("Selecione uma faixa com título, artista ou identificador.")
MSG_CACHE_CLEARED = N_("Cache de consultas removido.")
MSG_INVALID_CACHE = N_("Cache de consultas inválido.")
MSG_RECORDING_REQUIRED = N_("Escolha uma gravação antes de continuar.")
MSG_UNKNOWN_RECORDING = N_("A gravação escolhida não pertence à última busca.")
MSG_RELEASE_REQUIRED = N_("Escolha um lançamento para definir álbum, ano e capa.")
MSG_UNKNOWN_RELEASE = N_("O lançamento escolhido não pertence à gravação.")
MSG_COVER_CURRENT = N_("Capa atual")
MSG_COVER_NONE = N_("Sem capa")
MSG_COVER_PROPOSED = N_("Capa do lançamento selecionado")
MSG_IDENTIFIERS = N_("Identificadores adicionados: {names}")


def _now():
    return time.time()


def _digest(value: Dict[str, Any]) -> str:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _cache_path() -> Path:
    return Path(scoped_path(LEGACY_CACHE, "metadata/cache.json"))


@serialized
def load_cache() -> Dict[str, Any]:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@serialized
def save_cache(cache: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(cache, dict):
        raise ValueError(MSG_INVALID_CACHE)
    atomic_json(_cache_path(), dict(list(cache.items())[:MAX_CACHE_ENTRIES]))
    return cache


@serialized
def clear_cache() -> int:
    count = len(load_cache())
    atomic_json(_cache_path(), {})
    return count


def cache_key(track: Dict[str, Any], kind: str) -> str:
    """Cache entries die when the identity metadata used for the query changes."""
    from core.match_store import fingerprint, source_key
    return _digest({"kind": kind, "source": source_key(track), "fingerprint": fingerprint(track)})


def _identifier(track: Dict[str, Any], name: str) -> str:
    values = track.get("identifiers") or {}
    value = values.get(name, "") if isinstance(values, dict) else ""
    return str(value or track.get(name) or "").strip()


@serialized
def remember_search(key: str, result: Dict[str, Any]) -> Dict[str, Any]:
    now = _now()
    cache = {
        name: entry for name, entry in load_cache().items()
        if now - float((entry or {}).get("at", 0)) < CACHE_TTL
    }
    cache[key] = {"at": now, "result": dict(result)}
    oldest = sorted(cache, key=lambda name: float(cache[name].get("at", 0)))
    for name in oldest[:-MAX_CACHE_ENTRIES]:
        cache.pop(name, None)
    return save_cache(cache)


def search(track: Dict[str, Any], client=None, use_cache: bool = True, cancel=None) -> Dict[str, Any]:
    """Explicit lookup by title/artist or recording id; never reads audio or paths."""
    if not isinstance(track, dict) or not (
        str(track.get("title") or "").strip()
        or str(track.get("artist") or "").strip()
        or _identifier(track, "musicbrainz_recording_id")
    ):
        raise ValueError(MSG_NO_QUERY)
    source = client or musicbrainz
    recording_id = _identifier(track, "musicbrainz_recording_id")
    kind = "recording" if recording_id else "search"
    key = cache_key(track, kind)
    if use_cache:
        entry = load_cache().get(key) or {}
        if _now() - float(entry.get("at", 0)) < CACHE_TTL and isinstance(entry.get("result"), dict):
            return dict(entry["result"], from_cache=True, cache_key=key)
    if recording_id:
        result = source.lookup_recording(recording_id, cancel=cancel)
    else:
        result = source.search_recordings(
            str(track.get("title") or ""),
            str(track.get("artist") or ""),
            cancel=cancel,
        )
    result = dict(result)
    result.setdefault("source", "MusicBrainz")
    if use_cache:
        remember_search(key, result)
    return dict(result, from_cache=False, cache_key=key)


def _recording(result: Dict[str, Any], recording_id: str) -> Dict[str, Any]:
    if not recording_id:
        raise ValueError(MSG_RECORDING_REQUIRED)
    found = next(
        (item for item in (result or {}).get("recordings", []) if str(item.get("id")) == recording_id),
        None,
    )
    if found is None:
        raise ValueError(MSG_UNKNOWN_RECORDING)
    return found


def _release(recording: Dict[str, Any], release_id: str) -> Optional[Dict[str, Any]]:
    releases = [item for item in recording.get("releases", []) if item]
    if not releases:
        return None
    if not release_id:
        if len(releases) == 1:
            return releases[0]
        raise ValueError(MSG_RELEASE_REQUIRED)
    found = next((item for item in releases if str(item.get("id")) == release_id), None)
    if found is None:
        raise ValueError(MSG_UNKNOWN_RELEASE)
    return found


def select_candidate(result: Dict[str, Any], recording_id: str, release_id: str = "") -> Dict[str, Any]:
    """Build a proposal; album, year and cover always follow the chosen release."""
    chosen = _recording(result, recording_id)
    chosen_release = _release(chosen, release_id)
    values = {
        "title": str(chosen.get("title") or ""),
        "artist": str(chosen.get("artist") or ""),
    }
    identifiers: Dict[str, str] = {}
    if chosen.get("id"):
        identifiers["musicbrainz_recording_id"] = str(chosen["id"])
    isrcs = chosen.get("isrcs") or []
    if isrcs:
        identifiers["isrc"] = str(isrcs[0])
    if chosen_release:
        values["album"] = str(chosen_release.get("title") or "")
        values["album_artist"] = str(chosen_release.get("artist") or values["artist"])
        values["year"] = str(chosen_release.get("year") or "")
        if chosen_release.get("id"):
            identifiers["musicbrainz_release_id"] = str(chosen_release["id"])
    release_id = str((chosen_release or {}).get("id") or "")
    return {
        "source": str((result or {}).get("source") or "MusicBrainz"),
        "url": str(chosen.get("url") or ""),
        "recording": chosen,
        "release": chosen_release,
        "values": values,
        "identifiers": identifiers,
        "cover_url": f"{musicbrainz.COVER_BASE}/release/{release_id}" if release_id else "",
        "has_cover": bool(release_id),
    }


def field_diff(track: Dict[str, Any], selection: Dict[str, Any], cover_available: bool = False) -> List[Dict[str, str]]:
    """Only non-empty suggestions for supported fields are ever proposed."""
    changes = []
    for field in SUPPORTED_FIELDS:
        proposed = str((selection.get("values") or {}).get(field) or "").strip()
        if not proposed or proposed == str(track.get(field) or "").strip():
            continue
        changes.append({
            "field": field,
            "label": t(LABELS[field]),
            "current": str(track.get(field) or ""),
            "proposed": proposed,
        })
    if cover_available and selection.get("has_cover"):
        changes.append({
            "field": "cover",
            "label": t(N_("Capa")),
            "current": t(MSG_COVER_CURRENT) if track.get("cover_path") else t(MSG_COVER_NONE),
            "proposed": t(MSG_COVER_PROPOSED),
        })
    return changes


def confirmed_values(changes: List[Dict[str, str]], selected_fields) -> Dict[str, str]:
    """Take values only from changes the user explicitly checked."""
    allowed = set(selected_fields or ())
    return {
        change["field"]: change["proposed"]
        for change in changes
        if change["field"] in allowed and change["field"] in SUPPORTED_FIELDS
    }


def identifier_summary(selection: Dict[str, Any]) -> str:
    names = ", ".join(name for name in IDENTIFIER_KEYS if name in (selection.get("identifiers") or {}))
    return t(MSG_IDENTIFIERS, names=names) if names else ""

