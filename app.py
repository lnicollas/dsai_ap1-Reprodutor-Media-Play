from html import escape
import os
import streamlit as st

# Configuração inicial da página Streamlit
st.set_page_config(
    page_title="Media Player Desktop",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="expanded",
)

from core.library import (
    load_library,
    set_favorite,
    scan_directory,
    import_files,
    import_uploaded_files,
    open_folder_picker_dialog,
    save_custom_cover,
    add_external_track,
    DuplicateTrackError,
)
from core.playlist import (
    load_playlists,
    create_playlist,
    delete_playlist,
    rename_playlist,
    add_track_to_playlist,
    remove_track_from_playlist,
)
from core.user_storage import authenticate, register, select_user
from core.library_filters import filter_library, missing_metadata, track_format
from core.player import AudioPlayer, playable_tracks, start_collection
from core.navidrome_library import is_navidrome
from core.sources import is_local_track, SOURCE_LABELS, track_platform
from ui.components import (
    load_css,
    render_header,
    render_now_playing_panel,
    render_controls_bar,
    render_track_origin,
    render_external_link,
)

# Carrega estilização CSS do Windows Media Player
CSS_FILE = os.path.join("assets", "style.css")
load_css(CSS_FILE)

from core.i18n import LANGUAGES, N_, best_language, set_language, t
from core.preferences import PAGES, load_preferences

# Preferências da conta valem a partir do primeiro carregamento após o login.
if "identity" in st.session_state and "preferences_loaded" not in st.session_state:
    select_user(st.session_state.identity)
    preferences = load_preferences()
    st.session_state.preferences_loaded = True
    if preferences["language"]:
        st.session_state.pending_language = preferences["language"]
    st.session_state.setdefault("navigation_menu", preferences["start_page"])
# Trocas de idioma feitas depois do seletor ser desenhado chegam como pendentes.
if st.session_state.get("pending_language") in LANGUAGES:
    st.session_state.language = st.session_state.pop("pending_language")
if "language" not in st.session_state:
    try:
        accept = st.context.headers.get("Accept-Language", "")
    except Exception:
        accept = ""
    st.session_state.language = best_language(accept)
with st.sidebar:
    st.selectbox(t("🌐 Idioma / Language"), list(LANGUAGES), format_func=LANGUAGES.get, key="language")
set_language(st.session_state.language)
from core.i18n import is_rtl
if is_rtl():
    # Escrita da direita para a esquerda: texto e barra lateral espelhados, números e códigos intactos.
    st.markdown("<style>.stApp, section[data-testid='stSidebar'] { direction: rtl; text-align: right; }"
                ".stApp code, .stApp pre, .stApp input[type='number'] { direction: ltr; }</style>", unsafe_allow_html=True)

# Authentication precedes every library or playlist read.
if "identity" not in st.session_state:
    select_user(None)
    st.title(t("Sua biblioteca musical"))
    st.caption(t("Entre para acessar músicas e playlists da sua conta."))
    st.info(t("Demonstração com dados temporários: contas, músicas e playlists podem ser perdidas quando o Streamlit reiniciar. Guarde os arquivos originais."))
    with st.form("account_login"):
        username = st.text_input(t("Usuário"), max_chars=40)
        password = st.text_input(t("Senha"), type="password", max_chars=256)
        action = st.radio(t("Ação"), ["Entrar", "Criar conta"], format_func=t, horizontal=True)
        submitted = st.form_submit_button(t("Continuar"))
    if submitted:
        try:
            identity = register(username, password) if action == "Criar conta" else authenticate(username, password)
            if identity:
                from core.activity import log_activity
                select_user(identity)
                log_activity("login", t("Conta criada") if action == "Criar conta" else t("Entrada na conta"))
                language = st.session_state.get("language")
                st.session_state.clear()
                st.session_state.identity = identity
                st.session_state.pending_language = language
                st.rerun()
            else:
                st.error(t("Usuário ou senha inválidos."))
        except ValueError as error:
            st.error(t(str(error)))
    st.stop()

