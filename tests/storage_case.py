import os
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from core import (jobs, library, playlist, lyrics, audio_settings, match_store,
                  metadata_enrichment, metadata_revisions, navidrome_config,
                  transfer_store)
from core.user_storage import select_user, reset_user


class StorageCase(unittest.TestCase):
    """Todos os testes usam storage descartável, nunca a coleção do usuário."""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.dict(os.environ, MEDIA_PLAY_DATA=os.path.join(self.root, "private")))
        self.stack.callback(reset_user, select_user(None))
        covers = os.path.join(self.root, "covers")
        self.media = os.path.join(self.root, "media")
        values = {
            "STORAGE_DIR": self.root,
            "COVERS_DIR": covers,
            "MEDIA_DIR": self.media,
            "LIBRARY_JSON": os.path.join(self.root, "library.json"),
            "DEFAULT_COVER": os.path.join(covers, "default_cover.png"),
        }
        for name, value in values.items():
            self.stack.enter_context(patch.object(library, name, value))
        self.stack.enter_context(patch.object(playlist, "STORAGE_DIR", self.root))
        self.stack.enter_context(patch.object(lyrics, "LEGACY_LYRICS_DIR", os.path.join(self.root, "lyrics")))
        self.stack.enter_context(patch.object(
            audio_settings, "LEGACY_SETTINGS", os.path.join(self.root, "audio_settings.json")
        ))
        self.stack.enter_context(patch.object(
            playlist, "PLAYLISTS_JSON", os.path.join(self.root, "playlists.json")
        ))
        self.stack.enter_context(patch.object(
            transfer_store, "LEGACY_TRANSFERS", os.path.join(self.root, "transfers")
        ))
        self.stack.enter_context(patch.object(
            match_store, "DECISIONS_FILE", os.path.join(self.root, "matching.json")
        ))
        self.stack.enter_context(patch.object(
            jobs, "LEGACY_JOBS", os.path.join(self.root, "jobs")
        ))
        self.stack.enter_context(patch.object(
            metadata_enrichment, "LEGACY_CACHE", os.path.join(self.root, "metadata_cache.json")
        ))
        self.stack.enter_context(patch.object(
            metadata_revisions, "LEGACY_REVISIONS", os.path.join(self.root, "metadata_revisions")
        ))
        self.stack.enter_context(patch.object(
            navidrome_config, "LEGACY_FILE", os.path.join(self.root, "navidrome", "connection.json")
        ))

    def add_links(self):
        library.add_external_track("https://open.spotify.com/track/123", "Spotify test")
        return library.add_external_track("https://example.org/music/456", "Generic test")
