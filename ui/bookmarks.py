"""Bookmarks of the current track: jump, rename and delete."""

import streamlit as st
from core.bookmarks import delete_bookmark, rename_bookmark, track_bookmarks
from core.i18n import t
from core.playback_queue import format_duration


def render_bookmarks(player, track):
    marks = track_bookmarks(track["id"])
    with st.expander(t("🔖 Marcadores ({count})", count=len(marks))):
        if not marks:
            st.caption(t("Use Marcar posição (ou a tecla B) no player para criar marcadores."))
            return
        for mark in marks:
            identity = mark["id"]
            first, second, third, fourth = st.columns([1, 3, 1, 1])
            if first.button(format_duration(mark["position"]), key=f"bookmark_go_{identity}", help=t("Ir para esta posição")):
                player.seek(mark["position"])
                st.rerun()
            name = second.text_input(t("Nome"), value=mark.get("name", ""), key=f"bookmark_name_{identity}",
                                     label_visibility="collapsed", placeholder=t("Sem nome"))
            if third.button(t("Salvar"), key=f"bookmark_rename_{identity}", disabled=name == mark.get("name", "")):
                try:
                    rename_bookmark(track["id"], identity, name)
                except ValueError as error:
                    st.error(t(str(error)))
                else:
                    st.rerun()
            if fourth.button(t("Excluir"), key=f"bookmark_delete_{identity}"):
                delete_bookmark(track["id"], identity)
                st.rerun()
