"""Achievements grid and weekly goals."""

from datetime import datetime
import streamlit as st
from core.achievements import GOAL_FIELDS, GOAL_LIMITS, achievements, load_goals, save_goals, week_progress
from core.i18n import N_, t
from core.library import load_library
from core.listening_history import LOCAL_ZONE
from core.playlist import load_playlists

GOAL_LABELS = {"plays": N_("Reproduções por semana"), "minutes": N_("Minutos por semana"), "new_artists": N_("Artistas novos por semana")}


def _date(value):
    if not value:
        return ""
    return datetime.fromisoformat(value).astimezone(LOCAL_ZONE).strftime("%d/%m/%Y")


def _achievement_grid(items):
    unlocked = sum(item["unlocked"] for item in items)
    st.markdown(t("#### Conquistas ({done} de {total})", done=unlocked, total=len(items)))
    columns = st.columns(3)
    for position, item in enumerate(items):
        with columns[position % 3].container(border=True):
            icon = "🏆" if item["unlocked"] else "🔒"
            st.markdown(f"{icon} **{t(item['title'], target=item['target'])}**")
            st.caption(t(item["description"]))
            if item["unlocked"]:
                when = _date(item["unlocked_at"])
                st.caption(t("Conquistada em {date}", date=when) if when else t("Conquistada"))
            else:
                st.progress(item["progress"] / item["target"], text=f"{item['progress']} / {item['target']}")


def _goals(events, library):
    goals = load_goals()
    weeks = week_progress(events, library)
    current = weeks[0]
    st.markdown(t("#### Metas da semana"))
    columns = st.columns(len(GOAL_FIELDS))
    for column, field in zip(columns, GOAL_FIELDS):
        target = goals[field]
        value = current[field]
        column.metric(t(GOAL_LABELS[field]), f"{value} / {target}" if target else str(value))
        if target:
            column.progress(min(1.0, value / target))
    with st.expander(t("Ajustar metas")):
        with st.form("goals_form"):
            values = {field: int(st.number_input(t(GOAL_LABELS[field]), 0, GOAL_LIMITS[field], goals[field], key=f"goal_{field}"))
                      for field in GOAL_FIELDS}
            if st.form_submit_button(t("Salvar metas")):
                save_goals(values)
                st.toast(t("Metas salvas."))
                st.rerun()
    st.markdown(t("##### Últimas 8 semanas"))
    st.dataframe([{t("Semana de"): row["week"], t("Reproduções"): row["plays"], t("Minutos"): row["minutes"],
                   t("Artistas novos"): row["new_artists"],
                   t("Meta cumprida"): "✅" if all(row[f] >= goals[f] for f in GOAL_FIELDS) else "—"}
                  for row in weeks], hide_index=True, width="stretch")


def render_achievements(events):
    library = load_library()
    _goals(events, library)
    _achievement_grid(achievements(events, library, load_playlists()))
