"""Lyrics editor: timed table, paste, shift, preview and sync mode in the player."""

import streamlit as st
from core.i18n import t
from core.lyrics import build_lrc, format_stamp, lines_from_text, parse_stamp, save_lyrics, shift_lines, track_lyrics
from ui.browser_player import SYNC_KEY, cancel_lyrics_sync, start_lyrics_sync


def _rows(lines):
    return [{"time": format_stamp(line["time"]) if line["time"] is not None else "", "text": line["text"]} for line in lines]


def _lines(rows):
    lines = []
    for number, row in enumerate(rows, 1):
        text = str(row.get("text") or "").strip()
        stamp = str(row.get("time") or "").strip()
        if not text and not stamp:
            continue
        try:
            lines.append({"time": parse_stamp(stamp) if stamp else None, "text": text})
        except ValueError:
            raise ValueError(t("Linha {number}: use o tempo no formato mm:ss.xx.", number=number))
    return lines


def render_lyrics_editor(track):
    identity = track["id"]
    key = f"lyrics_editor_{identity}"
    with st.expander(t("✍️ Editar e sincronizar letra")):
        if key not in st.session_state:
            current = track_lyrics(track)
            st.session_state[key] = current["lines"] if current else []
        pasted = st.text_area(t("Colar letra (uma linha por verso)"), key=f"{key}_paste")
        if st.button(t("Usar texto colado"), key=f"{key}_use", disabled=not pasted.strip()):
            st.session_state[key] = lines_from_text(pasted)
            st.rerun()
        edited = st.data_editor(
            _rows(st.session_state[key]), num_rows="dynamic", key=f"{key}_table", width="stretch",
            column_config={"time": st.column_config.TextColumn(t("Tempo (mm:ss.xx)")),
                           "text": st.column_config.TextColumn(t("Texto"))},
        )
        try:
            lines = _lines(edited)
        except ValueError as error:
            st.error(t(str(error)))
            return
        shift = st.number_input(t("Deslocar todos os tempos (s)"), -60.0, 60.0, 0.0, 0.1, key=f"{key}_shift")
        first, second, third = st.columns(3)
        if first.button(t("Aplicar deslocamento"), key=f"{key}_apply_shift", disabled=not shift):
            st.session_state[key] = shift_lines(lines, shift)
            st.rerun()
        if second.button(t("Ordenar por tempo"), key=f"{key}_sort"):
            st.session_state[key] = sorted(lines, key=lambda line: (line["time"] is None, line["time"] or 0))
            st.rerun()
        if third.button(t("💾 Salvar letra"), key=f"{key}_save", disabled=not lines):
            save_lyrics(identity, build_lrc(lines, track.get("title", ""), track.get("artist", "")))
            st.session_state[key] = lines
            st.toast(t("Letra salva."))
            st.rerun()
        with st.popover(t("Pré-visualizar LRC")):
            st.code(build_lrc(lines, track.get("title", ""), track.get("artist", "")), language=None)
        st.markdown(t("**Sincronizar tocando a música**"))
        st.caption(t("Toque a música e use Marcar linha (ou Enter) no player a cada verso. Concluir salva o .lrc."))
        job = st.session_state.get(SYNC_KEY)
        if job and job["track_id"] == identity:
            st.info(t("Modo sincronizar ativo no player."))
            if st.button(t("Cancelar sincronização"), key=f"{key}_sync_cancel"):
                cancel_lyrics_sync()
                st.rerun()
        elif st.button(t("🎯 Sincronizar no player"), key=f"{key}_sync", disabled=not lines):
            start_lyrics_sync(identity, [{"time": None, "text": line["text"]} for line in lines])
            st.session_state.pop(key, None)
            st.rerun()