select_user(st.session_state.identity)
from core.themes import stylesheet
_look = load_preferences()
_css = stylesheet(_look["theme"], _look["font_scale"], _look["reduce_motion"])
if _css:
    st.markdown(f"<style>{_css}</style>", unsafe_allow_html=True)
with st.sidebar:
    st.caption(t("Conta: {name}", name=st.session_state.identity))
    st.caption(t("Dados temporários neste deploy. Mantenha uma cópia das suas músicas."))
    if st.button(t("Sair")):
        language = st.session_state.get("language")
        st.session_state.clear()
        st.session_state.pending_language = language
        select_user(None)
        st.rerun()

# Inicialização do estado da sessão (st.session_state)
if "player" not in st.session_state:
    st.session_state.player = AudioPlayer(browser=True)
    if load_preferences()["restore_queue"]:
        from core.queue_memory import restore_into
        restored = restore_into(st.session_state.player, load_library())
        if restored:
            st.session_state.queue_restored = restored

if "library" not in st.session_state:
    st.session_state.library = load_library()

if "playlists" not in st.session_state:
    st.session_state.playlists = load_playlists()

player: AudioPlayer = st.session_state.player


def play_collection(tracks, selected_id=None):
    """Todos os pontos de entrada compartilham a mesma política de fila local."""
    started, skipped = start_collection(player, tracks, selected_id)
    if not playable_tracks(tracks, player.browser):
        st.session_state.playback_feedback = (
            "warning", t("Não há faixas locais nesta coleção. Abra os links nos serviços.")
        )
    elif not started:
        st.session_state.playback_feedback = (
            "warning", t("Não foi possível reproduzir o áudio. Confira o arquivo local.")
        )
    elif skipped:
        st.session_state.playback_feedback = (
            "info", t("{count} link(s) excluído(s) da fila local. Abra-os nos serviços.", count=skipped)
        )
    else:
        st.session_state.pop("playback_feedback", None)
    st.rerun()


# Callbacks para controles do player
def play_track(track):
    player.play(track)
    st.rerun()

def pause_audio():
    player.pause()
    st.rerun()

def resume_audio():
    player.resume()
    st.rerun()

def stop_audio():
    player.stop()
    st.rerun()

def prev_audio():
    player.prev_track()
    st.rerun()

def next_audio():
    player.next_track()
    st.rerun()

def seek_audio(pos):
    player.seek(pos)
    st.rerun()

def volume_audio(vol):
    player.set_volume(vol)
    st.rerun()

def toggle_shuffle():
    player.toggle_shuffle()
    st.rerun()

def toggle_repeat():
    player.toggle_repeat()
    st.rerun()

