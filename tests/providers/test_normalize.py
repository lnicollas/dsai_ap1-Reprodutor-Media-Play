import socket
import unittest
from unittest.mock import Mock

from hypothesis import given, strategies as st

from core.providers import normalize


def public_dns(host, port, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))]


class NormalizeTests(unittest.TestCase):
    def test_text_strips_markup_entities_controls_and_hidden_script(self):
        self.assertEqual(normalize.text("<b>Caf&eacute;</b> \x00  azul"), "Café azul")
        self.assertEqual(normalize.text("before<script>alert(1)</script>after"), "beforeafter")
        self.assertEqual(normalize.text("&lt;b&gt;Safe&lt;/b&gt;"), "Safe")
        self.assertEqual(normalize.text(123), "")
        self.assertEqual(normalize.text(" long text ", limit=4), "long")

    @given(st.text(max_size=1000))
    def test_text_normalization_is_bounded_and_idempotent(self, value):
        normalized = normalize.text(value, limit=80)
        self.assertLessEqual(len(normalized), 80)
        self.assertEqual(normalize.text(normalized, limit=80), normalized)
        self.assertNotIn("<", normalized)

    def test_artist_shapes_and_deduplication(self):
        for value in ("Ana", {"name": "Ana"}, ["Ana", {"name": "Ana"}, None]):
            self.assertEqual(normalize.artists(value), ("Ana",))
        self.assertEqual(normalize.artists(None), ())
        self.assertEqual(normalize.artists(["Ana", "Bia"]), ("Ana", "Bia"))

    def test_duration_shapes_and_invalid_values(self):
        for value, expected in ((12.5, 12500), ("03:02", 182000), ("1:02:03", 3723000),
                                ("12.3", 12300), (0, 0), (None, None), (-1, None),
                                (True, None), ("1:99", None), (float("inf"), None),
                                ("abc", None), (1e100, None)):
            with self.subTest(value=value):
                self.assertEqual(normalize.duration_ms(value), expected)
        self.assertEqual(normalize.duration_ms(1234, unit="milliseconds"), 1234)

    @given(st.floats(allow_infinity=True, allow_nan=True))
    def test_duration_never_returns_out_of_bounds_value(self, value):
        result = normalize.duration_ms(value)
        self.assertTrue(result is None or isinstance(result, int) and 0 <= result <= 604800000)

    def test_dates_preserve_precision_and_validate_calendar(self):
        for value in ("2024", "2024-02", "2024-02-29"):
            self.assertEqual(normalize.release_date(value), value)
        for value in ("0000", "2023-02-29", "2024-13", "2024-01-00", "today", 2024):
            self.assertIsNone(normalize.release_date(value))

    def test_identifiers_are_not_silently_modified(self):
        self.assertEqual(normalize.remote_id(123), "123")
        self.assertEqual(normalize.remote_id("ABC_123-xy"), "ABC_123-xy")
        for value in ("", "a b", "a\nb", True, None, "x" * 501):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize.remote_id(value)

    def test_media_url_rejects_unsafe_shapes_before_dns(self):
        dns = Mock(side_effect=AssertionError("Must not resolve unsafe URL"))
        for value in ("http://cdn.example.org/a", "https://u:p@cdn.example.org/a",
                      "https://127.0.0.1/a", "https://localhost/a", "https://foo.local/a",
                      "https://cdn.example.org:444/a", "https://cdn.example.org/a#fragment",
                      "https://cdn.example.org/a\nb", "https://cdn.example.org\\a", None):
            with self.subTest(value=value):
                self.assertIsNone(normalize.media_url(value, resolver=dns))
        dns.assert_not_called()

    def test_media_url_requires_all_dns_answers_to_be_public(self):
        self.assertEqual(normalize.media_url("https://CDN.Example.org:443/a",
                                            resolver=public_dns), "https://cdn.example.org/a")
        for address in ("127.0.0.1", "169.254.169.254", "10.0.0.1", "::1"):
            dns = lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]
            self.assertIsNone(normalize.media_url("https://cdn.example.org/a", resolver=dns))
        self.assertIsNone(normalize.media_url("https://cdn.example.org", resolver=lambda *a, **k: []))
        self.assertIsNone(normalize.media_url("https://cdn.example.org", resolver=Mock(side_effect=OSError)))
