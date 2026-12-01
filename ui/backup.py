"""Backup download and restore controls."""

from datetime import date
import streamlit as st
from core.backup import BackupError, create_backup, restore_backup
from core.i18n import t
from core.library import load_library
from core.playlist import load_playlists


def render_backup():
    st.markdown(t("#### Backup da conta"))
    include = st.checkbox(t("Incluir os arquivos de áudio e podcasts baixados"), key="backup_media",
                          help=t("Sem os áudios, o backup traz biblioteca, playlists, histórico, letras, capas e ajustes."))
    if st.button(t("Preparar backup"), key="backup_prepare"):
        st.session_state["backup_zip"] = create_backup(include)
        from core.activity import log_activity
        log_activity("backup", "Backup preparado" + (" com áudios" if include else ""))
    if st.session_state.get("backup_zip"):
        st.download_button(t("⬇ Baixar backup (.zip)"), st.session_state["backup_zip"],
                           file_name=f"media-play-backup-{date.today().isoformat()}.zip", mime="application/zip",
                           key="backup_download")
    st.markdown(t("#### Restaurar backup"))
    upload = st.file_uploader(t("Arquivo de backup (.zip)"), type=["zip"], key="backup_upload")
    modes = {"merge": t("Mesclar com os dados atuais"), "replace": t("Substituir os dados atuais")}
    mode = st.radio(t("Modo"), list(modes), format_func=modes.get, key="backup_mode")
    if mode == "replace":
        st.warning(t("Substituir apaga os dados atuais da conta antes de restaurar."))
    if st.button(t("Restaurar"), key="backup_restore", disabled=upload is None):
        try:
            manifest = restore_backup(upload.getvalue(), mode)
        except BackupError as error:
            st.error(t(str(error)))
            return
        st.session_state.library = load_library()
        st.session_state.playlists = load_playlists()
        counts = manifest.get("counts", {})
        from core.activity import log_activity
        log_activity("restore", f"Modo {mode}: {counts.get('tracks', 0)} faixas")
        st.success(t("Backup restaurado: {tracks} faixas, {playlists} playlists e {plays} reproduções no arquivo.",
                     tracks=counts.get("tracks", 0), playlists=counts.get("playlists", 0), plays=counts.get("plays", 0)))
