"""History export: plain CSV, scrobble-importer CSV (Last.fm) and ListenBrainz JSON."""

import csv
from datetime import datetime, timezone
from io import StringIO
import json

from core.listening_history import LOCAL_ZONE, filter_history

FORMATS = ("csv", "lastfm", "listenbrainz")
CLIENT = "Media Play"


def in_range(events, start=None, end=None):
    """Events between local dates `start` and `end` (inclusive)."""
    if start and end and start > end:
        raise ValueError("A data inicial deve ser anterior à final.")
    result = []
    for event in events:
        day = datetime.fromisoformat(event["played_at"]).astimezone(LOCAL_ZONE).date()
        if (start is None or day >= start) and (end is None or day <= end):
            result.append(event)
    return result


def select_events(events, period="all", start=None, end=None):
    if period == "range":
        return sorted(in_range(events, start, end), key=lambda event: event["played_at"])
    return sorted(filter_history(events, period), key=lambda event: event["played_at"])


def _duration(event, lookup):
    value = event.get("duration")
    if value is None:
        value = lookup.get(event["track_id"], {}).get("duration", 0)
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError):
        return 0


def _write(rows, header):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return "﻿" + output.getvalue()


def export_csv(events, library=()):
    lookup = {track["id"]: track for track in library}
    rows = []
    for event in events:
        moment = datetime.fromisoformat(event["played_at"])
        rows.append([moment.astimezone(LOCAL_ZONE).strftime("%Y-%m-%d %H:%M:%S"),
                     moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     event.get("title", ""), event.get("artist", ""), event.get("album", ""),
                     _duration(event, lookup), event["track_id"]])
    return _write(rows, ["Data/hora (São Paulo)", "Data/hora (UTC)", "Título", "Artista", "Álbum", "Duração (s)", "Id da faixa"])


def export_lastfm(events, library=()):
    lookup = {track["id"]: track for track in library}
    rows = []
    for event in events:
        moment = datetime.fromisoformat(event["played_at"]).astimezone(timezone.utc)
        track = lookup.get(event["track_id"], {})
        rows.append([event.get("artist", ""), event.get("title", ""), event.get("album", ""),
                     moment.strftime("%Y-%m-%d %H:%M:%S"), track.get("album_artist", ""), _duration(event, lookup)])
    return _write(rows, ["Artist", "Track", "Album", "Timestamp", "Album Artist", "Duration"])


def export_listenbrainz(events, library=()):
    lookup = {track["id"]: track for track in library}
    listens = []
    for event in events:
        info = {"submission_client": CLIENT, "media_player": CLIENT}
        duration = _duration(event, lookup)
        if duration:
            info["duration_ms"] = duration * 1000
        metadata = {"artist_name": event.get("artist", ""), "track_name": event.get("title", ""), "additional_info": info}
        if event.get("album"):
            metadata["release_name"] = event["album"]
        listens.append({"listened_at": int(datetime.fromisoformat(event["played_at"]).timestamp()), "track_metadata": metadata})
    return json.dumps(listens, ensure_ascii=False, indent=2)


def export(events, kind, library=()):
    if kind not in FORMATS:
        raise ValueError("Formato de exportação inválido.")
    return {"csv": export_csv, "lastfm": export_lastfm, "listenbrainz": export_listenbrainz}[kind](events, library)


def default_range(today=None):
    today = today or datetime.now(LOCAL_ZONE).date()
    return today.replace(day=1), today

