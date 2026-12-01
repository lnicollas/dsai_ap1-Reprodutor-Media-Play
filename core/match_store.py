"""Per-account cross-origin match decisions with metadata fingerprints."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from core.library_filters import normalized
from core.user_storage import atomic_json, scoped_path, serialized

DECISIONS_FILE = "storage/matching.json"
DECISION_VERSION = 1
MAX_DECISIONS = 1000


def _path():
    return Path(scoped_path(DECISIONS_FILE, "matching.json"))


@serialized
def load_decisions() -> Dict[str, Any]:
    """Decisions keyed by source identity, scoped to the current account."""
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@serialized
def save_decisions(decisions: Dict[str, Any]) -> Dict[str, Any]:
    decisions = decisions if isinstance(decisions, dict) else {}
    atomic_json(_path(), dict(list(decisions.items())[:MAX_DECISIONS]))
    return decisions


def source_key(track: Dict[str, Any]) -> str:
    """Stable decision key: local ids/file paths or canonical external URLs."""
    if not isinstance(track, dict):
        return "unknown"
    if track.get("source_type", "local") == "local":
        return f"local:{track.get('id') or track.get('filepath') or ''}"
    from core.track_matching import track_url
    return f"ext:{track_url(track) or track.get('id') or ''}"


def fingerprint(track: Dict[str, Any]) -> str:
    """Identity fingerprint of the metadata that justifies reusing a decision."""
    version = ""
    try:
        from core.track_matching import version_of
        version = version_of(track) or ""
    except Exception:
        version = ""
    return "|".join((
        version,
        normalized(str(track.get("title") or "")),
        normalized(str(track.get("artist") or "")),
        normalized(str(track.get("album") or "")),
        str(track.get("duration") or 0),
    ))


def get_decision(source: str, candidate_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    decision = load_decisions().get(source) or {}
    if candidate_id is not None and decision.get("candidate_id") != candidate_id:
        return None
    return decision or None


def record_decision(source: str, candidate_id: str, state: str, source_track: Optional[Dict[str, Any]] = None, candidate: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Store an explicit user decision for one source/candidate pair."""
    decisions = load_decisions()
    decisions[source] = {
        "version": DECISION_VERSION,
        "state": state,
        "candidate_id": candidate_id,
        "fingerprint": fingerprint(source_track) if source_track is not None else "",
        "origin": {"key": source, "title": str((source_track or {}).get("title") or ""), "artist": str((source_track or {}).get("artist") or ""),
                   "album": str((source_track or {}).get("album") or ""), "duration": str((source_track or {}).get("duration") or "")},
        "candidate": {"id": candidate_id, "title": str((candidate or {}).get("title") or ""), "artist": str((candidate or {}).get("artist") or ""),
                      "album": str((candidate or {}).get("album") or "")},
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    decision = decisions[source]
    save_decisions(decisions)
    return decision


def clear_decision(source: str) -> Dict[str, Any]:
    decisions = load_decisions()
    decisions.pop(source, None)
    return save_decisions(decisions)
