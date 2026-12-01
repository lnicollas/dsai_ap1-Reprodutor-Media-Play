"""Radio stations: register, listen with a separate player and stop."""

import streamlit as st
from core.i18n import t
from core.library import load_library
from core.radio import add_station, import_stations
from core.sources import is_radio

STATE = "radio_station"


def render_radio_import():
    st.info(t("A rádio toca direto no seu navegador; o servidor não acessa o stream. Use a URL HTTPS do stream (MP3/AAC)."))
    with st.form("radio_form", clear_on_submit=True):
        url = st.text_input(t("URL HTTPS do stream"), key="radio_url")
        name = st.text_input(t("Nome da rádio (obrigatório)"), key="radio_name")
        genre = st.text_input(t("Gênero (opcional)"), key="radio_genre")
        country = st.text_input(t("País (opcional)"), key="radio_country")
        if st.form_submit_button(t("📻 Adicionar rádio")):
            try:
                add_station(url, name, genre, country)
            except ValueError as error:
                st.error(t(str(error)))
            else:
                st.session_state.library = load_library()
                st.success(t("Rádio adicionada à biblioteca."))
    upload = st.file_uploader(t("Importar rádios de um M3U ou PLS"), type=["m3u", "m3u8", "pls"], key="radio_import")
    if st.button(t("Importar rádios"), key="radio_import_button", disabled=upload is None):
        try:
            added, skipped = import_stations(upload.getvalue(), upload.name)
        except ValueError as error:
            st.error(t(str(error)))
            return
        st.session_state.library = load_library()
        st.success(t("{added} rádio(s) adicionada(s), {skipped} ignorada(s).", added=len(added), skipped=len(skipped)))
        for item in skipped[:50]:
            st.caption(f"{item['location']}: {t(item['reason'])}")


def render_radio_button(player, track, key):
    if st.button(t("📻 Ouvir rádio"), key=f"{key}_{track['id']}"):
        if player.is_playing and not player.is_paused:
            player.pause()
        st.session_state[STATE] = track["id"]
        st.rerun()


def render_radio_player(library):
    """Separate player above the main one; the queue stays paused meanwhile."""
    station = next((track for track in library if track["id"] == st.session_state.get(STATE) and is_radio(track)), None)
    if station is None:
        st.session_state.pop(STATE, None)
        return
    with st.container(border=True):
        first, second = st.columns([4, 1])
        first.markdown(t("📻 **Rádio:** {name}", name=station["title"]))
        if station.get("genre") and "desconhecido" not in station["genre"].lower():
            first.caption(station["genre"])
        if second.button(t("⏹ Parar rádio"), key="radio_stop"):
            st.session_state.pop(STATE, None)
            st.rerun()
        st.audio(station["external_url"], autoplay=True)

