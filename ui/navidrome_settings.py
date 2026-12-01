"""Navidrome connection controls inside Settings → Segurança.

Only public fields reach widgets and logs. The password stays in the submitted
form for the duration of the call and is never placed in session_state.
"""

import streamlit as st

from core import navidrome_config as config
from core.i18n import t
from core.subsonic_client import SubsonicClient, SubsonicError


def _show_error(error):
    st.error(t(str(error)))


def _saved_connection():
    try:
        current = config.load_connection()
    except config.ConfigError as error:
        st.warning(t(str(error)))
        return
    if current is None:
        st.caption(t("Nenhuma conexão salva nesta conta."))
        return
    public = current.public()
    st.caption(t("Conexão salva: {server} como {user}.", server=public["server"], user=public["username"]))
    st.caption(t("Identificador da chave: {fingerprint}", fingerprint=public["key_fingerprint"]))
    if st.button(t("Remover conexão"), key="navidrome_disconnect"):
        config.clear_connection()
        st.success(t("Conexão removida."))
        st.rerun()


def _test(server, username, password):
    client = SubsonicClient(server, username, password)
    client.ping()


def _form():
    with st.form("navidrome_form", clear_on_submit=True):
        server = st.text_input(t("Servidor HTTPS (domínio público)"))
        username = st.text_input(t("Usuário Navidrome"))
        password = st.text_input(t("Senha Navidrome"), type="password")
        save = st.checkbox(t("Salvar nesta conta"))
        st.checkbox(t("Sim, exigir chave de credenciais"), key="navidrome_key_ack")
        st.caption(t("A senha nunca é exibida nem enviada ao navegador."))
        st.caption(t("A gravação exige MEDIA_PLAY_CREDENTIAL_KEY no servidor."))
        test = st.form_submit_button(t("Testar conexão"))
        submit = st.form_submit_button(t("Salvar conexão"))
    if not (test or submit):
        return
    try:
        _test(server, username, password)
        if submit:
            if not save:
                _show_error(ValueError("Marque a opção de salvar antes de continuar."))
                return
            if not st.session_state.get("navidrome_key_ack"):
                _show_error(ValueError("Confirme a exigência da chave antes de salvar."))
                return
            config.save_connection(server, username, password)
    except (SubsonicError, config.ConfigError) as error:
        _show_error(error)
    else:
        st.success(t("Conexão testada com sucesso.") if test else t("Conexão salva nesta conta."))
        if submit:
            st.rerun()


def render_navidrome_settings():
    with st.expander(t("🔌 Navidrome (conexão da conta)")):
        _saved_connection()
        _form()
