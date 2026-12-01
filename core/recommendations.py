"""Explainable recommendations from listening history, playlists and metadata."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from core.library_filters import normalized
from core.playback_queue import duration_seconds
from core.smart_playlists import evaluate
from core.sources import is_local_track

UNKNOWN = {"artista desconhecido", "album desconhecido", "genero desconhecido", "n/a", ""}
SEQUENCE_GAP = timedelta(minutes=30)
CAP = 3


def _when(event):
    return datetime.fromisoformat(event["played_at"])


def _local(library):
    return {track["id"]: track for track in library if is_local_track(track)}


def most_played(events, library, limit=10):
    """Local tracks still in the library, by plays, then latest play, then title."""
    tracks = _local(library)
    plays = Counter(event["track_id"] for event in events if event["track_id"] in tracks)
    last = {}
    for event in events:
        last[event["track_id"]] = max(last.get(event["track_id"], ""), event["played_at"])
    ranked = sorted(plays, key=lambda identity: (
        -plays[identity], -_when({"played_at": last[identity]}).timestamp(), normalized(tracks[identity].get("title", ""))))
    return [{"track": tracks[identity], "plays": plays[identity], "last_played": last[identity]} for identity in ranked[:limit]]


def forgotten(events, library, days=30, now=None, limit=10):
    """Played before, but not within the last `days` days; most loved first."""
    if isinstance(days, bool) or not isinstance(days, int) or not 7 <= days <= 365:
        raise ValueError("Escolha de 7 a 365 dias.")
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    tracks = _local(library)
    plays, last = Counter(), {}
    for event in events:
        identity = event["track_id"]
        if identity in tracks:
            plays[identity] += 1
            last[identity] = max(last.get(identity, _when(event)), _when(event))
    stale = [identity for identity in plays if last[identity] < cutoff]
    stale.sort(key=lambda identity: (-plays[identity], last[identity]))
    return [{"track": tracks[identity], "plays": plays[identity], "last_played": last[identity].isoformat(),
             "days_ago": (now - last[identity]).days} for identity in stale[:limit]]


def never_played(events, library, limit=10):
    heard = {event["track_id"] for event in events}
    pending = [track for track in _local(library).values() if track["id"] not in heard]
    return sorted(pending, key=lambda track: normalized(track.get("title", "")))[:limit]


def _same(field, first, second):
    value = normalized(first.get(field, ""))
    return value not in UNKNOWN and value == normalized(second.get(field, ""))


def _sequences(events):
    """Pairs of different tracks played back to back (within 30 minutes)."""
    pairs = Counter()
    ordered = sorted(events, key=_when)
    for previous, current in zip(ordered, ordered[1:]):
        if previous["track_id"] != current["track_id"] and _when(current) - _when(previous) <= SEQUENCE_GAP:
            pairs[frozenset((previous["track_id"], current["track_id"]))] += 1
    return pairs


def similar_to(track_id, library, playlists=(), events=(), limit=10):
    """Score every other local track; each point carries a human-readable reason."""
    tracks = _local(library)
    seed = tracks.get(track_id)
    if seed is None:
        raise ValueError("Escolha uma faixa local da biblioteca.")
    reasons, keys = defaultdict(list), defaultdict(list)
    scores = Counter()

    def add(identity, points, template, **values):
        # Texto em português para a API e (modelo, valores) para traduzir na interface.
        scores[identity] += points
        reasons[identity].append(template.format(**values))
        keys[identity].append([template, values])

    for identity, track in tracks.items():
        if identity == track_id:
            continue
        for field, points, label in (("artist", 3, "mesmo artista"), ("album", 2, "mesmo álbum"), ("genre", 2, "mesmo gênero")):
            if _same(field, seed, track):
                add(identity, points, label)
        first, second = duration_seconds(seed), duration_seconds(track)
        if first and second and abs(first - second) <= 0.2 * max(first, second):
            add(identity, 1, "duração parecida")
    shared = defaultdict(list)
    for playlist in playlists:
        if playlist.get("type") == "smart":
            try:
                members = {track["id"] for track in evaluate(playlist["definition"], library, events)}
            except (KeyError, ValueError):
                continue
            label = ("na playlist inteligente {name}", playlist.get("name", ""))
        else:
            members = set(playlist.get("track_ids", []))
            label = ("na playlist {name}", playlist.get("name", ""))
        if track_id in members:
            for identity in members - {track_id}:
                if identity in tracks:
                    shared[identity].append(label)
    for identity, labels in shared.items():
        for template, name in labels[:CAP]:
            add(identity, 1, template, name=name)
    for pair, count in _sequences(events).items():
        if track_id in pair:
            (other,) = pair - {track_id}
            if other in tracks:
                add(other, min(count, CAP), "ouvidas em sequência {count}x", count=count)
    ranked = sorted(scores, key=lambda identity: (-scores[identity], normalized(tracks[identity].get("title", ""))))
    return [{"track": tracks[identity], "score": scores[identity], "reasons": reasons[identity],
             "reason_keys": keys[identity]} for identity in ranked[:limit]]
