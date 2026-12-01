import unittest

from streamlit.testing.v1 import AppTest

from core import search_query as sq
from core.library import save_library
from core.user_storage import select_user
from storage_case import StorageCase

LIBRARY = [
    {"id": "a", "title": "Time", "artist": "Pink Floyd", "album": "Dark Side", "genre": "Rock", "year": "1973",
     "duration": 413, "favorite": True, "filepath": "/a.flac"},
    {"id": "b", "title": "Intro", "artist": "Queen", "album": "Live", "genre": "Rock", "year": "1986-07-12",
     "duration": 125, "filepath": "/b.mp3"},
    {"id": "c", "title": "So What", "artist": "Miles Davis", "album": "Kind of Blue", "genre": "Jazz", "year": "N/A",
     "duration": 545, "filepath": "/c.wav"},
    {"id": "l", "title": "Intro (live)", "artist": "Queen", "source_type": "external",
     "external_url": "https://open.spotify.com/track/1", "platform": "Spotify"},
    {"id": "r", "title": "Rádio Jazz", "source_type": "radio", "external_url": "https://radio.example.com/s"},
]
CONTEXT = {"plays": {"a": 7, "b": 1}, "has_lyrics": lambda track: track["id"] == "c"}


def ids(query):
    return [track["id"] for track in sq.search(LIBRARY, query, CONTEXT)]


class ParseTests(unittest.TestCase):
    def test_detection(self):
        self.assertFalse(sq.is_advanced("pink floyd"))
        for query in ('artist:x', '"a b"', "-rock", "a OR b"):
            self.assertTrue(sq.is_advanced(query), query)

    def test_terms(self):
        (terms,) = sq.parse_query('artist:"pink floyd" -genre:jazz year:1970..1979 dur:<3:30 "dark side"')
        self.assertEqual(terms[0], {"field": "artist", "operator": "contains", "value": "pink floyd", "negate": False})
        self.assertTrue(terms[1]["negate"])
        self.assertEqual(terms[2]["value"], (1970, 1979))
        self.assertEqual(terms[3], {"field": "duration", "operator": "<", "value": 210, "negate": False})
        self.assertEqual(terms[4]["field"], "any")
        self.assertEqual(len(sq.parse_query("a OR b OR c")), 3)
        self.assertEqual(sq.parse_query(""), [])

    def test_errors_carry_position(self):
        for query, position in (('artist:"aberto', 7), ("cor:azul", 0), ("year:abc", 0), ("fav:talvez", 0),
                                ("OR a", 0), ("a OR", 4), ("year:>", 0), ("source:cd", 0), ("artist:", 0)):
            with self.subTest(query=query):
                with self.assertRaises(sq.SearchSyntaxError) as raised:
                    sq.parse_query(query)
                self.assertEqual(raised.exception.position, position)
        with self.assertRaises(sq.SearchSyntaxError):
            sq.parse_query("x" * 501)
        with self.assertRaises(sq.SearchSyntaxError):
            sq.parse_query(" ".join(["a:"] * 0 + ["t"] * 31))


class EvaluateTests(unittest.TestCase):
    def test_fields(self):
        self.assertEqual(ids("artist:queen"), ["b", "l"])
        self.assertEqual(ids("title:=intro"), ["b"])
        self.assertEqual(ids("year:>=1980"), ["b"])
        self.assertEqual(ids("ano:1970..1979"), ["a"])
        self.assertEqual(ids("dur:<3:00"), ["b"])
        self.assertEqual(ids("format:flac"), ["a"])
        self.assertEqual(ids("fav:sim"), ["a"])
        self.assertEqual(ids("fav:não genre:rock"), ["b"])
        self.assertEqual(ids("plays:>=5"), ["a"])
        self.assertEqual(ids("lyrics:sim"), ["c"])
        self.assertEqual(ids("source:link"), ["l"])
        self.assertEqual(ids("origem:radio"), ["r"])
        self.assertEqual(ids("platform:spotify"), ["l"])

    def test_combinations(self):
        self.assertEqual(ids("genre:rock -artist:queen"), ["a"])
        self.assertEqual(ids("artist:miles OR plays:>5"), ["a", "c"])
        self.assertEqual(ids('"kind of"'), ["c"])
        self.assertEqual(ids('"a:b"'), [])
        self.assertEqual(sq.search(LIBRARY, ""), LIBRARY)


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.library import load_library
from ui.search_help import advanced_search
select_user("alice")
query = st.text_input("q", key="q")
result = advanced_search(query)
st.write("plain" if result is None else ",".join(t["id"] for t in result(load_library())))
'''


class SearchUITests(StorageCase):
    def test_plain_advanced_and_error(self):
        select_user("alice")
        save_library(LIBRARY[:3])
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertEqual(app.markdown[-1].value, "plain")
        app.text_input(key="q").input("genre:rock").run()
        self.assertEqual(app.markdown[-1].value, "a,b")
        app.text_input(key="q").input("cor:azul").run()
        self.assertIn("posição 1", app.error[0].value)
