"""Activity log in Settings → Security."""

from datetime import datetime
import streamlit as st
from core.activity import KINDS, export_activity, filter_activity, load_activity
from core.i18n import t
from core.listening_history import LOCAL_ZONE

PAGE = 25


def render_activity():
    st.markdown(t("#### Registro de atividades"))
    events = load_activity()
    kinds = st.multiselect(t("Tipos"), list(KINDS), format_func=lambda key: t(KINDS[key]), key="activity_kinds")
    chosen = filter_activity(events, kinds)
    if not chosen:
        st.caption(t("Nenhuma atividade registrada."))
        return
    pages = max(1, (len(chosen) + PAGE - 1) // PAGE)
    page = st.number_input(t("Página"), 1, pages, 1, key="activity_page") if pages > 1 else 1
    rows = [{t("Quando"): datetime.fromisoformat(event["at"]).astimezone(LOCAL_ZONE).strftime("%d/%m/%Y %H:%M"),
             t("Tipo"): t(KINDS.get(event.get("kind"), event.get("kind", ""))), t("Resumo"): event.get("summary", "")}
            for event in chosen[(page - 1) * PAGE:page * PAGE]]
    st.dataframe(rows, hide_index=True, width="stretch")
    st.download_button(t("⬇ Exportar atividades (CSV)"), export_activity(chosen), file_name="atividades.csv",
                       mime="text/csv", key="activity_export")
