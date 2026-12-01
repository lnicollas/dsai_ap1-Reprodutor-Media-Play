import os
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from core import navidrome_playback as playback
from core.subsonic_client import StreamResult
from core.user_storage import database

KEY = "chave-de-teste-com-32-caracteres"
ALICE = SimpleNamespace(key_fingerprint="abc123")
BOB = SimpleNamespace(key_fingerprint="abc123")
OTHER_CONNECTION = SimpleNamespace(key_fingerprint="def456")
TRACK_ID = "navidrome:abc123:t1"


class PlaybackTokenTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        stack = patch.dict(os.environ, MEDIA_PLAY_CREDENTIAL_KEY=KEY, MEDIA_PLAY_DATA=self.temp.name)
        stack.start()
        self.addCleanup(stack.stop)

    def test_round_trip_and_opaque_contents(self):
        token = playback.issue("alice", TRACK_ID, ALICE, now=1000)
        self.assertEqual(playback.verify(token, "alice", ALICE, now=1001), TRACK_ID)
        self.assertNotIn("https://", token)
        self.assertNotIn("abc123", token)
        self.assertNotIn("alice", token)
        self.assertNotIn("t1", token)
        self.assertLessEqual(len(token), playback.MAX_TOKEN_CHARS)

    def test_resolve_without_bearer_and_unknown_index(self):
        token = playback.issue("alice", TRACK_ID, ALICE, now=1000)
        self.assertEqual(playback.resolve(token, now=1001), ("alice", TRACK_ID, "abc123"))
        with database() as connection:
            connection.execute("DELETE FROM playback_tokens")
        with self.assertRaises(playback.TokenError) as unknown:
            playback.resolve(token, now=1001)
        self.assertEqual(str(unknown.exception), playback.MSG_INVALID_TOKEN)

    def test_forged_malformed_and_expired_tokens(self):
        token = playback.issue("alice", TRACK_ID, ALICE, now=1000)
        forged = token[:-1] + ("0" if token[-1] != "0" else "1")
        for candidate in (forged, token + "x", token.replace(".", ""), "", "a.zz", 42, token * 100):
            with self.subTest(candidate=candidate), self.assertRaises(playback.TokenError) as error:
                playback.verify(candidate, "alice", ALICE, now=1001)
            if isinstance(candidate, str) and candidate:
                self.assertEqual(str(error.exception), playback.MSG_INVALID_TOKEN)
        with self.assertRaises(playback.TokenError) as expired:
            playback.verify(token, "alice", ALICE, now=1000 + playback.TOKEN_SECONDS + 1)
        self.assertEqual(str(expired.exception), playback.MSG_EXPIRED_TOKEN)

    def test_other_account_and_other_connection(self):
        token = playback.issue("alice", TRACK_ID, ALICE, now=1000)
        self.assertEqual(playback.verify_identity(token, "alice", now=1001), TRACK_ID)
        with self.assertRaises(playback.TokenError) as other_user:
            playback.verify_identity(token, "bob", now=1001)
        self.assertEqual(str(other_user.exception), playback.MSG_OTHER_ACCOUNT)
        with self.assertRaises(playback.TokenError) as other_user:
            playback.verify(token, "bob", ALICE, now=1001)
        self.assertEqual(str(other_user.exception), playback.MSG_OTHER_ACCOUNT)
        with self.assertRaises(playback.TokenError):
            playback.verify(token, "alice", OTHER_CONNECTION, now=1001)
        self.assertEqual(BOB.key_fingerprint, ALICE.key_fingerprint)

    def test_invalid_track_ids_and_missing_key(self):
        for track_id in ("", " https://evil.example/t1", "a b", "x" * (playback.MAX_TRACK_ID + 1)):
            with self.subTest(track_id=track_id), self.assertRaises(playback.TokenError):
                playback.issue("alice", track_id, ALICE)
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(Exception):
            playback.issue("alice", TRACK_ID, ALICE)

    def test_audio_validation_filters_headers_and_bounds_size(self):
        result = StreamResult(
            body=b"audio", content_type="audio/mpeg; charset=binary", status=206,
            headers={"Content-Range": "bytes 0-4/10", "Set-Cookie": "secret", "ETag": '"x"'},
        )
        checked = playback.validate_audio(result, max_bytes=5)
        self.assertEqual(checked["content_type"], "audio/mpeg")
        self.assertEqual(checked["status"], 206)
        self.assertEqual(checked["headers"], {"Content-Range": "bytes 0-4/10", "ETag": '"x"'})
        with self.assertRaises(playback.PlaybackError) as audio:
            playback.validate_audio(StreamResult(body=b"a", content_type="text/html", headers={}))
        self.assertEqual(str(audio.exception), playback.MSG_BAD_AUDIO)
        with self.assertRaises(playback.PlaybackError) as large:
            playback.validate_audio(result, max_bytes=4)
        self.assertEqual(str(large.exception), playback.MSG_TOO_LARGE)
        with self.assertRaises(playback.PlaybackError):
            playback.validate_audio(object())


if __name__ == "__main__":
    unittest.main()
