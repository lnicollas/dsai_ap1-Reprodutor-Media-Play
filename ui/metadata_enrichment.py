"""Optional MusicBrainz enrichment controls in the Library tab."""

import streamlit as st

from core import library as library_store
from core import metadata_enrichment as enrichment
from core import metadata_revisions as revisions
from core import musicbrainz
from core.i18n import N_, t
from core.tag_editor import LABELS

STATE_LABELS = {
    "prepared": N_("Preparada"),
    "applied": N_("Aplicada"),
    "failed": N_("Falhou"),
    "undone": N_("Desfeita"),
}


def _state_label(state):
    return t(STATE_LABELS.get(state, str(state)))


def _safe_key(value):
    return "".join(char if char.isalnum() else "_" for char in str(value)) or "x"


def _track_label(track):
    label = f"{track.get('artist') or ''} - {track.get('title') or ''}".strip(" -")
    return label or str(track.get("title") or track.get("id") or "")


def _error(error):
    st.error(t(str(error)))


def _render_results(track, track_id, result):
    recordings = [item for item in result.get("recordings", []) if item.get("id")]
    if not recordings:
        st.info(t("Nenhum candidato para esta faixa."))
        return
    recording_labels = {
        str(item["id"]): f"{item.get('title') or ''} — {item.get('artist') or ''} ({item.get('score', 0)})"
        for item in recordings
    }
    recording_id = st.selectbox(
        t("Gravação"), list(recording_labels),
        format_func=lambda key: recording_labels.get(key, key), key="metadata_recording",
    )
    chosen = next((item for item in recordings if str(item["id"]) == str(recording_id)), None)
    if chosen is None:
        return
    releases = [item for item in chosen.get("releases", []) if item.get("id")]
    if releases:
        release_labels = {
            str(item["id"]): f"{item.get('title') or ''} ({item.get('year') or '—'})"
            for item in releases
        }
        release_id = st.selectbox(
            t("Lançamento"), list(release_labels),
            format_func=lambda key: release_labels.get(key, key), key="metadata_release",
        )
    else:
        release_id = ""
    selection = enrichment.select_candidate(result, str(recording_id), str(release_id))
    use_cover = False
    if selection.get("has_cover"):
        use_cover = st.checkbox(t("Incluir capa do lançamento"), key=f"metadata_cover_{_safe_key(release_id)}")

    changes = enrichment.field_diff(track, selection, cover_available=use_cover)
    if not changes:
        st.info(t("Nenhuma alteração proposta para os campos permitidos."))
    selected_fields = []
    for change in changes:
        st.markdown(t("**{title}**", title=change["label"]))
        st.caption(t("Atual: {value}", value=change["current"] or "—"))
        st.caption(t("Proposto: {value}", value=change["proposed"]))
        if st.checkbox(t("Aplicar {label}", label=change["label"]), key=f"metadata_field_{change['field']}"):
            selected_fields.append(change["field"])
    summary = enrichment.identifier_summary(selection)
    if summary:
        st.caption(summary)
    if selection.get("url"):
        st.caption(t("Fonte: {source} — {url}", source=selection["source"], url=selection["url"]))

    if st.button(t("Aplicar campos confirmados"), key="metadata_apply", disabled=not selected_fields):
        try:
            values = enrichment.confirmed_values(changes, selected_fields)
            cover_bytes = None
            if "cover" in selected_fields and use_cover:
                cover_bytes = musicbrainz.cover_art(str((selection.get("release") or {}).get("id") or ""))
                if cover_bytes is None:
                    st.warning(t("A fonte não informou capa para este lançamento."))
            identifiers = selection.get("identifiers") or {} if values or cover_bytes else {}
            revision = revisions.prepare_revision(
                str(track_id), values, cover_bytes, identifiers,
                selection.get("source"), selection.get("url"),
            )
            revisions.apply_revision(revision["id"])
            st.session_state.library = library_store.load_library()
            st.session_state.pop("metadata_result", None)
            st.success(t("Metadados aplicados e revisão registrada."))
            st.rerun()
        except (ValueError, musicbrainz.MusicBrainzError) as error:
            _error(error)


def _render_revisions():
    with st.expander(t("Revisões de metadados")):
        st.caption(t("Remover uma revisão encerra o desfazer, mas não altera a biblioteca atual."))
        items = revisions.list_revisions()
        if not items:
            st.info(t("Nenhuma revisão registrada nesta conta."))
        for item in items:
            revision_id = str(item["id"])
            fields = ", ".join(t(LABELS[name]) for name in item.get("values", {}) if name in LABELS)
            st.markdown(t("**{title}**", title=item.get("source") or "MusicBrainz"))
            st.caption(t("Estado: {state}", state=_state_label(item.get("state"))))
            st.caption(t("Campos: {fields}", fields=fields or t("Nenhum item.")))
            if item.get("error"):
                st.warning(t(str(item["error"])))
            if item.get("state") == "applied":
                if st.button(t("Desfazer revisão"), key=f"metadata_undo_{_safe_key(revision_id)}"):
                    try:
                        revisions.undo_revision(revision_id)
                        st.session_state.library = library_store.load_library()
                        st.success(t("Revisão desfeita."))
                        st.rerun()
                    except ValueError as error:
                        _error(error)
            if st.button(t("Remover revisão"), key=f"metadata_delete_{_safe_key(revision_id)}"):
                revisions.delete_revision(revision_id)
                st.success(t("Revisão removida."))
                st.rerun()
        if any(item.get("state") == "prepared" for item in items):
            if st.button(t("Verificar revisões pendentes"), key="metadata_reconcile"):
                changed = revisions.reconcile_revisions()
                st.info(t("Revisões atualizadas: {count}", count=changed))
        if st.button(t("Limpar cache de consultas"), key="metadata_cache_clear"):
            count = enrichment.clear_cache()
            st.success(t("Cache removido: {count} entrada(s).", count=count))


def render_metadata_enrichment(library):
    """Search only after consent; apply only fields the user checks."""
    with st.expander(t("Enriquecer metadados (MusicBrainz)")):
        st.caption(t("Consulta opcional: enviamos título, artista e identificadores ao MusicBrainz. Nunca enviamos áudio, caminhos locais, senhas ou tokens."))
        tracks = list(library)
        if not tracks:
            st.info(t("Nenhuma música na biblioteca."))
        else:
            labels = {str(track.get("id")): _track_label(track) for track in tracks}
            track_id = st.selectbox(
                t("Faixa para enriquecer"), list(labels),
                format_func=lambda key: labels.get(key, key), key="metadata_track",
            )
            track = next((item for item in tracks if str(item.get("id")) == str(track_id)), None)
            if track is not None:
                consent_key = f"metadata_consent_{_safe_key(track_id)}"
                consent = st.checkbox(t("Autorizo consultar o MusicBrainz sobre esta faixa"), key=consent_key)
                if st.button(t("Buscar no MusicBrainz"), key="metadata_search", disabled=not consent):
                    try:
                        result = enrichment.search(track)
                        st.session_state["metadata_result"] = result
                        st.session_state["metadata_result_track"] = str(track_id)
                        st.session_state.pop("metadata_recording", None)
                        st.session_state.pop("metadata_release", None)
                        st.success(t("Busca concluída. Revise as propostas antes de aplicar."))
                    except (ValueError, musicbrainz.MusicBrainzError) as error:
                        st.session_state.pop("metadata_result", None)
                        _error(error)

                result = st.session_state.get("metadata_result")
                if result and st.session_state.get("metadata_result_track") != str(track_id):
                    result = None
                if isinstance(result, dict):
                    _render_results(track, track_id, result)
    _render_revisions()
