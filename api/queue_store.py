"""API-side queue per account, persisted with the EditableQueue rules."""

import json

from core.playback_queue import EditableQueue
from core.user_storage import atomic_json, serialized, user_directory


class ApiQueue(EditableQueue):
    def __init__(self, entries=(), current_index=-1, version=0):
        self.queue = list(entries)
        self.original_queue = list(self.queue)
        self.current_index = current_index if 0 <= current_index < len(self.queue) else (0 if self.queue else -1)
        self.queue_version = version
        self.shuffle_mode = False

    def get_current_track(self):
        return self.queue[self.current_index] if 0 <= self.current_index < len(self.queue) else None

    def select(self, entry_id):
        index = next((i for i, entry in enumerate(self.queue) if entry["_queue_id"] == entry_id), None)
        if index is None:
            raise KeyError(entry_id)
        self.current_index = index
        self.queue_version += 1

    def index_of(self, entry_id):
        index = next((i for i, entry in enumerate(self.queue) if entry["_queue_id"] == entry_id), None)
        if index is None:
            raise KeyError(entry_id)
        return index


def _path():
    return user_directory() / "api_queue.json"


@serialized
def load_queue():
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        return ApiQueue(data["entries"], data["current_index"], data["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return ApiQueue()


@serialized
def save_queue(queue):
    atomic_json(_path(), {"entries": queue.queue, "current_index": queue.current_index, "version": queue.queue_version})
