import unittest

from streamlit.testing.v1 import AppTest

from core import library_browse as browse
from core.library import save_library
from core.user_storage import select_user
from storage_case import StorageCase

LIBRARY = [
    {"id": "a", "title": "Zeta", "artist": "Banda", "album": "Disco", "genre": "Rock", "duration": 100,
     "track_number": "2/9", "year": "2001", "cover_path": "/c/a.png", "filepath": "/a.mp3"},
    {"id": "b", "title": "Alfa", "artist": "Bandá", "album": "disco", "genre": "rock", "duration": 50,
     "track_number": "1", "filepath": "/b.mp3"},
    {"id": "c", "title": "Solo", "artist": "Outra", "album": "Disco", "album_artist": "Vários", "genre": "Jazz",
     "duration": 30, "filepath": "/c.mp3"},
    {"id": "d", "title": "Sem dados", "artist": "Artista Desconhecido", "album": "Album Desconhecido",
     "genre": "Genero Desconhecido", "filepath": "/d.mp3"},
    {"id": "l", "title": "Link", "artist": "Banda", "album": "Disco", "source_type": "external",
     "external_url": "https://example.org/x"},
]


class GroupTests(unittest.TestCase):
    def test_artists_ignore_case_and_accents_unknown_last(self):
        items = browse.groups(LIBRARY, "artist")
        self.assertEqual([(g["name"], g["count"]) for g in items],
                         [("Banda", 3), ("Outra", 1), ("Artista desconhecido", 1)])
        self.assertEqual(items[0]["duration"], 150)
        self.assertEqual(items[0]["cover"], "/c/a.png")
        self.assertEqual([t["id"] for t in items[0]["tracks"]], ["b", "a", "l"])

    def test_albums_split_by_album_artist(self):
        items = browse.groups(LIBRARY, "album", sort="count")
        self.assertEqual([(g["name"], g["artist"], g["count"]) for g in items][:2], [("Disco", "Banda", 3), ("Disco", "Vários", 1)])
        self.assertEqual(items[0]["year"], "2001")
        self.assertFalse(items[-1]["known"])

    def test_sub_groups_find_and_paginate(self):
        artist = browse.find_group(LIBRARY, "artist", "banda")
        self.assertEqual([g["name"] for g in browse.sub_groups(artist)], ["Disco"])
        genre = browse.find_group(LIBRARY, "genre", "rock")
        self.assertEqual([g["key"] for g in browse.sub_groups(genre)], ["banda"])
        self.assertEqual(browse.sub_groups(browse.groups(LIBRARY, "album")[0]), [])
        self.assertIsNone(browse.find_group(LIBRARY, "genre", "nada"))
        page, pages = browse.paginate(list(range(50)), 9)
        self.assertEqual((page, pages), (list(range(48, 50)), 3))
        for args in (("year", "name"), ("artist", "plays")):
            with self.assertRaises(ValueError):
                browse.groups(LIBRARY, *args)


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.library import load_library
from core.player import AudioPlayer
from ui.browse import render_browse
select_user("alice")
if "player" not in st.session_state:
    st.session_state.player = AudioPlayer(browser=True)
render_browse(st.session_state.player, load_library(), st.session_state.get("kind", "artist"))
'''


class BrowseUITests(StorageCase):
    def test_grid_detail_play_and_back(self):
        select_user("alice")
        from core.user_storage import user_directory
        folder = user_directory() / "media"
        folder.mkdir(parents=True)
        library = []
        for track in LIBRARY:
            if track.get("source_type") != "external":
                path = folder / f"{track['id']}.mp3"
                path.write_bytes(b"x")
                track = dict(track, filepath=str(path))
            library.append(track)
        save_library(library)
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertIn("3 grupo(s)", [c.value for c in app.caption])
        app.button(key="browse_artist_banda").click().run()
        self.assertEqual(app.session_state["browse_open"], ("artist", "banda"))
        app.button(key="browse_enqueue_all").click().run()
        self.assertEqual(len(app.session_state.player.queue), 2)
        app.button(key="browse_track_a").click().run()
        self.assertEqual(app.session_state.player.get_current_track()["id"], "a")
        app.button(key="browse_back").click().run()
        self.assertNotIn("browse_open", app.session_state)
        app.session_state["kind"] = "genre"
        app.run()
        app.radio(key="browse_sort_genre").set_value("count").run()
        self.assertEqual(len(app.exception), 0)
