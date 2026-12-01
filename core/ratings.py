"""Star ratings (0 = unrated, 1 to 5 stars) stored in the library."""

from core.library import load_library, save_library
from core.user_storage import serialized

MAX_STARS = 5


def validate_rating(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_STARS:
        raise ValueError("A nota deve ser um número inteiro de 0 a 5.")
    return value


def track_rating(track):
    try:
        return validate_rating(track.get("rating", 0))
    except ValueError:
        return 0


@serialized
def set_rating(track_id, value):
    value = validate_rating(value)
    library = load_library()
    for track in library:
        if track["id"] == track_id:
            track["rating"] = value
            save_library(library)
            return True
    return False


@serialized
def set_ratings(track_ids, value):
    """Same rating for several tracks; returns how many were changed."""
    value = validate_rating(value)
    wanted = set(track_ids)
    library = load_library()
    changed = 0
    for track in library:
        if track["id"] in wanted:
            track["rating"] = value
            changed += 1
    if changed:
        save_library(library)
    return changed


def stars(value):
    value = track_rating({"rating": value})
    return "★" * value + "☆" * (MAX_STARS - value)
