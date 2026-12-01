from datetime import datetime, timezone
import plistlib
import unittest

from streamlit.testing.v1 import AppTest

from core import library_import as imp
from core.library import load_library, save_library
from core.playlist import load_playlists
from core.user_storage import select_user
from storage_case import StorageCase

ITUNES = plistlib.dumps({
    "Tracks": {
        "1": {"Name": "Canção", "Artist": "Banda", "Album": "Disco", "Rating": 80, "Play Count": 12, "Loved": True,
              "Play Date UTC": datetime(2025, 5, 1, 12), "Location": "file:///C:/Users/eu/Music/Can%C3%A7%C3%A3o.mp3"},
        "2": {"Name": "Outra", "Artist": "X", "Rating": 100, "Location": "file:///Users/eu/Music/outra.flac"},
        "3": {"Name": "Fora", "Artist": "Y"},
        "4": "lixo",
    },
    "Playlists": [
        {"Name": "Biblioteca", "Master": True, "Playlist Items": [{"Track ID": 1}]},
        {"Name": "Estrada", "Playlist Items": [{"Track ID": 2}, {"Track ID": 1}, {"Track ID": 99}, "x"]},
        {"Name": "Vazia", "Playlist Items": [{"Track ID": 3}]},
    ],
})
RHYTHMDB = b"""<?xml version="1.0"?>
<rhythmdb version="2.0">
  <entry type="song"><title>Outra</title><artist>X</artist><album>A</album><genre>Rock</genre>
    <date>730120</date><rating>4</rating><play-count>7</play-count><last-played>1700000000</last-played>
    <location>file:///home/eu/Musica/outra.flac</location></entry>
  <entry type="podcast-post"><title>Ep</title></entry>
  <entry type="song"><title>Sem par</title><location>file:///home/eu/x.mp3</location></entry>
</rhythmdb>"""
PLAYLISTS = b"""<?xml version="1.0"?>
<rhythmdb-playlists>
  <playlist name="Favoritas RB" type="static"><location>file:///home/eu/Musica/outra.flac</location></playlist>
  <playlist name="Auto" type="automatic"/>
</rhythmdb-playlists>"""
LIBRARY = [{"id": "a", "title": "Canção", "artist": "Banda", "filepath": "/musica/Canção.mp3", "filename": "Canção.mp3"},
           {"id": "b", "title": "Outra", "artist": "X", "filepath": "/musica/outra.flac"}]


class ParserTests(unittest.TestCase):
    def test_itunes(self):
        tracks, playlists = imp.parse_itunes(ITUNES)
        first = tracks[0]
        self.assertEqual((first["rating"], first["plays"], first["favorite"]), (4, 12, True))
        self.assertEqual(first["location"], "C:/Users/eu/Music/Canção.mp3")
        self.assertEqual(first["last_played"], "2025-05-01T12:00:00+00:00")
        self.assertEqual([p["name"] for p in playlists], ["Estrada", "Vazia"])
        self.assertEqual([t["title"] for t in playlists[0]["tracks"]], ["Outra", "Canção"])

    def test_rhythmbox(self):
        tracks, playlists = imp.parse_rhythmbox(RHYTHMDB, PLAYLISTS)
        self.assertEqual(len(tracks), 2)
        self.assertEqual((tracks[0]["rating"], tracks[0]["plays"], tracks[0]["year"]), (4, 7, "2000"))
        self.assertTrue(tracks[0]["last_played"].startswith("2023-11-14"))
        self.assertEqual([p["name"] for p in playlists], ["Favoritas RB"])

    def test_rejections(self):
        for call in (lambda: imp.parse_itunes(b"nada"), lambda: imp.parse_itunes(plistlib.dumps({"x": 1})),
                     lambda: imp.parse_rhythmbox(b"<x/>"), lambda: imp.parse_rhythmbox(b"<rhythmdb"),
                     lambda: imp.parse_rhythmbox(b'<!DOCTYPE x [<!ENTITY a "b">]><rhythmdb/>'),
                     lambda: imp.parse_rhythmbox(b"<!DOCTYPE rhythmdb><rhythmdb/>"),
                     lambda: imp.parse_itunes(b"x" * (imp.MAX_BYTES + 1))):
            with self.assertRaises(imp.LibraryImportError):
                call()
        self.assertEqual(imp.file_path("/plain/path.mp3"), "/plain/path.mp3")


class ApplyTests(StorageCase):
    def test_apply_is_idempotent_and_uses_mapping(self):
        select_user("alice")
        save_library(LIBRARY)
        tracks, playlists = imp.parse_itunes(ITUNES)
        summary = imp.apply_import(tracks, playlists, "C:/Users/eu/Music => /musica\n/Users/eu/Music => /musica")
        self.assertEqual((summary["matched"], summary["playlists"], len(summary["missing"])), (2, 1, 1))
        first, second = load_library()
        self.assertEqual((first["rating"], first["favorite"], first["imported_plays"]), (4, True, 12))
        self.assertEqual(second["rating"], 5)
        self.assertEqual(load_playlists()[0]["track_ids"], ["b", "a"])
        again = imp.apply_import(tracks, playlists)
        self.assertEqual(again["playlists"], 0)
        self.assertEqual(len(load_playlists()), 1)
        rb_tracks, rb_lists = imp.parse_rhythmbox(RHYTHMDB, PLAYLISTS)
        imp.apply_import(rb_tracks, rb_lists)
        self.assertEqual(load_library()[1]["imported_plays"], 7)


class ImportUITests(StorageCase):
    def test_tab_renders(self):
        select_user("alice")
        app = AppTest.from_string("from core.user_storage import select_user\nfrom ui.library_import import render_library_import\nselect_user('alice')\nrender_library_import()").run()
        self.assertTrue(app.button(key="libimport_button").disabled)
        app.radio(key="libimport_source").set_value("rhythmbox").run()
        self.assertEqual(len(app.exception), 0)
