"""Achievements computed from history, and weekly goals per account."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from core.i18n import N_
from core.library_filters import normalized
from core.listening_history import LOCAL_ZONE
from core.playback_queue import duration_seconds
from core.user_storage import atomic_json, scoped_path, serialized

UNKNOWN = {"artista desconhecido", "album desconhecido", "genero desconhecido", ""}
GOAL_FIELDS = ("plays", "minutes", "new_artists")
GOAL_LIMITS = {"plays": 10000, "minutes": 100000, "new_artists": 1000}
DEFAULT_GOALS = {"plays": 50, "minutes": 180, "new_artists": 3}
LEGACY_GOALS = "storage/goals.json"


def _local(event):
    return datetime.fromisoformat(event["played_at"]).astimezone(LOCAL_ZONE)


def _known(value):
    return normalized(value) not in UNKNOWN


def _when_reached(ordered, target, key=lambda event: True):
    """Moment the `target`-th event satisfying `key` happened."""
    count = 0
    for event in ordered:
        if key(event):
            count += 1
            if count == target:
                return event["played_at"]
    return None


def _distinct_reached(ordered, target, value):
    seen = set()
    for event in ordered:
        item = value(event)
        if item and item not in seen:
            seen.add(item)
            if len(seen) == target:
                return event["played_at"], len(seen)
    return None, len(seen)


def _streak(ordered, target):
    best = current = 0
    previous = None
    for event in ordered:
        day = _local(event).date()
        if day == previous:
            continue
        current = current + 1 if previous and day - previous == timedelta(days=1) else 1
        previous = day
        best = max(best, current)
        if current == target:
            return event["played_at"], target
    return None, best


def _seconds(event, lookup):
    value = event.get("duration")
    if value is None:
        value = duration_seconds(lookup.get(event["track_id"], {}))
    try:
        return min(max(float(value), 0), 3600)
    except (TypeError, ValueError):
        return 0.0


def _daily(ordered, lookup, target_seconds):
    per_day = defaultdict(float)
    best = 0.0
    for event in ordered:
        day = _local(event).date()
        per_day[day] += _seconds(event, lookup)
        best = max(best, per_day[day])
        if per_day[day] >= target_seconds:
            return event["played_at"], target_seconds
    return None, best


def _repeat(ordered, target):
    counts = Counter()
    for event in ordered:
        key = (_local(event).date(), event["track_id"])
        counts[key] += 1
        if counts[key] == target:
            return event["played_at"], target
    return None, max(counts.values(), default=0)


def _album(ordered, library):
    albums = defaultdict(set)
    for track in library:
        if _known(track.get("album", "")):
            albums[(normalized(track["album"]), normalized(track.get("album_artist") or track.get("artist", "")))].add(track["id"])
    complete = {key: ids for key, ids in albums.items() if len(ids) >= 3}
    heard, best = set(), 0.0
    for event in ordered:
        heard.add(event["track_id"])
        for ids in complete.values():
            share = len(ids & heard) / len(ids)
            best = max(best, share)
            if share == 1:
                return event["played_at"], 1
    return None, round(best, 2)


def _entry(key, title, description, target, reached, progress):
    return {"key": key, "title": title, "description": description, "target": target,
            "progress": min(progress, target), "unlocked": reached is not None, "unlocked_at": reached}


def achievements(events, library, playlists=()):
    ordered = sorted(events, key=lambda event: event["played_at"])
    lookup = {track["id"]: track for track in library}
    result = []
    for target, key, title in ((1, "first", N_("Primeira música")), (10, "plays_10", N_("{target} reproduções")),
                               (100, "plays_100", N_("{target} reproduções")), (1000, "plays_1000", N_("{target} reproduções"))):
        result.append(_entry(key, title, N_("Reproduções confirmadas no total."), target,
                             _when_reached(ordered, target), len(ordered)))
    for target in (3, 7, 30):
        reached, best = _streak(ordered, target)
        result.append(_entry(f"streak_{target}", N_("Sequência de {target} dias"), N_("Dias seguidos com pelo menos uma reprodução."),
                             target, reached, best))
    artist = lambda event: normalized(event.get("artist", "")) if _known(event.get("artist", "")) else ""
    for target in (10, 50):
        reached, count = _distinct_reached(ordered, target, artist)
        result.append(_entry(f"artists_{target}", N_("{target} artistas"), N_("Artistas diferentes ouvidos."), target, reached, count))
    genre = lambda event: normalized(lookup.get(event["track_id"], {}).get("genre", "")) \
        if _known(lookup.get(event["track_id"], {}).get("genre", "")) else ""
    reached, count = _distinct_reached(ordered, 5, genre)
    result.append(_entry("genres_5", N_("Explorador de gêneros"), N_("Cinco gêneros diferentes."), 5, reached, count))
    night = lambda event: _local(event).hour < 5
    early = lambda event: 5 <= _local(event).hour < 8
    result.append(_entry("night_owl", N_("Coruja"), N_("10 reproduções entre 0h e 5h."), 10,
                         _when_reached(ordered, 10, night), sum(map(night, ordered))))
    result.append(_entry("early_bird", N_("Madrugador"), N_("10 reproduções entre 5h e 8h."), 10,
                         _when_reached(ordered, 10, early), sum(map(early, ordered))))
    reached, best = _daily(ordered, lookup, 3600)
    result.append(_entry("marathon", N_("Maratona"), N_("60 minutos ouvidos em um dia."), 60, reached, int(best // 60)))
    reached, share = _album(ordered, library)
    result.append(_entry("full_album", N_("Álbum completo"), N_("Todas as faixas de um álbum com 3 ou mais faixas."),
                         100, reached, int(share * 100)))
    result.append(_entry("curator", N_("Curador"), N_("Cinco playlists criadas."), 5,
                         "" if len(playlists) >= 5 else None, len(playlists)))
    reached, best = _repeat(ordered, 10)
    result.append(_entry("on_repeat", N_("No repeat"), N_("A mesma música 10 vezes em um dia."), 10, reached, best))
    return result


# ----------------------------------------------------------------------
# Metas semanais
# ----------------------------------------------------------------------

def _goals_path():
    return Path(scoped_path(LEGACY_GOALS, "goals.json"))


def validate_goals(goals):
    if not isinstance(goals, dict):
        raise ValueError("Metas inválidas.")
    result = {}
    for field in GOAL_FIELDS:
        value = goals.get(field, DEFAULT_GOALS[field])
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= GOAL_LIMITS[field]:
            raise ValueError("Use metas inteiras entre 0 e o limite de cada campo.")
        result[field] = value
    return result


@serialized
def load_goals():
    try:
        return validate_goals(json.loads(_goals_path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return dict(DEFAULT_GOALS)


@serialized
def save_goals(goals):
    goals = validate_goals(goals)
    atomic_json(_goals_path(), goals)
    return goals


def week_start(moment):
    local = moment.astimezone(LOCAL_ZONE)
    return (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def week_progress(events, library, now=None, weeks=8):
    """Progress per week (newest first): plays, minutes and artists heard for the first time."""
    now = now or datetime.now(timezone.utc)
    lookup = {track["id"]: track for track in library}
    current = week_start(now)
    starts = [current - timedelta(weeks=offset) for offset in range(weeks)]
    rows = {start: {"week": start.date().isoformat(), "plays": 0, "seconds": 0.0, "new_artists": 0} for start in starts}
    seen = set()
    for event in sorted(events, key=lambda item: item["played_at"]):
        start = week_start(datetime.fromisoformat(event["played_at"]))
        name = normalized(event.get("artist", ""))
        first = _known(event.get("artist", "")) and name not in seen
        seen.add(name)
        row = rows.get(start)
        if row is None:
            continue
        row["plays"] += 1
        row["seconds"] += _seconds(event, lookup)
        row["new_artists"] += int(first)
    result = []
    for start in starts:
        row = rows[start]
        result.append({"week": row["week"], "plays": row["plays"], "minutes": int(row["seconds"] // 60),
                       "new_artists": row["new_artists"]})
    return result
