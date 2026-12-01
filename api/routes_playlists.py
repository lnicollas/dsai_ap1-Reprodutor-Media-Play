"""Playlist routes, including smart playlists and M3U/PLS/JSON exchange."""

from typing import List, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from api.auth import account
from api.routes_library import public
from core import playlist as store
from core.library import load_library
from core.playlist_io import export_playlist, import_playlist

router = APIRouter(prefix="/playlists", tags=["playlists"])
MEDIA = {"m3u": "audio/x-mpegurl", "pls": "audio/x-scpls", "json": "application/json"}


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class TrackRef(BaseModel):
    track_id: str


class Order(BaseModel):
    track_ids: List[str]


class Imported(BaseModel):
    content: str = Field(max_length=1024 * 1024)
    filename: str = Field("playlist.m3u", max_length=200)
    path_map: str = Field("", max_length=10000)


def find(playlist_id):
    playlist = store.get_playlist_by_id(playlist_id)
    if playlist is None:
        raise HTTPException(404, "Playlist não encontrada.")
    return playlist


def _manual(playlist_id, action):
    find(playlist_id)
    try:
        return action()
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


def _summary(playlist):
    return {"id": playlist["id"], "name": playlist["name"], "type": playlist.get("type", "manual"),
            "track_count": len(playlist.get("track_ids", [])), "created_at": playlist.get("created_at")}


@router.get("")
def list_playlists(user: str = Depends(account)):
    return [_summary(playlist) for playlist in store.load_playlists()]


@router.post("", status_code=201)
def create(body: Name, user: str = Depends(account)):
    return _summary(store.create_playlist(body.name))


@router.get("/{playlist_id}")
def get_playlist(playlist_id: str, user: str = Depends(account)):
    playlist = find(playlist_id)
    try:
        tracks = store.resolve_playlist_tracks(playlist, load_library())
    except ValueError as error:
        raise HTTPException(409, f"Regras inválidas: {error}") from error
    return dict(_summary(playlist), tracks=[public(track) for track in tracks], definition=playlist.get("definition"))


@router.patch("/{playlist_id}")
def rename(playlist_id: str, body: Name, user: str = Depends(account)):
    find(playlist_id)
    store.rename_playlist(playlist_id, body.name)
    return _summary(find(playlist_id))


@router.delete("/{playlist_id}", status_code=204)
def delete(playlist_id: str, user: str = Depends(account)):
    find(playlist_id)
    store.delete_playlist(playlist_id)
    return Response(status_code=204)


@router.post("/{playlist_id}/tracks")
def add_track(playlist_id: str, body: TrackRef, user: str = Depends(account)):
    if body.track_id not in {track["id"] for track in load_library()}:
        raise HTTPException(404, "Faixa não encontrada.")
    _manual(playlist_id, lambda: store.add_track_to_playlist(playlist_id, body.track_id))
    return _summary(find(playlist_id))


@router.delete("/{playlist_id}/tracks/{track_id}")
def remove_track(playlist_id: str, track_id: str, user: str = Depends(account)):
    if not _manual(playlist_id, lambda: store.remove_track_from_playlist(playlist_id, track_id)):
        raise HTTPException(404, "Faixa não está na playlist.")
    return _summary(find(playlist_id))


@router.put("/{playlist_id}/tracks")
def reorder(playlist_id: str, body: Order, user: str = Depends(account)):
    current = find(playlist_id).get("track_ids", [])
    if sorted(body.track_ids) != sorted(current):
        raise HTTPException(400, "Envie exatamente as faixas atuais em nova ordem.")
    _manual(playlist_id, lambda: store.reorder_playlist_tracks(playlist_id, body.track_ids))
    return _summary(find(playlist_id))


@router.get("/{playlist_id}/export")
def export(playlist_id: str, format: Literal["m3u", "pls", "json"] = "m3u", user: str = Depends(account)):
    playlist = find(playlist_id)
    tracks = store.resolve_playlist_tracks(playlist, load_library())
    return Response(export_playlist(playlist["name"], tracks, format), media_type=MEDIA[format],
                    headers={"Content-Disposition": f'attachment; filename="playlist.{format}"'})


@router.post("/import", status_code=201)
def import_(body: Imported, user: str = Depends(account)):
    try:
        playlist, missing = import_playlist(body.content.encode("utf-8"), body.filename, load_library(), body.path_map)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return {"playlist": _summary(playlist), "missing": missing}
