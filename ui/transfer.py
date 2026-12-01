"""Reviewed playlist transfer preview in the Playlists tab."""

import streamlit as st

from core.i18n import t
from core.playlist import load_playlists, resolve_playlist_tracks
from core.playlist_io import FORMATS
from core.transfer_plan import (
    DESTINATIONS, apply_plan, build_file_plan, build_plan,
    export_plan_csv, export_plan_json, export_selected_playlist,
)
from core.transfer_store import load_plan, load_plans, set_decision
from core.transfer_store import delete_plan


def render_transfer(library):
    with st.expander(t("Transferir playlist")):
        st.caption(t("A transferência cria apenas uma playlist nesta conta; não altera serviços externos."))
        st.caption(t("Planos guardados no Community Cloud podem desaparecer após reinício."))
        playlists = load_playlists()
        options = {str(item["id"]): item for item in playlists}
        origin = st.radio(t("Origem"), (t("Playlist da conta"), t("Arquivo de playlist")), key="transfer_origin")
        chosen = None
        upload = None
        if origin == t("Playlist da conta"):
            if options:
                chosen = st.selectbox(t("Selecione a Playlist:"), list(options),
                                      format_func=lambda key: options[key]["name"], key="transfer_source")
            else:
                st.info(t("Nenhuma playlist cadastrada. Crie uma acima para organizar suas faixas."))
        else:
            upload = st.file_uploader(t("Arquivo de playlist"), type=[*FORMATS, "m3u8"], key="transfer_file")
        destination = st.selectbox(t("Destino"), DESTINATIONS, key="transfer_destination")
        if st.button(t("Criar prévia"), key="transfer_preview", disabled=not (chosen or upload)):
            try:
                if chosen:
                    source = options[chosen]
                    plan = build_plan(source["name"], destination,
                                      resolve_playlist_tracks(source, library), library)
                else:
                    plan = build_file_plan(upload.getvalue(), upload.name, destination, library)
                st.session_state["transfer_plan"] = plan["id"]
                st.rerun()
            except ValueError as error:
                st.error(t(str(error)))

        plans = load_plans()
        if not plans:
            return
        ids = list(plans)
        selected = st.selectbox(t("Plano de transferência"), ids,
                                index=ids.index(st.session_state["transfer_plan"])
                                if st.session_state.get("transfer_plan") in ids else 0,
                                format_func=lambda key: plans[key].get("name") or key,
                                key="transfer_plan_select")
        plan = load_plan(selected)
        if plan is None:
            return
        st.caption(t("Destino: {destination}", destination=plan["destination"]))
        entries = plan.get("entries", [])
        if entries:
            pages = max(1, (len(entries) + 24) // 25)
            page = st.number_input(t("Página"), min_value=1, max_value=pages,
                                   value=1, key=f"transfer_page_{selected}")
            for entry in entries[(page - 1) * 25:page * 25]:
                position = entry["position"]
                st.text(f'{position}. {entry.get("source_artist") or ""} - {entry.get("source_title") or ""}')
                st.caption(t("Estado: {state}", state=entry.get("state") or "missing"))
                if entry.get("reason"):
                    st.warning(entry["reason"])
                candidates = entry.get("candidates") or []
                labels = {"": t("Revisar"), "__skip__": t("Ignorar")}
                labels.update({
                    candidate["id"]: f'{candidate["title"]} — {candidate["artist"]} ({candidate["score"]})'
                    for candidate in candidates
                })
                initial = entry.get("candidate_id") if entry.get("decision") == "confirmed" else (
                    "__skip__" if entry.get("decision") == "skipped" else ""
                )
                choice = st.selectbox(t("Correspondência"), list(labels),
                                      index=list(labels).index(initial) if initial in labels else 0,
                                      format_func=lambda key: labels[key],
                                      key=f"transfer_choice_{selected}_{position}")
                if st.button(t("Salvar"), key=f"transfer_save_{selected}_{position}", disabled=choice == ""):
                    try:
                        set_decision(selected, position, None if choice == "__skip__" else choice)
                        st.rerun()
                    except ValueError as error:
                        st.error(t(str(error)))
        reviewed = bool(entries) and all(entry.get("decision") in ("confirmed", "skipped") for entry in entries)
        if reviewed:
            repeats = len([entry for entry in entries if entry.get("decision") == "confirmed"]) - len({
                entry.get("candidate_id") for entry in entries if entry.get("decision") == "confirmed"
            })
            if repeats:
                st.warning(t("{count} repetição(ões) serão consolidadas na playlist criada.", count=repeats))
        if st.button(t("Aplicar transferência"), key=f"transfer_apply_{selected}",
                     disabled=not reviewed or bool(plan.get("playlist_id"))):
            try:
                result = apply_plan(plan, library)
                st.session_state.playlists = load_playlists()
                st.success(t("Playlist '{name}' criada com {count} faixa(s).",
                             name=plan["name"], count=len(result["applied"])))
                st.rerun()
            except ValueError as error:
                st.error(t(str(error)))
        st.download_button(t("Relatório JSON"), export_plan_json(plan),
                           file_name="transfer.json", mime="application/json", key=f"transfer_json_{selected}")
        st.download_button(t("Relatório CSV"), export_plan_csv(plan),
                           file_name="transfer.csv", mime="text/csv", key=f"transfer_csv_{selected}")
        if st.button(t("Excluir plano"), key=f"transfer_delete_{selected}"):
            delete_plan(selected)
            st.session_state.pop("transfer_plan", None)
            st.rerun()
        if reviewed:
            for kind in FORMATS:
                st.download_button(f"⬇ {kind.upper()}",
                                   export_selected_playlist(plan, library, kind),
                                   file_name=f"transfer.{kind}", key=f"transfer_playlist_{kind}_{selected}")
