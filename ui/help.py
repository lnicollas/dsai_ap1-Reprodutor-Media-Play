"""Help page: guide topics, index and search."""

import streamlit as st
from core.help import language_folder, search, topics
from core.i18n import current_language, t


def render_help():
    st.subheader(t("❓ Ajuda"))
    language = current_language()
    used, _ = language_folder(language)
    if used != language:
        st.caption(t("O guia ainda não existe neste idioma; mostrando a versão em inglês."))
    items = topics(language)
    query = st.text_input(t("Buscar na ajuda"), key="help_search")
    if query.strip():
        found = search(language, query)
        if not found:
            st.info(t("Nada encontrado para essa busca."))
        for slug, title, line in found:
            if st.button(f"{title} — {line[:80]}", key=f"help_hit_{slug}"):
                st.session_state.help_topic = slug
                st.rerun()
    slugs = [slug for slug, _, _ in items]
    titles = {slug: title for slug, title, _ in items}
    if st.session_state.get("help_topic") not in slugs:
        st.session_state.help_topic = slugs[0]
    index, content = st.columns([1, 3])
    with index:
        st.radio(t("Tópicos"), slugs, format_func=titles.get, key="help_topic")
    with content:
        st.markdown(next(text for slug, _, text in items if slug == st.session_state.help_topic))
