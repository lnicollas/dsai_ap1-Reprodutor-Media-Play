import os
from unittest.mock import patch

from api_case import ApiCase
from core import navidrome_config as config
from core import navidrome_library as remote_library
from core.subsonic_client import MSG_UNAVAILABLE, NetworkError, StreamResult
from core.user_storage import select_user

KEY = "chave-de-teste-com-32-caracteres"
RECORD = {"remote_id": "t1", "title": "Remota", "artist": "Ana", "album": "Álbum", "duration": 100}


class FakeClient:
    def __init__(self, failure=None):
        self.failure = failure
        self.calls = []

    def stream(self, track_id, *, range_header=None, max_bytes=None):
        self.calls.append((track_id, range_header, max_bytes))
        if self.failure is not None:
            raise self.failure(MSG_UNAVAILABLE)
        return StreamResult(
            body=b"AUDIO", content_type="audio/mpeg", status=206 if range_header else 200,
            headers={
                "Content-Type": "audio/mpeg", "Content-Length": "5", "Accept-Ranges": "bytes",
                "Content-Range": "bytes 0-4/10", "ETag": '"abc"', "Set-Cookie": "secret=1",
            },
        )


class NavidromeApiTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.dict(os.environ, MEDIA_PLAY_CREDENTIAL_KEY=KEY))
        select_user("alice")
        config.save_connection("https://music.example.org", "ana", "segredo-muito-forte")
        result = remote_library.import_tracks([RECORD])
        self.track_id = result["imported"][0]
        select_user(None)

    def token(self):
        data = self.call("POST", "/navidrome/playback-token", json={"track_id": self.track_id})
        return data["token"]

    def test_token_is_scoped_and_seek_headers_are_filtered(self):
        token = self.token()
        self.assertNotIn("music.example.org", token)
        self.assertNotIn("segredo", token)
        fake = FakeClient()
        with patch("api.routes_navidrome.build_client", return_value=fake):
            response = self.call("GET", f"/navidrome/stream/{token}", 206, headers={
                **self.headers, "Range": "bytes=0-4",
            })
        self.assertEqual(response.content, b"AUDIO")
        self.assertEqual(response.headers["content-range"], "bytes 0-4/10")
        self.assertEqual(response.headers["content-length"], "5")
        self.assertEqual(response.headers["accept-ranges"], "bytes")
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(fake.calls, [("t1", "bytes=0-4", None)])

    def test_token_only_stream_for_browser(self):
        token = self.token()
        fake = FakeClient()
        with patch("api.routes_navidrome.build_client", return_value=fake):
            response = self.call("GET", f"/navidrome/stream/{token}", headers={})
        self.assertEqual(response.content, b"AUDIO")
        self.assertEqual(fake.calls, [("t1", None, None)])

    def test_other_account_and_unknown_track_are_denied(self):
        token = self.token()
        bob = self.login("bob")
        self.call("GET", f"/navidrome/stream/{token}", 403, headers=bob)
        self.call("POST", "/navidrome/playback-token", 404, headers=bob, json={"track_id": self.track_id})
        self.call("POST", "/navidrome/playback-token", 404, json={"track_id": "navidrome:abc123:missing"})
        self.call("GET", "/navidrome/stream/" + "forgado.0" * 2, 403)

    def test_invalid_range_and_upstream_failure_are_safe(self):
        token = self.token()
        self.call("GET", f"/navidrome/stream/{token}", 400, headers={**self.headers, "Range": "bytes=abc"})
        self.call("GET", f"/navidrome/stream/{token}", 400,
                  headers={**self.headers, "Range": "bytes=0-9" * 20})
        with patch("api.routes_navidrome.build_client", return_value=FakeClient(NetworkError)):
            response = self.call("GET", f"/navidrome/stream/{token}", 502)
        self.assertNotIn("music.example.org", str(response))
        self.assertNotIn("segredo", str(response))
        self.assertEqual(response["detail"], MSG_UNAVAILABLE)

    def test_missing_connection_and_invalid_token(self):
        token = self.token()
        self.call("GET", "/navidrome/stream/x.y", 403)
        self.call("POST", "/navidrome/playback-token", 422, json={"track_id": ""})
        select_user("alice")
        config.clear_connection()
        self.call("POST", "/navidrome/playback-token", 400, json={"track_id": self.track_id})
        self.call("GET", f"/navidrome/stream/{token}", 400)
