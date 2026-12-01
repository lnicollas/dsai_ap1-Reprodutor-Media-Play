"""Transport-independent edits to the upcoming section of the queue."""

import streamlit as st
from core.playback_queue import format_duration
from core.i18n import t


def render_enqueue_actions(player, track):
    with st.popover(t("Adicionar à fila"), use_container_width=True):
        st.caption(t("Adicionar mantém a música atual. Repetições são permitidas."))
        if st.button(t("Tocar depois"), key=f"enqueue_next_{track['id']}"):
            player.enqueue(track, next_up=True)
            st.rerun()
        if st.button(t("Adicionar ao final"), key=f"enqueue_end_{track['id']}"):
            player.enqueue(track)
            st.rerun()


def _reorder_upcoming(player, mode):
    """Reordenar só as próximas faixas; a atual e as anteriores ficam como estão."""
    from collections import Counter
    from core.smart_shuffle import by_bpm, smart_shuffle
    start = player.current_index + 1
    upcoming = player.queue[start:]
    lookup = {track["id"]: track for track in st.session_state.get("library") or []}
    enriched = [dict(entry, bpm=lookup.get(entry["id"], entry).get("bpm")) for entry in upcoming]
    if mode == "shuffle":
        from core.playlist import account_events
        plays = Counter(event["track_id"] for event in account_events())
        ordered = smart_shuffle(enriched, plays=plays, favor_unplayed=True)
    else:
        ordered = by_bpm(enriched, descending=mode == "bpm_down")
    entries = {entry["_queue_id"]: entry for entry in upcoming}
    player.queue[start:] = [entries[entry["_queue_id"]] for entry in ordered]
    player._queue_changed()
    st.rerun()


def _queue_tools(player):
    restored = st.session_state.get("queue_restored")
    if restored:
        count, skipped = restored
        message = t("Fila anterior restaurada com {count} faixa(s), pausada.", count=count)
        if skipped:
            message += " " + t("{skipped} item(ns) não estão mais disponíveis.", skipped=skipped)
        st.info(message)
        if st.button(t("Descartar fila restaurada"), key="queue_discard_restored"):
            from core.queue_memory import clear_last_queue
            player.stop()
            player.queue, player.original_queue, player.current_index = [], [], -1
            player.queue_version += 1
            clear_last_queue()
            st.session_state.pop("queue_restored", None)
            st.rerun()
    if len(player.queue) - player.current_index - 1 > 1:
        first, second, third = st.columns(3)
        if first.button(t("🔀 Embaralhar inteligente"), key="queue_smart_shuffle",
                        help=t("Evita o mesmo artista e álbum em sequência; prioriza as menos tocadas.")):
            _reorder_upcoming(player, "shuffle")
        if second.button(t("🐢 BPM crescente"), key="queue_bpm_up"):
            _reorder_upcoming(player, "bpm_up")
        if third.button(t("🐇 BPM decrescente"), key="queue_bpm_down"):
            _reorder_upcoming(player, "bpm_down")
    if player.queue:
        with st.popover(t("💾 Salvar fila como playlist")):
            name = st.text_input(t("Nome da playlist"), key="queue_playlist_name", max_chars=100)
            if st.button(t("Salvar"), key="queue_save_playlist"):
                from core.queue_memory import save_queue_as_playlist
                from core.playlist import load_playlists
                try:
                    playlist = save_queue_as_playlist(player, name)
                except ValueError as error:
                    st.error(t(str(error)))
                else:
                    st.session_state.playlists = load_playlists()
                    st.toast(t("Playlist '{name}' criada com {count} faixa(s).", name=playlist["name"], count=len(playlist["track_ids"])))


def render_queue_editor(player):
    st.subheader(t("📋 Fila de Reprodução Atual"))
    _queue_tools(player)
    if not player.queue:
        st.info(t("A fila está vazia. Use Adicionar à fila na biblioteca."))
        return
    st.caption(t("A faixa atual e as anteriores ficam protegidas. Você pode editar as próximas sem interromper o áudio."))
    upcoming = len(player.queue) - player.current_index - 1
    st.caption(t("{count} próxima(s) · duração estimada: {duration}", count=upcoming, duration=format_duration(player.upcoming_duration())))
    from core.preferences import load_preferences
    confirmed = True
    if load_preferences()["confirm_clear_queue"] and upcoming:
        confirmed = st.checkbox(t("Confirmo limpar as próximas faixas"), key="queue_clear_confirm")
    if st.button(t("Limpar próximas"), disabled=upcoming == 0 or not confirmed, key="queue_clear_upcoming"):
        player.clear_upcoming()
        st.rerun()
    for index, track in enumerate(player.queue):
        active = index == player.current_index
        editable = index > player.current_index
        identity = track["_queue_id"]
        with st.container(border=True):
            state = t("Atual") if active else t("Anterior") if index < player.current_index else t("Próxima")
            st.write(f"{index + 1}. {track.get('title', t('Sem título'))} — {state}")
            st.caption(f"{track.get('artist', '')} · {track.get('duration_str', '00:00')}")
            if st.button(t("Tocar esta ocorrência"), key=f"queue_play_{identity}"):
                player.play(track)
                st.rerun()
            first, second, third = st.columns(3)
            with first:
                if st.button(t("Subir"), key=f"queue_up_{identity}", disabled=not editable or index <= player.current_index + 1):
                    player.move_queue_entry(index, index - 1)
                    st.rerun()
            with second:
                if st.button(t("Descer"), key=f"queue_down_{identity}", disabled=not editable or index == len(player.queue) - 1):
                    player.move_queue_entry(index, index + 1)
                    st.rerun()
            with third:
                if st.button(t("Remover da fila"), key=f"queue_remove_{identity}", disabled=not editable):
                    player.remove_queue_entry(index)
                    st.rerun()
