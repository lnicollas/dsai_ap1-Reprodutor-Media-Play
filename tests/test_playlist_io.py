import json
import unittest

from streamlit.testing.v1 import AppTest

from core import playlist_io as io
from core.library import save_library
from core.playlist import load_playlists
from core.user_storage import select_user
from storage_case import StorageCase

LIBRARY = [
    {"id": "a", "title": "Canção", "artist": "Banda", "album": "X", "duration": 125,
     "filepath": "/musica/rock/a.mp3", "filename": "a.mp3"},
    {"id": "b", "title": "Outra", "artist": "", "duration": 0, "filepath": "/musica/b.flac"},
    {"id": "l", "title": "Link", "artist": "Web", "source_type": "external",
     "external_url": "https://open.spotify.com/track/1"},
]


class ExportTests(unittest.TestCase):
    def test_m3u_pls_json_contents(self):
        m3u = io.export_playlist("Mix", LIBRARY, "m3u")
        self.assertTrue(m3u.startswith("#EXTM3U\n#PLAYLIST:Mix\n#EXTINF:125,Banda - Canção\n/musica/rock/a.mp3"))
        self.assertIn("#EXTINF:-1,Outra\n/musica/b.flac", m3u)
        pls = io.export_playlist("Mix", LIBRARY, "pls")
        self.assertIn("File3=https://open.spotify.com/track/1", pls)
        self.assertIn("NumberOfEntries=3\nVersion=2", pls)
        data = json.loads(io.export_playlist("Mix", LIBRARY, "json"))
        self.assertEqual((data["format"], data["name"], data["tracks"][2]["source_type"]), (io.JSON_FORMAT, "Mix", "external"))
        with self.assertRaises(ValueError):
            io.export_playlist("Mix", LIBRARY, "xspf")

    def test_round_trip_in_every_format(self):
        for kind in io.FORMATS:
            with self.subTest(kind=kind):
                name, entries = io.parse_playlist(io.export_playlist("Mix", LIBRARY, kind).encode(), f"mix.{kind}")
                found, missing = io.match_entries(entries, LIBRARY)
                self.assertEqual((found, missing), (["a", "b", "l"], []))
                self.assertEqual(name, "" if kind == "pls" else "Mix")


class ImportTests(unittest.TestCase):
    def test_path_mapping_longest_prefix_and_backslashes(self):
        mapping = io.parse_path_map("C:\\Musicas => /musica\nC:\\Musicas\\Rock => /musica/rock\n\n")
        entries = [{"location": "C:\\Musicas\\Rock\\a.mp3"}, {"location": "c:\\musicas\\b.flac"}]
        self.assertEqual(io.match_entries(entries, LIBRARY, mapping)[0], ["a", "b"])
        with self.assertRaises(ValueError):
            io.parse_path_map("sem seta")

    def test_filename_and_label_fallbacks_without_repeats(self):
        entries = [{"location": "/outro/lugar/A.MP3"}, {"location": "x.mp3", "title": "cancao", "artist": "BANDA"},
                   {"location": "nada.mp3", "title": "Nada"}, {"location": "", "title": ""},
                   {"location": "https://open.spotify.com/track/1#frag"}]
        found, missing = io.match_entries(entries, LIBRARY)
        self.assertEqual(found, ["a", "l"])
        self.assertEqual(len(missing), 2)

    def test_parse_detects_formats_and_rejects_bad_input(self):
        self.assertEqual(io.parse_playlist("[playlist]\nFile1=a.mp3\nTitle1=Banda - Canção")[1],
                         [{"location": "a.mp3", "artist": "Banda", "title": "Canção"}])
        self.assertEqual(io.parse_playlist("a.mp3\n# comentário\nb.mp3")[1], [{"location": "a.mp3"}, {"location": "b.mp3"}])
        for content, name in (("{bad", "x.json"), ('{"format": "outro"}', "x.json"), ("[outra]\nx=1", "x.pls"),
                              ("[playlist]\n[playlist", "x.pls"), (b"x" * (io.MAX_BYTES + 1), "x.m3u"),
                              ("\n".join(["a.mp3"] * (io.MAX_ENTRIES + 1)), "x.m3u")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                io.parse_playlist(content, name)


class WebAccountTests(StorageCase):
    def test_export_hides_server_paths_and_import_creates_playlist(self):
        select_user("alice")
        self.assertIn("\na.mp3\n", io.export_playlist("Mix", LIBRARY, "m3u"))
        playlist, missing = io.import_playlist(b"#EXTM3U\n#PLAYLIST:Nova\na.mp3\nnada.mp3\na.mp3", "x.m3u", LIBRARY)
        self.assertEqual((playlist["name"], playlist["track_ids"], len(missing)), ("Nova", ["a"], 1))
        self.assertEqual(load_playlists()[0]["track_ids"], ["a"])
        unnamed, _ = io.import_playlist(b"b.flac", "Minha lista.m3u", LIBRARY)
        self.assertEqual(unnamed["name"], "Minha lista")


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.library import load_library
from ui.playlist_io import render_playlist_export, render_playlist_import
select_user("alice")
render_playlist_import(load_library())
render_playlist_export({"id": "p", "name": "Mix/1"}, load_library())
'''


class PlaylistIOUITests(StorageCase):
    def test_export_buttons_render(self):
        select_user("alice")
        save_library(LIBRARY)
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(app.button(key="playlist_import_button").disabled)
        labels = [element.proto.label for element in app.get("download_button")]
        self.assertEqual(labels, ["⬇ M3U", "⬇ PLS", "⬇ JSON"])


if __name__ == "__main__":
    unittest.main()
