"""Advanced search box helpers for the library page."""

import streamlit as st
from core.i18n import N_, t
from core.search_query import SearchSyntaxError, is_advanced, parse_query, search

EXAMPLES = (
    ('artist:"pink floyd" year:1970..1979', N_("Artista e década")),
    ("genre:rock -artist:queen", N_("Rock, sem Queen")),
    ("dur:<3:30 fav:sim", N_("Favoritas com menos de 3 min 30 s")),
    ("plays:>=5 OR lyrics:sim", N_("Ouvidas 5+ vezes ou com letra")),
    ("source:link platform:spotify", N_("Links do Spotify")),
    ("format:flac title:=intro", N_("FLAC com título exatamente Intro")),
)


def _context():
    from core.listening_history import history_state
    from core.lyrics import track_lyrics
    from collections import Counter
    try:
        plays = Counter(event["track_id"] for event in history_state()["events"])
    except ValueError:
        plays = Counter()
    return {"plays": plays, "has_lyrics": lambda track: track_lyrics(track) is not None}


def advanced_search(query):
    """None for plain text; otherwise a filter function (shows syntax errors)."""
    with st.popover(t("Ajuda da busca avançada")):
        st.caption(t("Use campo:valor, aspas para frases, - para excluir e OR para alternativas."))
        st.caption(t("Campos: title, artist, album, genre, year, dur, format, fav, source, platform, plays, lyrics."))
        for example, meaning in EXAMPLES:
            st.code(example, language=None)
            st.caption(t(meaning))
    if not is_advanced(query):
        return None
    try:
        parse_query(query)
    except SearchSyntaxError as error:
        st.error(t("Busca avançada: {message} (posição {position}).", message=t(str(error)), position=error.position + 1))
        return lambda tracks: []
    context = _context()
    return lambda tracks: search(tracks, query, context)
