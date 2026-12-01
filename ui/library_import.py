"""Import tab for iTunes/Music and Rhythmbox library exports."""

import streamlit as st
from core.i18n import t
from core.library import load_library
from core.library_import import LibraryImportError, apply_import, parse_itunes, parse_rhythmbox
from core.playlist import load_playlists


def render_library_import():
    st.info(t("Traz notas, favoritas, contagem de reproduções e playlists de outro player para as faixas que você já importou. Nenhum arquivo de áudio é lido ou copiado."))
    source = st.radio(t("Origem"), ["itunes", "rhythmbox"], horizontal=True, key="libimport_source",
                      format_func=lambda key: t("iTunes / Apple Música (Library.xml)") if key == "itunes" else t("Rhythmbox (rhythmdb.xml)"))
    main = st.file_uploader(t("Arquivo da biblioteca"), type=["xml"], key="libimport_file")
    extra = st.file_uploader(t("playlists.xml do Rhythmbox (opcional)"), type=["xml"], key="libimport_playlists") \
        if source == "rhythmbox" else None
    path_map = st.text_area(t("Mapeamento de caminhos (opcional)"), key="libimport_map",
                            placeholder="C:\\Users\\eu\\Music => /home/eu/Musica")
    if st.button(t("Importar dados da biblioteca"), key="libimport_button", disabled=main is None):
        try:
            if source == "itunes":
                tracks, playlists = parse_itunes(main.getvalue())
            else:
                tracks, playlists = parse_rhythmbox(main.getvalue(), extra.getvalue() if extra else None)
            summary = apply_import(tracks, playlists, path_map)
        except (LibraryImportError, ValueError) as error:
            st.error(t(str(error)))
            return
        st.session_state.library = load_library()
        st.session_state.playlists = load_playlists()
        st.success(t("{matched} de {tracks} faixa(s) encontradas; {playlists} playlist(s) criada(s).",
                     matched=summary["matched"], tracks=summary["tracks"], playlists=summary["playlists"]))
        if summary["missing"]:
            with st.expander(t("Faixas sem correspondência ({count})", count=len(summary["missing"]))):
                st.dataframe([{t("Título"): item["title"], t("Artista"): item["artist"], t("Local"): item["location"]}
                              for item in summary["missing"][:500]], hide_index=True, width="stretch")
