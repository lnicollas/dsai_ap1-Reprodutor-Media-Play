import os
import socket
from unittest.mock import patch

from core import navidrome_browser as browser
from core import navidrome_config as config
from core import navidrome_library as remote_library
from core import navidrome_playback as playback
from core.subsonic_client import MSG_UNAVAILABLE, NetworkError, StreamResult
from core.user_storage import select_user
from storage_case import StorageCase

KEY = "chave-de-teste-com-32-caracteres"
TRACK = {
    "id": "navidrome:abc123:t1", "source_type": "navidrome", "platform": "Navidrome",
    "remote_id": "t1", "connection_fingerprint": "abc123", "title": "Remota", "duration": 10,
}


def _resolver(address):
    def resolve(host, port):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port or 0))]
    return resolve


class FakeClient:
    def __init__(self, failure=None):
        self.failure = failure
        self.calls = []

    def stream(self, remote_id, *, range_header=None):
        self.calls.append((remote_id, range_header))
        if self.failure is not None:
            raise self.failure(MSG_UNAVAILABLE)
        return StreamResult(body=b"audio", content_type="audio/mpeg", headers={})


class BrowserSourceTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.dict(os.environ, MEDIA_PLAY_CREDENTIAL_KEY=KEY))
        select_user("alice")
        config.save_connection("https://music.example.org", "ana", "segredo-muito-forte")
        self.track = dict(TRACK, connection_fingerprint=config.fingerprint())
        self.track["id"] = remote_library.track_id(config.fingerprint(), "t1")
        self.cache = {}

    def test_api_base_validation(self):
        cases = {
            "http://127.0.0.1:8000": "http://127.0.0.1:8000",
            "https://api.example.org/music/": "https://api.example.org/music",
            "https://user:pass@api.example.org": None,
            "https://api.example.org/?x=1": None,
            "http://192.168.1.10:8000": None,
            "ftp://api.example.org": None,
            "": None,
        }
        public = _resolver("93.184.216.34")
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(browser.api_base_url(raw, resolver=public), expected)
        self.assertIsNone(
            browser.api_base_url("https://api.example.org", resolver=_resolver("10.0.0.5"))
        )

    def test_gateway_token_is_opaque_and_reused(self):
        with patch.dict(os.environ, {browser.ENV_API_BASE: "http://127.0.0.1:8000"}), \
                patch.object(browser, "api_available", return_value=True):
            first = browser.browser_source(self.track, "alice", self.cache, now=1000)
            second = browser.browser_source(self.track, "alice", self.cache, now=1001)
        token = first["src"].rsplit("/", 1)[-1]
        self.assertTrue(first["src"].startswith("http://127.0.0.1:8000/navidrome/stream/"))
        self.assertEqual(first["src"], second["src"])
        self.assertFalse(first["fallback"])
        self.assertIsNone(first["warning"])
        for secret in ("music.example.org", "ana", "segredo", "abc123"):
            self.assertNotIn(secret, token)
        self.assertEqual(playback.verify(token, "alice", config.load_connection(), now=1001), self.track["id"])

    def test_fallback_uses_only_audio_bytes_and_warns(self):
        fake = FakeClient()
        with patch.dict(os.environ, {browser.ENV_API_BASE: "http://127.0.0.1:8000"}), \
                patch.object(browser, "api_available", return_value=False), \
                patch.object(browser, "build_client", return_value=fake):
            result = browser.browser_source(self.track, "alice", self.cache, now=1000)
        self.assertTrue(result["fallback"])
        self.assertEqual(result["warning"], browser.MSG_API_UNAVAILABLE)
        self.assertTrue(result["src"].startswith("data:audio/mpeg;base64,"))
        for secret in ("music.example.org", "ana", "segredo"):
            self.assertNotIn(secret, result["src"])
        self.assertEqual(fake.calls, [("t1", None)])

    def test_failed_fallback_and_mismatched_account(self):
        with patch.object(browser, "api_available", return_value=False), \
                patch.object(browser, "build_client", return_value=FakeClient(NetworkError)):
            with self.assertRaises(ValueError) as failed:
                browser.browser_source(self.track, "alice", self.cache, now=1000)
        self.assertEqual(str(failed.exception), browser.MSG_FALLBACK_FAILED)
        other = dict(self.track, connection_fingerprint="outra")
        with self.assertRaises(ValueError) as wrong:
            browser.browser_source(other, "alice", self.cache, now=1000)
        self.assertEqual(str(wrong.exception), browser.MSG_NO_TRACK)


if __name__ == "__main__":
    import unittest
    unittest.main()
