"""Lyrics upload and preview for the track that is playing."""

import streamlit as st
from core.i18n import t
from core.lyrics import delete_lyrics, save_lyrics, track_lyrics


def render_lyrics_manager(track):
    with st.popover(t("📝 Letra desta música"), width="stretch"):
        lyrics = track_lyrics(track)
        if lyrics:
            template = "Letra sincronizada ({count} linhas), fonte: {source}." if lyrics["synced"] \
                else "Letra sem tempo ({count} linhas), fonte: {source}."
            st.caption(t(template, count=len(lyrics['lines']), source=t(lyrics['source'])))
        else:
            st.caption(t("Sem letra. Envie um .lrc ou coloque um .lrc com o mesmo nome ao lado do áudio."))
        upload = st.file_uploader(t("Arquivo de letra (.lrc ou .txt)"), type=["lrc", "txt"], key=f"lyrics_upload_{track['id']}")
        if st.button(t("💾 Salvar letra"), key=f"lyrics_save_{track['id']}", disabled=upload is None):
            try:
                parsed = save_lyrics(track["id"], upload.getvalue())
            except ValueError as error:
                st.error(t(str(error)))
            else:
                st.toast(t("Letra salva: {count} linhas.", count=len(parsed['lines'])))
                st.rerun()
        if lyrics and lyrics["source"] == "upload":
            if st.button(t("🗑 Remover letra enviada"), key=f"lyrics_delete_{track['id']}"):
                delete_lyrics(track["id"])
                st.rerun()
