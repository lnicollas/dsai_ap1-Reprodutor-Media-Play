from pathlib import Path
import unittest
import uuid

from streamlit.testing.v1 import AppTest

from core import file_organizer as organizer, library_cleanup as cleanup
from core.library import load_library, save_library
from core.listening_history import history_path, history_state
from core.lyrics import save_lyrics, track_lyrics
from core.playlist import create_playlist, load_playlists, reorder_playlist_tracks
from core.user_storage import atomic_json, select_user, user_directory
from storage_case import StorageCase


class AccountMedia(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")
        self.media = user_directory() / "media"
        self.media.mkdir(parents=True)

    def track(self, identity, content=b"x", **values):
        path = self.media / f"{identity}.mp3"
        path.write_bytes(content)
        return dict({"id": identity, "title": identity.upper(), "artist": "Banda", "album": "Disco",
                     "duration": 100, "format": "mp3", "filepath": str(path)}, **values)


class DuplicateTests(AccountMedia):
    def test_three_kinds_and_best_choice(self):
        library = [
            self.track("a", b"same"), self.track("b", b"same", favorite=True),
            self.track("c", b"c1", title="Canção", duration=200), self.track("d", b"d1", title="cancao", duration=201.5),
            self.track("e", b"e1", title="Canção", duration=260),
            {"id": "l1", "title": "L", "source_type": "external", "external_url": "https://example.org/x"},
            {"id": "l2", "title": "L2", "source_type": "external", "external_url": "https://EXAMPLE.org/x#y"},
            self.track("u", b"u1", title="Sem", artist="Artista Desconhecido"),
            self.track("v", b"v1", title="Sem", artist="Artista Desconhecido"),
        ]
        groups = {group["kind"]: group for group in cleanup.find_duplicates(library)}
        self.assertEqual(groups["content"]["keep"], "b")
        self.assertEqual({t["id"] for t in groups["song"]["tracks"]}, {"c", "d"})
        self.assertEqual({t["id"] for t in groups["link"]["tracks"]}, {"l1", "l2"})
        self.assertEqual(len(cleanup.find_duplicates(library)), 3)

    def test_merge_moves_playlists_favorite_lyrics_and_history(self):
        library = [self.track("a", b"1"), self.track("b", b"2", favorite=True, gain_db=3), self.track("c", b"3")]
        save_library(library)
        playlist = create_playlist("Mix")
        reorder_playlist_tracks(playlist["id"], ["b", "c", "a"])
        save_lyrics("b", "[00:01]Letra")
        state = history_state()
        state["events"] = [{"attempt_id": uuid.uuid4().hex, "track_id": "b", "played_at": "2026-11-01T10:00:00+00:00"}]
        atomic_json(history_path(), state)
        result = cleanup.merge_duplicates("a", ["b"], delete_files=True)
        self.assertEqual((result["removed"], result["deleted_files"]), (1, 1))
        kept = load_library()[0]
        self.assertEqual((kept["favorite"], kept["gain_db"], kept["merged_ids"]), (True, 3, ["b"]))
        self.assertEqual(load_playlists()[0]["track_ids"], ["a", "c"])
        self.assertEqual(track_lyrics(kept)["lines"][0]["text"], "Letra")
        event = history_state()["events"][0]
        self.assertEqual((event["track_id"], event["original_track_id"]), ("a", "b"))
        self.assertFalse((self.media / "b.mp3").exists())
        for args in (("a", []), ("zz", ["c"]), ("a", ["zz"])):
            with self.assertRaises(ValueError):
                cleanup.merge_duplicates(*args)


class CleanupTests(AccountMedia):
    def test_missing_orphans_and_outside_playlists(self):
        library = [self.track("a"), self.track("b")]
        (self.media / "b.mp3").unlink()
        (self.media / "solto.mp3").write_bytes(b"x")
        covers = user_directory() / "covers"
        covers.mkdir()
        (covers / "velha.png").write_bytes(b"x")
        save_library(library)
        self.assertEqual([t["id"] for t in cleanup.missing_files(library)], ["b"])
        orphans = cleanup.orphan_media(library) + cleanup.orphan_covers(library)
        self.assertEqual(sorted(p.name for p in orphans), ["solto.mp3", "velha.png"])
        self.assertEqual(len(cleanup.outside_playlists(library, [{"track_ids": ["a"]}])), 1)
        self.assertEqual(cleanup.remove_missing(), 1)
        self.assertEqual(cleanup.delete_orphans(orphans + [self.media / "a.mp3"]), 2)
        self.assertTrue((self.media / "a.mp3").exists())


class PatternTests(unittest.TestCase):
    def test_render_and_clean(self):
        track = {"title": 'Ação: "1"?', "artist": "A/B", "album": "Álbum Desconhecido", "track_number": "3/10",
                 "year": "1999-01-01", "filepath": "/x/a.FLAC"}
        self.assertEqual(str(organizer.render_path(track, "{album_artist}/{album}/{track} - {title}")),
                         "A_B/Desconhecido/03 - Ação_ _1__.flac")
        self.assertEqual(str(organizer.render_path(track, "{year}/{format}/{title}")), "1999/flac/Ação_ _1__.flac")
        self.assertEqual(organizer.clean_part("CON"), "_CON")
        self.assertEqual(organizer.clean_part(" .. "), "Desconhecido")
        self.assertEqual(len(organizer.clean_part("x" * 300)), organizer.MAX_PART)
        for pattern in ("", "{artist}", "{nada}/{title}", "../{title}", "a\\{title}"):
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                organizer.validate_pattern(pattern)


class OrganizerTests(AccountMedia):
    def test_plan_and_apply_moves_files(self):
        library = [self.track("a", track_number="1"), self.track("b", title="A"),
                   self.track("c", title="Fora"), self.track("d")]
        outside = Path(self.root) / "fora.mp3"
        outside.write_bytes(b"x")
        library[2]["filepath"] = str(outside)
        (self.media / "d.mp3").unlink()
        Path(library[0]["filepath"]).with_suffix(".lrc").write_text("[00:01]x", encoding="utf-8")
        save_library(library)
        rows = {row["track_id"]: row for row in organizer.plan(library, "{artist}/{title}")}
        self.assertEqual((rows["a"]["status"], rows["b"]["status"]), ("move", "conflict"))
        self.assertTrue(rows["b"]["new"].endswith("A (2).mp3"))
        # Na conta web, arquivo fora da pasta da conta nem é acessível: aparece como ausente.
        self.assertEqual((rows["c"]["status"], rows["d"]["status"]), ("missing", "missing"))
        select_user(None)
        legacy = organizer.plan([dict(library[2])], "{title}", root=self.media)
        self.assertEqual(legacy[0]["status"], "outside")
        select_user("alice")
        results = organizer.apply("{artist}/{title}")
        self.assertTrue(all(row["ok"] for row in results))
        moved = {t["id"]: t for t in load_library()}
        self.assertEqual(Path(moved["a"]["filepath"]), self.media / "Banda" / "A.mp3")
        self.assertTrue((self.media / "Banda" / "A.lrc").exists())
        self.assertEqual(organizer.plan(load_library(), "{artist}/{title}")[0]["status"], "same")
        self.assertEqual(organizer.apply("{artist}/{title}"), [])
        organizer.apply("{title}")
        self.assertFalse((self.media / "Banda").exists())


UI_SCRIPT = '''
from core.user_storage import select_user
from ui.organize import render_organize
select_user("alice")
render_organize()
'''


class OrganizeUITests(AccountMedia):
    def test_tabs_scan_merge_and_organize(self):
        save_library([self.track("a", b"same"), self.track("b", b"same")])
        app = AppTest.from_string(UI_SCRIPT).run()
        app.button(key="dup_scan").click().run()
        merge = next(button for button in app.button if button.key.startswith("dup_merge_"))
        merge.click().run()
        self.assertEqual(len(app.session_state.library), 1)
        app.button(key="organizer_apply").click().run()
        self.assertTrue(any("organizado" in item.value for item in app.success))
        self.assertEqual(len(app.exception), 0)
