"""Cross-origin track comparison with explainable confidence and review states.

Pure functions: no network, no writes, no Streamlit. The score is a weighted
heuristic explained by reasons; it is never presented as a probability.
"""

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from core.library_filters import normalized
from core.playback_queue import duration_seconds
from core.sources import is_local_track, normalize_external_url

STRONG_SCORE = 92
REVIEW_SCORE = 60
STRONG_MARGIN = 10
EXACT_DURATION_TOLERANCE = 2.0
MAX_CANDIDATES = 5
MAX_FUZZY_POOL = 200
MAX_ANALYSIS_ENTRIES = 5000
MAX_DESTINATIONS = 50000

STATE_STRONG = "strong"
STATE_REVIEW = "review"
STATE_AMBIGUOUS = "ambiguous"
STATE_MISSING = "missing"

VERSION_TOKENS = ("live", "ao vivo", "remix", "acoustic", "acustico", "remaster", "radio", "instrumental")


def version_of(track: Dict[str, Any]) -> Optional[str]:
    """Best-effort version qualifier of a track; absence means no version known."""
    value = normalized(" ".join(str(track.get(field) or "") for field in ("title", "artist", "album")))
    for token in VERSION_TOKENS:
        if re.search(rf"\b{re.escape(token)}\b", value):
            return token
    return None


def track_url(track: Dict[str, Any]) -> Optional[str]:
    """Canonical external URL for external/radio records; empty for local files."""
    if not isinstance(track, dict) or is_local_track(track):
        return None
    try:
        return normalize_external_url(str(track.get("external_url") or ""))
    except ValueError:
        return None


def track_identifiers(track: Dict[str, Any]) -> Dict[str, str]:
    """Optional ISRC / MusicBrainz recording identifiers accepted from stored data."""
    raw = track.get("identifiers") if isinstance(track.get("identifiers"), dict) else {}
    values: Dict[str, str] = {}
    for key, field in (("isrc", "isrc"), ("mbid", "mbid"), ("recording_mbid", "mbid")):
        value = str((raw or {}).get(key) or track.get(key) or "").strip().lower()
        if value:
            values[field] = value
    return values


def _similarity(left: str, right: str) -> float:
    a, b = normalized(left), normalized(right)
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def _duration_similarity(left: float, right: float) -> float:
    if left <= 0 or right <= 0:
        return 0.0
    return max(0.0, 1.0 - abs(left - right) / max(left, right, 1.0))


def _fuzzy_score(source: Dict[str, Any], candidate: Dict[str, Any]) -> float:
    """Weighted heuristic: title 55, artist 30, album 5, duration 10; absence contributes zero."""
    total = 0.0
    pairs = (
        (55.0, str(source.get("title") or ""), str(candidate.get("title") or "")),
        (30.0, str(source.get("artist") or ""), str(candidate.get("artist") or "")),
        (5.0, str(source.get("album") or ""), str(candidate.get("album") or "")),
    )
    for weight, left, right in pairs:
        total += weight * _similarity(left, right)
    total += 10.0 * _duration_similarity(duration_seconds(source), duration_seconds(candidate))
    return min(100.0, round(total, 2))


def _final_state(score: float, conflict: Optional[str], identity_ok: bool, duration_ok: bool, margin: float, has_competitor: bool) -> str:
    if conflict:
        # Divergent versions or identifiers always require an explicit decision.
        return STATE_REVIEW
    if score < REVIEW_SCORE:
        return STATE_MISSING
    if not (score >= STRONG_SCORE and identity_ok and duration_ok):
        return STATE_REVIEW
    if has_competitor and margin < STRONG_MARGIN:
        return STATE_AMBIGUOUS
    return STATE_STRONG


