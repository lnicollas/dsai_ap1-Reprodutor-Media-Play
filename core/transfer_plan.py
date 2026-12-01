"""Reviewed playlist transfer plans, applied safely and idempotently."""

import csv
import hashlib
import io
import json
import ntpath
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.match_store import fingerprint
from core.library import load_library
from core.playlist import create_playlist, get_playlist_by_id, get_playlist_by_transfer_plan
from core.playlist_io import export_playlist, parse_playlist
from core.sources import is_local_track, is_radio, platform_for_url, track_platform
from core.transfer_store import delete_plan, load_plan, save_plan
from core.track_matching import compare_tracks, rank_matches
from core.user_storage import serialized

TRANSFER_VERSION = 1
MAX_ENTRIES = 5000
MAX_PLANS_PER_ACCOUNT = 50
DESTINATIONS = ("Local", "Spotify", "YouTube", "YouTube Music", "Apple Music", "Deezer", "SoundCloud", "Tidal", "Amazon Music", "Link externo")


def destination_candidates(destination: str, library) -> list:
    """Tracks that can receive transferred entries for the chosen destination."""
    if destination in (None, "", "Local", "local"):
        return [track for track in library if is_local_track(track)]
    return [track for track in library if not is_radio(track) and track_platform(track) == destination]


