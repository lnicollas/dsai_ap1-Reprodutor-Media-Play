"""Calendar (year × day) and weekday × hour play matrices for heat maps."""

from collections import Counter
from datetime import date, datetime, timedelta

from core.listening_history import LOCAL_ZONE

LEVELS = 5


def _local(event):
    return datetime.fromisoformat(event["played_at"]).astimezone(LOCAL_ZONE)


def level(plays, highest):
    """0 for no plays, then 1..4 in proportion to the busiest day."""
    if plays <= 0 or highest <= 0:
        return 0
    return min(LEVELS - 1, 1 + int((plays - 1) * (LEVELS - 2) / max(highest - 1, 1)))


def calendar(events, year):
    """One cell per day of `year`: week column (Monday-based), weekday row, plays and level."""
    if isinstance(year, bool) or not isinstance(year, int) or not 1970 <= year <= 9999:
        raise ValueError("Ano inválido.")
    counts = Counter(_local(event).date() for event in events if _local(event).year == year)
    first = date(year, 1, 1)
    start = first - timedelta(days=first.weekday())
    highest = max(counts.values(), default=0)
    cells, day = [], first
    while day.year == year:
        plays = counts.get(day, 0)
        cells.append({"date": day.isoformat(), "week": (day - start).days // 7, "weekday": day.weekday(),
                      "plays": plays, "level": level(plays, highest)})
        day += timedelta(days=1)
    return cells


def week_hours(events):
    """7 × 24 cells with the number of plays per weekday and hour."""
    counts = Counter((_local(event).weekday(), _local(event).hour) for event in events)
    highest = max(counts.values(), default=0)
    return [{"weekday": weekday, "hour": hour, "plays": counts.get((weekday, hour), 0),
             "level": level(counts.get((weekday, hour), 0), highest)} for weekday in range(7) for hour in range(24)]
