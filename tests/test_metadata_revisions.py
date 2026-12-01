from io import BytesIO
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from PIL import Image

from core import library, metadata_revisions as revisions, tag_editor
from core.audio_formats import read_audio_tags
from core.user_storage import reset_user, select_user, user_directory
from audio_fixture import AudioFixtures
from storage_case import StorageCase


VALUES = {"artist": "Banda Nova", "year": "2024"}
IDENTIFIERS = {"musicbrainz_recording_id": "8f2b0e6c-4a6a-4d2e-8f55-4a7c6f0f1b22"}


def image():
    output = BytesIO()
    Image.new("RGB", (80, 80), "green").save(output, format="PNG")
    return output.getvalue()


class RevisionTests(StorageCase):
    def setUp(self):
        super().setUp()
        token = select_user("alice")
        self.addCleanup(reset_user, token)
        fixtures = AudioFixtures()
        fixtures.setUp()
        self.addCleanup(fixtures.doCleanups)
        folder = user_directory() / "media"
        folder.mkdir(parents=True, exist_ok=True)
        self.path = str(Path(fixtures.write("song.mp3")).replace(folder / "song.mp3"))
        tag_editor.write_verified(self.path, {"title": "Original", "artist": "Velho"})
        library.save_library([{
            "id": "a", "title": "Original", "artist": "Velho", "album": "", "album_artist": "",
            "year": "", "cover_path": "", "filepath": self.path, "favorite": True, "gain_db": 2,
        }])
        self.original = Path(self.path).read_bytes()

    def track(self):
        return next(item for item in library.load_library() if item["id"] == "a")

    def test_apply_and_undo_restore_bytes_tags_and_cover_absence(self):
        revision = revisions.prepare_revision("a", VALUES, image(), IDENTIFIERS, "MusicBrainz", "https://musicbrainz.org/recording/x")
        self.assertEqual(revision["state"], "prepared")
        applied = revisions.apply_revision(revision["id"])
        self.assertEqual(applied["state"], "applied")
        self.assertEqual(read_audio_tags(self.path)[0]["artist"], "Banda Nova")
        self.assertEqual(self.track()["year"], "2024")
        self.assertEqual(self.track()["identifiers"], IDENTIFIERS)
        self.assertTrue(os.path.isfile(self.track()["cover_path"]))
        self.assertNotEqual(Path(self.path).read_bytes(), self.original)
        self.assertEqual(self.track()["favorite"], True)
        self.assertEqual(self.track()["gain_db"], 2)

        undone = revisions.undo_revision(revision["id"])
        self.assertEqual(undone["state"], "undone")
        self.assertEqual(Path(self.path).read_bytes(), self.original)
        self.assertEqual(read_audio_tags(self.path)[0]["artist"], "Velho")
        self.assertEqual(self.track()["cover_path"], "")
        self.assertEqual(self.track()["identifiers"], {})
        self.assertEqual(revisions.undo_revision(revision["id"])["state"], "undone")

    def test_undo_refuses_later_edits(self):
        revision = revisions.prepare_revision("a", VALUES)
        revisions.apply_revision(revision["id"])
        current = library.load_library()
        current[0]["title"] = "Editado depois"
        library.save_library(current)
        with self.assertRaises(revisions.RevisionConflict):
            revisions.undo_revision(revision["id"])
        self.assertEqual(revisions.load_revision(revision["id"])["state"], "applied")
        self.assertEqual(self.track()["title"], "Editado depois")

    def test_failed_apply_restores_file_and_records_failure(self):
        revision = revisions.prepare_revision("a", VALUES)
        with patch.object(tag_editor, "write_verified", side_effect=OSError("disco cheio")):
            with self.assertRaises(revisions.RevisionError):
                revisions.apply_revision(revision["id"])
        self.assertEqual(Path(self.path).read_bytes(), self.original)
        self.assertEqual(revisions.load_revision(revision["id"])["state"], "failed")
        self.assertEqual(self.track()["artist"], "Velho")

    def test_external_track_changes_only_the_library(self):
        library.save_library([{
            "id": "l", "title": "Link", "artist": "Antigo", "album": "", "year": "",
            "source_type": "external", "external_url": "https://example.org/music",
            "favorite": True, "cover_path": "",
        }])
        revision = revisions.prepare_revision("l", {"artist": "Novo"}, identifiers=IDENTIFIERS)
        revisions.apply_revision(revision["id"])
        self.assertEqual(library.load_library()[0]["artist"], "Novo")
        self.assertTrue(library.load_library()[0]["favorite"])
        revisions.undo_revision(revision["id"])
        self.assertEqual(library.load_library()[0]["artist"], "Antigo")

    def test_reconcile_marks_incomplete_journal_as_failed(self):
        revision = revisions.prepare_revision("a", VALUES)
        self.assertEqual(revisions.reconcile_revisions(), 1)
        self.assertEqual(revisions.load_revision(revision["id"])["state"], "failed")

    def test_limit_isolation_and_cleanup(self):
        made = [revisions.prepare_revision("a", {"artist": f"Nome {index}"}) for index in range(10)]
        with self.assertRaises(ValueError):
            revisions.prepare_revision("a", VALUES)
        bob = select_user("bob")
        try:
            self.assertIsNone(revisions.load_revision(made[0]["id"]))
            self.assertEqual(revisions.list_revisions(), [])
            self.assertFalse(revisions.delete_revision(made[0]["id"]))
            with self.assertRaises(revisions.RevisionError):
                revisions.apply_revision(made[0]["id"])
        finally:
            reset_user(bob)
        self.assertTrue(revisions.delete_revision(made[0]["id"]))
        self.assertIsNotNone(revisions.prepare_revision("a", VALUES))


if __name__ == "__main__":
    unittest.main()
