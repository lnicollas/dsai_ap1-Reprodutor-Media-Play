"""Streamlit rule editor and live results for smart playlists."""

import streamlit as st
from core.i18n import N_, t
from core.library import load_library
from core.playlist import (
    create_smart_playlist, update_smart_playlist, delete_playlist,
    load_playlists, resolve_playlist_tracks, account_events,
)
from core.smart_playlists import evaluate
from core.sources import is_local_track, track_platform, PLATFORMS, SOURCE_LABELS
from core.player import playable_tracks, start_collection
from ui.components import render_external_link

FIELDS = {
    N_("Título"): "title", N_("Artista"): "artist", N_("Álbum"): "album",
    N_("Gênero"): "genre", N_("Formato"): "format", N_("Duração"): "duration",
    N_("Favorita"): "favorite", N_("Metadados incompletos"): "missing_metadata",
    N_("Origem"): "source_type", N_("Plataforma"): "platform",
    N_("Nota (estrelas)"): "rating", N_("Reproduções"): "plays", N_("Última reprodução"): "last_played_days", N_("Nunca tocada"): "never_played",
}
MAX_SUBGROUPS = 5
SORTS = {N_("Título"): "title", N_("Artista"): "artist", N_("Álbum"): "album", N_("Duração"): "duration", N_("Formato"): "format"}


def selected_label(mapping, value):
    return next((label for label, code in mapping.items() if code == value), next(iter(mapping)))


def rule_editor(prefix, index, initial):
    st.markdown(t("**Regra {number}**", number=index + 1))
    base = f"{prefix}_rule_{index}"
    options = list(FIELDS)
    label = st.selectbox(
        t("Campo"), options,
        index=options.index(selected_label(FIELDS, initial.get("field", "favorite"))),
        key=f"{base}_field", format_func=t,
    )
    field = FIELDS[label]
    key = f"{base}_{field}"
    original = initial if initial.get("field") == field else {}
    if field == "rating":
        operators = {N_("No mínimo"): "gte", N_("No máximo"): "lte"}
        value = int(st.number_input(t("Estrelas (0 a 5)"), min_value=0, max_value=5,
                                    value=int(original.get("value", 4)), step=1, key=f"{key}_value"))
    elif field == "plays":
        operators = {N_("No mínimo"): "gte", N_("No máximo"): "lte"}
        value = int(st.number_input(t("Número de reproduções"), min_value=0, max_value=100000,
                                    value=int(original.get("value", 5)), step=1, key=f"{key}_value"))
    elif field == "last_played_days":
        operators = {N_("Tocada nos últimos"): "within", N_("Sem tocar há pelo menos"): "older"}
        value = int(st.number_input(t("Dias"), min_value=1, max_value=3650, value=int(original.get("value", 30)),
                                    step=1, key=f"{key}_value"))
    elif field in ("favorite", "missing_metadata", "never_played"):
        value = st.selectbox(t("Valor"), ["Sim", "Não"], index=0 if original.get("value", True) else 1, key=f"{key}_value", format_func=t)
        return {"field": field, "operator": "equals", "value": value == "Sim"}
    elif field == "duration":
        operators = {N_("No mínimo"): "gte", N_("No máximo"): "lte"}
        default = float(original.get("value", 300))
        value = st.number_input(t("Duração em segundos"), min_value=0.0, value=default, step=1.0, key=f"{key}_value")
    elif field in ("source_type", "platform"):
        operators = {N_("É igual a"): "equals", N_("É diferente de"): "not_equals"}
        mapping = SOURCE_LABELS if field == "source_type" else {value: value for value in PLATFORMS}
        labels = list(mapping)
        default = selected_label(mapping, original.get("value"))
        label = st.selectbox(t("Origem da regra") if field == "source_type" else t("Plataforma da regra"),
                             labels, index=labels.index(default), key=f"{key}_value", format_func=t)
        value = mapping[label]
    elif field == "format":
        operators = {N_("É igual a"): "equals", N_("É diferente de"): "not_equals"}
        formats = ["mp3", "wav", "flac"]
        value = st.selectbox(t("Formato da regra"), formats, index=formats.index(original.get("value", "mp3")), key=f"{key}_value", format_func=t)
    else:
        operators = {N_("Contém"): "contains", N_("É igual a"): "equals", N_("Não contém"): "not_contains"}
        value = st.text_input(t("Texto da regra"), value=original.get("value", ""), max_chars=200, key=f"{key}_value")
    labels = list(operators)
    operator = st.selectbox(
        t("Comparação"), labels,
        index=labels.index(selected_label(operators, original.get("operator"))),
        key=f"{key}_operator", format_func=t,
    )
    return {"field": field, "operator": operators[operator], "value": value}


