"""Star rating widget for a library row."""

import streamlit as st
from core.i18n import t
from core.library import load_library
from core.ratings import set_rating, track_rating


def _save(track_id, key):
    choice = st.session_state.get(key)
    set_rating(track_id, 0 if choice is None else choice + 1)
    st.session_state.library = load_library()


def render_rating(track):
    key = f"rating_{track['id']}"
    if key not in st.session_state:
        value = track_rating(track)
        st.session_state[key] = value - 1 if value else None
    st.feedback("stars", key=key, on_change=_save, args=(track["id"], key))
    if track_rating(track):
        st.caption(t("Nota: {stars}/5", stars=track_rating(track)))
