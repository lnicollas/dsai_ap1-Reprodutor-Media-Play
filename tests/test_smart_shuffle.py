import unittest
from unittest.mock import patch

from hypothesis import given, strategies as st
from streamlit.testing.v1 import AppTest

from core import smart_shuffle as shuffle
from core.library import load_library, save_library
from core.player import AudioPlayer
from core.user_storage import select_user, user_directory
from storage_case import StorageCase
from ui import browser_player

tracks = st.lists(st.tuples(st.sampled_from("ABCDE"), st.sampled_from("xyz")), min_size=0, max_size=40).map(
    lambda rows: [{"id": f"t{i}", "artist": artist, "album": album} for i, (artist, album) in enumerate(rows)])


class ShuffleProperties(unittest.TestCase):
    @given(tracks, st.integers(0, 10 ** 6))
    def test_same_tracks_and_minimal_artist_repeats(self, items, seed):
        result = shuffle.smart_shuffle(items, seed=seed)
        self.assertEqual(sorted(t["id"] for t in result), sorted(t["id"] for t in items))
        self.assertLessEqual(shuffle.adjacent_repeats(result), shuffle.best_possible_repeats(items))

    def test_reproducible_and_favor_unplayed(self):
        items = [{"id": f"t{i}", "artist": "Banda"} for i in range(5)]
        self.assertEqual(shuffle.smart_shuffle(items, seed=3), shuffle.smart_shuffle(items, seed=3))
        first = shuffle.smart_shuffle(items, seed=1, plays={"t0": 9, "t1": 9, "t2": 9, "t3": 0, "t4": 9}, favor_unplayed=True)
        self.assertEqual(first[0]["id"], "t3")
        self.assertEqual(shuffle.best_possible_repeats([]), 0)


class BpmTests(StorageCase):
    def test_validation_and_order(self):
        for bad in (10, 300, "x", True, float("nan")):
            with self.assertRaises(ValueError):
                shuffle.validate_bpm(bad)
        items = [{"id": "a", "bpm": 128}, {"id": "b"}, {"id": "c", "bpm": 90.25}, {"id": "d", "bpm": "x"}]
        self.assertEqual([t["id"] for t in shuffle.by_bpm(items)], ["c", "a", "b", "d"])
        self.assertEqual([t["id"] for t in shuffle.by_bpm(items, descending=True)], ["a", "c", "b", "d"])

    def test_measured_value_never_overrides_manual(self):
        select_user("alice")
        save_library([{"id": "a"}])
        self.assertTrue(shuffle.set_bpm("a", 120))
        self.assertFalse(shuffle.set_bpm("a", 99, measured=True))
        self.assertFalse(shuffle.set_bpm("zz", 99))
        self.assertEqual(load_library()[0]["bpm"], 120)
        save_library([{"id": "b"}])
        state = {"identity": "alice"}
        with patch.object(browser_player.st, "session_state", state):
            browser_player._handle_extra({"kind": "transport", "bpm_measure": {"track_id": "b", "value": 133.3}})
            browser_player._handle_extra({"bpm_measure": {"track_id": "b", "value": "x"}})
        self.assertEqual((load_library()[0]["bpm"], load_library()[0]["bpm_source"]), (133.3, "measured"))


SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.library import load_library
from core.player import AudioPlayer
from ui.queue_editor import render_queue_editor
select_user("alice")
st.session_state.library = load_library()
if "player" not in st.session_state:
    player = AudioPlayer(browser=True)
    for track in st.session_state.library:
        player.enqueue(track)
    st.session_state.player = player
render_queue_editor(st.session_state.player)
'''


class QueueButtonsTests(StorageCase):
    def test_reorder_only_upcoming(self):
        select_user("alice")
        media = user_directory() / "media"
        media.mkdir(parents=True)
        library = []
        for i, bpm in enumerate((100, 160, 80, 120)):
            path = media / f"{i}.mp3"
            path.write_bytes(b"x")
            library.append({"id": f"t{i}", "title": f"T{i}", "artist": "AB"[i % 2], "bpm": bpm, "filepath": str(path)})
        save_library(library)
        app = AppTest.from_string(SCRIPT).run()
        app.button(key="queue_bpm_up").click().run()
        self.assertEqual([t["id"] for t in app.session_state.player.queue], ["t0", "t2", "t3", "t1"])
        app.button(key="queue_bpm_down").click().run()
        self.assertEqual([t["id"] for t in app.session_state.player.queue], ["t0", "t1", "t3", "t2"])
        app.button(key="queue_smart_shuffle").click().run()
        self.assertEqual(app.session_state.player.queue[0]["id"], "t0")
        self.assertEqual(len(app.exception), 0)
