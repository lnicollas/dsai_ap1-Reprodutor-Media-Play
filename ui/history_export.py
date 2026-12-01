"""Export controls on the History page."""

import streamlit as st
from core.history_export import default_range, export, select_events
from core.i18n import N_, t

KINDS = {"csv": ("CSV", "csv", "text/csv"), "lastfm": (N_("Last.fm (CSV para importadores)"), "csv", "text/csv"),
         "listenbrainz": ("ListenBrainz (JSON)", "json", "application/json")}
PERIODS = {"today": N_("Hoje"), "week": N_("Últimos 7 dias"), "all": N_("Todo o histórico"), "range": N_("Intervalo de datas")}


def render_history_export(events, library):
    with st.expander(t("⬇ Exportar histórico")):
        st.caption(t("Nada é enviado a serviços externos. O Last.fm não importa arquivos oficialmente: o CSV segue o formato aceito por importadores de scrobbles."))
        period = st.selectbox(t("Período da exportação"), list(PERIODS), format_func=lambda key: t(PERIODS[key]), index=2, key="export_period")
        start = end = None
        if period == "range":
            first, last = default_range()
            start, end = st.date_input(t("De"), first, key="export_start"), st.date_input(t("Até"), last, key="export_end")
        try:
            chosen = select_events(events, period, start, end)
        except ValueError as error:
            st.error(t(str(error)))
            return
        st.caption(t("{count} reprodução(ões) no período.", count=len(chosen)))
        columns = st.columns(len(KINDS))
        for column, (kind, (label, extension, mime)) in zip(columns, KINDS.items()):
            column.download_button(t(label), export(chosen, kind, library), file_name=f"historico-{kind}.{extension}",
                                   mime=mime, key=f"export_{kind}", disabled=not chosen, width="stretch")