def build_receipt(plan_body: Dict[str, Any]) -> str:
    payload = json.dumps(
        {key: plan_body.get(key) for key in ("id", "version", "destination", "entries")},
        sort_keys=True, ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_plan(name: str, destination: str, sources, library, limit: int = MAX_ENTRIES) -> Dict[str, Any]:
    """Plan a transfer from ordered source tracks into the chosen destination."""
    plan = {
        "id": uuid.uuid4().hex,
        "version": TRANSFER_VERSION,
        "name": str(name or "Transferência")[:100],
        "destination": destination or "Local",
        "entries": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if destination not in DESTINATIONS:
        raise ValueError("Destino de transferência inválido.")
    if not 1 <= limit <= MAX_ENTRIES:
        raise ValueError("Plano de transferência excede o limite de entradas.")
    if len(sources) > limit:
        raise ValueError("Plano de transferência excede o limite de entradas.")
    candidates = destination_candidates(destination, library)
    for position, source in enumerate(sources, 1):
        if is_radio(source):
            raise ValueError("Rádio não pode ser transferida como gravação.")
        results = rank_matches(source, candidates)
        ranked = results["results"]
        # A playlist já pode conter registros da plataforma escolhida.
        if source.get("id") and any(track.get("id") == source["id"] for track in candidates):
            exact = next(track for track in candidates if track.get("id") == source["id"])
            ranked = [{"track": exact, **compare_tracks(source, exact)}] + [
                item for item in ranked if item["track"].get("id") != source["id"]
            ][:4]
        best = ranked[0] if ranked else None
        plan["entries"].append({
            "position": position,
            "source_track_id": str(source.get("id") or ""),
            "source_title": str(source.get("title") or ""),
            "source_artist": str(source.get("artist") or ""),
            "candidate_id": None,
            "candidate_title": str((best.get("track") or {}).get("title") or "") if best else "",
            "candidate_artist": str((best.get("track") or {}).get("artist") or "") if best else "",
            "state": best["state"] if best else "missing",
            "reason": str(best.get("conflict") or "") if best else "",
            "decision": None,
            "source_fingerprint": fingerprint(source) if source.get("id") else None,
            "candidates": [{
                "id": str(item["track"]["id"]),
                "title": str(item["track"].get("title") or ""),
                "artist": str(item["track"].get("artist") or ""),
                "score": item["score"],
                "state": item["state"],
                "reason": str(item.get("conflict") or ""),
                "fingerprint": fingerprint(item["track"]),
            } for item in ranked],
        })
    plan["receipt"] = build_receipt(plan)
    return save_plan(plan)


def build_file_plan(content, filename: str, destination: str, library) -> Dict[str, Any]:
    """Parse an accepted playlist without persisting private paths or opening them."""
    name, entries = parse_playlist(content, filename)
    sources = []
    for entry in entries:
        url = entry.get("external_url") or entry.get("location", "")
        source = {
            "title": entry.get("title") or entry.get("filename") or "",
            "artist": entry.get("artist") or "",
        }
        if url.startswith("https://"):
            source["source_type"] = "external"
            source["external_url"] = url
        sources.append(source)
    return build_plan(name or filename.rsplit(".", 1)[0], destination, sources, library)


def playlist_for_plan(plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Playlist já criada por este plano, inclusive após queda entre gravações."""
    return get_playlist_by_transfer_plan(str(plan.get("id") or ""))


@serialized
def apply_plan(plan: Dict[str, Any], library) -> Dict[str, Any]:
    """Apply only a saved, fully reviewed plan in the active account."""
    plan = load_plan(str(plan.get("id") or "")) or {}
    if not plan:
        raise ValueError("Plano de transferência não encontrado nesta conta.")
    playlist_id = str(plan.get("playlist_id") or "")
    if playlist_id and get_playlist_by_id(playlist_id):
        return {"playlist_id": playlist_id, "applied": [], "skipped": [], "idempotent": True, "plan": plan}
    recovered = playlist_for_plan(plan)
    if recovered:
        save_plan({**plan, "playlist_id": str(recovered["id"]), "applied": len(recovered.get("track_ids") or [])})
        return {"playlist_id": str(recovered["id"]), "applied": list(recovered.get("track_ids") or []), "skipped": [], "idempotent": True, "plan": plan}

    # Reload under the account lock: caller/session snapshots may be obsolete.
    lookup = {str(track.get("id")): track for track in load_library()}
    applied_ids: List[str] = []
    skipped: List[Dict[str, Any]] = []
    for entry in plan.get("entries") or []:
        decision = entry.get("decision")
        if decision == "skipped":
            skipped.append({**entry, "reason": "skipped"})
            continue
        if decision != "confirmed":
            raise ValueError("Revise todas as posições antes de aplicar o plano.")
        candidate_id = str(entry.get("candidate_id") or "")
        candidate = lookup.get(candidate_id) if candidate_id else None
        if candidate is None or track_platform(candidate) != plan["destination"]:
            raise ValueError("Candidato confirmado indisponível. Revise o plano.")
        if fingerprint(candidate) != entry.get("candidate_fingerprint"):
            raise ValueError("Metadados do candidato mudaram. Revise o plano.")
        source = lookup.get(str(entry.get("source_track_id") or ""))
        if entry.get("source_fingerprint") and (not source or fingerprint(source) != entry["source_fingerprint"]):
            raise ValueError("Metadados da origem mudaram. Revise o plano.")
        if candidate_id not in applied_ids:
            applied_ids.append(candidate_id)

    playlist = create_playlist(
        str(plan.get("name") or "Transferência"),
        track_ids=applied_ids,
        transfer_plan_id=str(plan.get("id") or ""),
    )
    save_plan({**plan, "playlist_id": str(playlist["id"]), "applied": len(applied_ids)})
    return {"playlist_id": str(playlist["id"]), "applied": applied_ids, "skipped": skipped, "idempotent": False, "plan": plan}


def delete_transfer(plan_id: str) -> bool:
    return delete_plan(str(plan_id))


def export_selected_playlist(plan: Dict[str, Any], library, kind: str) -> str:
    lookup = {str(track.get("id")): track for track in library}
    selected = []
    seen = set()
    for entry in plan.get("entries", []):
        identity = str(entry.get("candidate_id") or "")
        if entry.get("decision") == "confirmed" and identity in lookup and identity not in seen:
            track = dict(lookup[identity])
            if is_local_track(track):
                track["filename"] = track.get("filename") or ntpath.basename(str(track.get("filepath") or ""))
                track["filepath"] = track["filename"]
            selected.append(track)
            seen.add(identity)
    return export_playlist(str(plan.get("name") or "Transferência"), selected, kind)


def export_plan_json(plan: Dict[str, Any]) -> str:
    return json.dumps(
        {key: plan.get(key) for key in ("id", "version", "name", "destination", "entries", "receipt")},
        ensure_ascii=False, indent=2,
    )


def _cell(value: Any) -> str:
    text = str(value if value is not None else "")
    if text and text[0] in "=+@-\t\r\n":
        text = "'" + text
    return text


def export_plan_csv(plan: Dict[str, Any]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(["Posição", "Faixa de origem", "Artista", "Candidato", "Estado", "Motivo"])
    for entry in plan.get("entries") or []:
        writer.writerow([
            _cell(entry.get("position")),
            _cell(entry.get("source_title") or entry.get("source_track_id")),
            _cell(entry.get("source_artist") or entry.get("candidate_artist") or ""),
            _cell(entry.get("candidate_id")),
            _cell(entry.get("state")),
            _cell(entry.get("reason")),
        ])
    return buffer.getvalue()
