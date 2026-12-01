from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

from streamlit.testing.v1 import AppTest

from core import recommendations as rec
from core.library import save_library
from core.listening_history import history_path, history_state
from core.playlist import save_playlists
from core.user_storage import atomic_json, select_user, reset_user

NOW = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)


def track(identity, **values):
    return dict({"id": identity, "title": identity.upper(), "artist": "Artista Desconhecido",
                 "album": "Album Desconhecido", "genre": "Genero Desconhecido", "duration": 0,
                 "filepath": f"/{identity}.mp3"}, **values)


def play(identity, when):
    return {"attempt_id": uuid.uuid4().hex, "track_id": identity, "played_at": when.isoformat()}


LIBRARY = [
    track("a", artist="Banda", album="Disco", genre="Rock", duration=200),
    track("b", artist="Banda", album="Disco", genre="Rock", duration=210),
    track("c", artist="Outra", genre="Rock", duration=400),
    track("d"),
    track("link", source_type="external", external_url="https://example.org/x"),
]


class ListTests(unittest.TestCase):
    def test_most_played_ignores_missing_and_external_tracks(self):
        events = [play("a", NOW), play("b", NOW - timedelta(days=1)), play("b", NOW - timedelta(days=2)),
                  play("gone", NOW), play("link", NOW), play("c", NOW - timedelta(hours=1)), play("a", NOW - timedelta(days=9))]
        rows = rec.most_played(events, LIBRARY)
        self.assertEqual([row["track"]["id"] for row in rows], ["a", "b", "c"])
        self.assertEqual(rows[0]["plays"], 2)
        self.assertEqual(rows[0]["last_played"], NOW.isoformat())
        self.assertEqual(len(rec.most_played(events, LIBRARY, limit=1)), 1)

    def test_forgotten_window_and_never_played(self):
        events = [play("a", NOW - timedelta(days=40)), play("a", NOW - timedelta(days=50)),
                  play("b", NOW - timedelta(days=35)), play("c", NOW - timedelta(days=2))]
        rows = rec.forgotten(events, LIBRARY, now=NOW)
        self.assertEqual([(row["track"]["id"], row["plays"], row["days_ago"]) for row in rows], [("a", 2, 40), ("b", 1, 35)])
        self.assertEqual([row["track"]["id"] for row in rec.forgotten(events, LIBRARY, days=38, now=NOW)], ["a"])
        self.assertEqual([t["id"] for t in rec.never_played(events, LIBRARY)], ["d"])
        for days in (6, 366, True, "30"):
            with self.subTest(days=days), self.assertRaises(ValueError):
                rec.forgotten(events, LIBRARY, days=days, now=NOW)


class SimilarTests(unittest.TestCase):
    def test_metadata_scores_and_reasons(self):
        rows = rec.similar_to("a", LIBRARY)
        self.assertEqual(rows[0]["track"]["id"], "b")
        self.assertEqual(rows[0]["score"], 8)
        self.assertEqual(rows[0]["reasons"], ["mesmo artista", "mesmo álbum", "mesmo gênero", "duração parecida"])
        self.assertEqual([(r["track"]["id"], r["score"]) for r in rows[1:]], [("c", 2)])

    def test_unknown_metadata_does_not_count(self):
        self.assertEqual(rec.similar_to("d", LIBRARY), [])
        with self.assertRaises(ValueError):
            rec.similar_to("link", LIBRARY)

    def test_playlists_and_sequences_are_capped(self):
        playlists = [{"name": f"P{i}", "track_ids": ["d", "c"]} for i in range(5)]
        playlists.append({"name": "Rock", "type": "smart", "definition": {
            "match": "all", "rules": [{"field": "genre", "operator": "equals", "value": "Rock"}]}})
        playlists.append({"name": "Quebrada", "type": "smart", "definition": {"rules": []}})
        events = []
        for day in range(5):
            start = NOW - timedelta(days=day)
            events += [play("d", start), play("c", start + timedelta(minutes=4))]
        events.append(play("c", NOW + timedelta(hours=5)))
        rows = {row["track"]["id"]: row for row in rec.similar_to("d", LIBRARY, playlists, events)}
        self.assertEqual(rows["c"]["score"], 6)
        self.assertIn("ouvidas em sequência 5x", rows["c"]["reasons"])
        smart = rec.similar_to("a", LIBRARY, playlists)
        self.assertIn("na playlist inteligente Rock", smart[0]["reasons"])


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.player import AudioPlayer
from ui.discover import render_discover
select_user("alice")
if "player" not in st.session_state:
    st.session_state.player = AudioPlayer(browser=True)
render_discover(st.session_state.player)
'''


class DiscoverUITests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, MEDIA_PLAY_DATA=directory.name)
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(reset_user, select_user("alice"))
        folder = history_path().parent
        folder.mkdir(parents=True, exist_ok=True)
        library = []
        for item in LIBRARY[:4]:
            path = Path(folder) / f"{item['id']}.mp3"
            path.write_bytes(b"fixture")
            library.append(dict(item, filepath=str(path)))
        save_library(library)
        save_playlists([])
        state = history_state()
        state["events"] = [play("a", datetime.now(timezone.utc)), play("b", datetime.now(timezone.utc) - timedelta(days=60))]
        atomic_json(history_path(), state)

    def test_tabs_render_and_enqueue(self):
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertEqual(len(app.exception), 0)
        captions = " ".join(caption.value for caption in app.caption)
        self.assertIn("há 60 dias", captions)
        self.assertIn("Pontuação 8: mesmo artista", captions)
        app.button(key="top_enqueue_a").click().run()
        self.assertEqual(app.session_state.player.queue[0]["id"], "a")
        app.button(key="similar_play_b").click().run()
        self.assertTrue(app.session_state.player.is_playing)