def compare_tracks(source: Dict[str, Any], candidate: Dict[str, Any]) -> Dict[str, Any]:
    """Compare one source with one candidate; return evidence and a provisional state."""
    reasons: List[str] = []
    conflict: Optional[str] = None
    version_source = version_of(source) if isinstance(source, dict) else None
    version_candidate = version_of(candidate) if isinstance(candidate, dict) else None
    version = version_source or version_candidate
    if version_source and version_candidate and version_source != version_candidate:
        conflict = f"Versões diferentes: {version_source} e {version_candidate}."

    source_url = track_url(source) if isinstance(source, dict) else None
    candidate_url = track_url(candidate) if isinstance(candidate, dict) else None
    url_match = bool(source_url and candidate_url and source_url == candidate_url)
    duration_source = duration_seconds(source) if isinstance(source, dict) else 0.0
    duration_candidate = duration_seconds(candidate) if isinstance(candidate, dict) else 0.0
    duration_delta = abs(duration_source - duration_candidate)
    duration_conflict = duration_source > 0 and duration_candidate > 0 and duration_delta > max(10.0, 0.05 * max(duration_source, duration_candidate))

    source_ids = track_identifiers(source)
    candidate_ids = track_identifiers(candidate)
    same_recording = bool(source_ids and candidate_ids and source_ids == candidate_ids)
    identifier_conflict = bool(source_ids and candidate_ids and source_ids != candidate_ids)
    if identifier_conflict:
        conflict = conflict or "Identificadores incompatíveis entre a origem e o candidato."

    score = 0.0
    if url_match:
        score = 100.0
        reasons.append("url")
    elif source.get("id") and source.get("id") == candidate.get("id"):
        score = 100.0
        reasons.append("id")
    elif source_ids and candidate_ids and source_ids != candidate_ids:
        score = _fuzzy_score(source, candidate)
    elif same_recording:
        score = 98.0
        reasons.append("identificador")
    else:
        score = _fuzzy_score(source, candidate)
        if score >= STRONG_SCORE:
            reasons.append("similaridade")

    title_ok = bool(normalized(str(source.get("title") or "")) and normalized(str(source.get("title") or "")) == normalized(str(candidate.get("title") or "")))
    artist_ok = bool(normalized(str(source.get("artist") or "")) and normalized(str(source.get("artist") or "")) == normalized(str(candidate.get("artist") or "")))
    identity_ok = bool(url_match or (source.get("id") and source.get("id") == candidate.get("id")) or (title_ok and artist_ok) or same_recording)
    if url_match or same_recording:
        duration_ok = True
    elif duration_source > 0 and duration_candidate > 0:
        duration_ok = duration_delta <= EXACT_DURATION_TOLERANCE
    else:
        duration_ok = False

    state = _final_state(float(score), conflict, bool(identity_ok), bool(duration_ok), 0.0, False)
    return {
        "score": int(round(score)),
        "state": state,
        "strong": state == STATE_STRONG,
        "reasons": reasons,
        "conflict": conflict,
        "version": version,
        "duration_delta": round(duration_delta, 2),
        "duration_conflict": bool(duration_conflict),
        "url_match": bool(url_match),
    }


def rank_matches(source: Dict[str, Any], library: List[Dict[str, Any]], limit: int = MAX_CANDIDATES, pool: int = MAX_FUZZY_POOL) -> Dict[str, Any]:
    """Rank up to `limit` candidates for one source, explaining score and state."""
    scored = []
    for candidate in library:
        if not isinstance(candidate, dict):
            continue
        if source.get("id") and candidate.get("id") == source.get("id"):
            continue
        scored.append((compare_tracks(source, candidate), candidate))
    scored.sort(key=lambda item: (-item[0]["score"], normalized(str(item[1].get("title") or "")), str(item[1].get("id") or "")))
    truncated = len(scored) > pool
    results = []
    for result, candidate in scored[: min(pool, len(scored))][: min(limit, len(scored))]:
        entry = dict(result)
        entry["track"] = candidate
        results.append(entry)
    margin = 0.0
    if len(results) > 1:
        margin = float(results[0]["score"]) - float(results[1]["score"])
    if results and results[0]["state"] == STATE_STRONG and margin < STRONG_MARGIN:
        results[0]["state"] = STATE_AMBIGUOUS
        results[0]["strong"] = False
    return {
        "source_id": str(source.get("id") or source.get("filepath") or source.get("external_url") or ""),
        "results": results,
        "truncated": truncated,
        "limit": limit,
        "pool": pool,
    }
