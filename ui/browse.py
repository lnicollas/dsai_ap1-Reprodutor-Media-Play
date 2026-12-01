"""Library browsing by artist, album or genre with a cover grid."""

import streamlit as st
from core.i18n import t
from core.library_browse import find_group, groups, paginate, sub_groups
from core.playback_queue import format_duration
from core.player import playable_tracks, start_collection
from core.library import resolve_coverpath

COLUMNS = 4
STATE = "browse_open"


def _cover(group):
    source = resolve_coverpath(group.get("cover", ""))
    if source:
        st.image(source, width="stretch")
    else:
        st.markdown("<div style='aspect-ratio:1;background:#214767;border-radius:8px'></div>", unsafe_allow_html=True)


def _caption(group):
    parts = [t("{count} faixa(s)", count=group["count"]), format_duration(group["duration"])]
    if group.get("artist"):
        parts.insert(0, group["artist"])
    if group.get("year"):
        parts.append(group["year"])
    return " · ".join(parts)


def _grid(items, prefix):
    for start in range(0, len(items), COLUMNS):
        for column, group in zip(st.columns(COLUMNS), items[start:start + COLUMNS]):
            with column:
                _cover(group)
                if st.button(t(group["name"]), key=f"{prefix}_{group['kind']}_{group['key']}", width="stretch"):
                    st.session_state[STATE] = (group["kind"], group["key"])
                    st.rerun()
                st.caption(_caption(group))


def _play(player, tracks, append=False):
    playable = playable_tracks(tracks, getattr(player, "browser", False))
    if not playable:
        st.warning(t("Não há faixas reproduzíveis neste grupo."))
        return
    if append:
        for track in playable:
            player.enqueue(track)
        st.toast(t("{count} faixa(s) adicionada(s) à fila.", count=len(playable)))
    else:
        start_collection(player, playable)
    st.rerun()


def _detail(player, library, kind, key):
    group = find_group(library, kind, key)
    if group is None:
        st.session_state.pop(STATE, None)
        st.rerun()
    if st.button(t("← Voltar"), key="browse_back"):
        st.session_state.pop(STATE, None)
        st.rerun()
    left, right = st.columns([1, 3])
    with left:
        _cover(group)
    with right:
        st.markdown(f"### {t(group['name'])}")
        st.caption(_caption(group))
        first, second = st.columns(2)
        if first.button(t("▶ Tocar tudo"), key="browse_play_all"):
            _play(player, group["tracks"])
        if second.button(t("Adicionar tudo à fila"), key="browse_enqueue_all"):
            _play(player, group["tracks"], append=True)
    children = sub_groups(group)
    if children:
        st.markdown("#### " + (t("Álbuns") if kind == "artist" else t("Artistas")))
        _grid(children, "browse_child")
    st.markdown("#### " + t("Faixas"))
    for number, track in enumerate(group["tracks"], 1):
        first, second, third = st.columns([6, 1, 1])
        first.text(f"{number}. {track.get('title', '')} — {track.get('artist', '')}")
        second.caption(track.get("duration_str", ""))
        if playable_tracks([track], getattr(player, "browser", False)) and third.button(
            "▶", key=f"browse_track_{track['id']}", help=t("Tocar a partir desta faixa")
        ):
            start_collection(player, group["tracks"], track["id"])
            st.rerun()


def render_browse(player, library, kind):
    opened = st.session_state.get(STATE)
    if opened:
        _detail(player, library, *opened)
        return
    sorts = {"name": t("Nome"), "count": t("Quantidade de faixas")}
    first, second = st.columns([2, 1])
    sort = first.radio(t("Ordenar grupos por"), list(sorts), format_func=sorts.get, horizontal=True, key=f"browse_sort_{kind}")
    items = groups(library, kind, sort)
    if not items:
        st.info(t("Nenhuma música na biblioteca."))
        return
    page_items, pages = paginate(items, st.session_state.get(f"browse_page_{kind}", 1))
    if pages > 1:
        second.number_input(t("Página"), 1, pages, key=f"browse_page_{kind}")
    st.caption(t("{count} grupo(s)", count=len(items)))
    _grid(page_items, "browse")
