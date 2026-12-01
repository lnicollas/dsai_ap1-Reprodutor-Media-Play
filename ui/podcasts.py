"""Podcasts page: subscribe, refresh, download, resume and mark as listened."""

from datetime import datetime
import streamlit as st
from core.i18n import N_, t
from core.listening_history import LOCAL_ZONE
from core.playback_queue import format_duration
from core import podcasts

FILTERS = {N_("Novos"): "new", N_("Em andamento"): "in_progress", N_("Ouvidos"): "listened", N_("Todos"): "all"}
PAGE = 20


def _run(action, success=None):
    """Executar uma ação do núcleo mostrando erros traduzidos; True quando deu certo."""
    try:
        action()
    except podcasts.FeedError as error:
        st.error(t(str(error)))
        return False
    if success:
        st.toast(success)
    return True


def _subscribe_form():
    with st.form("podcast_subscribe", clear_on_submit=True):
        url = st.text_input(t("URL do feed RSS (https://...)"), key="podcast_url")
        if st.form_submit_button(t("Assinar podcast")):
            with st.spinner(t("Buscando o feed...")):
                if _run(lambda: podcasts.subscribe(url), t("Podcast assinado.")):
                    from core.activity import log_activity
                    log_activity("podcast", "Assinatura adicionada")
                    st.rerun()


def _published(value):
    if not value:
        return t("sem data")
    return datetime.fromisoformat(value).astimezone(LOCAL_ZONE).strftime("%d/%m/%Y")


def _episode_row(player, feed, episode):
    identity = episode["id"]
    with st.container(border=True):
        st.markdown(f"**{episode['title']}**")
        duration = episode.get("duration", 0)
        parts = [_published(episode.get("published")), format_duration(duration) if duration else t("duração desconhecida")]
        state = podcasts.status(episode)
        parts.append({"new": t("Novo"), "in_progress": t("Em andamento"), "listened": t("Ouvido")}[state])
        st.caption(" · ".join(parts))
        if state == "in_progress" and duration:
            st.progress(min(1.0, episode["position"] / duration), text=t("Parou em {time}", time=format_duration(episode["position"])))
        if episode.get("description"):
            with st.expander(t("Descrição")):
                st.text(episode["description"])
        columns = st.columns(4)
        if not episode.get("file"):
            if columns[0].button(t("⬇ Baixar"), key=f"pod_download_{identity}"):
                with st.spinner(t("Baixando episódio...")):
                    if _run(lambda: podcasts.download(identity), t("Episódio baixado.")):
                        st.rerun()
        else:
            resume = episode["position"] if state == "in_progress" else 0.0
            label = t("▶ Retomar") if resume else t("▶ Tocar")
            if columns[0].button(label, key=f"pod_play_{identity}"):
                if player.play(podcasts.episode_track(feed, episode), start_pos=resume):
                    st.rerun()
                st.error(t("Não foi possível abrir o arquivo."))
            if columns[1].button(t("Adicionar à fila"), key=f"pod_enqueue_{identity}"):
                player.enqueue(podcasts.episode_track(feed, episode))
                st.toast(t("Episódio adicionado à fila."))
                st.rerun()
            if columns[3].button(t("Apagar download"), key=f"pod_delete_{identity}"):
                podcasts.delete_download(identity)
                st.rerun()
        listened = episode.get("listened", False)
        if columns[2].button(t("Marcar como não ouvido") if listened else t("Marcar como ouvido"), key=f"pod_mark_{identity}"):
            podcasts.set_listened(identity, not listened)
            st.rerun()


def _feed_header(feed):
    st.markdown(f"### {feed['title']}")
    if feed.get("author"):
        st.caption(feed["author"])
    if feed.get("description"):
        st.caption(feed["description"][:400])
    first, second = st.columns(2)
    if first.button(t("🔄 Atualizar episódios"), key=f"pod_refresh_{feed['id']}"):
        with st.spinner(t("Buscando o feed...")):
            if _run(lambda: podcasts.refresh(feed["id"]), t("Episódios atualizados.")):
                st.rerun()
    with second.popover(t("Cancelar assinatura")):
        st.caption(t("Remove o podcast e apaga os episódios baixados."))
        if st.button(t("Confirmar cancelamento"), key=f"pod_unsubscribe_{feed['id']}"):
            podcasts.unsubscribe(feed["id"])
            st.rerun()


def render_podcasts(player):
    st.subheader(t("🎙️ Podcasts"))
    st.caption(t("Assine pelo feed RSS. Episódios baixados tocam no player e retomam de onde você parou."))
    _subscribe_form()
    feeds = podcasts.load_podcasts()
    if not feeds:
        st.info(t("Nenhuma assinatura ainda. Cole a URL do feed de um podcast acima."))
        return
    lookup = {feed["id"]: feed for feed in feeds}
    identity = st.selectbox(t("Podcast"), list(lookup), format_func=lambda key: lookup[key]["title"], key="podcast_selected")
    feed = lookup[identity]
    _feed_header(feed)
    labels = list(FILTERS)
    choice = st.radio(t("Mostrar"), labels, horizontal=True, format_func=t, key="podcast_filter")
    wanted = FILTERS[choice]
    episodes = [episode for episode in feed["episodes"] if wanted == "all" or podcasts.status(episode) == wanted]
    if not episodes:
        st.info(t("Nenhum episódio neste filtro."))
        return
    pages = max(1, (len(episodes) + PAGE - 1) // PAGE)
    page = st.number_input(t("Página"), 1, pages, 1, key=f"podcast_page_{identity}") if pages > 1 else 1
    st.caption(t("{count} episódio(s)", count=len(episodes)))
    for episode in episodes[(page - 1) * PAGE:page * PAGE]:
        _episode_row(player, feed, episode)
