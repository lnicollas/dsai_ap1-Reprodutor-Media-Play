"""Cross-origin matching review controls rendered inside the Library tab."""

import streamlit as st

from core import match_store
from core.i18n import N_, t
from core.sources import is_local_track
from core.track_matching import rank_matches

STATE_KEYS = {
    "strong": N_("Correspondência forte"),
    "review": N_("Correspondência revisão necessária"),
    "ambiguous": N_("Correspondência ambígua"),
    "missing": N_("Nenhuma correspondência"),
}


def _state_label(state):
    return t(STATE_KEYS.get(state, STATE_KEYS["missing"]))


def _safe_key(value):
    return "".join(char if char.isalnum() else "_" for char in str(value)) or "x"


def render_track_matching(library):
    """Review explainable candidates for local tracks against the account library."""
    local_tracks = [track for track in library if is_local_track(track)]
    with st.expander(t("Correspondências entre plataformas")):
        if not local_tracks:
            return
        labels = {}
        for track in local_tracks:
            label = f"{track.get('artist') or ''} - {track.get('title') or ''}".strip(" -") or str(track.get("title") or "")
            labels[str(track.get("id"))] = label
        selected_id = st.selectbox(t("Música local"), list(labels), format_func=lambda value: labels.get(str(value), str(value)), key="track_match_track")
        track = next((item for item in local_tracks if str(item.get("id")) == str(selected_id)), None)
        if track is None:
            return
        decision = match_store.get_decision(match_store.source_key(track))
        stale = bool(decision and decision.get("fingerprint") and decision.get("fingerprint") != match_store.fingerprint(track))
        if decision and stale:
            match_store.clear_decision(match_store.source_key(track))

        matches = rank_matches(track, library)
        st.markdown(t("**{title}**", title=track.get("title") or ""))
        st.caption(t("Artista: {artist}", artist=track.get("artist") or ""))
        for result in matches["results"]:
            candidate = result.get("track") or {}
            candidate_id = str(candidate.get("id") or "")
            with st.container():
                st.markdown(f"**{candidate.get('title') or ''}** — {candidate.get('artist') or ''}")
                st.caption(t("Confiança: {score}", score=result.get("score", 0)))
                if result.get("conflict"):
                    st.warning(result["conflict"])
                if result.get("version"):
                    st.caption(t("Versão: {version}", version=result["version"]))
                if result.get("duration_conflict"):
                    st.caption(t("Duração diferente: {delta}", delta=result.get("duration_delta", 0)))
                state_label = _state_label(result.get("state"))
                st.caption(state_label)
                action_key = f"track_match_action_{_safe_key(match_store.source_key(track))}_{_safe_key(candidate_id)}"
                c_confirm, c_reject, c_clear = st.columns([1, 1, 1])
                with c_confirm:
                    if st.button(t("Confirmar"), key=f"{action_key}_confirm"):
                        match_store.record_decision(match_store.source_key(track), candidate_id, "confirmed", source_track=track, candidate=candidate)
                        st.toast(t("Correspondência confirmada"))
                with c_reject:
                    if st.button(t("Rejeitar"), key=f"{action_key}_reject"):
                        match_store.record_decision(match_store.source_key(track), candidate_id, "rejected", source_track=track, candidate=candidate)
                        st.toast(t("Correspondência rejeitada"))
                with c_clear:
                    if st.button(t("Limpar"), key=f"{action_key}_clear"):
                        match_store.clear_decision(match_store.source_key(track))
                        st.toast(t("Decisão limpa"))
        if not matches["results"]:
            st.info(t("Nenhuma correspondência"))
