"""History, statistics, recommendations and retrospective routes."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from api.auth import account
from core.library import load_library
from core.listening_history import filter_history, history_state, history_statistics
from core.recommendations import forgotten, most_played, never_played
from core.retrospective import available_periods, retrospective

router = APIRouter(tags=["histórico"])


def history_events():
    try:
        return history_state()["events"]
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


def events_or_empty():
    try:
        return history_state()["events"]
    except ValueError:
        return []


def _brief(track):
    return {field: track.get(field) for field in ("id", "title", "artist", "album")}


@router.get("/history")
def get_history(user: str = Depends(account), period: Literal["today", "week", "all"] = "all",
                offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=500)):
    events = filter_history(history_events(), period)
    return {"total": len(events), "items": events[offset:offset + limit]}


@router.get("/history/stats")
def get_stats(user: str = Depends(account), period: Literal["today", "week", "all"] = "all"):
    return history_statistics(filter_history(history_events(), period))


@router.get("/recommendations")
def get_recommendations(user: str = Depends(account), days: int = Query(30, ge=7, le=365),
                        limit: int = Query(10, ge=1, le=50)):
    events, library = history_events(), load_library()
    return {
        "most_played": [dict(row, track=_brief(row["track"])) for row in most_played(events, library, limit)],
        "forgotten": [dict(row, track=_brief(row["track"])) for row in forgotten(events, library, days, limit=limit)],
        "never_played": [_brief(track) for track in never_played(events, library, limit)],
    }


@router.get("/retrospective")
def get_retrospective(year: Optional[int] = None, month: Optional[int] = Query(None, ge=1, le=12),
                      user: str = Depends(account)):
    events = history_events()
    years, months = available_periods(events)
    if year is None:
        if not years:
            return {"years": [], "months": [], "summary": None}
        year = years[0]
    try:
        summary = retrospective(events, load_library(), year, month)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return {"years": years, "months": [{"year": y, "month": m} for y, m in months], "year": year,
            "month": month, "summary": summary}
