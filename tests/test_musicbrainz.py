import json
import socket
import unittest
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from core import musicbrainz as mb


RELEASE = "3f3b32d2-3d3f-4d0a-9d19-1d62c2cc0a11"
RECORDING = "8f2b0e6c-4a6a-4d2e-8f55-4a7c6f0f1b22"


class Clock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def value(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def public_resolver(host, port, kind):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]


def private_resolver(host, port, kind):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]


class Transport:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers, timeout):
        self.calls.append((url, dict(headers), timeout))
        response = self.responses.pop(0)
        return response(url) if callable(response) else response


def response(status, body=b"", headers=None):
    return mb._Response(status, headers or {}, body)


def json_response(payload, status=200):
    return response(status, json.dumps(payload).encode("utf-8"), {"Content-Type": "application/json"})


def search_payload(*ids):
    return {"recordings": [
        {
            "id": value,
            "title": f"Title {index}",
            "score": 90 - index,
            "artist-credit": [{"name": f"Artist {index}"}],
            "releases": [
                {"id": RELEASE, "title": "Release", "date": "2024-05-01", "status": "Official"}
            ],
        }
        for index, value in enumerate(ids)
    ]}


class ClientTests(unittest.TestCase):
    def client(self, *responses, resolver=public_resolver):
        self.clock = Clock()
        self.transport = Transport(*responses)
        limiter = mb.RateLimiter(clock=self.clock.value, sleep=self.clock.sleep)
        return mb.MusicBrainzClient(
            transport=self.transport,
            resolver=resolver,
            limiter=limiter,
            clock=self.clock.value,
            sleep=self.clock.sleep,
        )

    def test_search_escapes_query_uses_agent_and_returns_candidates(self):
        client = self.client(json_response(search_payload(RECORDING)))
        result = client.search_recordings("A+B", "Cantor", limit=50)
        self.assertEqual(result["recordings"][0]["id"], RECORDING)
        self.assertEqual(result["recordings"][0]["artist"], "Artist 0")
        self.assertEqual(result["recordings"][0]["releases"][0]["year"], "2024")
        url, headers, timeout = self.transport.calls[0]
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["query"], ['recording:"A\\+B" AND artist:"Cantor"'])
        self.assertEqual(query["limit"], ["10"])
        self.assertEqual(headers["User-Agent"], mb.USER_AGENT)
        self.assertIn("github.com", mb.USER_AGENT)
        self.assertEqual(timeout, mb.TIMEOUT)

    def test_rate_limit_spaces_attempts_and_cancel_stops_waiting(self):
        client = self.client(json_response(search_payload(RECORDING)), json_response(search_payload(RECORDING)))
        client.search_recordings("A")
        client.search_recordings("B")
        self.assertEqual(len(self.transport.calls), 2)
        self.assertGreaterEqual(self.clock.sleeps[0], 1.1)
        with self.assertRaises(mb.Cancelled):
            client.search_recordings("C", cancel=lambda: True)
        self.assertEqual(len(self.transport.calls), 2)

    def test_retries_are_bounded_and_retry_after_is_capped(self):
        retry = response(429, b"", {"Retry-After": "60"})
        unavailable = response(503)
        client = self.client(retry, unavailable, json_response(search_payload(RECORDING)))
        result = client.search_recordings("A")
        self.assertEqual(len(result["recordings"]), 1)
        self.assertEqual(self.clock.sleeps, [30.0, 2.0])
        self.assertEqual(len(self.transport.calls), 3)

        client = self.client(response(429, b"", {"Retry-After": "1"}), response(429), response(429))
        with self.assertRaises(mb.RateLimited):
            client.search_recordings("A")
        self.assertEqual(len(self.transport.calls), 3)

    def test_unsafe_redirect_and_private_host_are_rejected(self):
        client = self.client(response(302, b"", {"Location": "http://example.org/next"}))
        with self.assertRaises(mb.UnsafeURL):
            client.search_recordings("A")
        self.assertEqual(len(self.transport.calls), 1)

        client = self.client(json_response(search_payload(RECORDING)), resolver=private_resolver)
        with self.assertRaises(mb.UnsafeURL):
            client.search_recordings("A")
        self.assertEqual(self.transport.calls, [])

    def test_oversized_response_and_bad_json_are_rejected(self):
        client = self.client(response(200, b"x" * (mb.MAX_JSON_BYTES + 1)))
        with self.assertRaises(mb.ResponseError):
            client.search_recordings("A")
        client = self.client(response(200, b"<html></html>"))
        with self.assertRaises(mb.ResponseError):
            client.search_recordings("A")

    def test_lookup_validates_id_and_uses_release_includes(self):
        client = self.client(json_response({"id": RECORDING, "title": "Title"}))
        result = client.lookup_recording(RECORDING.upper())
        self.assertEqual(result["recordings"][0]["id"], RECORDING)
        self.assertIn("artist-credits", parse_qs(urlsplit(self.transport.calls[0][0]).query)["inc"][0])
        with self.assertRaises(ValueError):
            client.lookup_recording("not-a-uuid")

    def test_cover_art_validates_image_and_reports_absence(self):
        image = BytesIO()
        Image.new("RGB", (20, 20), "blue").save(image, format="PNG")
        client = self.client(response(200, image.getvalue()), response(404))
        cover = client.cover_art(RELEASE)
        with Image.open(BytesIO(cover)) as result:
            self.assertEqual(result.format, "JPEG")
        self.assertIsNone(client.cover_art(RELEASE))
        with self.assertRaises(ValueError):
            client.cover_art("../etc/passwd")


if __name__ == "__main__":
    unittest.main()
