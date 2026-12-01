"""Track editor popover and batch tag editing for the library page."""

import streamlit as st
from core.i18n import t
from core.library import load_library, save_custom_cover, update_track_metadata
from core.sources import is_local_track
from core.tag_editor import BATCH_FIELDS, LABELS, batch_edit, edit_track, reload_tags

LOCAL_FIELDS = ("title", "artist", "album", "album_artist", "genre", "year", "track_number")
EXTERNAL_FIELDS = ("title", "artist", "album", "genre", "year")


def _done(message):
    st.session_state.library = load_library()
    st.toast(message)
    st.rerun()


def render_track_editor(track):
    identity = track["id"]
    st.markdown(t("**Editar metadados: {title}**", title=track['title']))
    local = is_local_track(track)
    cover = st.file_uploader("🖼️ Capa (gravada no arquivo):" if local else "🖼️ Alterar Capa:",
                             type=["png", "jpg", "jpeg", "webp"], key=f"edit_cover_{identity}")
    fields = LOCAL_FIELDS if local else EXTERNAL_FIELDS
    values = {field: st.text_input(t(LABELS[field]), value=str(track.get(field, "")), key=f"edit_{field}_{identity}")
              for field in fields}
    if st.button(t("Salvar Alterações"), key=f"save_edit_{identity}"):
        try:
            if local:
                edit_track(identity, values, cover.getvalue() if cover else None)
            elif not values["title"].strip():
                raise ValueError("Informe o título da música.")
            else:
                if cover:
                    save_custom_cover(identity, cover)
                update_track_metadata(identity, values)
        except ValueError as error:
            st.error(t(str(error)))
        else:
            _done(t("Tags gravadas no arquivo e na biblioteca. 🎨") if local else t("Metadados atualizados."))
    if local and st.button(t("🔄 Reler tags do arquivo"), key=f"reload_tags_{identity}"):
        try:
            reload_tags(identity)
        except ValueError as error:
            st.error(t(str(error)))
        else:
            _done(t("Biblioteca atualizada com as tags do arquivo."))


def render_batch_editor(tracks):
    local = [track for track in tracks if is_local_track(track)]
    if not local:
        return
    with st.expander(t("🏷️ Editar tags em lote")):
        labels = {track["id"]: f"{track['title']} — {track.get('artist', '')}" for track in local}
        chosen = st.multiselect(t("Faixas"), list(labels), format_func=labels.get, key="batch_tracks")
        st.caption(t("Campos vazios não são alterados."))
        values = {field: st.text_input(t(LABELS[field]), key=f"batch_{field}") for field in BATCH_FIELDS}
        rating = st.selectbox(t("Nota"), [None, 0, 1, 2, 3, 4, 5], key="batch_rating",
                              format_func=lambda value: t("Não alterar") if value is None else ("★" * value or t("Sem nota")))
        if st.button(t("Gravar nas faixas selecionadas"), disabled=not chosen, key="batch_save"):
            try:
                if rating is not None:
                    from core.ratings import set_ratings
                    set_ratings(chosen, rating)
                if not any(value.strip() for value in values.values()):
                    st.session_state.library = load_library()
                    st.toast(t("Nota aplicada às faixas selecionadas."))
                    st.rerun()
                results = batch_edit(chosen, values)
            except ValueError as error:
                st.error(t(str(error)))
                return
            st.session_state.library = load_library()
            st.session_state.batch_results = results
            st.rerun()
        results = st.session_state.pop("batch_results", None)
        if results:
            ok = sum(result["ok"] for result in results)
            st.success(t("{ok} de {total} faixa(s) atualizada(s).", ok=ok, total=len(results)))
            for result in results:
                if not result["ok"]:
                    st.error(f"{labels.get(result['track_id'], result['track_id'])}: {t(result['message'])}")
