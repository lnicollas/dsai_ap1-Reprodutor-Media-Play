import os
from types import SimpleNamespace
from unittest.mock import patch

from core import library, navidrome_config as config, navidrome_library as remote
from core.user_storage import reset_user, select_user, user_directory
from storage_case import StorageCase

KEY = "chave-de-teste-com-32-caracteres"
CONNECTION = SimpleNamespace(
    server="https://music.example.org", username="ana", key_fingerprint="abc123",
    nonce="n", ciphertext="c", updated_at="",
)
RECORDS = [
    {"remote_id": "t1", "title": "Uma", "artist": "Ana", "album": "Álbum", "duration": 100},
    {"remote_id": "t2", "title": "Duas", "artist": "Ana", "album": "Álbum", "duration": 200},
]


class NavidromeLibraryTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.dict(os.environ, MEDIA_PLAY_CREDENTIAL_KEY=KEY))
        token = select_user("alice")
        self.addCleanup(reset_user, token)

    def test_import_is_stable_idempotent_and_isolated(self):
        first = remote.import_tracks(RECORDS, CONNECTION)
        self.assertEqual(first["imported"], (remote.track_id("abc123", "t1"), remote.track_id("abc123", "t2")))
        second = remote.import_tracks(RECORDS, CONNECTION)
        self.assertEqual(second["imported"], ())
        self.assertEqual(second["reused"], first["imported"])
        self.assertEqual(len(library.load_library()), 2)
        self.assertEqual(len(remote.imported_tracks(CONNECTION)), 2)

        other = select_user("bob")
        try:
            self.assertEqual(remote.imported_tracks(CONNECTION), [])
            remote.import_tracks([RECORDS[0]], CONNECTION)
            self.assertEqual(len(library.load_library()), 1)
        finally:
            reset_user(other)
        self.assertEqual(len(library.load_library()), 2)

    def test_import_rejects_too_many_records(self):
        with self.assertRaises(remote.LibraryError) as error:
            remote.import_tracks([{"remote_id": str(i)} for i in range(remote.MAX_IMPORT + 1)], CONNECTION)
        self.assertEqual(str(error.exception), remote.MSG_TOO_MANY)
        self.assertEqual(library.load_library(), [])

    def test_preview_categories_and_conflicts(self):
        remote.import_tracks(RECORDS, CONNECTION)
        changed = [{**RECORDS[0], "title": "Uma (remaster)"}]
        preview = remote.preview_sync(changed, CONNECTION)
        self.assertEqual(len(preview.added), 0)
        self.assertEqual(len(preview.changed), 1)
        self.assertEqual(len(preview.removed), 1)
        self.assertEqual(preview.total(), 2)

        current = library.load_library()
        current[0]["title"] = "Edição local"
        library.save_library(current)
        preview = remote.preview_sync(changed, CONNECTION)
        self.assertEqual(len(preview.conflict), 1)
        self.assertEqual(len(preview.changed), 0)

    def test_apply_only_approved_changes(self):
        remote.import_tracks(RECORDS, CONNECTION)
        changed = {**RECORDS[0], "title": "Uma (remaster)"}
        added = {"remote_id": "t3", "title": "Tres", "artist": "B", "album": "C", "duration": 30}
        preview = remote.preview_sync([changed, added], CONNECTION)
        result = remote.apply_sync(preview, {"records": [changed, added], "changed": [preview.changed[0]["id"]]}, CONNECTION)
        self.assertEqual((result["added"], result["changed"], result["removed"]), (0, 1, 0))
        tracks = {item["remote_id"]: item for item in remote.imported_tracks(CONNECTION)}
        self.assertEqual(tracks["t1"]["title"], "Uma (remaster)")
        self.assertNotIn("t3", tracks)
        self.assertIn("t2", tracks)

        result = remote.apply_sync(preview, {"records": [added], "added": ["t3"], "removed": [preview.removed[0]["id"]]}, CONNECTION)
        self.assertEqual((result["added"], result["removed"]), (1, 1))
        tracks = {item["remote_id"]: item for item in remote.imported_tracks(CONNECTION)}
        self.assertEqual(set(tracks), {"t1", "t3"})

    def test_conflict_needs_explicit_approval(self):
        remote.import_tracks(RECORDS[:1], CONNECTION)
        current = library.load_library()
        current[0]["title"] = "Edição local"
        library.save_library(current)
        record = {**RECORDS[0], "title": "Remaster"}
        preview = remote.preview_sync([record], CONNECTION)
        remote.apply_sync(preview, {"records": [record], "changed": [preview.conflict[0]["id"]]}, CONNECTION)
        self.assertEqual(remote.imported_tracks(CONNECTION)[0]["title"], "Edição local")
        remote.apply_sync(preview, {"records": [record], "conflict": [preview.conflict[0]["id"]]}, CONNECTION)
        self.assertEqual(remote.imported_tracks(CONNECTION)[0]["title"], "Remaster")

    def test_playlist_keeps_order_and_pending_positions(self):
        remote.import_tracks(RECORDS, CONNECTION)
        tracks = [{"remote_id": "t2"}, {"remote_id": "missing"}, {"remote_id": "t1"}]
        result = remote.import_playlist({"remote_id": "p1", "name": "Remota"}, tracks, CONNECTION)
        self.assertEqual(result.resolved, 2)
        self.assertEqual(result.pending, [{"position": 2, "remote_id": "missing"}])
        self.assertEqual(result.playlist["track_ids"], [
            remote.track_id("abc123", "t2"), remote.track_id("abc123", "t1"),
        ])
        again = remote.import_playlist({"remote_id": "p1", "name": "Outro nome"}, tracks, CONNECTION)
        self.assertEqual(again.playlist["id"], result.playlist["id"])
        self.assertEqual(again.playlist["name"], "Remota")

    def test_disconnect_keeps_local_audio_and_playlists(self):
        remote.import_tracks(RECORDS, CONNECTION)
        media = user_directory() / "media"
        media.mkdir(parents=True, exist_ok=True)
        audio = media / "local.mp3"
        audio.write_bytes(b"audio")
        tracks = library.load_library()
        tracks.append({"id": "local1", "source_type": "local", "filepath": str(audio), "title": "Local"})
        library.save_library(tracks)
        remote.import_playlist({"remote_id": "p1", "name": "Remota"}, [{"remote_id": "t1"}], CONNECTION)
        config.save_connection("https://music.example.org", "ana", "segredo-muito-forte")

        remote.clear_associations()
        self.assertIsNone(config.load_connection())
        self.assertTrue(audio.exists())
        self.assertEqual(len(library.load_library()), 3)
        self.assertEqual(len(__import__("core.playlist", fromlist=["load_playlists"]).load_playlists()), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
