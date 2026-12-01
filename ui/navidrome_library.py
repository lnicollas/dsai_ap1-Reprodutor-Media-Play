"""Navidrome catalog browsing, explicit import and manual sync in the UI."""

import streamlit as st

from core import library as library_store
from core import navidrome_config as config
from core import playlist as playlist_store
from core import navidrome_library as remote
from core import subsonic_catalog as catalog
from core.i18n import t
from core.subsonic_client import SubsonicClient, SubsonicError

SECTIONS = (("artists", "Artistas"), ("albums", "Álbuns"), ("tracks", "Faixas"))
PAGE_SIZE = 20


def _error(error):
    st.error(t(str(error)))


def _client(connection):
    if connection is None:
        st.warning(t("Nenhuma conexão salva nesta conta."))
        return None
    return SubsonicClient(connection.server, connection.username, connection.password())


def _page(client, section, offset, query=""):
    if section == "artists":
        return catalog.artists(client, offset, PAGE_SIZE)
    if section == "albums":
        return catalog.albums(client, offset, PAGE_SIZE)
    if section == "playlists":
        return catalog.playlists(client, offset, PAGE_SIZE)
    if not query:
        return None
    return catalog.search(client, query, offset, PAGE_SIZE)


def _pager(key, page):
    offset = st.session_state.get(key, 0)
    previous, following = st.columns(2)
    if previous.button(t("Anterior"), key=f"{key}_prev", disabled=offset == 0):
        st.session_state[key] = max(0, offset - PAGE_SIZE)
        st.rerun()
    if following.button(t("Próxima"), key=f"{key}_next", disabled=page.next_offset is None):
        st.session_state[key] = offset + PAGE_SIZE
        st.rerun()
    st.caption(t("Página {page}", page=offset // PAGE_SIZE + 1))


def _refresh():
    st.session_state.library = library_store.load_library()


def render_navidrome_library():
    with st.expander(t("🔌 Catálogo Navidrome")):
        try:
            connection = config.load_connection()
            client = _client(connection)
            if client is None:
                return
            labels = [t(label) for _, label in SECTIONS]
            choice = st.selectbox(t("Seção"), labels, key="navidrome_section_label")
            section = SECTIONS[labels.index(choice)][0]
            offset_key = f"navidrome_offset_{section}"
            st.session_state.setdefault(offset_key, 0)
            query = st.text_input(t("Buscar faixas no catálogo"), "") if section == "tracks" else ""
            page = _page(client, section, st.session_state[offset_key], query.strip())
            if page is None:
                st.caption(t("Informe um termo para buscar faixas."))
                return
            _pager(offset_key, page)
            if not page.items:
                st.caption(t("Nenhum item nesta página."))
                return
            selected = st.multiselect(
                t("Selecionar itens"), range(len(page.items)),
                format_func=lambda index: f"{page.items[index].get('title', page.items[index].get('name', ''))} — "
                                          f"{page.items[index].get('artist', '')}",
                key=f"navidrome_select_{section}",
            )
            if st.button(t("Importar selecionadas"), key="navidrome_import"):
                result = remote.import_tracks([page.items[index] for index in selected], connection)
                _refresh()
                st.success(t("Importação: {count} nova(s), {reused} já existente(s).",
                             count=len(result["imported"]), reused=len(result["reused"])))
            if section != "tracks":
                return
            preview = remote.preview_sync(list(page.items), connection)
            st.caption(t("Prévia: {count} alteração(ões).", count=preview.total()))
            approvals = {
                name: st.checkbox(t(label), key=f"navidrome_apply_{name}")
                for name, label in (("added", "Aplicar adições"), ("changed", "Aplicar alterações"),
                                    ("removed", "Aplicar remoções"), ("conflict", "Aplicar conflitos"))
            }
            if st.button(t("Aplicar sincronização"), key="navidrome_sync"):
                approved = {name: [entry.get("remote_id") if name == "added" else entry["id"]
                                   for entry in getattr(preview, name)] if checked else []
                            for name, checked in approvals.items()}
                remote.apply_sync(preview, {**approved, "records": list(page.items)}, connection)
                _refresh()
                st.success(t("Sincronização aplicada."))
        except (SubsonicError, config.ConfigError, remote.LibraryError, catalog.CatalogError, ValueError) as error:
            _error(error)


def render_navidrome_playlists():
    with st.expander(t("🔌 Playlists Navidrome")):
        try:
            connection = config.load_connection()
            client = _client(connection)
            if client is None:
                return
            offset_key = "navidrome_offset_playlists"
            st.session_state.setdefault(offset_key, 0)
            page = catalog.playlists(client, st.session_state[offset_key], PAGE_SIZE)
            _pager(offset_key, page)
            if not page.items:
                st.caption(t("Nenhuma playlist remota nesta página."))
                return
            index = st.selectbox(t("Playlist remota"), range(len(page.items)),
                                 format_func=lambda value: page.items[value]["name"],
                                 key="navidrome_playlist_index")
            if st.button(t("Importar playlist"), key="navidrome_import_playlist"):
                selected = page.items[index]
                tracks = catalog.playlist_tracks(client, selected["remote_id"]).items
                result = remote.import_playlist(selected, list(tracks), connection)
                st.session_state.playlists = playlist_store.load_playlists()
                st.success(t("Playlist importada: {pending} posição(ões) pendente(s).", pending=len(result.pending)))
        except (SubsonicError, config.ConfigError, remote.LibraryError, catalog.CatalogError, ValueError) as error:
            _error(error)
