from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import library, playlist
from core.user_storage import reset_user, select_user
from storage_case import StorageCase

LIBRARY_SCRIPT = """
import streamlit as st
from core.user_storage import select_user
st.session_state.setdefault("identity", "alice")
st.session_state.setdefault("library", [])
select_user("alice")
from ui.navidrome_library import render_navidrome_library
render_navidrome_library()
"""
CONNECTION = SimpleNamespace(
    server="https://music.example.org", username="ana", key_fingerprint="abc123",
    nonce="n", ciphertext="c", updated_at="",
)
PLAYLIST_SCRIPT = """
import streamlit as st
from core.user_storage import select_user
st.session_state.setdefault("identity", "alice")
st.session_state.setdefault("playlists", [])
select_user("alice")
from ui.navidrome_library import render_navidrome_playlists
render_navidrome_playlists()
"""


class FakeClient:
    def __init__(self, song_title="Uma"):
        self.song_title = song_title
        self.calls = []

    def json(self, method, params=None):
        self.calls.append((method, dict(params or {})))
        if method == "getSearch3":
            return {"searchResults3": {"song": [
                {"id": "t1", "title": self.song_title, "artist": "Ana", "album": "Álbum", "duration": 100},
            ]}}
        if method == "getPlaylists":
            return {"playlists": {"playlist": [{"id": "p1", "name": "Remota", "songCount": 2}]}}
        if method == "getPlaylist":
            return {"playlist": {"song": [{"id": "t1", "title": "Uma"}, {"id": "missing", "title": "?"}]}}
        return {}


class NavidromeLibraryUITests(StorageCase):
    def setUp(self):
        super().setUp()
        token = select_user("alice")
        self.addCleanup(reset_user, token)

    def test_search_import_and_conflict_apply(self):
        client = FakeClient()
        with patch("ui.navidrome_library._client", return_value=client), \
                patch("ui.navidrome_library.config.load_connection", return_value=CONNECTION):
            app = AppTest.from_string(LIBRARY_SCRIPT).run()
            app.selectbox[0].set_value("Faixas").run()
            app.text_input[0].input("ana").run()
            app.multiselect[0].set_value([0])
            app.button(key="navidrome_import").click().run()
        self.assertEqual(len(library.load_library()), 1)
        self.assertEqual(library.load_library()[0]["title"], "Uma")

        client = FakeClient("Uma (remaster)")
        with patch("ui.navidrome_library._client", return_value=client), \
                patch("ui.navidrome_library.config.load_connection", return_value=CONNECTION):
            app = AppTest.from_string(LIBRARY_SCRIPT).run()
            app.selectbox[0].set_value("Faixas").run()
            app.text_input[0].input("ana").run()
            app.checkbox(key="navidrome_apply_changed").check()
            app.button(key="navidrome_sync").click().run()
        self.assertEqual(library.load_library()[0]["title"], "Uma (remaster)")

    def test_remote_playlist_import_records_pending_position(self):
        from core import navidrome_library as remote
        remote.import_tracks([{"remote_id": "t1", "title": "Uma"}], CONNECTION)
        with patch("ui.navidrome_library._client", return_value=FakeClient()), \
                patch("ui.navidrome_library.config.load_connection", return_value=CONNECTION):
            app = AppTest.from_string(PLAYLIST_SCRIPT).run()
            app.button(key="navidrome_import_playlist").click().run()
        created = playlist.load_playlists()[0]
        self.assertEqual(created["name"], "Remota")
        self.assertEqual(created["navidrome_playlist_id"], "p1")
        self.assertEqual(created["pending_positions"], [{"position": 2, "remote_id": "missing"}])

    def test_missing_connection_shows_warning_without_network(self):
        with patch("ui.navidrome_library.config.load_connection", return_value=None):
            app = AppTest.from_string(LIBRARY_SCRIPT).run()
        self.assertTrue(any("Nenhuma conexão" in item.value for item in app.warning))
        self.assertEqual(library.load_library(), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
