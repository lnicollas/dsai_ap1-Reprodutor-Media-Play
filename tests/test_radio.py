import unittest

from streamlit.testing.v1 import AppTest

from core import radio
from core.library import load_library
from core.library_filters import filter_library
from core.search_query import search
from core.smart_playlists import evaluate
from core.sources import source_type, track_platform
from core.user_storage import select_user
from storage_case import StorageCase

URL = "https://stream.example.com/jazz.mp3"


class ValidationTests(unittest.TestCase):
    def test_stream_urls(self):
        self.assertEqual(radio.validate_stream_url(" https://Stream.Example.com/a "), "https://stream.example.com/a")
        for url in ("http://stream.example.com/a", "https://127.0.0.1/a", "https://10.1.2.3/s", "https://[::1]/s",
                    "https://localhost/s", "https://radio.local/s", "https://user:pw@x.com/s", "ftp://x.com"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                radio.validate_stream_url(url)
        self.assertEqual(radio.validate_stream_url("https://8.8.8.8/s"), "https://8.8.8.8/s")


class StationTests(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")

    def test_add_filter_search_and_smart(self):
        station = radio.add_station(URL, " Jazz  FM ", "Jazz", "Brasil")
        self.assertEqual((station["title"], source_type(station), track_platform(station)), ("Jazz FM", "radio", "Rádio online"))
        with self.assertRaisesRegex(ValueError, "já está"):
            radio.add_station(URL, "Outra")
        for args in (("https://x.example.com/s", ""), ("https://x.example.com/s", "n" * 121)):
            with self.assertRaises(ValueError):
                radio.add_station(*args)
        library = load_library()
        self.assertEqual(filter_library(library, sources=["radio"]), library)
        self.assertEqual(filter_library(library, sources=["external"]), [])
        self.assertEqual(len(search(library, "source:radio genre:jazz")), 1)
        rule = {"rules": [{"field": "source_type", "operator": "equals", "value": "radio"}]}
        self.assertEqual(len(evaluate(rule, library)), 1)

    def test_import_m3u_and_pls(self):
        added, skipped = radio.import_stations(
            "#EXTM3U\n#EXTINF:-1,Rádio Um\nhttps://a.example.com/1\nhttp://b.example.com/2\nhttps://a.example.com/1\n".encode(),
            "radios.m3u")
        self.assertEqual((len(added), len(skipped)), (1, 2))
        added, _ = radio.import_stations(b"[playlist]\nFile1=https://c.example.com/3\nTitle1=Tres\n", "x.pls")
        self.assertEqual(added[0]["title"], "Tres")


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.library import load_library
from core.player import AudioPlayer
from ui.radio import render_radio_button, render_radio_player, render_radio_import
select_user("alice")
if "player" not in st.session_state:
    st.session_state.player = AudioPlayer(browser=True)
library = load_library()
render_radio_player(library)
for track in library:
    render_radio_button(st.session_state.player, track, "r")
render_radio_import()
'''


class RadioUITests(StorageCase):
    def test_listen_and_stop(self):
        select_user("alice")
        station = radio.add_station(URL, "Jazz FM")
        app = AppTest.from_string(UI_SCRIPT).run()
        app.button(key=f"r_{station['id']}").click().run()
        self.assertEqual(app.session_state["radio_station"], station["id"])
        self.assertTrue(any("Jazz FM" in m.value for m in app.markdown))
        app.button(key="radio_stop").click().run()
        self.assertNotIn("radio_station", app.session_state)
        self.assertEqual(len(app.exception), 0)
