"""Browser owns timing, transport and queue completion; Python supplies media."""

import base64
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from core.audio_formats import audio_mime_type
from core.library import resolve_filepath
from core import navidrome_browser as remote_browser
from core import navidrome_library as remote_library
from core.sources import is_local_track
from core.user_storage import user_directory, select_user
from core.listening_history import history_state, record_confirmation
from core.lyrics import track_lyrics
from core.audio_settings import load_audio_settings, replaygain_db, track_gain
from core.bookmarks import add_bookmark, load_bookmarks
from core.lyrics import apply_stamps, build_lrc, save_lyrics
from core.i18n import t
from ui.player_texts import player_labels

SYNC_KEY = "lyrics_sync_job"

_component = components.declare_component("media_play_browser", path=str(Path(__file__).parent / "browser_player"))


TRANSPORT_KEY = "browser_transport"
HISTORY_MENU = "📊 Histórico"


def _mime(track, path):
    # Episódios de podcast podem ser M4A/OGG, fora dos formatos da biblioteca.
    return track.get("mime_type") if track.get("podcast") else audio_mime_type(path)


def _save_podcast_progress(player, event):
    """Guardar o ponto de retomada sem gravar a cada evento de tempo."""
    track = player.get_current_track() if hasattr(player, "get_current_track") else None
    if not isinstance(track, dict) or not track.get("podcast"):
        return
    try:
        position = float(event.get("position", 0))
    except (TypeError, ValueError):
        return
    saved = st.session_state.get("podcast_progress", {})
    last = saved.get(track["id"])
    if last is not None and abs(position - last) < 5 and event.get("status") == "playing":
        return
    from core.podcasts import save_progress
    save_progress(track["id"], position, track.get("duration", 0))
    st.session_state["podcast_progress"] = dict(saved, **{track["id"]: position})


def handle_browser_event():
    """Aplicar o evento do componente antes do rerun que ele dispara.

    O componente fica fora de st.fragment: dentro de um fragmento, reruns
    completos podem fazer o Streamlit recriar o iframe e o elemento de áudio.
    Tratar o evento no callback evita um segundo rerun só para refletir o estado.
    """
    event = st.session_state.get(TRANSPORT_KEY)
    if not isinstance(event, dict) or event.get("sequence") == st.session_state.get("audio_event_sequence"):
        return
    st.session_state["audio_event_sequence"] = event.get("sequence")
    player = st.session_state.get("player")
    if player is None:
        return
    select_user(st.session_state.get("identity"))
    _record_history(event.get("history", []))
    if player.apply_browser_feedback(event):
        _save_podcast_progress(player, event)
    _handle_extra(event)


def _handle_extra(event):
    """Marcadores e letras sincronizadas enviados pelo componente."""
    kind = event.get("kind")
    _save_bpm(event.get("bpm_measure"))
    try:
        if kind == "bookmark" and isinstance(event.get("bookmark"), dict):
            mark = event["bookmark"]
            add_bookmark(str(mark.get("track_id", "")), mark.get("position"))
            st.session_state["player_notice"] = t("Marcador salvo.")
        result = event.get("lyrics_sync") if kind in ("lyrics_sync", "lyrics_sync_cancel") else event.get("lyrics_sync_result")
        job = st.session_state.get(SYNC_KEY)
        if isinstance(result, dict) and job and result.get("token") in (None, job["token"]):
            st.session_state.pop(SYNC_KEY, None)
            stamps = result.get("stamps")
            if not result.get("cancel") and kind != "lyrics_sync_cancel" and isinstance(stamps, list):
                lines = apply_stamps(job["lines"], stamps[:len(job["lines"])])
                save_lyrics(job["track_id"], build_lrc(lines))
                st.session_state["player_notice"] = t("Letra sincronizada salva.")
    except ValueError as error:
        st.session_state["history_error"] = t(str(error))


def _record_history(confirmations):
    if user_directory() is None or not isinstance(confirmations, list):
        return
    try:
        if not history_state()["generation"]:
            return
    except ValueError as error:
        st.session_state["history_error"] = str(error)
        return
    acknowledgements = st.session_state.get("history_acknowledgements", [])
    for confirmation in confirmations[:50]:
        if not isinstance(confirmation, dict) or not isinstance(confirmation.get("attempt_id"), str):
            continue
        try:
            record_confirmation(confirmation)
        except ValueError as error:
            st.session_state["history_error"] = str(error)
            break
        if confirmation["attempt_id"] not in acknowledgements:
            acknowledgements = (acknowledgements + [confirmation["attempt_id"]])[-100:]
    st.session_state["history_acknowledgements"] = acknowledgements


