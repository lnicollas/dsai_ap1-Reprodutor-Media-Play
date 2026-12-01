import hashlib
import unittest
from unittest.mock import patch

from core.providers.base import RemoteTrack
from core.providers.mapping import (
    DEFAULT_COVER,
    UNKNOWN_ALBUM,
    UNKNOWN_ARTIST,
    UNKNOWN_GENRE,
    as_library_record,
)
from core.providers.registry import get


class MappingTests(unittest.TestCase):
    def setUp(self):
        self.descriptor = get("spotify")

    def test_record_is_deterministic_and_uses_provider_scoped_id(self):
        track = RemoteTrack(remote_id="123", title="Song", url="https://open.spotify.com/track/123")
        first = as_library_record(track, self.descriptor)
        second = as_library_record(track, self.descriptor)
        self.assertEqual(first, second)
        expected = "ext_" + hashlib.sha256(b"spotify:123").hexdigest()
        self.assertEqual(first["id"], expected)
        self.assertEqual(len(expected), 68)

    def test_id_changes_with_provider_or_remote_id(self):
        track = RemoteTrack(remote_id="123", title="Song", url="https://open.spotify.com/track/123")
        other_provider = as_library_record(track, get("deezer"))
        other_track = as_library_record(
            RemoteTrack(remote_id="124", title="Song", url="https://open.spotify.com/track/124"),
            self.descriptor,
        )
        self.assertNotEqual(as_library_record(track, self.descriptor)["id"], other_provider["id"])
        self.assertNotEqual(as_library_record(track, self.descriptor)["id"], other_track["id"])

    def test_fields_match_the_library_shape(self):
        track = RemoteTrack(
            remote_id="123",
            title="Song",
            artists=("Ana", "Bia"),
            album="Album",
            duration_ms=182000,
            url="https://open.spotify.com/track/123",
            image_url="https://cdn.example.org/cover.jpg",
        )
        record = as_library_record(track, self.descriptor)
        self.assertEqual(record["source_type"], "external")
        self.assertEqual(record["platform"], "Spotify")
        self.assertEqual(record["external_url"], "https://open.spotify.com/track/123")
        self.assertEqual(record["filepath"], "")
        self.assertEqual(record["filename"], "")
        self.assertEqual(record["title"], "Song")
        self.assertEqual(record["artist"], "Ana, Bia")
        self.assertEqual(record["album"], "Album")
        self.assertEqual(record["duration"], 182)
        self.assertEqual(record["duration_str"], "03:02")
        self.assertEqual(record["cover_path"], "https://cdn.example.org/cover.jpg")
        self.assertFalse(record["favorite"])
        self.assertEqual(record["year"], "N/A")
        self.assertEqual(record["genre"], UNKNOWN_GENRE)

    def test_missing_optional_fields_use_documented_fallbacks(self):
        record = as_library_record(
            RemoteTrack(remote_id="123", title="Song", url="https://open.spotify.com/track/123"),
            self.descriptor,
        )
        self.assertEqual(record["artist"], UNKNOWN_ARTIST)
        self.assertEqual(record["album"], UNKNOWN_ALBUM)
        self.assertEqual(record["duration"], 0)
        self.assertEqual(record["duration_str"], "—")
        self.assertEqual(record["cover_path"], DEFAULT_COVER)

    def test_mapping_is_pure_and_never_writes(self):
        track = RemoteTrack(remote_id="123", title="Song", url="https://open.spotify.com/track/123")
        with patch("builtins.open", side_effect=AssertionError("no file access")), \
                patch("os.makedirs", side_effect=AssertionError("no directory creation")):
            record = as_library_record(track, self.descriptor)
        self.assertIsInstance(record, dict)
        self.assertEqual(track.title, "Song")

    def test_invalid_arguments_fail_without_partial_records(self):
        with self.assertRaises(TypeError):
            as_library_record({"remote_id": "1"}, self.descriptor)
        with self.assertRaises(TypeError):
            as_library_record(RemoteTrack(remote_id="1", title="Song"), {"id": "spotify"})
        with self.assertRaises(ValueError):
            as_library_record(RemoteTrack(remote_id="1", title="Song"), self.descriptor)

    def test_record_contains_no_secret_material(self):
        record = as_library_record(
            RemoteTrack(remote_id="1", title="Song", url="https://open.spotify.com/track/1"),
            self.descriptor,
        )
        text = repr(record).lower()
        for word in ("token", "secret", "authorization", "password", "cookie"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
