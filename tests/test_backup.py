import hashlib
from io import BytesIO
import json
import uuid
import zipfile

from core import backup
from core.library import load_library, save_library
from core.listening_history import history_path, history_state
from core.lyrics import save_lyrics, track_lyrics
from core.playlist import create_playlist, load_playlists
from core.user_storage import atomic_json, select_user, user_directory
from storage_case import StorageCase


def zip_with(files, manifest=None):
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        listed = {}
        for name, data in files.items():
            archive.writestr(name, data)
            listed[name] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        archive.writestr("manifest.json", json.dumps(manifest or {"format": backup.FORMAT, "version": 1, "files": listed}))
    return buffer.getvalue()


class BackupCase(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")
        media = user_directory() / "media"
        media.mkdir(parents=True)
        (media / "song.mp3").write_bytes(b"audio")
        save_library([{"id": "a", "title": "A", "filepath": str(media / "song.mp3")}])
        create_playlist("Mix")
        save_lyrics("a", "[00:01]Oi")
        state = history_state()
        state["events"] = [{"attempt_id": "e1", "track_id": "a", "played_at": "2026-11-01T10:00:00+00:00"}]
        atomic_json(history_path(), state)


class RoundTripTests(BackupCase):
    def test_backup_without_and_with_media(self):
        names = set(zipfile.ZipFile(BytesIO(backup.create_backup())).namelist())
        self.assertIn("library.json", names)
        self.assertNotIn("media/song.mp3", names)
        manifest, files = backup.read_backup(backup.create_backup(include_media=True))
        self.assertIn("media/song.mp3", files)
        self.assertEqual(manifest["counts"], {"tracks": 1, "playlists": 1, "plays": 1})

    def test_restore_into_other_account_relocates_paths(self):
        content = backup.create_backup(include_media=True)
        select_user("bob")
        backup.restore_backup(content, "replace")
        track = load_library()[0]
        self.assertTrue(track["filepath"].startswith(str(user_directory())))
        self.assertEqual(track_lyrics(track)["lines"][0]["text"], "Oi")
        self.assertEqual(len(history_state()["events"]), 1)

    def test_merge_does_not_duplicate(self):
        content = backup.create_backup()
        save_library(load_library() + [{"id": "b", "title": "B"}])
        backup.restore_backup(content, "merge")
        self.assertEqual([t["id"] for t in load_library()], ["a", "b"])
        self.assertEqual(len(load_playlists()), 1)
        self.assertEqual(len(history_state()["events"]), 1)
        select_user("carol")
        backup.restore_backup(content, "merge")
        self.assertEqual(len(load_library()), 1)

    def test_replace_drops_current_data(self):
        content = backup.create_backup()
        create_playlist("Nova")
        backup.restore_backup(content, "replace")
        self.assertEqual([p["name"] for p in load_playlists()], ["Mix"])
        with self.assertRaises(backup.BackupError):
            backup.restore_backup(content, "sobrescrever")


class SafetyTests(BackupCase):
    def assertRejected(self, content, message):
        with self.assertRaisesRegex(backup.BackupError, message):
            backup.restore_backup(content)
        self.assertEqual(load_library()[0]["id"], "a")

    def test_rejects_unsafe_entries(self):
        self.assertRejected(b"not a zip", "zip válido")
        self.assertRejected(zip_with({"../x.json": b"{}"}), "Caminho")
        self.assertRejected(zip_with({"secret.txt": b"x"}), "não esperado")
        self.assertRejected(zip_with({}, {"format": "outro"}), "compatível")
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("library.json", "[]")
        self.assertRejected(buffer.getvalue(), "manifest")

    def test_rejects_checksum_list_and_json_errors(self):
        good = zip_with({"library.json": b"[]"})
        tampered = BytesIO()
        with zipfile.ZipFile(BytesIO(good)) as source, zipfile.ZipFile(tampered, "w") as target:
            target.writestr("manifest.json", source.read("manifest.json"))
            target.writestr("library.json", b"[1]")
        self.assertRejected(tampered.getvalue(), "corrompido")
        self.assertRejected(zip_with({"library.json": b"[]"}, {"format": backup.FORMAT, "version": 1, "files": {}}), "não confere")
        self.assertRejected(zip_with({"library.json": b"{"}), "JSON inválido")
        self.assertRejected(zip_with({"library.json": b"[1]"}), "Faixa inválida")
        self.assertRejected(zip_with({"history.json": b"[]"}), "history")
        self.assertRejected(zip_with({"playlists.json": b"{}"}), "playlists")

    def test_rejects_zip_bomb_and_symlink(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("media/big.mp3", b"\0" * (3 * 1024 * 1024))
            info = zipfile.ZipInfo("covers/link.png")
            info.external_attr = 0o120777 << 16
            archive.writestr(info, "target")
        with self.assertRaisesRegex(backup.BackupError, "zip bomb|simbólicos"):
            backup.read_backup(buffer.getvalue())
        bomb = BytesIO()
        with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("media/big.mp3", b"\0" * (3 * 1024 * 1024))
        self.assertRejected(bomb.getvalue(), "zip bomb")

    def test_requires_account(self):
        select_user(None)
        with self.assertRaises(backup.BackupError):
            backup.create_backup()
