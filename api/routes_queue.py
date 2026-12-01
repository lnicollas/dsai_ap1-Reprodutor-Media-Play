"""Queue routes; the API queue is separate from the Streamlit session queue."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import account
from api.queue_store import load_queue, save_queue
from api.routes_library import find, public
from core.playback_queue import format_duration
from core.user_storage import serialized

router = APIRouter(prefix="/queue", tags=["fila"])


class Add(BaseModel):
    track_id: str
    position: Literal["end", "next"] = "end"


class Move(BaseModel):
    entry_id: str
    to_index: int


class Current(BaseModel):
    entry_id: str


def view(queue):
    return {
        "current_index": queue.current_index, "version": queue.queue_version,
        "upcoming_duration": format_duration(queue.upcoming_duration()),
        "entries": [dict(public(entry), entry_id=entry["_queue_id"]) for entry in queue.queue],
    }


@serialized
def _edit(action):
    queue = load_queue()
    try:
        action(queue)
    except KeyError as error:
        raise HTTPException(404, "Item da fila não encontrado.") from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    save_queue(queue)
    return view(queue)


@router.get("")
def get_queue(user: str = Depends(account)):
    return view(load_queue())


@router.post("", status_code=201)
def add(body: Add, user: str = Depends(account)):
    track = find(body.track_id)
    return _edit(lambda queue: queue.enqueue(track, next_up=body.position == "next"))


@router.post("/move")
def move(body: Move, user: str = Depends(account)):
    return _edit(lambda queue: queue.move_queue_entry(queue.index_of(body.entry_id), body.to_index))


@router.delete("/{entry_id}")
def remove(entry_id: str, user: str = Depends(account)):
    return _edit(lambda queue: queue.remove_queue_entry(queue.index_of(entry_id)))


@router.delete("")
def clear(user: str = Depends(account)):
    return _edit(lambda queue: queue.clear_upcoming())


@router.put("/current")
def set_current(body: Current, user: str = Depends(account)):
    return _edit(lambda queue: queue.select(body.entry_id))
