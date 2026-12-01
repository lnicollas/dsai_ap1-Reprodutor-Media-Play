import json

from streamlit.testing.v1 import AppTest

from core import queue_memory as memory
from core.library import save_library
from core.player import AudioPlayer
from core.playlist import load_playlists
from core.preferences import save_preferences
from core.user_storage import select_user, user_directory
from storage_case import StorageCase


class MemoryCase(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")
        media = user_directory() / "media"
        media.mkdir(parents=True)
        self.library = []
        for name in ("a", "b", "c"):
            (media / f"{name}.mp3").write_bytes(b"x")
            self.library.append({"id": name, "title": name.upper(), "filepath": str(media / f"{name}.mp3")})
        save_library(self.library)
        self.player = AudioPlayer(browser=True)
        for track in self.library:
            self.player.enqueue(track)
        self.player.current_index = 1
        self.player._paused_at_pos = 42.26
        self.player.repeat_mode = "all"


class QueueMemoryTests(MemoryCase):
    def test_save_and_restore_paused(self):
        memory.save_last_queue(self.player)
        restored = AudioPlayer(browser=True)
        self.assertEqual(memory.restore_into(restored, self.library), (3, 0))
        self.assertEqual([t["id"] for t in restored.queue], ["a", "b", "c"])
        self.assertEqual((restored.current_index, restored._paused_at_pos, restored.repeat_mode), (1, 42.3, "all"))
        self.assertTrue(restored.is_paused)
        self.assertNotEqual(restored.queue[0]["_queue_id"], self.player.queue[0]["_queue_id"])

    def test_missing_tracks_bad_index_and_damaged_file(self):
        memory.save_last_queue(self.player)
        tracks, index, _, _, skipped = memory.load_last_queue(self.library[2:])
        self.assertEqual(([t["id"] for t in tracks], index, skipped), (["c"], 0, 2))
        self.assertIsNone(memory.load_last_queue([]))
        data = json.loads(memory._path().read_text(encoding="utf-8"))
        data.update(index="x", position="y", repeat="sempre", entries=data["entries"] + ["lixo"])
        memory._path().write_text(json.dumps(data), encoding="utf-8")
        _, index, position, repeat, skipped = memory.load_last_queue(self.library)
        self.assertEqual((index, position, repeat, skipped), (0, 0.0, "off", 1))
        memory._path().write_text("{", encoding="utf-8")
        self.assertIsNone(memory.restore_into(AudioPlayer(browser=True), self.library))
        memory.clear_last_queue()
        self.assertFalse(memory._path().exists())

    def test_podcast_entries_kept_when_file_exists(self):
        path = user_directory() / "podcasts" / "ep.mp3"
        path.parent.mkdir()
        path.write_bytes(b"x")
        self.player.enqueue({"id": "pod_1", "title": "Ep", "filepath": str(path), "podcast": True, "source_type": "local"})
        memory.save_last_queue(self.player)
        tracks = memory.load_last_queue(self.library)[0]
        self.assertTrue(tracks[-1]["podcast"])
        path.unlink()
        self.assertEqual(memory.load_last_queue(self.library)[4], 1)

    def test_save_queue_as_playlist(self):
        self.player.enqueue(self.library[0])
        playlist = memory.save_queue_as_playlist(self.player, "  Minha fila ")
        self.assertEqual((playlist["name"], playlist["track_ids"]), ("Minha fila", ["a", "b", "c"]))
        self.assertEqual(load_playlists()[0]["track_ids"], ["a", "b", "c"])
        for name in ("", "x" * 101):
            with self.assertRaises(ValueError):
                memory.save_queue_as_playlist(self.player, name)
        with self.assertRaises(ValueError):
            memory.save_queue_as_playlist(AudioPlayer(browser=True), "Vazia")


class AppRestoreTests(MemoryCase):
    def open(self):
        from pathlib import Path
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        app.session_state["identity"] = "alice"
        return app.run()

    def test_login_restores_and_discard_clears(self):
        memory.save_last_queue(self.player)
        app = self.open()
        self.assertEqual([t["id"] for t in app.session_state.player.queue], ["a", "b", "c"])
        self.assertTrue(any("restaurada" in info.value for info in app.info))
        app.button(key="queue_discard_restored").click().run()
        self.assertEqual(app.session_state.player.queue, [])
        select_user("alice")
        self.assertFalse(memory._path().exists())

    def test_preference_off_skips_restore(self):
        memory.save_last_queue(self.player)
        save_preferences({"restore_queue": False})
        self.assertEqual(self.open().session_state.player.queue, [])