DEFAULT_RULE = {"field": "favorite", "operator": "equals", "value": True}
MATCHES = [N_("Todas (E)"), N_("Qualquer uma (OU)")]


def _split(initial):
    """Top-level rules, top-level match and subgroups of a v1 or v2 definition."""
    if initial.get("version") == 2:
        items = initial["group"]["items"]
        return ([item for item in items if "items" not in item] or [DEFAULT_RULE], initial["group"]["match"],
                [item for item in items if "items" in item])
    return initial["rules"], initial.get("match", "all"), []


def rules_editor(prefix, rules, label=N_("Quantidade de regras")):
    count = st.number_input(t(label), min_value=1, max_value=20, value=len(rules), step=1, key=f"{prefix}_count")
    return [rule_editor(prefix, index, rules[index] if index < len(rules) else DEFAULT_RULE) for index in range(int(count))]


def subgroup_editor(prefix, index, initial):
    with st.container(border=True):
        st.markdown(t("**Subgrupo {number}**", number=index + 1))
        base = f"{prefix}_group_{index}"
        match = st.selectbox(t("Combinar regras do subgrupo"), MATCHES, index=1 if initial.get("match") == "any" else 0, key=f"{base}_match", format_func=t)
        rules = [item for item in initial.get("items", []) if "items" not in item] or [DEFAULT_RULE]
        items = rules_editor(base, rules, N_("Regras do subgrupo"))
        return {"match": "all" if match.startswith("Todas") else "any", "items": items}


def definition_editor(prefix, initial=None):
    initial = initial or {"rules": [DEFAULT_RULE]}
    rules, top_match, groups = _split(initial)
    result = rules_editor(prefix, rules)
    st.caption(t("Textos ignoram maiúsculas e acentos. Duração é medida em segundos."))
    group_count = st.number_input(t("Subgrupos (grupos de regras com E/OU próprios)"), min_value=0, max_value=MAX_SUBGROUPS,
                                  value=len(groups), step=1, key=f"{prefix}_groups")
    subgroups = [subgroup_editor(prefix, index, groups[index] if index < len(groups) else {"match": "any"})
                 for index in range(int(group_count))]
    match = st.selectbox(t("Combinar regras"), MATCHES, index=1 if top_match == "any" else 0, key=f"{prefix}_match", format_func=t)
    labels = list(SORTS)
    sort = st.selectbox(t("Ordenar resultados por"), labels, index=labels.index(selected_label(SORTS, initial.get("sort", "title"))), key=f"{prefix}_sort", format_func=t)
    descending = st.checkbox(t("Resultados em ordem decrescente"), value=initial.get("descending", False), key=f"{prefix}_descending")
    limit = st.number_input(t("Máximo de faixas (0 = sem limite)"), min_value=0, max_value=10000, value=initial.get("limit", 0), step=1, key=f"{prefix}_limit")
    options = {"sort": SORTS[sort], "descending": descending, "limit": int(limit)}
    combine = "all" if match.startswith("Todas") else "any"
    if subgroups:
        return dict({"version": 2, "group": {"match": combine, "items": result + subgroups}}, **options)
    return dict({"rules": result, "match": combine}, **options)


