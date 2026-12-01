"""Organize page: duplicates, cleanup and file organizer."""

from pathlib import Path
import streamlit as st
from core import file_organizer, library_cleanup
from core.i18n import N_, t
from core.library import load_library
from core.playlist import load_playlists

KINDS = {"content": N_("Conteúdo idêntico"), "song": N_("Mesma música"), "link": N_("Mesmo link")}
STATUS = {"move": N_("Mover"), "same": N_("Já organizado"), "conflict": N_("Mover (nome ajustado)"),
          "outside": N_("Fora da pasta de mídia"), "missing": N_("Arquivo não encontrado")}


def _refresh():
    st.session_state.library = load_library()
    st.session_state.playlists = load_playlists()


def _label(track):
    return f"{track.get('title', '')} — {track.get('artist', '')} · {track.get('duration_str', '')} · {track.get('format', '') or t('link')}"


def _duplicates():
    if st.button(t("🔍 Procurar duplicatas"), key="dup_scan"):
        st.session_state.duplicate_groups = library_cleanup.find_duplicates(load_library())
    groups = st.session_state.get("duplicate_groups")
    if groups is None:
        st.caption(t("Compara o conteúdo dos arquivos, título + artista + duração e links repetidos."))
        return
    if not groups:
        st.success(t("Nenhuma duplicata encontrada."))
        return
    st.caption(t("{count} grupo(s) de duplicatas.", count=len(groups)))
    delete = st.checkbox(t("Apagar também os arquivos das faixas removidas"), key="dup_delete_files")
    for number, group in enumerate(groups):
        with st.container(border=True):
            st.markdown(f"**{t(KINDS[group['kind']])}**")
            options = [track["id"] for track in group["tracks"]]
            labels = {track["id"]: _label(track) for track in group["tracks"]}
            keep = st.radio(t("Manter"), options, index=options.index(group["keep"]), format_func=labels.get,
                            key=f"dup_keep_{number}_{'_'.join(options)}")
            if st.button(t("Mesclar grupo"), key=f"dup_merge_{number}_{keep}"):
                try:
                    result = library_cleanup.merge_duplicates(keep, [i for i in options if i != keep], delete)
                except ValueError as error:
                    st.error(t(str(error)))
                    continue
                _refresh()
                from core.activity import log_activity
                log_activity("merge", f"{result['removed']} faixa(s) mescladas")
                st.session_state.duplicate_groups = library_cleanup.find_duplicates(st.session_state.library)
                st.toast(t("{removed} faixa(s) mescladas, {files} arquivo(s) apagado(s).",
                           removed=result["removed"], files=result["deleted_files"]))
                st.rerun()


def _cleanup():
    library = load_library()
    missing = library_cleanup.missing_files(library)
    media = library_cleanup.orphan_media(library)
    covers = library_cleanup.orphan_covers(library)
    loose = library_cleanup.outside_playlists(library, load_playlists())
    columns = st.columns(4)
    for column, label, items in zip(columns, (N_("Arquivos ausentes"), N_("Mídia fora da biblioteca"), N_("Capas órfãs"), N_("Fora de playlists")),
                                    (missing, media, covers, loose)):
        column.metric(t(label), len(items))
    if missing:
        with st.expander(t("Registros sem arquivo ({count})", count=len(missing))):
            for track in missing[:100]:
                st.text(_label(track))
            if st.button(t("Remover registros sem arquivo"), key="clean_missing"):
                count = library_cleanup.remove_missing()
                _refresh()
                st.toast(t("{count} registro(s) removido(s).", count=count))
                st.rerun()
    orphans = media + covers
    if orphans:
        with st.expander(t("Arquivos órfãos ({count})", count=len(orphans))):
            for path in orphans[:100]:
                st.text(Path(path).name)
            if st.checkbox(t("Confirmo apagar os arquivos órfãos"), key="clean_orphans_confirm") and \
                    st.button(t("Apagar arquivos órfãos"), key="clean_orphans"):
                count = library_cleanup.delete_orphans(orphans)
                st.toast(t("{count} arquivo(s) apagado(s).", count=count))
                st.rerun()
    if loose:
        with st.expander(t("Faixas fora de qualquer playlist ({count})", count=len(loose))):
            for track in loose[:200]:
                st.text(_label(track))


def _organizer():
    st.caption(t("Campos: {fields}. Use / para criar pastas.", fields=", ".join("{" + f + "}" for f in file_organizer.FIELDS)))
    pattern = st.text_input(t("Padrão de nomes"), value=file_organizer.DEFAULT_PATTERN, key="organizer_pattern")
    try:
        rows = file_organizer.plan(load_library(), pattern)
    except ValueError as error:
        st.error(t(str(error)))
        return
    moving = [row for row in rows if row["status"] in ("move", "conflict")]
    st.caption(t("{moving} de {total} arquivo(s) serão movidos.", moving=len(moving), total=len(rows)))
    st.dataframe([{t("Faixa"): row["title"], t("Atual"): Path(row["old"]).name if row["old"] else "",
                   t("Novo"): row["new"], t("Situação"): t(STATUS[row["status"]])} for row in rows[:500]],
                 hide_index=True, width="stretch")
    if st.button(t("Organizar arquivos"), key="organizer_apply", disabled=not moving):
        results = file_organizer.apply(pattern)
        _refresh()
        from core.activity import log_activity
        log_activity("organize", f"{len(results)} arquivo(s) processados")
        failed = [row for row in results if not row["ok"]]
        st.session_state.organizer_result = (len(results) - len(failed), failed)
        st.rerun()
    result = st.session_state.pop("organizer_result", None)
    if result:
        done, failed = result
        st.success(t("{count} arquivo(s) organizado(s).", count=done))
        for row in failed:
            st.error(f"{row['title']}: {row['message']}")


def render_organize():
    st.subheader(t("🧹 Organizar biblioteca"))
    duplicates, cleanup, files = st.tabs([t("Duplicatas"), t("Limpeza"), t("Organizar arquivos")])
    with duplicates:
        _duplicates()
    with cleanup:
        _cleanup()
    with files:
        _organizer()
