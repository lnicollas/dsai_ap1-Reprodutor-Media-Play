"""Library routes: list, read, edit, favorite, links, lyrics and similar tracks."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.auth import account
from core.library import DuplicateTrackError, add_external_track, load_library, set_favorite, update_track_metadata
from core.library_filters import filter_library
from api.routes_history import events_or_empty
from core.lyrics import track_lyrics
from core.playlist import load_playlists
from core.recommendations import similar_to
from core.sources import is_local_track
from core.tag_editor import edit_track

router = APIRouter(prefix="/tracks", tags=["biblioteca"])
PUBLIC = ("id", "title", "artist", "album", "album_artist", "year", "genre", "track_number", "duration",
          "duration_str", "format", "source_type", "platform", "external_url", "favorite", "gain_db")


def public(track):
    """Never expose server file paths."""
    data = {field: track[field] for field in PUBLIC if field in track}
    data.setdefault("source_type", "local" if is_local_track(track) else "external")
    return data


def find(track_id):
    track = next((item for item in load_library() if item["id"] == track_id), None)
    if track is None:
        raise HTTPException(404, "Faixa não encontrada.")
    return track


class TrackPatch(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    artist: Optional[str] = Field(None, max_length=200)
    album: Optional[str] = Field(None, max_length=200)
    album_artist: Optional[str] = Field(None, max_length=200)
    year: Optional[str] = Field(None, max_length=4)
    genre: Optional[str] = Field(None, max_length=200)
    track_number: Optional[str] = Field(None, max_length=9)


class Favorite(BaseModel):
    favorite: bool


class Link(BaseModel):
    url: str = Field(max_length=2000)
    title: str = Field(max_length=200)
    artist: str = Field("", max_length=200)
    album: str = Field("", max_length=200)


@router.get("")
def list_tracks(user: str = Depends(account), q: str = "", source: Optional[Literal["local", "external"]] = None,
                format: Optional[Literal["mp3", "wav", "flac"]] = None, favorite: bool = False,
                sort: Literal["title", "artist", "album", "duration", "format"] = "title",
                offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=500)):
    tracks = filter_library(load_library(), q, [format] if format else (), favorites=favorite, sort=sort,
                            sources=[source] if source else ())
    return {"total": len(tracks), "items": [public(track) for track in tracks[offset:offset + limit]]}


@router.get("/{track_id}")
def get_track(track_id: str, user: str = Depends(account)):
    return public(find(track_id))


@router.patch("/{track_id}")
def patch_track(track_id: str, patch: TrackPatch, user: str = Depends(account)):
    track = find(track_id)
    values = patch.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(400, "Envie pelo menos um campo.")
    try:
        if is_local_track(track):
            return public(edit_track(track_id, values))
        values.pop("album_artist", None)
        values.pop("track_number", None)
        update_track_metadata(track_id, values)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return public(find(track_id))


@router.put("/{track_id}/favorite")
def put_favorite(track_id: str, body: Favorite, user: str = Depends(account)):
    find(track_id)
    set_favorite(track_id, body.favorite)
    return public(find(track_id))


@router.post("/links", status_code=201)
def post_link(body: Link, user: str = Depends(account)):
    try:
        library = add_external_track(body.url, body.title, body.artist, body.album)
    except DuplicateTrackError as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return public(library[-1])


@router.get("/{track_id}/lyrics")
def get_lyrics(track_id: str, user: str = Depends(account)):
    lyrics = track_lyrics(find(track_id))
    if lyrics is None:
        raise HTTPException(404, "Faixa sem letra.")
    return lyrics


@router.get("/{track_id}/similar")
def get_similar(track_id: str, user: str = Depends(account), limit: int = Query(10, ge=1, le=50)):
    find(track_id)
    try:
        rows = similar_to(track_id, load_library(), load_playlists(), events_or_empty(), limit)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return [{"track": public(row["track"]), "score": row["score"], "reasons": row["reasons"]} for row in rows]
