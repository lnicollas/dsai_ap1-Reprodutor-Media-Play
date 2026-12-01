"""Shuffle that avoids neighbouring tracks of the same artist/album, and BPM ordering."""

from collections import Counter, defaultdict
import math
import random

from core.library import load_library, save_library
from core.library_filters import normalized
from core.user_storage import serialized

MIN_BPM, MAX_BPM = 40, 250


def _artist(track):
    return normalized(track.get("artist", ""))


def _album(track):
    return normalized(track.get("album", ""))


def smart_shuffle(tracks, seed=None, plays=None, favor_unplayed=False):
    """Random order where the same artist (then album) rarely plays twice in a row.

    Greedy: repeatedly pick, among the artists with the most tracks left, one different from
    the previous artist; this spreads big artists evenly. With `favor_unplayed`, tracks with
    fewer plays (history) tend to come first inside each artist.
    """
    generator = random.Random(seed)
    plays = plays or {}
    by_artist = defaultdict(list)
    for track in tracks:
        by_artist[_artist(track)].append(track)
    for items in by_artist.values():
        generator.shuffle(items)
        if favor_unplayed:
            items.sort(key=lambda track: plays.get(track.get("id"), 0))
    result, previous, previous_album = [], None, None
    while by_artist:
        candidates = [artist for artist in by_artist if artist != previous] or list(by_artist)
        weights = [len(by_artist[artist]) for artist in candidates]
        top = max(weights)
        leaders = [artist for artist, weight in zip(candidates, weights) if weight == top]
        artist = generator.choice(leaders)
        items = by_artist[artist]
        index = next((i for i, track in enumerate(items) if _album(track) != previous_album), 0)
        track = items.pop(index)
        if not items:
            del by_artist[artist]
        result.append(track)
        previous, previous_album = artist, _album(track)
    return result


def adjacent_repeats(tracks, key=_artist):
    return sum(1 for first, second in zip(tracks, tracks[1:]) if key(first) and key(first) == key(second))


def best_possible_repeats(tracks, key=_artist):
    """Lower bound of neighbouring repeats: an artist with n tracks among N needs n-1-(N-n)."""
    counts = Counter(key(track) for track in tracks)
    if not counts:
        return 0
    largest = max(count for name, count in counts.items() if name) if any(counts) else 0
    return max(0, largest - 1 - (len(tracks) - largest))


def validate_bpm(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("BPM inválido.")
    if not MIN_BPM <= value <= MAX_BPM:
        raise ValueError("Use um BPM entre 40 e 250.")
    return round(float(value), 1)


def track_bpm(track):
    try:
        return validate_bpm(track.get("bpm"))
    except ValueError:
        return None


def by_bpm(tracks, descending=False):
    """Known BPM first (ascending or descending); tracks without BPM keep their order at the end."""
    known = [track for track in tracks if track_bpm(track) is not None]
    unknown = [track for track in tracks if track_bpm(track) is None]
    return sorted(known, key=track_bpm, reverse=descending) + unknown


@serialized
def set_bpm(track_id, value, measured=False):
    value = validate_bpm(value)
    library = load_library()
    for track in library:
        if track["id"] == track_id:
            if measured and track.get("bpm_source") == "manual":
                return False
            track["bpm"] = value
            track["bpm_source"] = "measured" if measured else "manual"
            save_library(library)
            return True
    return False