def render_browser_player(player):
    select_user(st.session_state.get("identity"))
    generation = None
    if user_directory() is not None:
        try:
            generation = history_state()["generation"]
        except ValueError as error:
            st.error(t(str(error)))
    error = st.session_state.pop("history_error", None)
    if error:
        st.error(error)
    notice = st.session_state.pop("player_notice", None)
    if notice:
        st.toast(notice)
    queue = []
    marks = load_bookmarks()
    # Ganhos editados na biblioteca valem também para faixas já na fila.
    library = {item["id"]: item for item in st.session_state.get("library") or []}
    cache = st.session_state.setdefault("navidrome_browser_cache", {})
    warnings = set()
    for track in player.queue:
        if not is_local_track(track):
            if remote_library.is_navidrome(track):
                try:
                    media = remote_browser.browser_source(
                        track, st.session_state.get("identity"), cache
                    )
                except ValueError as error:
                    st.warning(t(str(error)))
                    continue
                if media["warning"]:
                    warnings.add(media["warning"])
                queue.append({
                    "id": track["id"], "title": track.get("title", ""), "artist": track.get("artist", ""),
                    "entry_id": track["_queue_id"], "duration": track.get("duration", 0),
                    "src": media["src"],
                    "lyrics": track_lyrics(track),
                    "gain_db": track_gain(library.get(track["id"], track)),
                    "replaygain": None,
                    "bookmarks": [item.get("position", 0) for item in marks.get(track["id"], [])],
                    "bpm": library.get(track["id"], track).get("bpm"),
                })
            continue
        path = resolve_filepath(track.get("filepath", ""))
        if not path or not Path(path).is_file():
            st.warning(f"Arquivo indisponível: {track.get('title', '')}")
            continue
        content = Path(path).read_bytes()
        queue.append({
            "id": track["id"], "title": track.get("title", ""), "artist": track.get("artist", ""),
            "entry_id": track["_queue_id"], "duration": track.get("duration", 0),
            "src": f"data:{_mime(track, path)};base64,{base64.b64encode(content).decode()}",
            "lyrics": track_lyrics(dict(track, filepath=path)),
            "gain_db": track_gain(library.get(track["id"], track)),
            "replaygain": replaygain_db(path),
            "bookmarks": [item.get("position", 0) for item in marks.get(track["id"], [])],
            "bpm": library.get(track["id"], track).get("bpm"),
        })
    for message in sorted(warnings):
        st.warning(t(message))
    _remember_queue(player)
    track = player.get_current_track()
    _component(
        queue=queue, selected=track["_queue_id"] if track else None,
        queue_version=player.queue_version,
        command=player.command_version, playing=player.is_playing and not player.is_paused,
        action=getattr(player, "last_action", None),
        history_generation=generation,
        history_acknowledgements=st.session_state.get("history_acknowledgements", []),
        # Confirmações só disparam rerun próprio com a aba Histórico aberta; nas
        # demais abas seguem no próximo evento de transporte e não fecham editores.
        history_live=st.session_state.get("navigation_menu") == HISTORY_MENU,
        audio_settings=load_audio_settings(),
        labels=player_labels(),
        theme=_player_theme(),
        lyrics_sync=_sync_request(),
        position=player._paused_at_pos, volume=player.volume,
        repeat=player.repeat_mode, key=TRANSPORT_KEY, default=None,
        on_change=handle_browser_event,
    )


def _sync_request():
    job = st.session_state.get(SYNC_KEY)
    if not job:
        return None
    return {"token": job["token"], "track_id": job["track_id"], "lines": [line["text"] for line in job["lines"]]}


def start_lyrics_sync(track_id, lines):
    """Ativar o modo sincronizar no player para as linhas informadas."""
    import uuid
    if not lines:
        raise ValueError("Escreva ou cole a letra antes de sincronizar.")
    st.session_state[SYNC_KEY] = {"token": uuid.uuid4().hex, "track_id": track_id, "lines": list(lines)}


def cancel_lyrics_sync():
    st.session_state.pop(SYNC_KEY, None)


def _remember_queue(player):
    """Gravar a última fila só quando ela, a faixa atual ou a posição mudam."""
    from core.playback_queue import EditableQueue
    if user_directory() is None or not isinstance(player, EditableQueue):
        return
    from core.queue_memory import clear_last_queue, save_last_queue
    position = getattr(player, "_paused_at_pos", 0) or 0
    signature = (player.queue_version, player.current_index, int(position // 5), player.repeat_mode)
    if st.session_state.get("queue_memory_signature") == signature:
        return
    st.session_state["queue_memory_signature"] = signature
    if player.queue:
        save_last_queue(player)
    else:
        clear_last_queue()


def _player_theme():
    from core.preferences import load_preferences
    from core.themes import player_theme
    preferences = load_preferences()
    colors = player_theme(preferences["theme"])
    colors["reduce_motion"] = preferences["reduce_motion"]
    from core.i18n import is_rtl
    colors["rtl"] = is_rtl()
    return colors


def _save_bpm(measure):
    """BPM medido no navegador; nunca substitui um valor digitado pelo usuário."""
    if not isinstance(measure, dict):
        return
    from core.smart_shuffle import set_bpm
    try:
        if set_bpm(str(measure.get("track_id", "")), measure.get("value"), measured=True):
            from core.library import load_library
            st.session_state["library"] = load_library()
    except ValueError:
        pass
