"""Equalizer, normalization, fade and per-track gain controls."""

import streamlit as st
from core.audio_settings import (
    BAND_LABELS, PRESETS, load_audio_settings, preset_name, save_audio_settings,
    set_track_gain, track_gain,
)
from core.i18n import t
from core.library import load_library


def _apply_preset():
    values = PRESETS.get(st.session_state.get("eq_preset"))
    if values:
        for label, value in zip(BAND_LABELS, values):
            st.session_state[f"eq_{label}"] = float(value)


def render_audio_settings(track):
    settings = load_audio_settings()
    with st.expander(t("🎚️ Equalizador e volume")):
        presets = list(PRESETS) + ["Personalizado"]
        current = preset_name(settings["eq"])
        st.selectbox(t("Predefinição"), presets, index=presets.index(current), key="eq_preset", on_change=_apply_preset, format_func=t)
        with st.form("audio_settings_form"):
            columns = st.columns(len(BAND_LABELS))
            eq = []
            for column, label, value in zip(columns, BAND_LABELS, settings["eq"]):
                st.session_state.setdefault(f"eq_{label}", value)
                with column:
                    eq.append(st.slider(label, -12.0, 12.0, step=0.5, key=f"eq_{label}"))
            normalize = st.checkbox(t("Normalizar volume entre faixas"), value=settings["normalize"],
                                    help=t("Usa ReplayGain da tag ou mede o volume da faixa no navegador."))
            fade = st.slider(t("Transição suave entre faixas (s)"), 0.0, 12.0, settings["fade_seconds"], 0.5)
            visuals = {"off": t("Desligado"), "spectrum": t("Espectro"), "oscilloscope": t("Osciloscópio"), "both": t("Ambos")}
            visualizer = st.selectbox(t("Visualizador"), list(visuals), index=list(visuals).index(settings["visualizer"]),
                                      format_func=visuals.get, key="visualizer_mode")
            if st.form_submit_button(t("Aplicar ajustes de áudio")):
                save_audio_settings({"eq": eq, "normalize": normalize, "fade_seconds": fade, "visualizer": visualizer})
                st.toast(t("Ajustes de áudio aplicados."))
                st.rerun()
        st.caption(t("A transição abaixa o volume no fim da faixa e sobe no início da próxima, sem sobrepor as duas."))
        if track:
            gain = st.slider(t("Ganho desta faixa: {title} (dB)", title=track.get('title', '')), -12.0, 12.0,
                             track_gain(track), 0.5, key=f"track_gain_{track['id']}")
            if st.button(t("Salvar ganho da faixa"), key=f"save_gain_{track['id']}"):
                set_track_gain(track["id"], gain)
                st.session_state.library = load_library()
                st.toast(t("Ganho da faixa salvo."))
                st.rerun()