def show_tracks(tracks):
    st.caption(t("{count} faixa(s) correspondem às regras.", count=len(tracks)))
    if not tracks:
        st.info(t("Nenhuma faixa corresponde. Importe músicas ou ajuste as regras."))
        return
    st.dataframe(
        [{t("Título"): track.get("title", ""), t("Artista"): track.get("artist", ""), t("Álbum"): track.get("album", ""),
          t("Duração"): track.get("duration_str", ""), t("Plataforma"): t(track_platform(track))} for track in tracks],
        hide_index=True, use_container_width=True,
    )
    links = [track for track in tracks if not is_local_track(track)]
    if links:
        with st.expander(t("Abrir links da seleção")):
            for track in links:
                st.text(f"{track.get('title', '')} · {track_platform(track)}")
                render_external_link(track)


def render_smart_playlists(player):
    st.subheader(t("Playlists inteligentes"))
    feedback = st.session_state.pop("smart_playback_feedback", None)
    if feedback:
        st.info(feedback)
    st.caption(t("Salve regras para selecionar músicas automaticamente. Novas faixas compatíveis entram na próxima consulta; a fila já tocando permanece como foi iniciada."))
    library = load_library()
    with st.expander(t("Criar playlist inteligente")):
        name = st.text_input(t("Nome da playlist inteligente"), max_chars=100, key="smart_new_name")
        definition = definition_editor("smart_new")
        if st.button(t("Pré-visualizar seleção"), key="smart_new_preview"):
            try:
                show_tracks(evaluate(definition, library, account_events()))
            except ValueError as error:
                st.error(t(str(error)))
        if st.button(t("Salvar playlist inteligente"), key="smart_new_save"):
            try:
                create_smart_playlist(name, definition)
                st.session_state.playlists = load_playlists()
                st.rerun()
            except ValueError as error:
                st.error(t(str(error)))
    playlists = [p for p in load_playlists() if p.get("type") == "smart"]
    if not playlists:
        st.info(t("Você ainda não criou playlists inteligentes."))
        return
    lookup = {p["id"]: p for p in playlists}
    identity = st.selectbox(t("Playlist inteligente"), list(lookup), format_func=lambda value: lookup[value]["name"], key="smart_selected")
    playlist = lookup[identity]
    warning = st.session_state.get("smart_playback_warning")
    if warning and warning[0] == identity:
        st.warning(warning[1])
    try:
        tracks = resolve_playlist_tracks(playlist, library)
    except ValueError as error:
        st.error(t("Regras inválidas: {error}. Edite a playlist para corrigir.", error=t(str(error))))
        tracks = []
    show_tracks(tracks)
    from ui.playlist_io import render_playlist_export
    render_playlist_export(playlist, tracks)
    if st.button(t("Reproduzir seleção inteligente"), disabled=not tracks):
        if not playable_tracks(tracks, getattr(player, "browser", False)):
            st.session_state.smart_playback_warning = (
                identity, t("Não há faixas reproduzíveis nesta seleção. Abra os links nos serviços.")
            )
            st.rerun()
        else:
            st.session_state.pop("smart_playback_warning", None)
            started, skipped = start_collection(player, tracks)
            if started:
                if skipped:
                    st.session_state.smart_playback_feedback = (
                        t("{count} link(s) excluído(s) da fila local. Abra-os nos serviços.", count=skipped)
                    )
                st.rerun()
            else:
                st.warning(t("Não foi possível reproduzir o áudio. Confira o arquivo local."))
    with st.expander(t("Editar regras e nome")):
        name = st.text_input(t("Nome"), value=playlist["name"], max_chars=100, key=f"smart_edit_{identity}_name")
        definition = definition_editor(f"smart_edit_{identity}", playlist["definition"])
        if st.button(t("Salvar alterações da inteligente"), key=f"smart_edit_{identity}_save"):
            try:
                update_smart_playlist(identity, name, definition)
                st.session_state.pop("smart_playback_warning", None)
                st.session_state.playlists = load_playlists()
                st.rerun()
            except ValueError as error:
                st.error(t(str(error)))
    if st.button(t("Excluir playlist inteligente"), key=f"smart_delete_{identity}"):
        delete_playlist(identity)
        st.session_state.playlists = load_playlists()
        st.rerun()
