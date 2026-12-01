import os
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import library, match_store, track_matching
from core.user_storage import reset_user, select_user, user_directory
from storage_case import StorageCase

APP = str(Path(__file__).resolve().parents[1] / "app.py")


class TrackMatchingUnitTests(unittest.TestCase):
    def test_exact_url_match_is_strong(self):
        source = {"id": "ext_1", "source_type": "external", "external_url": "https://open.spotify.com/track/123", "title": "My song", "artist": "Artist"}
        candidate = {"id": "ext_2", "source_type": "external", "external_url": "https://open.spotify.com/track/123", "title": "My song", "artist": "Artist"}
        result = track_matching.compare_tracks(source, candidate)
        self.assertTrue(result["strong"])
        self.assertEqual(result["score"], 100)
        self.assertTrue(result["url_match"])
        self.assertIsNone(result["conflict"])

    def test_fuzzy_exact_identity_with_duration_is_strong(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist", "album": "Album", "duration": 200}
        candidate = {"id": "ext_9", "source_type": "external", "external_url": "https://open.spotify.com/track/9", "title": "Song", "artist": "ARTIST", "album": "Álbum", "duration": 201}
        result = track_matching.compare_tracks(source, candidate)
        self.assertTrue(result["strong"])
        self.assertEqual(result["score"], 100)
        self.assertEqual(result["duration_delta"], 1)

    def test_version_conflict_blocks_strong(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song - Ao Vivo", "artist": "Artist", "duration": 200}
        candidate = {"id": "ext_9", "source_type": "external", "external_url": "https://open.spotify.com/track/9", "title": "Song - Remix", "artist": "Artist", "duration": 200}
        result = track_matching.compare_tracks(source, candidate)
        self.assertIsNotNone(result["conflict"])
        self.assertEqual(result["state"], "review")
        self.assertFalse(result["strong"])

    def test_duration_conflict_blocks_strong(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist", "duration": 200}
        candidate = {"id": "ext_9", "source_type": "external", "external_url": "https://open.spotify.com/track/9", "title": "Song", "artist": "Artist", "duration": 300}
        result = track_matching.compare_tracks(source, candidate)
        self.assertTrue(result["duration_conflict"])
        self.assertEqual(result["state"], "review")
        self.assertFalse(result["strong"])

    def test_identifier_conflict_marks_review(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist", "isrc": "ABC123"}
        candidate = {"id": "ext_9", "source_type": "external", "external_url": "https://open.spotify.com/track/9", "title": "Song", "artist": "Artist", "isrc": "XYZ789"}
        result = track_matching.compare_tracks(source, candidate)
        self.assertIsNotNone(result["conflict"])
        self.assertEqual(result["state"], "review")

    def test_equal_identifier_is_strong_evidence(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist", "isrc": "ABC123"}
        candidate = {"id": "ext_9", "source_type": "external", "external_url": "https://open.spotify.com/track/9", "title": "Song", "artist": "Artist", "isrc": "abc123"}
        result = track_matching.compare_tracks(source, candidate)
        self.assertEqual(result["score"], 98)
        self.assertIsNone(result["conflict"])

    def test_weak_candidates_are_missing(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Zzz", "artist": "Qqq"}
        candidate = {"id": "ext_9", "source_type": "external", "external_url": "https://open.spotify.com/track/9", "title": "Www", "artist": "Eee"}
        result = track_matching.compare_tracks(source, candidate)
        self.assertEqual(result["state"], "missing")
        self.assertLess(result["score"], 60)

    def test_ambiguous_when_top_candidates_tie(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist", "duration": 200}
        library_tracks = [
            {"id": "ext_a", "source_type": "external", "external_url": "https://open.spotify.com/track/1", "title": "Song", "artist": "Artist", "duration": 200},
            {"id": "ext_b", "source_type": "external", "external_url": "https://open.spotify.com/track/2", "title": "Song", "artist": "Artist", "duration": 200},
        ]
        ranked = track_matching.rank_matches(source, library_tracks)
        self.assertEqual(len(ranked["results"]), 2)
        self.assertEqual(ranked["results"][0]["state"], "ambiguous")
        self.assertFalse(ranked["results"][0]["strong"])

    def test_rank_matches_limits_and_reports_truncation(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist", "duration": 200}
        library_tracks = [
            {"id": f"ext_{index}", "source_type": "external", "external_url": f"https://open.spotify.com/track/{index}", "title": "Song", "artist": "Artist", "duration": 200}
            for index in range(7)
        ]
        ranked = track_matching.rank_matches(source, library_tracks, limit=5, pool=5)
        self.assertEqual(len(ranked["results"]), 5)
        self.assertTrue(ranked["truncated"])


class MatchStoreTests(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")

    def tearDown(self):
        select_user(None)
        super().tearDown()

    def test_decision_lifecycle_and_clear(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist"}
        source_key = match_store.source_key(source)
        self.assertIsNone(match_store.get_decision(source_key, "ext_9"))
        decision = match_store.record_decision(source_key, "ext_9", "confirmed", source_track=source, candidate={"id": "ext_9", "title": "Song", "artist": "Artist"})
        self.assertEqual(decision["state"], "confirmed")
        self.assertEqual(decision["candidate_id"], "ext_9")
        self.assertTrue(match_store.get_decision(source_key, "ext_9")["version"])
        self.assertIsNone(match_store.get_decision(source_key, "ext_other"))
        self.assertEqual(match_store.clear_decision(source_key), {})

    def test_decisions_are_isolated_per_account(self):
        source = {"id": "local_1", "source_type": "local", "filepath": "/tmp/song.mp3", "title": "Song", "artist": "Artist"}
        key = match_store.source_key(source)
        match_store.record_decision(key, "ext_9", "confirmed", source_track=source)
        token = select_user("bob")
        try:
            self.assertEqual(match_store.load_decisions(), {})
        finally:
            reset_user(token)


class TrackMatchingUiTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch("core.player.PYGAME_AVAILABLE", False))
        self.stack.callback(reset_user, select_user("link_test"))
        os.makedirs(str(user_directory() / "media"), exist_ok=True)

    def open_app(self, menu):
        app = AppTest.from_file(APP)
        app.session_state["identity"] = "link_test"
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        app.sidebar.radio[0].set_value(menu).run()
        self.assertEqual(len(app.exception), 0)
        return app

    def test_library_matching_panel_confirms_candidate(self):
        tracks = self.add_links()
        path = os.path.join(str(user_directory() / "media"), "local.mp3")
        with open(path, "wb") as file:
            file.write(b"mock audio")
        local = dict(tracks[0], id="local", source_type="local", filepath=path, title="Local song", duration_str="00:10", duration=10)
        library.save_library(tracks + [local])
        app = self.open_app("📚 Biblioteca de Mídias")
        app.selectbox(key="track_match_track").set_value("local").run()
        self.assertEqual(len(app.exception), 0)
        confirm_keys = [button.key for button in app.button if button.key and button.key.endswith("_confirm")]
        self.assertTrue(len(confirm_keys) > 0)
        app.button(key=confirm_keys[0]).click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(len(match_store.load_decisions()) > 0)


if __name__ == "__main__":
    unittest.main()
