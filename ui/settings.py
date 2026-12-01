"""Account settings: preferences, password, storage, backup and account deletion."""

import streamlit as st
from core.i18n import N_, LANGUAGES, t
from core.preferences import PAGES, load_preferences, save_preferences
from core.user_storage import change_password, delete_account, select_user, storage_usage

USAGE_LABELS = {"media": N_("Músicas"), "podcasts": N_("Podcasts"), "covers": N_("Capas"), "data": N_("Dados (JSON, letras)")}


def _size(value):
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


def _preferences():
    preferences = load_preferences()
    with st.form("preferences_form"):
        languages = [""] + list(LANGUAGES)
        language = st.selectbox(t("Idioma da conta"), languages, index=languages.index(preferences["language"]),
                                format_func=lambda code: t("Automático (navegador)") if not code else LANGUAGES[code])
        start = st.selectbox(t("Página inicial"), list(PAGES), index=PAGES.index(preferences["start_page"]), format_func=t)
        size = st.number_input(t("Faixas por página na Biblioteca"), 10, 200, preferences["page_size"], 10)
        from core.themes import FONT_SCALES, THEMES
        theme = st.selectbox(t("Tema"), list(THEMES), index=list(THEMES).index(preferences["theme"]),
                             format_func=lambda key: t(THEMES[key]["label"]))
        font = st.select_slider(t("Tamanho do texto"), FONT_SCALES, value=preferences["font_scale"],
                                format_func=lambda value: f"{value}%")
        motion = st.checkbox(t("Reduzir animações"), value=preferences["reduce_motion"])
        restore = st.checkbox(t("Restaurar a última fila ao entrar"), value=preferences["restore_queue"])
        confirm = st.checkbox(t("Pedir confirmação antes de limpar a fila"), value=preferences["confirm_clear_queue"])
        if st.form_submit_button(t("Salvar preferências")):
            save_preferences({"language": language, "start_page": start, "page_size": int(size),
                              "restore_queue": restore, "confirm_clear_queue": confirm,
                              "theme": theme, "font_scale": int(font), "reduce_motion": motion})
            if language:
                st.session_state["pending_language"] = language
            st.toast(t("Preferências salvas."))
            st.rerun()


def _password():
    with st.form("password_form", clear_on_submit=True):
        current = st.text_input(t("Senha atual"), type="password")
        new = st.text_input(t("Nova senha (mínimo 12 caracteres)"), type="password")
        repeat = st.text_input(t("Repita a nova senha"), type="password")
        if st.form_submit_button(t("Trocar senha")):
            if new != repeat:
                st.error(t("As senhas novas não conferem."))
                return
            try:
                change_password(st.session_state.identity, current, new)
            except ValueError as error:
                st.error(t(str(error)))
            else:
                from core.activity import log_activity
                log_activity("password", "Senha alterada")
                st.success(t("Senha alterada."))


def _usage():
    usage = storage_usage()
    columns = st.columns(len(usage))
    for column, (kind, value) in zip(columns, usage.items()):
        column.metric(t(USAGE_LABELS[kind]), _size(value))
    st.caption(t("Total: {size}", size=_size(sum(usage.values()))))


def _delete():
    with st.expander(t("🗑 Excluir conta")):
        st.warning(t("Apaga a conta e todos os dados: músicas, playlists, histórico, letras e podcasts. Não dá para desfazer."))
        with st.form("delete_account_form"):
            name = st.text_input(t("Digite seu nome de usuário para confirmar"))
            password = st.text_input(t("Senha"), type="password")
            if st.form_submit_button(t("Excluir minha conta")):
                if name.strip().lower() != st.session_state.identity:
                    st.error(t("O nome de usuário não confere."))
                    return
                try:
                    delete_account(st.session_state.identity, password)
                except ValueError as error:
                    st.error(t(str(error)))
                    return
                language = st.session_state.get("language")
                st.session_state.clear()
                st.session_state.pending_language = language
                select_user(None)
                st.rerun()


def render_settings():
    st.subheader(t("⚙️ Configurações"))
    preferences, security, data = st.tabs([t("Preferências"), t("Segurança"), t("Dados e backup")])
    with preferences:
        _preferences()
    with security:
        _password()
        from ui.activity import render_activity
        render_activity()
        _delete()
        from ui.navidrome_settings import render_navidrome_settings
        render_navidrome_settings()
    with data:
        _usage()
        from ui.backup import render_backup
        render_backup()
