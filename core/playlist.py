from core.user_storage import atomic_json
from core.user_storage import scoped_path, serialized
import os
import json
import uuid
import datetime
from typing import List, Dict, Any, Optional
from core.library import STORAGE_DIR
from core.smart_playlists import validate_definition, evaluate, uses_history

PLAYLISTS_JSON = os.path.join(STORAGE_DIR, "playlists.json")


def ensure_playlists_file():
    """Garante que a pasta storage e o arquivo playlists.json existam."""
    os.makedirs(scoped_path(STORAGE_DIR, ""), exist_ok=True)
    if not os.path.exists(scoped_path(PLAYLISTS_JSON, "playlists.json")):
        with open(scoped_path(PLAYLISTS_JSON, "playlists.json"), "w", encoding="utf-8") as f:
            json.dump([], f, ensure_ascii=False, indent=2)


@serialized
def load_playlists() -> List[Dict[str, Any]]:
    """Carrega as playlists do arquivo JSON local."""
    ensure_playlists_file()
    try:
        with open(scoped_path(PLAYLISTS_JSON, "playlists.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Erro ao carregar {scoped_path(PLAYLISTS_JSON, "playlists.json")}: {e}")
        return []


@serialized
def save_playlists(playlists: List[Dict[str, Any]]):
    """Salva a lista de playlists no arquivo JSON local."""
    ensure_playlists_file()
    atomic_json(scoped_path(PLAYLISTS_JSON, "playlists.json"), playlists)


@serialized
def create_playlist(name: str, track_ids: Optional[List[str]] = None, transfer_plan_id: Optional[str] = None) -> Dict[str, Any]:
    """Cria uma nova playlist personalizada em uma única gravação."""
    playlists = load_playlists()
    playlist_id = str(uuid.uuid4())[:8]

    new_playlist = {
        "id": playlist_id,
        "name": name.strip() if name.strip() else "Nova Playlist",
        "track_ids": list(track_ids or []),
        "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if transfer_plan_id:
        new_playlist["transfer_plan_id"] = str(transfer_plan_id)

    playlists.append(new_playlist)
    save_playlists(playlists)
    return new_playlist


@serialized
def delete_playlist(playlist_id: str) -> bool:
    """Exclui uma playlist pelo ID."""
    playlists = load_playlists()
    initial_count = len(playlists)
    playlists = [p for p in playlists if p["id"] != playlist_id]
    if len(playlists) < initial_count:
        save_playlists(playlists)
        return True
    return False


@serialized
def rename_playlist(playlist_id: str, new_name: str) -> bool:
    """Renomeia uma playlist existente."""
    playlists = load_playlists()
    updated = False
    for p in playlists:
        if p["id"] == playlist_id:
            p["name"] = new_name.strip()
            updated = True
            break
    if updated:
        save_playlists(playlists)
    return updated


@serialized
def add_track_to_playlist(playlist_id: str, track_id: str) -> bool:
    """Adiciona o ID de uma faixa ao final de uma playlist."""
    playlists = load_playlists()
    updated = False
    for p in playlists:
        if p["id"] == playlist_id:
            if p.get("type") == "smart":
                raise ValueError("Edite as regras para alterar uma playlist inteligente.")
            if track_id not in p["track_ids"]:
                p["track_ids"].append(track_id)
                updated = True
            break
    if updated:
        save_playlists(playlists)
    return updated


@serialized
def remove_track_from_playlist(playlist_id: str, track_id: str) -> bool:
    """Remove uma faixa de uma playlist específica."""
    playlists = load_playlists()
    updated = False
    for p in playlists:
        if p["id"] == playlist_id:
            if p.get("type") == "smart":
                raise ValueError("Edite as regras para alterar uma playlist inteligente.")
            if track_id in p["track_ids"]:
                p["track_ids"].remove(track_id)
                updated = True
            break
    if updated:
        save_playlists(playlists)
    return updated


@serialized
def reorder_playlist_tracks(playlist_id: str, new_track_ids: List[str]) -> bool:
    """Reordena a lista de IDs de faixas de uma playlist."""
    playlists = load_playlists()
    updated = False
    for p in playlists:
        if p["id"] == playlist_id:
            if p.get("type") == "smart":
                raise ValueError("Edite as regras para alterar uma playlist inteligente.")
            p["track_ids"] = new_track_ids
            updated = True
            break
    if updated:
        save_playlists(playlists)
    return updated


@serialized
def get_playlist_by_id(playlist_id: str) -> Optional[Dict[str, Any]]:
    """Busca uma playlist pelo ID."""
    playlists = load_playlists()
    for p in playlists:
        if p["id"] == playlist_id:
            return p
    return None


@serialized
def get_playlist_by_transfer_plan(plan_id: str) -> Optional[Dict[str, Any]]:
    """Playlist criada a partir de um plano de transferência (recuperação pós-queda)."""
    plan_id = str(plan_id or "")
    if not plan_id:
        return None
    for p in load_playlists():
        if p.get("transfer_plan_id") == plan_id:
            return p
    return None


@serialized
def create_smart_playlist(name, definition):
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("O nome deve ter de 1 a 100 caracteres.")
    definition = validate_definition(definition)
    playlists = load_playlists()
    playlist = {
        "id": str(uuid.uuid4()),
        "name": name,
        "type": "smart",
        "track_ids": [],
        "definition": definition,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    playlists.append(playlist)
    save_playlists(playlists)
    return playlist


@serialized
def update_smart_playlist(playlist_id, name, definition):
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("O nome deve ter de 1 a 100 caracteres.")
    definition = validate_definition(definition)
    playlists = load_playlists()
    for playlist in playlists:
        if playlist["id"] == playlist_id and playlist.get("type") == "smart":
            playlist["name"] = name
            playlist["definition"] = definition
            save_playlists(playlists)
            return True
    return False


def account_events():
    """History events of the current account, or [] when unavailable."""
    from core.listening_history import history_state
    try:
        return history_state()["events"]
    except ValueError:
        return []


def resolve_playlist_tracks(playlist, library, events=None):
    if playlist.get("type") == "smart":
        if events is None and uses_history(playlist["definition"]):
            events = account_events()
        return evaluate(playlist["definition"], library, events)
    lookup = {track["id"]: track for track in library}
    return [lookup[identity] for identity in playlist.get("track_ids", []) if identity in lookup]
