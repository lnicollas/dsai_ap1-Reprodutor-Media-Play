from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import library, metadata_enrichment as enrichment
from core import metadata_revisions as revisions
from core import musicbrainz
from core.user_storage import reset_user, select_user
from storage_case import StorageCase

APP = str(Path(__file__).resolve().parents[1] / "app.py")
RECORDING = "8f2b0e6c-4a6a-4d2e-8f55-4a7c6f0f1b22"
RELEASE_A = "1c1b32d2-3d3f-4d0a-9d19-1d62c2cc0a11"
RELEASE_B = "2c2b32d2-3d3f-4d0a-9d19-1d62c2cc0a11"


def payload():
    return {
        "source": "MusicBrainz",
        "recordings": [{
            "id": RECORDING,
            "title": "Música certa",
            "artist": "Banda certa",
            "score": 100,
            "isrcs": ["BRABC240001"],
            "url": f"https://musicbrainz.org/recording/{RECORDING}",
            "releases": [
                {"id": RELEASE_A, "title": "Álbum A", "artist": "Banda A", "year": "2020"},
                {"id": RELEASE_B, "title": "Álbum B", "artist": "Banda B", "year": "2024"},
            ],
        }],
    }


class MetadataUiTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch("core.player.PYGAME_AVAILABLE", False))
        token = select_user("metadata_ui")
        self.addCleanup(reset_user, token)
        library.save_library([{
            "id": "link1", "title": "Musica", "artist": "Antigo", "album": "",
            "album_artist": "", "year": "", "source_type": "external",
            "external_url": "https://example.org/musica", "favorite": True, "cover_path": "",
        }])

    def open_app(self):
        app = AppTest.from_file(APP)
        app.session_state["identity"] = "metadata_ui"
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        app.sidebar.radio[0].set_value("📚 Biblioteca de Mídias").run()
        self.assertEqual(len(app.exception), 0)
        return app

    def track(self):
        return next(item for item in library.load_library() if item["id"] == "link1")

    def test_consent_review_apply_and_undo(self):
        with patch.object(enrichment, "search", return_value=payload()) as search:
            app = self.open_app()
            self.assertTrue(app.button(key="metadata_search").disabled)
            app.checkbox(key="metadata_consent_link1").set_value(True).run()
            app.button(key="metadata_search").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(search.call_count, 1)
            app.selectbox(key="metadata_release").set_value("Álbum B (2024)").run()
            self.assertTrue(any("Álbum B" in item.value for item in app.caption))

            app.checkbox(key="metadata_field_artist").set_value(True).run()
            app.button(key="metadata_apply").click().run()
            app.run()
            self.assertEqual(len(app.exception), 0)
            applied = self.track()
            self.assertEqual(applied["artist"], "Banda certa")
            self.assertEqual(applied["album"], "")
            self.assertEqual(applied["year"], "")
            self.assertTrue(applied["favorite"])
            self.assertEqual(applied["identifiers"]["musicbrainz_recording_id"], RECORDING)
            revision = revisions.list_revisions()[0]
            self.assertEqual(revision["state"], "applied")

            app.button(key=f"metadata_undo_{revision['id']}").click().run()
            app.run()
            self.assertEqual(len(app.exception), 0)
            undone = self.track()
            self.assertEqual(undone["artist"], "Antigo")
            self.assertEqual(undone["identifiers"], {})
            self.assertEqual(revisions.load_revision(revision["id"])["state"], "undone")

    def test_cover_failure_keeps_library_and_reports_error(self):
        with patch.object(enrichment, "search", return_value=payload()):
            with patch.object(musicbrainz, "cover_art", side_effect=musicbrainz.RateLimited(musicbrainz.MSG_RATE_LIMITED)):
                app = self.open_app()
                app.checkbox(key="metadata_consent_link1").set_value(True).run()
                app.button(key="metadata_search").click().run()
                app.selectbox(key="metadata_release").set_value("Álbum B (2024)").run()
                app.checkbox(key="metadata_cover_2c2b32d2_3d3f_4d0a_9d19_1d62c2cc0a11").set_value(True).run()
                app.checkbox(key="metadata_field_cover").set_value(True).run()
                app.checkbox(key="metadata_field_artist").set_value(True).run()
                app.button(key="metadata_apply").click().run()
                self.assertEqual(len(app.exception), 0)
                self.assertTrue(any(musicbrainz.MSG_RATE_LIMITED in item.value for item in app.error))
                self.assertEqual(self.track()["artist"], "Antigo")
                self.assertEqual(revisions.list_revisions(), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