# -----------------------------------------------------------------------------
# MENU LATERAL DE NAVEGAÇÃO
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        f"""
        <div style='text-align: center; padding: 10px 0;'>
            <h2 style='color: #00e5ff; margin-bottom: 0;'>🎵 Media Player</h2>
            <p style='color: #8ab4f8; font-size: 0.85rem;'>{t("Player de Áudio Desktop")}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    # O rótulo em português é o identificador estável da página; só a exibição é traduzida.
    menu = st.radio(
        t("Navegação"),
        list(PAGES),
        format_func=t,
        label_visibility="collapsed",
        key="navigation_menu",
    )

    st.divider()
    st.markdown(t("### 📊 Status da Biblioteca"))
    st.write(t("Total de Faixas: **{count}**", count=len(st.session_state.library)))
    st.write(t("Playlists Salvas: **{count}**", count=len(st.session_state.playlists)))

    if player.get_current_track():
        st.divider()
        st.markdown(t("### 🔊 Tocando"))
        st.caption(player.get_current_track().get("title", ""))

def _on_play():
    if player.is_paused:
        player.resume()
    else:
        if not player.queue:
            play_collection(st.session_state.get("library", []))
        player.play()
    st.rerun()


# Renderiza o cabeçalho principal WMP
render_header()
feedback_area = st.empty()
feedback = st.session_state.pop("playback_feedback", None)
if feedback:
    level, message = feedback
    if level == "warning":
        feedback_area.warning(message)
    else:
        feedback_area.info(message)

# Keep the audio component at a stable position across navigation branches.
transport_slot = st.container()
with transport_slot:
    from ui.radio import render_radio_player
    render_radio_player(st.session_state.library)
    render_controls_bar(
        player=player,
        on_play=_on_play,
        on_pause=pause_audio,
        on_stop=stop_audio,
        on_prev=prev_audio,
        on_next=next_audio,
        on_seek=seek_audio,
        on_volume=volume_audio,
        on_shuffle=toggle_shuffle,
        on_repeat=toggle_repeat,
    )


# -----------------------------------------------------------------------------
# TAB 1: TOCANDO AGORA
# -----------------------------------------------------------------------------
if menu == "🎧 Tocando Agora":
    col_left, col_right = st.columns([1.2, 1.8])

    with col_left:
        current_tr = player.get_current_track()
        render_now_playing_panel(current_tr, is_playing=player.is_playing and not player.is_paused)

        if current_tr:
            with st.popover(t("🖼️ Alterar Capa desta Música"), use_container_width=True):
                st.markdown(t("**Nova Capa para:** `{title}`", title=current_tr.get('title')))
                uploaded_cover = st.file_uploader(
                    t("Selecione uma imagem de capa:"),
                    type=["png", "jpg", "jpeg", "webp"],
                    key="now_playing_cover_uploader",
                )
                if st.button(t("💾 Salvar Nova Capa"), key="save_now_playing_cover", use_container_width=True):
                    if uploaded_cover:
                        save_custom_cover(current_tr["id"], uploaded_cover)
                        st.session_state.library = load_library()
                        # Atualiza a faixa atual na fila
                        for item in player.queue:
                            if item["id"] == current_tr["id"]:
                                item["cover_path"] = next(t["cover_path"] for t in st.session_state.library if t["id"] == current_tr["id"])
                        st.toast(t("Capa atualizada com sucesso! 🎨"))
                        st.rerun()
                    else:
                        st.warning(t("Selecione uma imagem primeiro."))
            from ui.lyrics import render_lyrics_manager
            render_lyrics_manager(current_tr)
            from ui.lyrics_editor import render_lyrics_editor
            from ui.bookmarks import render_bookmarks
            render_lyrics_editor(current_tr)
            render_bookmarks(player, current_tr)
        from ui.audio_settings import render_audio_settings
        render_audio_settings(next((t for t in st.session_state.library if current_tr and t["id"] == current_tr["id"]), None))

    with col_right:
        st.markdown("<div class='wmp-card'>", unsafe_allow_html=True)
        from ui.queue_editor import render_queue_editor
        render_queue_editor(player)

        st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# TAB 2: BIBLIOTECA DE MÍDIAS
# -----------------------------------------------------------------------------
elif menu == "📚 Biblioteca de Mídias":
    st.markdown("<div class='wmp-card'>", unsafe_allow_html=True)
    st.subheader(t("📚 Biblioteca de Músicas"))

    library = st.session_state.library
    from core.i18n import t
    views = {"list": t("Lista"), "artist": t("Artistas"), "album": t("Álbuns"), "genre": t("Gêneros")}
    view = st.radio(t("Exibir"), list(views), format_func=views.get, horizontal=True, key="library_view")
    if view != "list":
        from ui.browse import render_browse
        render_browse(player, library, view)
        st.markdown("</div>", unsafe_allow_html=True)
        st.stop()
    st.session_state.pop("browse_open", None)

    search_query = st.text_input(t("🔍 Buscar por título, artista ou álbum:"), "")
    sources = st.multiselect(t("Origem"), list(SOURCE_LABELS), format_func=t)
    platforms = st.multiselect(t("Plataforma"), sorted({track_platform(t) for t in library}), format_func=t)
    formats = st.multiselect(t("Formato"), ["mp3", "wav", "flac"], format_func=t)
    artists = st.multiselect(t("Artista"), sorted({t.get("artist", "") for t in library if t.get("artist")}), format_func=t)
    albums = st.multiselect(t("Álbum"), sorted({t.get("album", "") for t in library if t.get("album")}), format_func=t)
    favorites = st.checkbox(t("Somente favoritas"))
    min_rating = st.select_slider(t("Nota mínima"), options=[0, 1, 2, 3, 4, 5], value=0,
                                  format_func=lambda value: t("Qualquer nota") if not value else "★" * value)
    incomplete = st.checkbox(t("Somente faixas com metadados incompletos"))
    sort_labels = {N_("Título"): "title", N_("Artista"): "artist", N_("Álbum"): "album", N_("Duração"): "duration", N_("Formato"): "format", N_("Nota"): "rating"}
    sort_label = st.selectbox(t("Ordenar por"), list(sort_labels), format_func=t)
    descending = st.checkbox(t("Ordem decrescente"))
    from ui.search_help import advanced_search
    advanced = advanced_search(search_query)
    filtered_lib = filter_library(
        library, "" if advanced is not None else search_query, formats, artists, albums, favorites, incomplete,
        sort_labels[sort_label], descending,
        sources=[SOURCE_LABELS[source] for source in sources], platforms=platforms, min_rating=min_rating,
    )
    if advanced is not None:
        filtered_lib = advanced(filtered_lib)

    from ui.track_matching import render_track_matching
    render_track_matching(library)

    from ui.metadata_enrichment import render_metadata_enrichment
    render_metadata_enrichment(library)

    from ui.navidrome_library import render_navidrome_library
    render_navidrome_library()

    if not filtered_lib:
        st.warning(t("Nenhuma música encontrada na biblioteca."))
    else:
        st.markdown(t("**Exibindo {shown} de {total} faixas**", shown=len(filtered_lib), total=len(library)))
        from ui.tag_editor import render_batch_editor
        render_batch_editor(filtered_lib)

        # Botão para reproduzir todas na fila
        if st.button(t("▶ Reproduzir Áudios Locais da Biblioteca")):
            play_collection(filtered_lib)

        st.divider()

        # Tabela de Músicas
        page_size = load_preferences()["page_size"]
        pages = max(1, (len(filtered_lib) + page_size - 1) // page_size)
        page = st.number_input(t("Página"), 1, pages, 1, key="library_page") if pages > 1 else 1
        for idx, track in enumerate(filtered_lib[(page - 1) * page_size:page * page_size]):
            c_act, c_title, c_artist, c_album, c_dur, c_pl, c_edit = st.columns([2.2, 3.5, 2.5, 2, 1, 1.5, 1])

            with c_act:
                from core.sources import is_radio
                from ui.radio import render_radio_button
                if is_radio(track):
                    render_radio_button(player, track, "lib_radio")
                elif not is_local_track(track) and not is_navidrome(track):
                    render_external_link(track)
                else:
                    if st.button(t("▶ Play"), key=f"lib_play_{track['id']}"):
                        play_collection(filtered_lib, track["id"])
                    from ui.queue_editor import render_enqueue_actions
                    render_enqueue_actions(player, track)

            with c_title:
                st.text(track["title"])
                render_track_origin(track)
                if is_local_track(track):
                    st.caption(track_format(track).upper())
                if missing_metadata(track):
                    st.caption(t("Metadados incompletos: artista ou álbum"))
                from ui.ratings import render_rating
                render_rating(track)
                favorite = bool(track.get("favorite", False))
                if st.button("Remover favorita" if favorite else "Favoritar", key=f"favorite_{track['id']}"):
                    set_favorite(track["id"], not favorite)
                    st.session_state.library = load_library()
                    st.rerun()
            with c_artist:
                st.text(track['artist'])
            with c_album:
                st.text(track['album'])
            with c_dur:
                st.caption(track.get('duration_str', '00:00'))

            with c_pl:
                playlists = [p for p in st.session_state.playlists if p.get("type") != "smart"]
                if playlists:
                    pl_dict = {p["id"]: p for p in playlists}
                    selected_pl_id = st.selectbox(
                        t("Playlist"),
                        options=list(pl_dict.keys()),
                        format_func=lambda pid: pl_dict[pid]["name"],
                        key=f"pl_select_{track['id']}",
                        label_visibility="collapsed",
                    )
                    if st.button(t("+ Playlist"), key=f"add_pl_{track['id']}"):
                        add_track_to_playlist(selected_pl_id, track["id"])
                        st.session_state.playlists = load_playlists()
                        st.toast(t("Adicionado à {name}!", name=pl_dict[selected_pl_id]['name']))

            with c_edit:
                with st.popover(t("✏️ Editar")):
                    from ui.tag_editor import render_track_editor
                    render_track_editor(track)

    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# TAB 3: PLAYLISTS
# -----------------------------------------------------------------------------
elif menu == "🎵 Playlists":
    st.markdown("<div class='wmp-card'>", unsafe_allow_html=True)
    from ui.smart_playlists import render_smart_playlists
    render_smart_playlists(player)
    st.divider()
    st.subheader(t("🎵 Playlists manuais"))

    # Criar nova playlist com st.form (atômico e confiável no Streamlit Cloud)
    with st.form("create_playlist_form", clear_on_submit=True):
        c_p1, c_p2 = st.columns([3, 1])
        with c_p1:
            new_pl_name = st.text_input(
                t("Nome da Nova Playlist:"),
                placeholder=t("Ex: Minhas Favoritas"),
                label_visibility="collapsed",
            )
        with c_p2:
            submitted = st.form_submit_button(t("➕ Criar Playlist"), use_container_width=True)

        if submitted:
            final_name = new_pl_name.strip() if new_pl_name and new_pl_name.strip() else "Nova Playlist"
            created = create_playlist(final_name)
            st.session_state.playlists = load_playlists()
            st.toast(t("Playlist '{name}' criada com sucesso! 🎉", name=created['name']))
            st.rerun()

    from ui.playlist_io import render_playlist_export, render_playlist_import
    render_playlist_import(st.session_state.library)
    from ui.transfer import render_transfer
    render_transfer(st.session_state.library)
    from ui.navidrome_library import render_navidrome_playlists
    render_navidrome_playlists()

    st.divider()

    playlists = [p for p in st.session_state.playlists if p.get("type") != "smart"]
    if not playlists:
        st.info(t("Nenhuma playlist cadastrada. Crie uma acima para organizar suas faixas."))
    else:
        pl_dict = {p["id"]: p for p in playlists}
        selected_pl_id = st.selectbox(
            t("Selecione a Playlist:"),
            options=list(pl_dict.keys()),
            format_func=lambda pid: f"{pl_dict[pid]['name']} ({len(pl_dict[pid]['track_ids'])} faixas)",
        )
        selected_pl = pl_dict[selected_pl_id]

        st.markdown(t("### Playlist: **{name}** ({count} músicas)", name=selected_pl['name'], count=len(selected_pl['track_ids'])))

        # Mapeia IDs para objetos de faixas da biblioteca
        lib_dict = {t["id"]: t for t in st.session_state.library}
        pl_tracks = [lib_dict[tid] for tid in selected_pl["track_ids"] if tid in lib_dict]

        col_pl_act1, col_pl_act2, col_pl_act3 = st.columns([2, 1, 1])
        with col_pl_act1:
            if st.button(t("▶ Reproduzir Áudios Locais da Playlist")):
                play_collection(pl_tracks)

        with col_pl_act2:
            with st.popover(t("✏️ Renomear")):
                r_name = st.text_input(t("Novo nome:"), value=selected_pl["name"])
                if st.button(t("Confirmar Renomeação")):
                    rename_playlist(selected_pl["id"], r_name)
                    st.session_state.playlists = load_playlists()
                    st.rerun()

        with col_pl_act3:
            if st.button(t("🗑 Excluir Playlist")):
                delete_playlist(selected_pl["id"])
                st.session_state.playlists = load_playlists()
                st.rerun()

        render_playlist_export(selected_pl, pl_tracks)

        st.markdown(t("#### Faixas da Playlist"))
        if not pl_tracks:
            st.caption(t("Playlist sem faixas. Adicione faixas na aba Biblioteca de Mídias."))
        else:
            for idx, tr in enumerate(pl_tracks):
                col_pt1, col_pt2, col_pt3, col_pt_link, col_pt4 = st.columns([0.5, 5, 2, 2, 1])
                with col_pt1:
                    st.write(f"{idx+1}.")
                with col_pt2:
                    st.text(f"{tr['title']} - {tr['artist']}")
                    render_track_origin(tr)
                with col_pt3:
                    st.text(tr['album'])
                with col_pt_link:
                    from core.sources import is_radio
                    from ui.radio import render_radio_button
                    if is_radio(tr):
                        render_radio_button(player, tr, f"pl_radio_{selected_pl['id']}")
                    elif not is_local_track(tr):
                        render_external_link(tr)
                with col_pt4:
                    if st.button(t("❌ Remover"), key=f"rm_pl_{selected_pl['id']}_{tr['id']}"):
                        remove_track_from_playlist(selected_pl["id"], tr["id"])
                        st.session_state.playlists = load_playlists()
                        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# TAB 4: IMPORTAR ÁUDIOS
# -----------------------------------------------------------------------------
elif menu == "📊 Histórico":
    from ui.listening_history import render_listening_history
    render_listening_history(player)

elif menu == "✨ Descobrir":
    from ui.discover import render_discover
    render_discover(player)

elif menu == "🎁 Retrospectiva":
    from ui.retrospective import render_retrospective
    render_retrospective()

elif menu == "🎙️ Podcasts":
    from ui.podcasts import render_podcasts
    render_podcasts(player)

elif menu == "❓ Ajuda":
    from ui.help import render_help
    render_help()

elif menu == "⚙️ Configurações":
    from ui.settings import render_settings
    render_settings()

elif menu == "🧹 Organizar":
    from ui.organize import render_organize
    render_organize()

elif menu == "📁 Importar Áudios":
    st.markdown("<div class='wmp-card'>", unsafe_allow_html=True)
    st.subheader(t("📁 Importar Músicas e Links"))

    tab_upload, tab_folder, tab_link, tab_radio, tab_library, tab_jobs = st.tabs([
        t("🎵 Selecionar Arquivos de áudio (Explorador)"),
        t("📂 Escanear Pasta Inteira"),
        t("🔗 Link de Plataforma"),
        t("📻 Rádio online"),
        t("🗂️ iTunes / Rhythmbox"),
        t("📋 Tarefas"),
    ])

    with tab_library:
        from ui.library_import import render_library_import
        render_library_import()

    with tab_jobs:
        from ui.jobs import render_jobs_panel
        render_jobs_panel()

    with tab_radio:
        from ui.radio import render_radio_import
        render_radio_import()

    with tab_link:
        st.info(t("Salve um link para abrir no serviço. Não há download nem streaming integrado."))
        with st.form("import_link_form"):
            link_url = st.text_input(t("URL HTTPS da música"), key="link_url")
            link_title = st.text_input(t("Título da música (obrigatório)"), key="link_title")
            link_artist = st.text_input(t("Artista (opcional)"), key="link_artist")
            link_album = st.text_input(t("Álbum (opcional)"), key="link_album")
            submit_link = st.form_submit_button(t("🔗 Adicionar Link"))
        if submit_link:
            try:
                updated = add_external_track(link_url, link_title, link_artist, link_album)
            except DuplicateTrackError as error:
                st.warning(t(str(error)))
            except ValueError as error:
                st.error(t(str(error)))
            else:
                st.session_state.library = updated
                st.success(t("Link adicionado à biblioteca!"))

    with tab_upload:
        st.markdown(t("Clique abaixo para abrir o **Explorador de Arquivos do Windows** e selecionar um ou vários arquivos `.mp3`, `.wav` e `.flac` do seu computador:"))
        
        uploaded_files = st.file_uploader(
            t("Selecione as músicas MP3, WAV ou FLAC:"),
            type=["mp3", "wav", "flac"],
            accept_multiple_files=True,
            help=t("Abre o explorador de arquivos nativo do seu sistema"),
        )

        if uploaded_files:
            background = st.checkbox(t("Processar em segundo plano (tarefa)"), key="jobs_background")
            if st.button(t("📥 Processar e Importar {count} Arquivo(s)", count=len(uploaded_files)), use_container_width=True):
                if background:
                    from core.jobs import JobError, create_job, stage_files, submit_job
                    try:
                        job = create_job(
                            "import_audio",
                            t("Importar {count} arquivo(s)", count=len(uploaded_files)),
                            [{"label": getattr(item, "name", f"arquivo-{index}")}
                             for index, item in enumerate(uploaded_files, 1)],
                        )
                        stage_files(job["id"], uploaded_files)
                        submit_job(job["id"])
                    except (JobError, ValueError) as error:
                        st.error(str(error))
                    else:
                        st.success(t("Tarefa criada: {title}. Acompanhe na aba Tarefas.", title=job["title"]))
                        st.rerun()
                else:
                    with st.spinner(t("Importando músicas e extraindo metadados/capas...")):
                        try:
                            updated_lib = import_uploaded_files(uploaded_files)
                        except ValueError as error:
                            st.error(t(str(error)))
                            st.stop()
                        st.session_state.library = updated_lib
                        from core.activity import log_activity
                        log_activity("import", f"{len(uploaded_files)} arquivo(s) de áudio")
                        st.success(t("Sucesso! {count} música(s) adicionada(s) à sua biblioteca.", count=len(uploaded_files)))
                        st.rerun()

    with tab_folder:
        st.info(t("Na conta web, importe pelo upload. A varredura de pastas do servidor está desabilitada."))
        st.markdown(t("Abra a janela do **Explorador de Arquivos do Windows** para selecionar a pasta com suas músicas:"))

        if "selected_folder_path" not in st.session_state:
            st.session_state.selected_folder_path = ""

        c_f1, c_f2 = st.columns([3, 1])
        with c_f1:
            folder_path = st.text_input(
                t("Caminho da Pasta:"),
                value=st.session_state.selected_folder_path,
                placeholder=t("Clique no botão ao lado para escolher..."),
                key="folder_path_input",
            )
        with c_f2:
            if st.button(t("📂 Escolher Pasta"), use_container_width=True, disabled=True):
                chosen_folder = open_folder_picker_dialog()
                if chosen_folder:
                    st.session_state.selected_folder_path = chosen_folder
                    st.rerun()

        if st.button(t("🔍 Varrer e Importar Pasta"), use_container_width=True, disabled=True):
            target_path = folder_path if folder_path else st.session_state.selected_folder_path
            if target_path and os.path.exists(target_path):
                with st.spinner(t("Escaneando MP3, WAV e FLAC e extraindo metadados...")):
                    try:
                        scanned_list = scan_directory(target_path)
                    except ValueError as error:
                        st.error(t(str(error)))
                        st.stop()
                    st.session_state.library = scanned_list
                    st.success(t("Varredura concluída! Biblioteca atualizada com {count} faixas.", count=len(scanned_list)))
                    st.rerun()
            else:
                st.error(t("Por favor, selecione uma pasta válida."))

    st.markdown("</div>", unsafe_allow_html=True)
