from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import bookmarks, lyrics
from core.audio_settings import validate_settings
from core.user_storage import select_user
from storage_case import StorageCase
from ui import browser_player


class BookmarkTests(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")

    def test_add_list_rename_delete(self):
        late = bookmarks.add_bookmark("t1", 90.456, "  Refrão   final ")
        early = bookmarks.add_bookmark("t1", 10)
        self.assertEqual([m["position"] for m in bookmarks.track_bookmarks("t1")], [10, 90.46])
        self.assertEqual(late["name"], "Refrão final")
        self.assertTrue(bookmarks.rename_bookmark("t1", early["id"], "Início"))
        self.assertFalse(bookmarks.rename_bookmark("t1", "nada", "x"))
        self.assertTrue(bookmarks.delete_bookmark("t1", early["id"]))
        self.assertTrue(bookmarks.delete_bookmark("t1", late["id"]))
        self.assertEqual(bookmarks.load_bookmarks(), {})

    def test_validation_limits_and_isolation(self):
        for args in (("../x", 1), ("t", -1), ("t", "x"), ("t", 1, "n" * 81)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                bookmarks.add_bookmark(*args)
        for _ in range(bookmarks.LIMIT):
            bookmarks.add_bookmark("t", 1)
        with self.assertRaisesRegex(ValueError, "Limite"):
            bookmarks.add_bookmark("t", 1)
        select_user("bob")
        self.assertEqual(bookmarks.track_bookmarks("t"), [])
        bookmarks._path().parent.mkdir(parents=True, exist_ok=True)
        bookmarks._path().write_text("[1]", encoding="utf-8")
        self.assertEqual(bookmarks.load_bookmarks(), {})


class LyricsBuilderTests(StorageCase):
    def test_stamps_build_and_round_trip(self):
        self.assertEqual(lyrics.format_stamp(65.237), "01:05.24")
        self.assertEqual(lyrics.format_stamp(-3), "00:00.00")
        self.assertEqual(lyrics.parse_stamp("01:05.5"), 65.5)
        for bad in ("1:75", "abc", "10"):
            with self.assertRaises(ValueError):
                lyrics.parse_stamp(bad)
        lines = [{"time": 1.5, "text": "Um"}, {"time": None, "text": "Livre"}, {"time": 62.25, "text": "Dois\nlinhas"}]
        text = lyrics.build_lrc(lines, "Título", "Banda")
        self.assertTrue(text.startswith("[ti:Título]\n[ar:Banda]\n[00:01.50]Um\nLivre\n"))
        parsed = lyrics.parse_lrc(text)
        self.assertEqual([(l["time"], l["text"]) for l in parsed["lines"]], [(1.5, "Um"), (62.25, "Dois linhas")])

    def test_shift_text_and_stamps(self):
        lines = lyrics.lines_from_text("  a \n\n b ")
        self.assertEqual([l["text"] for l in lines], ["a", "b"])
        marked = lyrics.apply_stamps(lines, [3.456, "x"])
        self.assertEqual([l["time"] for l in marked], [3.46, None])
        self.assertEqual([l["time"] for l in lyrics.shift_lines(marked, -5)], [0, None])

    def test_visualizer_setting(self):
        self.assertEqual(validate_settings({"visualizer": "both"})["visualizer"], "both")
        with self.assertRaises(ValueError):
            validate_settings({"visualizer": "laser"})


class ComponentEventTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.state = {"identity": "alice"}
        session = patch.object(browser_player.st, "session_state", self.state)
        session.start()
        self.addCleanup(session.stop)
        select_user("alice")

    def test_bookmark_event(self):
        browser_player._handle_extra({"kind": "bookmark", "bookmark": {"track_id": "t1", "position": 12}})
        self.assertEqual(bookmarks.track_bookmarks("t1")[0]["position"], 12)
        self.assertEqual(self.state["player_notice"], "Marcador salvo.")
        browser_player._handle_extra({"kind": "bookmark", "bookmark": {"track_id": "../", "position": 1}})
        self.assertEqual(self.state["history_error"], "Faixa inválida.")

    def test_lyrics_sync_flow(self):
        with self.assertRaises(ValueError):
            browser_player.start_lyrics_sync("t1", [])
        browser_player.start_lyrics_sync("t1", [{"time": None, "text": "A"}, {"time": None, "text": "B"}])
        request = browser_player._sync_request()
        self.assertEqual((request["track_id"], request["lines"]), ("t1", ["A", "B"]))
        browser_player._handle_extra({"kind": "lyrics_sync", "lyrics_sync": {"track_id": "t1", "stamps": [1, 2.5, 9]}})
        saved = lyrics.track_lyrics({"id": "t1"})
        self.assertEqual([(l["time"], l["text"]) for l in saved["lines"]], [(1, "A"), (2.5, "B")])
        self.assertIsNone(browser_player._sync_request())
        browser_player.start_lyrics_sync("t1", [{"time": None, "text": "A"}])
        browser_player._handle_extra({"kind": "lyrics_sync_cancel", "lyrics_sync": {"track_id": "t1"}})
        self.assertIsNone(browser_player._sync_request())
        browser_player.cancel_lyrics_sync()


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.player import AudioPlayer
from ui.lyrics_editor import render_lyrics_editor
from ui.bookmarks import render_bookmarks
select_user("alice")
if "player" not in st.session_state:
    st.session_state.player = AudioPlayer(browser=True)
track = {"id": "t1", "title": "Faixa", "artist": "Banda", "filepath": ""}
render_lyrics_editor(track)
render_bookmarks(st.session_state.player, track)
'''


class EditorUITests(StorageCase):
    def test_paste_shift_save_and_sync(self):
        select_user("alice")
        app = AppTest.from_string(UI_SCRIPT).run()
        app.text_area(key="lyrics_editor_t1_paste").input("Linha um\nLinha dois").run()
        app.button(key="lyrics_editor_t1_use").click().run()
        app.button(key="lyrics_editor_t1_save").click().run()
        select_user("alice")
        self.assertEqual(len(lyrics.track_lyrics({"id": "t1"})["lines"]), 2)
        app.button(key="lyrics_editor_t1_sync").click().run()
        self.assertEqual(app.session_state["lyrics_sync_job"]["track_id"], "t1")
        self.assertTrue(any("Modo sincronizar" in info.value for info in app.info))
        app.button(key="lyrics_editor_t1_sync_cancel").click().run()
        self.assertNotIn("lyrics_sync_job", app.session_state)
        self.assertEqual(len(app.exception), 0)

    def test_bookmarks_rename_go_delete(self):
        select_user("alice")
        mark = bookmarks.add_bookmark("t1", 30)
        app = AppTest.from_string(UI_SCRIPT).run()
        app.text_input(key=f"bookmark_name_{mark['id']}").input("Solo").run()
        app.button(key=f"bookmark_rename_{mark['id']}").click().run()
        select_user("alice")
        self.assertEqual(bookmarks.track_bookmarks("t1")[0]["name"], "Solo")
        app.button(key=f"bookmark_go_{mark['id']}").click().run()
        app.button(key=f"bookmark_delete_{mark['id']}").click().run()
        select_user("alice")
        self.assertEqual(bookmarks.track_bookmarks("t1"), [])
