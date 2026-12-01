"""History browsing and statistics without changing the active queue implicitly."""

from datetime import datetime
import streamlit as st
from core.i18n import N_, t
from core.library import load_library
from core.listening_history import (
    LOCAL_ZONE, available_track, clear_history, filter_history,
    history_state, history_statistics,
)


def render_listening_history(player):
    st.subheader(t("Histórico e estatísticas"))
    st.caption(t("Uma reprodução conta após 5 segundos efetivos, ou metade de uma faixa mais curta. Pausas e saltos de posição não contam como tempo ouvido."))
    st.caption(t("Horários de São Paulo. Dados temporários neste deploy; abrir links externos não registra reprodução."))
    try:
        state = history_state()
    except ValueError as error:
        st.error(t(str(error)))
        return
    periods = {N_("Hoje"): "today", N_("Últimos 7 dias"): "week", N_("Todo o histórico"): "all"}
    period = st.selectbox(t("Período do histórico"), list(periods), index=2, format_func=t)
    events = filter_history(state["events"], periods[period])
    stats = history_statistics(events)
    first, second = st.columns(2)
    first.metric(t("Reproduções confirmadas"), stats["plays"])
    second.metric(t("Músicas diferentes"), stats["unique_tracks"])
    st.markdown(t("#### Mais ouvidas no período"))
    if stats["ranking"]:
        st.dataframe([
            {t("Música"): row["title"], t("Artista"): row["artist"], t("Reproduções"): row["plays"]}
            for row in stats["ranking"]
        ], hide_index=True, use_container_width=True)
    else:
        st.info(t("Nenhuma reprodução confirmada neste período."))
    library = load_library()
    from ui.history_export import render_history_export
    render_history_export(state["events"], library)
    st.markdown(t("#### Ouvidas recentemente"))
    pages = max(1, (len(events) + 19) // 20)
    page = st.selectbox(t("Página do histórico"), list(range(1, pages + 1)), format_func=t)
    for event in events[(page - 1) * 20:page * 20]:
        timestamp = datetime.fromisoformat(event["played_at"]).astimezone(LOCAL_ZONE)
        with st.container(border=True):
            st.text(f"{event.get('title', '')} — {event.get('artist', '')}")
            st.caption(timestamp.strftime("%d/%m/%Y %H:%M:%S"))
            track = available_track(event, library)
            if track is None:
                st.caption(t("Arquivo indisponível na biblioteca atual."))
            first, second = st.columns(2)
            with first:
                if st.button(t("Tocar novamente"), key=f"history_play_{event['attempt_id']}", disabled=track is None):
                    if player.play(track):
                        st.rerun()
                    else:
                        st.error(t("Não foi possível abrir o arquivo."))
            with second:
                if st.button(t("Adicionar ao final da fila"), key=f"history_enqueue_{event['attempt_id']}", disabled=track is None):
                    player.enqueue(track)
                    st.toast(t("Música adicionada ao final da fila."))
                    st.rerun()
    with st.expander(t("Limpar meu histórico")):
        st.caption(t("Remove todo o histórico desta conta, inclusive registros fora do período selecionado. Biblioteca, playlists e áudio atual são preservados."))
        confirm = st.checkbox(t("Confirmo a limpeza de todo o meu histórico"), key=f"history_clear_confirm_{state['generation']}")
        if st.button(t("Limpar histórico"), disabled=not confirm or not state["events"]):
            clear_history()
            from core.activity import log_activity
            log_activity("history", "Histórico limpo")
            st.toast(t("Histórico da conta limpo."))
            st.rerun()
