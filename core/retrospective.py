"""Monthly or yearly listening summary ("Wrapped") from confirmed plays."""

from core.i18n import N_
from collections import Counter
from datetime import date, datetime, timedelta

from core.listening_history import LOCAL_ZONE
from core.playback_queue import duration_seconds

WEEKDAYS = (N_("Seg"), N_("Ter"), N_("Qua"), N_("Qui"), N_("Sex"), N_("Sáb"), N_("Dom"))
MONTHS = (N_("Jan"), N_("Fev"), N_("Mar"), N_("Abr"), N_("Mai"), N_("Jun"), N_("Jul"), N_("Ago"), N_("Set"), N_("Out"), N_("Nov"), N_("Dez"))
MAX_EVENT_SECONDS = 3600
UNKNOWN = ("Artista Desconhecido", "Album Desconhecido", "Genero Desconhecido", "")


def _local(event):
    return datetime.fromisoformat(event["played_at"]).astimezone(LOCAL_ZONE)


def available_periods(events):
    """Sorted (year, month) pairs with plays, newest first, plus the years."""
    months = sorted({(_local(e).year, _local(e).month) for e in events}, reverse=True)
    years = sorted({year for year, _ in months}, reverse=True)
    return years, months


def _validate(year, month):
    if isinstance(year, bool) or not isinstance(year, int) or not 1970 <= year <= 9999:
        raise ValueError("Ano inválido.")
    if month is not None and (isinstance(month, bool) or not isinstance(month, int) or not 1 <= month <= 12):
        raise ValueError("Mês inválido.")


def in_period(events, year, month=None):
    _validate(year, month)
    return [e for e in events if _local(e).year == year and (month is None or _local(e).month == month)]


def previous_period(year, month=None):
    if month is None:
        return year - 1, None
    return (year - 1, 12) if month == 1 else (year, month - 1)


def _top(counter, limit=5):
    return [{"name": name, "plays": plays} for name, plays in
            sorted(counter.items(), key=lambda item: (-item[1], str(item[0]).casefold()))[:limit]]


def longest_streak(days):
    best = current = 0
    previous = None
    for day in sorted(days):
        current = current + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, current)
        previous = day
    return best


def _seconds(event, library):
    duration = event.get("duration")
    if duration is None:
        duration = duration_seconds(library.get(event["track_id"], {}))
    try:
        return min(max(float(duration), 0), MAX_EVENT_SECONDS)
    except (TypeError, ValueError):
        return 0.0


def retrospective(events, library, year, month=None):
    lookup = {track["id"]: track for track in library}
    chosen = sorted(in_period(events, year, month), key=_local)
    earlier = {e["track_id"] for e in events if _local(e) < _local(chosen[0])} if chosen else set()
    tracks, artists, albums, genres, days = Counter(), Counter(), Counter(), Counter(), Counter()
    weekdays, hours, buckets = Counter(), Counter(), Counter()
    titles, seconds = {}, 0.0
    for event in chosen:
        moment = _local(event)
        track = lookup.get(event["track_id"], {})
        titles[event["track_id"]] = f"{event.get('title', 'Sem título')} — {event.get('artist', '')}"
        tracks[event["track_id"]] += 1
        for counter, value in ((artists, event.get("artist", "")), (albums, event.get("album", "")),
                               (genres, track.get("genre", ""))):
            if value not in UNKNOWN:
                counter[value] += 1
        days[moment.date()] += 1
        weekdays[moment.weekday()] += 1
        hours[moment.hour] += 1
        buckets[moment.day if month else moment.month] += 1
        seconds += _seconds(event, lookup)
    new = Counter({identity: plays for identity, plays in tracks.items() if identity not in earlier})
    discovery = max(new, key=lambda identity: (new[identity], -list(tracks).index(identity)), default=None)
    before = len(in_period(events, *previous_period(year, month)))
    span = (date(year + (month == 12), month % 12 + 1, 1) - date(year, month, 1)).days if month else 12
    top_day = max(days, key=lambda day: (days[day], day), default=None)
    return {
        "plays": len(chosen), "minutes": round(seconds / 60), "tracks": len(tracks),
        "artists": len(artists), "albums": len(albums),
        "top_tracks": [{"name": titles[row["name"]], "plays": row["plays"]} for row in _top(tracks)],
        "top_artists": _top(artists), "top_albums": _top(albums), "top_genres": _top(genres),
        "top_day": {"date": top_day.isoformat(), "plays": days[top_day]} if top_day else None,
        "streak": longest_streak(days),
        "first": titles[chosen[0]["track_id"]] if chosen else None,
        "discovery": titles[discovery] if discovery else None,
        "by_period": {(str(i) if month else MONTHS[i - 1]): buckets[i] for i in range(1, span + 1)},
        "by_weekday": {WEEKDAYS[i]: weekdays[i] for i in range(7)},
        "by_hour": {f"{hour:02d}h": hours[hour] for hour in range(24)},
        "previous_plays": before,
        "change": round((len(chosen) - before) / before * 100) if before else None,
    }
